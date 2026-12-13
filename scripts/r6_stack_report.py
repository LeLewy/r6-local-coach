import json
from pathlib import Path

from r6_paths import get_data_dir
RANKED_PATH = get_data_dir() / "ranked_only.json"
matches = json.loads(RANKED_PATH.read_text(encoding="utf-8"))

stack_stats = {}
friend_stats = {}

for m in matches:
    for r in m.get("rounds", []):
        st_label = r.get("stack", "Solo")
        rk = len(r.get("kills", []))
        deaths = r.get("deaths", [])
        rd = len(deaths)
        ru = r.get("untradedDeaths", 0)
        won = 1 if r.get("wonRound") else 0

        s = stack_stats.setdefault(st_label, {"rounds": 0, "wins": 0, "kills": 0, "deaths": 0, "untraded": 0})
        s["rounds"] += 1
        s["wins"] += won
        s["kills"] += rk
        s["deaths"] += rd
        s["untraded"] += ru

        for f in r.get("friendsInTeam", []):
            fs = friend_stats.setdefault(f, {"rounds": 0, "wins": 0, "kills": 0, "deaths": 0, "untraded": 0, "tradedYou": 0})
            fs["rounds"] += 1
            fs["wins"] += won
            fs["kills"] += rk
            fs["deaths"] += rd
            fs["untraded"] += ru
            for d in deaths:
                if (d.get("tradedBy") or "").lower() == f.lower():
                    fs["tradedYou"] += 1

print("=== RANKED PERFORMANCE NACH STACK-GRÖSSE ===")
for label, s in sorted(stack_stats.items(), key=lambda x: x[1]["rounds"], reverse=True):
    win_pct = round((s["wins"] / s["rounds"]) * 100, 1) if s["rounds"] else 0.0
    print(f"  {label:10s} | Runden: {s['rounds']:3d} | Win%: {win_pct:5.1f}% | K/D: {s['kills']:3d}/{s['deaths']:2d} | Untraded: {s['untraded']:2d}")

print("\n=== FREUNDE IN DEINEN AKTUELLEN RANKED-MATCHES ===")
if not friend_stats:
    print("  Keine Freunde aus der Liste in den gespeicherten 18 Ranked-Matches gefunden.")
else:
    for f, fs in sorted(friend_stats.items(), key=lambda x: x[1]["rounds"], reverse=True):
        win_pct = round((fs["wins"] / fs["rounds"]) * 100, 1) if fs["rounds"] else 0.0
        print(f"  {f:18s} | Runden: {fs['rounds']:3d} | Win%: {win_pct:5.1f}% | K/D: {fs['kills']:3d}/{fs['deaths']:2d} | Dich getradet: {fs['tradedYou']}")
