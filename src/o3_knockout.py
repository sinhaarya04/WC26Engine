import os
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
#!/usr/bin/env python3
"""Query o3 for detailed knockout bracket analysis."""
import json
from openai import OpenAI
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API_KEY = os.environ["OPENAI_API_KEY"]

client = OpenAI(api_key=API_KEY)

prompt = (
    "You are a world-class football analyst. Today is June 8, 2026. World Cup starts June 11.\n\n"
    "Our predicted knockout bracket from group stage results:\n\n"
    "R32:\n"
    "M73: South Korea vs Canada\n"
    "M74: Germany vs Czechia\n"
    "M75: Netherlands vs Morocco\n"
    "M76: Brazil vs Japan\n"
    "M77: France vs Scotland\n"
    "M78: Ecuador vs Senegal\n"
    "M79: Mexico vs Sweden\n"
    "M80: England vs Ivory Coast\n"
    "M81: USA vs Bosnia and Herzegovina\n"
    "M82: Belgium vs Norway\n"
    "M83: Portugal vs Croatia\n"
    "M84: Spain vs Austria\n"
    "M85: Switzerland vs Iran\n"
    "M86: Argentina vs Uruguay\n"
    "M87: Colombia vs Paraguay\n"
    "M88: Turkiye vs Egypt\n\n"
    "R16 (winners from above):\n"
    "M89: Germany vs France\n"
    "M90: South Korea vs Netherlands\n"
    "M91: Brazil vs Senegal\n"
    "M92: Mexico vs England\n"
    "M93: Portugal vs Spain\n"
    "M94: USA vs Belgium\n"
    "M95: Argentina vs Turkiye\n"
    "M96: Switzerland vs Colombia\n\n"
    "QF: M97: France vs Netherlands, M98: Spain vs Belgium, M99: Brazil vs England, M100: Argentina vs Colombia\n"
    "SF: M101: France vs Spain, M102: England vs Argentina\n"
    "3rd: M103: France vs England\n"
    "Final: M104: Spain vs Argentina\n\n"
    "KEY INJURIES:\n"
    "- Mbappe (France): DOUBTFUL with injury\n"
    "- Rodrygo (Brazil): OUT with torn ACL since March 2026\n"
    "- Estevao (Brazil): OUT with hamstring\n"
    "- Timber and de Ligt (Netherlands): BOTH OUT\n"
    "- Gnabry (Germany): OUT\n"
    "- Neymar (Brazil): IN squad but doubtful\n\n"
    "BETTING ODDS: Spain +480, France +470, England +650, Brazil +800, Argentina +950\n\n"
    "For EACH of the 32 knockout matches, predict:\n"
    "1. Winner\n"
    "2. Score (e.g. 2-1, or 1-1 pens)\n"
    "3. Brief rationale\n\n"
    "Also give: champion, golden boot, biggest upset.\n\n"
    "Respond ONLY with valid JSON. Keys: predictions (object of M73-M104 each with winner/score/rationale), "
    "champion, confidence, golden_boot, biggest_upset."
)

print("Querying o3 for knockout analysis...")
resp = client.chat.completions.create(
    model="o3",
    messages=[{"role": "user", "content": prompt}],
    temperature=1,
)
content = resp.choices[0].message.content

if "```json" in content:
    content = content.split("```json")[1].split("```")[0]
elif "```" in content:
    content = content.split("```")[1].split("```")[0]

try:
    data = json.loads(content.strip())
except json.JSONDecodeError:
    print("Failed to parse JSON. Raw response:")
    print(content[:2000])
    exit(1)

json.dump(data, open(ROOT / "o3_knockout_research.json", "w"), indent=2)

print("\n" + "=" * 70)
print("  O3 KNOCKOUT PREDICTIONS")
print("=" * 70)

for mid in sorted(data.get("predictions", {}), key=lambda x: int(x[1:])):
    p = data["predictions"][mid]
    n = int(mid[1:])
    stage = "R32" if n < 89 else "R16" if n < 97 else "QF" if n < 101 else "SF" if n < 103 else "3RD" if n == 103 else "FINAL"
    print(f"  {mid} [{stage:>5}]: {p['winner']:<20} {p['score']:>7}  {p.get('rationale','')[:65]}")

print(f"\n  CHAMPION: {data.get('champion')} (confidence: {data.get('confidence')})")
print(f"  GOLDEN BOOT: {data.get('golden_boot')}")
print(f"  BIGGEST UPSET: {data.get('biggest_upset')}")
