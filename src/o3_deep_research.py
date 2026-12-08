import os
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
#!/usr/bin/env python3
"""
OpenAI o3 Deep Research — queries o3 for current June 2026 intel on all 12 groups.

Sends structured prompts to get:
  - Current squad/injury status
  - Recent form (last 6 months)
  - Expert predictions & betting odds consensus
  - Tactical matchup analysis
  - Specific score predictions with rationale

Results saved to ../o3_research_cache.json
"""

import json
import time
import sys
from pathlib import Path
from openai import OpenAI

ROOT = Path(__file__).resolve().parent.parent
CACHE_PATH = ROOT / "o3_research_cache.json"
TEAMS_PATH = ROOT / "teams.json"
MATCHES_PATH = ROOT / "matches.json"

API_KEY = os.environ["OPENAI_API_KEY"]

client = OpenAI(api_key=API_KEY)

def load_group_matches():
    with open(MATCHES_PATH) as f:
        matches = json.load(f)
    return [m for m in matches if m["type"] == "group"]

def load_teams():
    with open(TEAMS_PATH) as f:
        return json.load(f)

def get_groups():
    teams = load_teams()
    groups = {}
    for t in teams:
        groups.setdefault(t["group"], []).append(t["name"])
    return groups

def get_group_matches(group_letter):
    matches = load_group_matches()
    return [m for m in matches if m["group"] == group_letter]

def research_group(group_letter, team_names, matches):
    """Call o3 to research a single group."""
    match_list = "\n".join(
        f"  M{m['id']}: {m['home_team']} vs {m['away_team']} (MD{m['matchday']}, {m['kickoff_et'][:10]})"
        for m in matches
    )

    prompt = f"""You are a world-class football analyst. Today is June 8, 2026. The FIFA World Cup 2026 starts June 11 in USA/Mexico/Canada.

Research Group {group_letter} thoroughly: {', '.join(team_names)}

Matches:
{match_list}

For EACH of the 4 teams, provide:
1. Current manager and tactical system
2. Confirmed/likely squad (key 5-6 players) and any injury concerns as of June 2026
3. Recent form: results from the last 6 international matches (2025-2026)
4. Strengths and weaknesses heading into the tournament

Then for EACH of the 6 matches, predict:
1. The exact score (e.g., "2-1")
2. Brief rationale (1-2 sentences)
3. Confidence level (high/medium/low)

Finally provide:
1. Predicted final group standings (1st through 4th with points)
2. The single most likely upset in this group
3. Any "dark horse" or "trap game" warnings

IMPORTANT: Respond ONLY with valid JSON in this exact format:
{{
  "group": "{group_letter}",
  "teams": {{
    "TeamName": {{
      "manager": "...",
      "system": "...",
      "key_players": ["..."],
      "injuries": "...",
      "recent_form": "W-W-D-L-W-W",
      "strengths": "...",
      "weaknesses": "..."
    }}
  }},
  "match_predictions": {{
    "M<id>": {{
      "home_team": "...",
      "away_team": "...",
      "home_score": 1,
      "away_score": 0,
      "rationale": "...",
      "confidence": "high"
    }}
  }},
  "standings": [
    {{"team": "...", "pts": 9, "gd": "+5"}},
    {{"team": "...", "pts": 4, "gd": "+1"}},
    {{"team": "...", "pts": 3, "gd": "-2"}},
    {{"team": "...", "pts": 0, "gd": "-4"}}
  ],
  "most_likely_upset": "...",
  "trap_game_warning": "..."
}}"""

    print(f"  Querying o3 for Group {group_letter}...", flush=True)
    try:
        response = client.chat.completions.create(
            model="o3",
            messages=[{"role": "user", "content": prompt}],
            temperature=1,
        )
        content = response.choices[0].message.content
        # Try to parse JSON from the response
        # Strip markdown code fences if present
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]
        return json.loads(content.strip())
    except json.JSONDecodeError as e:
        print(f"    Warning: Could not parse JSON for Group {group_letter}: {e}")
        print(f"    Raw response (first 500 chars): {content[:500]}")
        return {"group": group_letter, "raw_response": content, "error": str(e)}
    except Exception as e:
        print(f"    Error for Group {group_letter}: {e}")
        return {"group": group_letter, "error": str(e)}


def main():
    force = "--force" in sys.argv

    if not force and CACHE_PATH.exists():
        with open(CACHE_PATH) as f:
            cache = json.load(f)
        print(f"  Loaded o3 research from cache ({len(cache)} groups)")
        print(f"  Use --force to re-run\n")
        for g, data in sorted(cache.items()):
            if "standings" in data:
                standings = data["standings"]
                print(f"  Group {g}: {' > '.join(s['team'] for s in standings)}")
        return cache

    groups = get_groups()
    all_matches = load_group_matches()
    results = {}

    for letter in sorted(groups.keys()):
        team_names = groups[letter]
        group_matches = [m for m in all_matches if m["group"] == letter]
        result = research_group(letter, team_names, group_matches)
        results[letter] = result
        # Brief pause between API calls
        time.sleep(1)

    # Save cache
    with open(CACHE_PATH, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\n  Saved o3 research to {CACHE_PATH.name}")

    # Print summary
    print(f"\n{'=' * 60}")
    print(f"  O3 RESEARCH SUMMARY")
    print(f"{'=' * 60}")
    for g in sorted(results):
        data = results[g]
        if "standings" in data:
            standings = data["standings"]
            print(f"\n  Group {g}: {' > '.join(s['team'] for s in standings)}")
            if "match_predictions" in data:
                for mid, pred in data["match_predictions"].items():
                    conf = pred.get("confidence", "?")
                    print(f"    {mid}: {pred['home_team']} {pred['home_score']}-{pred['away_score']} {pred['away_team']} [{conf}]")
            if "most_likely_upset" in data:
                print(f"    Upset watch: {data['most_likely_upset']}")
        elif "error" in data:
            print(f"\n  Group {g}: ERROR - {data['error']}")

    return results


if __name__ == "__main__":
    main()
