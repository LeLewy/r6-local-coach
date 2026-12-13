import json
from collections import defaultdict
from pathlib import Path

from r6_paths import get_data_dir
RANKED_PATH = get_data_dir() / "ranked_only.json"
matches = json.loads(RANKED_PATH.read_text(encoding="utf-8"))

map_info = defaultdict(lambda: {"rounds": 0, "wins": 0, "kills": 0, "deaths": 0, "sites": set(), "timestamps": set()})

for m in matches:
    ts = m.get("timestamp")
    for r in m.get("rounds", []):
        mname = r.get("map") or "Unknown"
        info = map_info[mname]
        info["rounds"] += 1
        if r.get("wonRound"):
            info["wins"] += 1
        info["kills"] += len(r.get("kills", []))
        info["deaths"] += len(r.get("deaths", []))
        if r.get("site"):
            info["sites"].add(r.get("site"))
        if ts:
            info["timestamps"].add(str(ts)[:10])

print("=== ALLE MAPS IN RANKED_ONLY.JSON ===")
for mname, info in sorted(map_info.items(), key=lambda x: x[1]["rounds"], reverse=True):
    wr = round((info["wins"] / info["rounds"]) * 100, 1) if info["rounds"] else 0.0
    sites_str = " | ".join(sorted(info["sites"])) if info["sites"] else "(keine Site)"
    days_str = ", ".join(sorted(info["timestamps"]))
    print(f"\n{mname}  [Runden: {info['rounds']} | Win%: {wr}% | K/D: {info['kills']}/{info['deaths']} | Tage: {days_str}]")
    print(f"  Sites: {sites_str}")
