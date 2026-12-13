import json
from collections import Counter
from pathlib import Path

from r6_paths import get_data_dir
IDX_PATH = get_data_dir() / "all_matches_index.json"

def main() -> None:
    if not IDX_PATH.exists():
        print(f"Index nicht gefunden: {IDX_PATH}")
        return

    matches = json.loads(IDX_PATH.read_text(encoding="utf-8"))
    type_counts = Counter(m.get("matchType") or "Unknown" for m in matches)
    print("Gefundene Match-Typen im Index:", dict(type_counts))

    # Ranked strikt filtern (case-insensitive, inkl. "Ranked")
    ranked_matches = [
        m for m in matches
        if "rank" in str(m.get("matchType") or "").lower()
    ]

    if not ranked_matches:
        print("\nHinweis: In den bisherigen geparsten Matches ist kein Ranked-Match enthalten.")
        print("Falls du auch andere Modi prüfen willst, sag Bescheid – Quick Match bleibt fürs Coaching bewusst aussen vor.")
        return

    unmapped = {}
    total_rounds = total_kills = total_deaths = total_untraded = total_hs_kills = total_wins = 0
    op_stats = {}

    for m in ranked_matches:
        for oid, info in m.get("operatorsInMatch", {}).items():
            if str(info.get("mappedName", "")).startswith("Operator("):
                unmapped[oid] = info

        for r in m.get("rounds", []):
            total_rounds += 1
            op = r.get("operator") or "Unknown"
            rk = len(r.get("kills", []))
            rd = len(r.get("deaths", []))
            ru = r.get("untradedDeaths", 0)
            rhs = sum(1 for k in r.get("kills", []) if k.get("headshot"))
            won = bool(r.get("wonRound"))

            total_kills += rk
            total_deaths += rd
            total_untraded += ru
            total_hs_kills += rhs
            if won:
                total_wins += 1

            st = op_stats.setdefault(
                op, {"rounds": 0, "kills": 0, "deaths": 0, "untraded": 0, "wins": 0}
            )
            st["rounds"] += 1
            st["kills"] += rk
            st["deaths"] += rd
            st["untraded"] += ru
            if won:
                st["wins"] += 1

    win_rate = round((total_wins / total_rounds) * 100, 1) if total_rounds else 0.0
    hs_pct = round((total_hs_kills / total_kills) * 100, 1) if total_kills else 0.0
    untraded_pct = round((total_untraded / total_deaths) * 100, 1) if total_deaths else 0.0

    print(f"\n=== RANKED COACHING REPORT: {matches[0].get('player', 'Player')} ===")
    print(
        f"Ranked-Matches: {len(ranked_matches)} | Runden: {total_rounds} | "
        f"Round-Win%: {win_rate}% | K/D: {total_kills}/{total_deaths} | "
        f"HS%: {hs_pct}% | Untraded Deaths: {total_untraded}/{total_deaths} ({untraded_pct}%)"
    )

    print("\nOperatoren im Ranked (sortiert nach Runden):")
    for op, st in sorted(op_stats.items(), key=lambda x: x[1]["rounds"], reverse=True):
        print(
            f"  {op:14s} | Runden: {st['rounds']:2d} | K/D: {st['kills']:2d}/{st['deaths']:2d} | "
            f"Untraded: {st['untraded']:2d} | Round-Wins: {st['wins']:2d}"
        )

    if unmapped:
        print("\nNoch unbenannte Operator-IDs in Ranked:", json.dumps(unmapped, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
