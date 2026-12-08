"""
Feature Engine — converts team profiles into match-level predictive features.

Produces per-match feature vectors consumed by the prediction model:
  - ELO difference & average
  - Home advantage bonus (co-host nations)
  - Confederation strength adjustment
  - World Cup pedigree factor
  - Expected goals (lambda) for Poisson model
"""

import json
import math
from pathlib import Path

from team_researcher import build_profiles

ROOT = Path(__file__).resolve().parent.parent
MATCHES_PATH = ROOT / "matches.json"

# ---------- model constants ----------
# ELO → expected-goals calibration (tuned to World Cup group-stage averages)
# Historical WC group-stage average: ~2.5 goals/game, ~1.35 per team
BASE_LAMBDA = 1.38          # baseline expected goals per team (WC group avg ≈ 1.35)
ELO_SCALE = 460.0           # controls sensitivity of ELO gap on win probability
HOME_BOOST_ELO = 65         # ELO-equivalent boost for co-host nations
PEDIGREE_WEIGHT = 0.015     # small bonus per WC appearance (caps at ~0.3)
PEDIGREE_CAP = 20           # max appearances to count

# Confederation adjustment — stronger confederations produce teams that
# slightly outperform their ELO in WC group stages
CONF_ADJ = {
    "UEFA": 10,
    "CONMEBOL": 15,
    "CONCACAF": -5,
    "CAF": -5,
    "AFC": -10,
    "OFC": -15,
}


def load_group_matches() -> list[dict]:
    with open(MATCHES_PATH) as f:
        matches = json.load(f)
    return [m for m in matches if m["type"] == "group"]


def effective_elo(profile: dict, is_home: bool) -> float:
    """Compute match-adjusted ELO for a team."""
    elo = profile["elo"]
    elo += CONF_ADJ.get(profile["confederation"], 0)
    pedigree = min(profile["wc_appearances"], PEDIGREE_CAP)
    elo += pedigree * PEDIGREE_WEIGHT * 100  # scale to ELO units
    if is_home and profile["is_host"]:
        elo += HOME_BOOST_ELO
    return elo


def elo_win_probability(elo_a: float, elo_b: float) -> float:
    """Standard ELO expected score for team A."""
    return 1.0 / (1.0 + 10 ** ((elo_b - elo_a) / ELO_SCALE))


def expected_goals(elo_a: float, elo_b: float) -> tuple[float, float]:
    """
    Convert ELO ratings into expected goals (Poisson lambda) for each team.
    The stronger team's lambda increases while the weaker team's decreases,
    anchored around BASE_LAMBDA.
    """
    diff = elo_a - elo_b
    # Sigmoid-like scaling: large diff → bigger goal advantage
    goal_factor = diff / 600.0
    lambda_a = BASE_LAMBDA * math.exp(goal_factor * 0.7)
    lambda_b = BASE_LAMBDA * math.exp(-goal_factor * 0.7)
    # Clamp to reasonable range
    lambda_a = max(0.35, min(3.8, lambda_a))
    lambda_b = max(0.35, min(3.8, lambda_b))
    return lambda_a, lambda_b


def build_match_features() -> list[dict]:
    """Build feature vectors for all 72 group-stage matches."""
    profiles = build_profiles()
    matches = load_group_matches()
    features = []

    for m in matches:
        home = profiles[m["home_team_id"]]
        away = profiles[m["away_team_id"]]

        elo_h = effective_elo(home, is_home=True)
        elo_a = effective_elo(away, is_home=False)

        lam_h, lam_a = expected_goals(elo_h, elo_a)
        win_prob = elo_win_probability(elo_h, elo_a)

        features.append({
            "match_id": m["id"],
            "group": m["group"],
            "matchday": m["matchday"],
            "home_team": home["name"],
            "away_team": away["name"],
            "home_id": home["id"],
            "away_id": away["id"],
            "home_elo_raw": home["elo"],
            "away_elo_raw": away["elo"],
            "home_elo_eff": round(elo_h, 1),
            "away_elo_eff": round(elo_a, 1),
            "elo_diff": round(elo_h - elo_a, 1),
            "home_lambda": round(lam_h, 3),
            "away_lambda": round(lam_a, 3),
            "home_win_prob": round(win_prob, 3),
            "draw_prob": None,  # filled by predict step
            "away_win_prob": round(1 - win_prob, 3),
            "home_is_host": home["is_host"],
            "away_is_host": away["is_host"],
            "kickoff": m.get("kickoff_et", ""),
        })

    return features


if __name__ == "__main__":
    feats = build_match_features()
    print(f"Built features for {len(feats)} group-stage matches\n")
    for f in feats[:5]:
        print(f"M{f['match_id']:>2}: {f['home_team']:>22} vs {f['away_team']:<22} "
              f"ELO {f['home_elo_eff']:.0f}-{f['away_elo_eff']:.0f}  "
              f"λ({f['home_lambda']:.2f}, {f['away_lambda']:.2f})  "
              f"P(H)={f['home_win_prob']:.1%}")
    print(f"... and {len(feats) - 5} more")
