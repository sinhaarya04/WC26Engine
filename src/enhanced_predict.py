#!/usr/bin/env python3
"""
Enhanced Predict — Poisson-model predictor for all 72 WC2026 group-stage matches.

Uses ELO-derived expected goals (lambdas) from the feature engine, runs a bivariate
Poisson simulation, and picks the most-likely scoreline. Also computes group standings.

Results are cached to ../predictions_cache.json so they survive session restarts.
"""

import json
import math
import sys
from collections import defaultdict
from pathlib import Path

from feature_engine import build_match_features
from research_overrides import OVERRIDES

ROOT = Path(__file__).resolve().parent.parent
CACHE_PATH = ROOT / "predictions_cache.json"
MAX_GOALS = 7  # max goals per team to evaluate in Poisson grid


# ---------- Poisson math ----------
def poisson_pmf(k: int, lam: float) -> float:
    """P(X=k) for Poisson(lam)."""
    return (lam ** k) * math.exp(-lam) / math.factorial(k)


def score_probabilities(lam_h: float, lam_a: float) -> dict:
    """
    Compute probability matrix for all scorelines up to MAX_GOALS-MAX_GOALS.
    Returns dict with keys: 'home_win', 'draw', 'away_win', 'scores' (sorted list).
    """
    scores = {}
    home_win = draw = away_win = 0.0

    for h in range(MAX_GOALS + 1):
        ph = poisson_pmf(h, lam_h)
        for a in range(MAX_GOALS + 1):
            pa = poisson_pmf(a, lam_a)
            p = ph * pa
            scores[(h, a)] = p
            if h > a:
                home_win += p
            elif h == a:
                draw += p
            else:
                away_win += p

    # Normalize (we truncated at MAX_GOALS)
    total = home_win + draw + away_win
    home_win /= total
    draw /= total
    away_win /= total

    sorted_scores = sorted(scores.items(), key=lambda x: -x[1])
    return {
        "home_win": home_win,
        "draw": draw,
        "away_win": away_win,
        "scores": sorted_scores,
    }


def pick_score(probs: dict, lam_h: float, lam_a: float) -> tuple[int, int]:
    """
    Pick scoreline using a blend of mode (most likely) and rounded expected goals.

    For mismatches (elo gap > 200), uses rounded lambdas to produce more realistic
    high-scoring lines. For close games, uses the Poisson mode but breaks draw ties
    when one team is clearly favored.
    """
    best_score, best_p = probs["scores"][0]

    # For big mismatches, round the expected goals to get realistic scorelines
    elo_gap = abs(lam_h - lam_a)
    if elo_gap > 0.45:
        h = max(0, round(lam_h))
        a = max(0, round(lam_a))
        if h == a and probs["home_win"] > probs["away_win"]:
            h += 1
        elif h == a and probs["away_win"] > probs["home_win"]:
            a += 1
        return (h, a)

    # For close matches, use the mode but prefer decisive results when warranted
    if best_score[0] == best_score[1] and max(probs["home_win"], probs["away_win"]) > 0.42:
        for score, p in probs["scores"]:
            if score[0] != score[1]:
                if p >= best_p * 0.55:
                    return score
                break

    return best_score


def predict_all_matches() -> list[dict]:
    """Generate predictions for all 72 group-stage matches."""
    features = build_match_features()
    predictions = []

    for f in features:
        probs = score_probabilities(f["home_lambda"], f["away_lambda"])
        mid = f["match_id"]

        # Use research override if available, otherwise Poisson model
        if mid in OVERRIDES:
            h_score, a_score, rationale = OVERRIDES[mid]
            source = "research"
        else:
            h_score, a_score = pick_score(probs, f["home_lambda"], f["away_lambda"])
            rationale = ""
            source = "poisson"

        predictions.append({
            "match_id": mid,
            "group": f["group"],
            "matchday": f["matchday"],
            "home_team": f["home_team"],
            "away_team": f["away_team"],
            "home_score": h_score,
            "away_score": a_score,
            "home_win_prob": round(probs["home_win"], 3),
            "draw_prob": round(probs["draw"], 3),
            "away_win_prob": round(probs["away_win"], 3),
            "home_lambda": f["home_lambda"],
            "away_lambda": f["away_lambda"],
            "home_elo": f["home_elo_eff"],
            "away_elo": f["away_elo_eff"],
            "kickoff": f["kickoff"],
            "source": source,
            "rationale": rationale,
        })

    return predictions


# ---------- Group standings ----------
def compute_standings(predictions: list[dict]) -> dict[str, list[dict]]:
    """Compute group standings from predicted results using FIFA tiebreakers."""
    from team_researcher import build_profiles
    profiles = build_profiles()
    # Build id→name lookup
    name_to_id = {p["name"]: pid for pid, p in profiles.items()}

    teams = defaultdict(lambda: {"pts": 0, "gf": 0, "ga": 0, "gd": 0, "w": 0, "d": 0, "l": 0})

    for p in predictions:
        h, a = p["home_score"], p["away_score"]
        ht, at = p["home_team"], p["away_team"]

        teams[(p["group"], ht)]["gf"] += h
        teams[(p["group"], ht)]["ga"] += a
        teams[(p["group"], at)]["gf"] += a
        teams[(p["group"], at)]["ga"] += h

        if h > a:
            teams[(p["group"], ht)]["pts"] += 3
            teams[(p["group"], ht)]["w"] += 1
            teams[(p["group"], at)]["l"] += 1
        elif h == a:
            teams[(p["group"], ht)]["pts"] += 1
            teams[(p["group"], ht)]["d"] += 1
            teams[(p["group"], at)]["pts"] += 1
            teams[(p["group"], at)]["d"] += 1
        else:
            teams[(p["group"], at)]["pts"] += 3
            teams[(p["group"], at)]["w"] += 1
            teams[(p["group"], ht)]["l"] += 1

    # Organize by group
    groups = defaultdict(list)
    for (grp, name), stats in teams.items():
        stats["name"] = name
        stats["group"] = grp
        stats["gd"] = stats["gf"] - stats["ga"]
        tid = name_to_id.get(name, 99)
        stats["seed"] = profiles.get(tid, {}).get("seed", 99)
        groups[grp].append(stats)

    # Sort each group: pts > gd > gf > seed (lower = better)
    for grp in groups:
        groups[grp].sort(key=lambda x: (-x["pts"], -x["gd"], -x["gf"], x["seed"]))

    return dict(groups)


