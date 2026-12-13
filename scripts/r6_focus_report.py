import json
from pathlib import Path

from r6_paths import get_data_dir
RANKED_PATH = get_data_dir() / "ranked_only.json"
matches = json.loads(RANKED_PATH.read_text(encoding="utf-8"))

by_role_untraded = {}
by_map = {}
duo_deaths_total = 0
duo_deaths_untraded = 0

for m in matches:
    for r in m.get("rounds", []):
        role = r.get("role") or "Unknown"
        map_name = r.get("map") or "Unknown"
        deaths = r.get("deaths", [])
        kills = r.get("kills", [])
        untraded = r.get("untradedDeaths", 0)
        won = 1 if r.get("wonRound") else 0
        has_duo = any((t.get("username") or "").lower() == "gold.d.ussop" for t in r.get("teammates", []))

        rr = by_role_untraded.setdefault(role, {"deaths": 0, "untraded": 0})
        rr["deaths"] += len(deaths)
        rr["untraded"] += untraded

        mp = by_map.setdefault(map_name, {"rounds": 0, "wins": 0, "kills": 0, "deaths": 0, "untraded": 0})
        mp["rounds"] += 1
        mp["wins"] += won
        mp["kills"] += len(kills)
        mp["deaths"] += len(deaths)
        mp["untraded"] += untraded

        if has_duo:
            duo_deaths_total += len(deaths)
            duo_deaths_untraded += untraded

print("=== UNTRADED DEATHS NACH ROLLE ===")
for role, rr in sorted(by_role_untraded.items()):
    pct = round((rr["untraded"] / rr["deaths"]) * 100, 1) if rr["deaths"] else 0.0
    print(f"  {role:10s} | Untraded: {rr['untraded']:2d}/{rr['deaths']:2d} ({pct}%)")

print(f"\nDeaths in Runden mit SquadMate.EU: {duo_deaths_untraded}/{duo_deaths_total} ungetradet")

print("\n=== MAP-ÜBERSICHT (RANKED) ===")
for map_name, mp in sorted(by_map.items(), key=lambda x: x[1]["rounds"], reverse=True):
    wr = round((mp["wins"] / mp["rounds"]) * 100, 1) if mp["rounds"] else 0.0
    print(f"  {map_name:18s} | Runden: {mp['rounds']:2d} | Win%: {wr:5.1f}% | K/D: {mp['kills']:2d}/{mp['deaths']:2d} | Untraded: {mp['untraded']:2d}")
