#!/usr/bin/env python3
"""
Submit WC2026 predictions to the live Tigress Picks API.

Maps predictions by team names (not match IDs) since the server DB
has different match IDs than our local matches.json.
"""

import json
import os
import sys
from pathlib import Path
from collections import defaultdict

import requests

ROOT = Path(__file__).resolve().parent.parent
CACHE_PATH = ROOT / "predictions_cache.json"
TEAMS_PATH = ROOT / "teams.json"

API_BASE = "https://wc26-api.vercel.app"
EMAIL = os.environ["TIGRESS_PICKS_EMAIL"]
PASSWORD = os.environ["TIGRESS_PICKS_PASSWORD"]

from team_researcher import build_profiles, ELO_OVERRIDES


def main():
    print("=" * 60)
    print("  TIGRESS PICKS — PREDICTION SUBMISSION v2")
    print("=" * 60)

    # ── Step 1: Login ──
    print("\n  [1/5] Logging in...")
    resp = requests.post(f"{API_BASE}/auth/login", json={"email": EMAIL, "password": PASSWORD})
    if resp.status_code != 200:
        print(f"  LOGIN FAILED: {resp.status_code} {resp.text}")
        return
    token = resp.json()["token"]
    user = resp.json().get("user", {})
    print(f"  Logged in as: {user.get('name', EMAIL)}")
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    # ── Step 2: Fetch server matches ──
    print("\n  [2/5] Fetching server match data...")
    resp = requests.get(f"{API_BASE}/matches")
    server_matches = resp.json()["matches"]
    server_group = [m for m in server_matches if m["type"] == "group"]
    server_ko = [m for m in server_matches if m["type"] != "group"]
    print(f"  {len(server_group)} group + {len(server_ko)} knockout matches from server")

    # Build server match lookup by (home_name, away_name) → match
    server_by_teams = {}
    for m in server_group:
        key = (m["home"]["name"], m["away"]["name"])
        server_by_teams[key] = m

    # ── Step 3: Map our predictions to server match IDs ──
    print("\n  [3/5] Mapping predictions to server match IDs...")
    cache = json.load(open(CACHE_PATH))
    predictions = cache["predictions"]

    groups_payload = []
    unmapped = []
    for p in predictions:
        key = (p["home_team"], p["away_team"])
        server_m = server_by_teams.get(key)
        if not server_m:
            unmapped.append(key)
            continue
        groups_payload.append({
            "matchId": server_m["id"],
            "homeScorePred": p["home_score"],
            "awayScorePred": p["away_score"],
        })

    if unmapped:
        print(f"  WARNING: {len(unmapped)} predictions couldn't be mapped!")
        for u in unmapped[:5]:
            print(f"    {u[0]} vs {u[1]}")
    print(f"  {len(groups_payload)} group predictions mapped")

    # ── Step 4: Compute knockout bracket using server's team IDs ──
    print("\n  [4/5] Computing knockout bracket...")

    # Get team name → server team ID mapping
    teams_raw = json.load(open(TEAMS_PATH))
    name_to_id = {t["name"]: str(t["id"]) for t in teams_raw}
    id_to_name = {str(t["id"]): t["name"] for t in teams_raw}
    id_to_elo = {}
    profiles = build_profiles()
    for tid, p in profiles.items():
        id_to_elo[str(tid)] = p["elo"]

    # Submit with TEST winners first to get server-computed team IDs for each slot
    print("  Probing server for bracket resolution...")
    test_ko = [{"matchId": m["id"], "homeScorePred": 0, "awayScorePred": 0, "winnerPickTeamId": "PROBE"} for m in server_ko]
    probe_resp = requests.put(f"{API_BASE}/predictions/bracket",
        json={"groups": groups_payload, "knockouts": test_ko}, headers=headers)
    probe_data = probe_resp.json()

    if probe_resp.status_code != 400 or "details" not in probe_data:
        print(f"  Unexpected probe response: {probe_resp.status_code}")
        print(f"  {json.dumps(probe_data, indent=2)}")
        return

    # Parse server-computed teams from error messages
    # Format: "slot X: winnerPickTeamId PROBE is not one of the two teams in your bracket (A or B)"
    slot_teams = {}  # match_id → (home_id, away_id)
    for detail in probe_data["details"]:
        if "is not one of the two teams" in detail:
            parts = detail.split("slot ")[1]
            mid = int(parts.split(":")[0])
            team_part = detail.split("(")[1].rstrip(")")
            team_ids = team_part.split(" or ")
            slot_teams[mid] = (team_ids[0].strip(), team_ids[1].strip())

    print(f"  Resolved {len(slot_teams)} knockout slot teams from server")

    # Now pick winners using ELO ratings
    ko_payload = []
    ko_winners = {}  # match_id → winning team_id
    ko_losers = {}

    # Process slots in order
    for mid in sorted(slot_teams.keys()):
        home_id, away_id = slot_teams[mid]
        home_elo = id_to_elo.get(home_id, 1500)
        away_elo = id_to_elo.get(away_id, 1500)

        if home_elo >= away_elo:
            winner_id = home_id
            loser_id = away_id
            diff = home_elo - away_elo
        else:
            winner_id = away_id
            loser_id = home_id
            diff = away_elo - home_elo

        # Score based on ELO gap
        if diff > 200:
            w_score, l_score = 2, 0
        elif diff > 80:
            w_score, l_score = 2, 1
        else:
            w_score, l_score = 1, 0

        if winner_id == home_id:
            h_score, a_score = w_score, l_score
        else:
            h_score, a_score = l_score, w_score

        ko_payload.append({
            "matchId": mid,
            "homeScorePred": h_score,
            "awayScorePred": a_score,
            "winnerPickTeamId": winner_id,
        })
        ko_winners[mid] = winner_id
        ko_losers[mid] = loser_id

        home_name = id_to_name.get(home_id, home_id)
        away_name = id_to_name.get(away_id, away_id)
        winner_name = id_to_name.get(winner_id, winner_id)
        stage = "R32" if mid < 89 else "R16" if mid < 97 else "QF" if mid < 101 else "SF" if mid < 103 else "3rd" if mid == 103 else "FINAL"
        print(f"  M{mid} [{stage}]: {home_name} vs {away_name} → {winner_name} ({h_score}-{a_score})")

    # Cascade R16+ from R32 results using KO_FEEDERS map
    KO_FEEDERS = {
        89: ("winnerOf", 74, "winnerOf", 77),
        90: ("winnerOf", 73, "winnerOf", 75),
        91: ("winnerOf", 76, "winnerOf", 78),
        92: ("winnerOf", 79, "winnerOf", 80),
        93: ("winnerOf", 83, "winnerOf", 84),
        94: ("winnerOf", 81, "winnerOf", 82),
        95: ("winnerOf", 86, "winnerOf", 88),
        96: ("winnerOf", 85, "winnerOf", 87),
        97: ("winnerOf", 89, "winnerOf", 90),
        98: ("winnerOf", 93, "winnerOf", 94),
        99: ("winnerOf", 91, "winnerOf", 92),
        100: ("winnerOf", 95, "winnerOf", 96),
        101: ("winnerOf", 97, "winnerOf", 98),
        102: ("winnerOf", 99, "winnerOf", 100),
        103: ("loserOf", 101, "loserOf", 102),
        104: ("winnerOf", 101, "winnerOf", 102),
    }

    # Track winners and losers
    ko_winner_map = {}  # mid → winner_id
    ko_loser_map = {}   # mid → loser_id
    for k in ko_payload:
        mid = k["matchId"]
        w_id = k["winnerPickTeamId"]
        home_id, away_id = slot_teams[mid]
        ko_winner_map[mid] = w_id
        ko_loser_map[mid] = away_id if w_id == home_id else home_id

    # Generate R16 through Final
    for mid in range(89, 105):
        kind_h, ref_h, kind_a, ref_a = KO_FEEDERS[mid]
        home_id = ko_winner_map[ref_h] if kind_h == "winnerOf" else ko_loser_map[ref_h]
        away_id = ko_winner_map[ref_a] if kind_a == "winnerOf" else ko_loser_map[ref_a]

        home_elo = id_to_elo.get(home_id, 1500)
        away_elo = id_to_elo.get(away_id, 1500)
        winner_id = home_id if home_elo >= away_elo else away_id
        loser_id = away_id if winner_id == home_id else home_id
        diff = abs(home_elo - away_elo)

        if diff > 200:
            w_score, l_score = 2, 0
        elif diff > 80:
            w_score, l_score = 2, 1
        else:
            w_score, l_score = 1, 0

        if winner_id == home_id:
            h_score, a_score = w_score, l_score
        else:
            h_score, a_score = l_score, w_score

        ko_payload.append({
            "matchId": mid,
            "homeScorePred": h_score,
            "awayScorePred": a_score,
            "winnerPickTeamId": winner_id,
        })
        ko_winner_map[mid] = winner_id
        ko_loser_map[mid] = loser_id

        home_name = id_to_name.get(home_id, home_id)
        away_name = id_to_name.get(away_id, away_id)
        winner_name = id_to_name.get(winner_id, winner_id)
        stage = "R16" if mid < 97 else "QF" if mid < 101 else "SF" if mid < 103 else "3rd" if mid == 103 else "FINAL"
        print(f"  M{mid} [{stage}]: {home_name} vs {away_name} → {winner_name} ({h_score}-{a_score})")

    # Final submission attempt
    print(f"\n  [5/5] Final submission...")
    ko_payload.sort(key=lambda x: x["matchId"])
    resp = requests.put(f"{API_BASE}/predictions/bracket",
        json={"groups": groups_payload, "knockouts": ko_payload}, headers=headers)
    print(f"  Response: {resp.status_code}")
    result = resp.json()
    print(f"  {json.dumps(result, indent=2)}")

    if resp.status_code == 200:
        print("\n  ✓ PREDICTIONS SUBMITTED SUCCESSFULLY!")
        # Verify
        resp2 = requests.get(f"{API_BASE}/predictions/bracket", headers=headers)
        data = resp2.json()
        print(f"  Groups: {len(data.get('groups', []))}")
        print(f"  Knockouts: {len(data.get('knockouts', []))}")
        print(f"  Submitted at: {data.get('submittedAt')}")


if __name__ == "__main__":
    main()