# ---------- Display ----------
def display_predictions(predictions: list[dict]):
    """Pretty-print all predictions grouped by matchday."""
    print("=" * 80)
    print("  WC2026 GROUP STAGE PREDICTIONS — ELO-Poisson Model")
    print("=" * 80)

    by_matchday = defaultdict(list)
    for p in predictions:
        by_matchday[p["matchday"]].append(p)

    for md in sorted(by_matchday):
        print(f"\n{'─' * 80}")
        print(f"  MATCHDAY {md}")
        print(f"{'─' * 80}")
        for p in by_matchday[md]:
            flag = ""
            src = p.get("source", "poisson")
            if src == "research":
                # Check if this is an upset (draw/loss for the favorite)
                if p["home_win_prob"] > 0.45 and p["home_score"] <= p["away_score"]:
                    flag = "  ** UPSET"
                elif p["away_win_prob"] > 0.45 and p["away_score"] <= p["home_score"]:
                    flag = "  ** UPSET"
                elif p["home_score"] == p["away_score"]:
                    flag = "  * research"
                else:
                    flag = "  ~ research"
            elif p["home_win_prob"] > 0.65:
                flag = "  ◀ strong fav"
            elif p["away_win_prob"] > 0.65:
                flag = "  strong fav ▶"
            print(f"  [{p['group']}] {p['home_team']:>22}  {p['home_score']} - {p['away_score']}  "
                  f"{p['away_team']:<22}  "
                  f"({p['home_win_prob']:.0%}/{p['draw_prob']:.0%}/{p['away_win_prob']:.0%}){flag}")


def display_standings(standings: dict[str, list[dict]]):
    """Pretty-print group standings."""
    print(f"\n{'=' * 80}")
    print("  GROUP STANDINGS")
    print(f"{'=' * 80}")

    for grp in sorted(standings):
        print(f"\n  Group {grp}")
        print(f"  {'Team':<28} {'Pld':>3} {'W':>3} {'D':>3} {'L':>3} {'GF':>3} {'GA':>3} {'GD':>4} {'Pts':>4}")
        print(f"  {'─' * 55}")
        for i, t in enumerate(standings[grp]):
            marker = " ●" if i < 2 else " ◎" if i == 2 else "  "
            print(f" {marker}{t['name']:<28} {3:>3} {t['w']:>3} {t['d']:>3} {t['l']:>3} "
                  f"{t['gf']:>3} {t['ga']:>3} {t['gd']:>+4} {t['pts']:>4}")
    print(f"\n  ● = Qualified (top 2)  ◎ = Possible 3rd-place qualifier")


def save_cache(predictions: list[dict], standings: dict[str, list[dict]]):
    """Cache predictions and standings to JSON file."""
    cache = {
        "predictions": predictions,
        "standings": {g: teams for g, teams in standings.items()},
        "model": "ELO-Poisson v2 + Research Overrides",
        "matches_predicted": len(predictions),
    }
    with open(CACHE_PATH, "w") as f:
        json.dump(cache, f, indent=2)
    print(f"\n  ✓ Cached to {CACHE_PATH.name}")


def load_cache() -> dict | None:
    """Load cached predictions if available."""
    if CACHE_PATH.exists():
        with open(CACHE_PATH) as f:
            return json.load(f)
    return None


# ---------- Main ----------
def main():
    # Check for --force flag to bypass cache
    force = "--force" in sys.argv

    if not force:
        cache = load_cache()
        if cache:
            print(f"  ✓ Loaded {cache['matches_predicted']} predictions from cache ({cache['model']})")
            print(f"    Use --force to regenerate\n")
            display_predictions(cache["predictions"])
            display_standings(cache["standings"])
            return

    print("  Generating predictions...")
    predictions = predict_all_matches()
    standings = compute_standings(predictions)

    display_predictions(predictions)
    display_standings(standings)
    save_cache(predictions, standings)

    # Summary stats
    home_wins = sum(1 for p in predictions if p["home_score"] > p["away_score"])
    draws = sum(1 for p in predictions if p["home_score"] == p["away_score"])
    away_wins = sum(1 for p in predictions if p["home_score"] < p["away_score"])
    total_goals = sum(p["home_score"] + p["away_score"] for p in predictions)

    print(f"\n{'─' * 80}")
    print(f"  SUMMARY")
    print(f"  Home wins: {home_wins}  |  Draws: {draws}  |  Away wins: {away_wins}")
    print(f"  Total goals: {total_goals}  |  Avg per match: {total_goals / len(predictions):.2f}")
    print(f"{'─' * 80}")


if __name__ == "__main__":
    main()
