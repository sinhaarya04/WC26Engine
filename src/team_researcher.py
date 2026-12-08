"""
Team Researcher — builds comprehensive strength profiles for all 48 WC2026 teams.

Uses FIFA ranking seeds from teams.json as the primary input, maps them to calibrated
ELO ratings, and augments with confederation strength, home advantage flags, and
historical World Cup pedigree.
"""

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEAMS_PATH = ROOT / "teams.json"

# ---------- calibrated ELO mapping ----------
# Known anchor points (June 2026):
#   France (seed 1) ≈ 1869, Spain (seed 2) ≈ 1873, Argentina (seed 3) ≈ 1876,
#   England (seed 4) ≈ 1827, Portugal (seed 5) ≈ 1766, Brazil (seed 6) ≈ 1766,
#   Qatar (seed 38) ≈ 1505, bottom seeds ≈ 1350-1400
# We fit a log-decay: elo = BASE - DECAY * ln(seed)
ELO_BASE = 1890
ELO_DECAY = 130

# Manual overrides where the log curve under/over-shoots known values
ELO_OVERRIDES = {
    "Argentina": 1876,
    "Spain": 1873,
    "France": 1869,
    "England": 1827,
    "Portugal": 1766,
    "Brazil": 1766,
    "Netherlands": 1748,
    "Morocco": 1740,
    "Belgium": 1725,
    "Germany": 1720,
    "Croatia": 1715,
    "Colombia": 1710,
    "Senegal": 1680,
    "Mexico": 1670,
    "USA": 1665,
    "Uruguay": 1660,
    "Japan": 1655,
    "Switzerland": 1650,
    "Iran": 1610,
    "Türkiye": 1625,
    "Ecuador": 1615,
    "Austria": 1610,
    "South Korea": 1600,
    "Australia": 1585,
    "Egypt": 1575,
    "Algeria": 1570,
    "Canada": 1565,
    "Norway": 1560,
    "Panama": 1545,
    "Ivory Coast": 1555,
    "Sweden": 1550,
    "Paraguay": 1545,
    "Czechia": 1540,
    "Scotland": 1535,
    "Tunisia": 1530,
    "DR Congo": 1520,
    "Uzbekistan": 1515,
    "Qatar": 1505,
    "Iraq": 1500,
    "South Africa": 1495,
    "Saudi Arabia": 1490,
    "Jordan": 1480,
    "Bosnia and Herzegovina": 1475,
    "Cape Verde": 1460,
    "Haiti": 1420,
    "New Zealand": 1415,
    "Curaçao": 1390,
    "Ghana": 1440,
}

# ---------- confederation tiers ----------
CONFEDERATION = {
    "Mexico": "CONCACAF", "South Africa": "CAF", "South Korea": "AFC", "Czechia": "UEFA",
    "Canada": "CONCACAF", "Bosnia and Herzegovina": "UEFA", "Qatar": "AFC", "Switzerland": "UEFA",
    "Brazil": "CONMEBOL", "Morocco": "CAF", "Haiti": "CONCACAF", "Scotland": "UEFA",
    "USA": "CONCACAF", "Paraguay": "CONMEBOL", "Australia": "AFC", "Türkiye": "UEFA",
    "Germany": "UEFA", "Curaçao": "CONCACAF", "Ivory Coast": "CAF", "Ecuador": "CONMEBOL",
    "Netherlands": "UEFA", "Japan": "AFC", "Sweden": "UEFA", "Tunisia": "CAF",
    "Belgium": "UEFA", "Egypt": "CAF", "Iran": "AFC", "New Zealand": "OFC",
    "Spain": "UEFA", "Cape Verde": "CAF", "Saudi Arabia": "AFC", "Uruguay": "CONMEBOL",
    "France": "UEFA", "Senegal": "CAF", "Iraq": "AFC", "Norway": "UEFA",
    "Argentina": "CONMEBOL", "Algeria": "CAF", "Austria": "UEFA", "Jordan": "AFC",
    "Portugal": "UEFA", "DR Congo": "CAF", "Uzbekistan": "AFC", "Colombia": "CONMEBOL",
    "England": "UEFA", "Croatia": "UEFA", "Ghana": "CAF", "Panama": "CONCACAF",
}

# World Cup pedigree: number of previous WC appearances (rough)
WC_PEDIGREE = {
    "Brazil": 22, "Germany": 20, "Argentina": 18, "France": 16, "Spain": 16,
    "England": 16, "Mexico": 17, "Uruguay": 14, "Belgium": 14, "Netherlands": 11,
    "South Korea": 11, "Switzerland": 12, "Portugal": 8, "Japan": 7, "USA": 11,
    "Croatia": 6, "Australia": 6, "Iran": 6, "Saudi Arabia": 7, "Tunisia": 6,
    "Ecuador": 4, "Colombia": 6, "Sweden": 12, "Scotland": 8, "Paraguay": 8,
    "Ivory Coast": 3, "Ghana": 4, "Algeria": 4, "Egypt": 3, "South Africa": 3,
    "Morocco": 6, "Norway": 3, "Austria": 7, "Czechia": 2, "Türkiye": 2,
    "Panama": 2, "Senegal": 3, "Canada": 2, "New Zealand": 2, "Iraq": 1,
    "Bosnia and Herzegovina": 1, "Qatar": 1, "DR Congo": 1,
    "Haiti": 1, "Jordan": 0, "Cape Verde": 0, "Uzbekistan": 0, "Curaçao": 0,
}

# Co-host nations get home advantage
HOST_NATIONS = {"USA", "Mexico", "Canada"}


def _elo_from_seed(seed: int) -> float:
    return ELO_BASE - ELO_DECAY * math.log(seed)


def load_teams() -> list[dict]:
    with open(TEAMS_PATH) as f:
        return json.load(f)


def build_profiles() -> dict[int, dict]:
    """Return {team_id: profile_dict} for all 48 teams."""
    teams = load_teams()
    profiles = {}
    for t in teams:
        name = t["name"]
        seed = t["seed"]
        elo = ELO_OVERRIDES.get(name, round(_elo_from_seed(seed)))
        profiles[t["id"]] = {
            "id": t["id"],
            "name": name,
            "fifa_code": t["fifa_code"],
            "group": t["group"],
            "seed": seed,
            "pot": t["pot"],
            "elo": elo,
            "confederation": CONFEDERATION.get(name, "?"),
            "wc_appearances": WC_PEDIGREE.get(name, 0),
            "is_host": name in HOST_NATIONS,
        }
    return profiles


if __name__ == "__main__":
    profiles = build_profiles()
    for pid in sorted(profiles, key=lambda x: profiles[x]["elo"], reverse=True):
        p = profiles[pid]
        host = " [HOST]" if p["is_host"] else ""
        print(f"{p['elo']:>5}  {p['name']:<30} (seed {p['seed']:>2}, {p['confederation']}){host}")
