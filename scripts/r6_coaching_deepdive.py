import json
from pathlib import Path

from r6_paths import get_data_dir
RANKED_PATH = get_data_dir() / "ranked_only.json"
matches = json.loads(RANKED_PATH.read_text(encoding="utf-8"))

role_stats = {}
deltas = []
revenge_count = 0
duo_revenge_count = 0

for m in matches:
    for r in m.get("rounds", []):
        role = r.get("role") or "Unknown"
        rs = role_stats.setdefault(role, {"rounds": 0, "wins": 0, "kills": 0, "deaths": 0})
        rs["rounds"] += 1
        if r.get("wonRound"):
            rs["wins"] += 1
        rs["kills"] += len(r.get("kills", []))
        deaths = r.get("deaths", [])
        rs["deaths"] += len(deaths)

        for d in deaths:
            if d.get("revengeTradedWithin8s"):
                revenge_count += 1
                if (d.get("revengeBy") or "").lower() == "gold.d.ussop":
                    duo_revenge_count += 1
            if d.get("nextTeamKillDeltaSec") is not None:
                deltas.append(d["nextTeamKillDeltaSec"])

print("=== ATTACK VS. DEFENSE (RANKED) ===")
for role, rs in sorted(role_stats.items()):
    wr = round((rs["wins"] / rs["rounds"]) * 100, 1) if rs["rounds"] else 0.0
    print(f"  {role:10s} | Runden: {rs['rounds']:2d} | Win%: {wr:5.1f}% | K/D: {rs['kills']:2d}/{rs['deaths']:2d}")

avg_delta = round(sum(deltas) / len(deltas), 1) if deltas else None
print(f"\nRevenge-Trades (<=8s): {revenge_count} (davon durch SquadMate.EU: {duo_revenge_count})")
print(f"Durchschn. Zeitabstand zum nächsten Team-Kill nach deinem Tod: {avg_delta}s (bei {len(deltas)} Deaths mit Folge-Kill)")
