import json
import shutil
from pathlib import Path

import sys
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from r6_paths import get_data_dir
_D = get_data_dir()
ALL_INDEX = _D / "all_matches_index.json"
MATCHES_DIR = _D / "matches"
RANKED_MATCHES_DIR = _D / "ranked_matches"
RANKED_INDEX = _D / "ranked_only.json"

def main() -> None:
    if RANKED_MATCHES_DIR.exists():
        shutil.rmtree(RANKED_MATCHES_DIR)
    RANKED_MATCHES_DIR.mkdir(parents=True, exist_ok=True)

    all_matches = json.loads(ALL_INDEX.read_text(encoding="utf-8"))
    raw_list = list(all_matches) if isinstance(all_matches, list) else []
    seen_ids = set()
    deduped_all = []
    for m in raw_list:
        if not isinstance(m, dict):
            continue
        k = m.get("matchID") or m.get("sourceFolder") or m.get("timestamp")
        if k:
            if k in seen_ids:
                continue
            seen_ids.add(k)
        deduped_all.append(m)
    raw_list = deduped_all
    exported_matches = [
        m for m in raw_list
        if str((m or {}).get("matchType") or "").strip() not in ("3v3", "MatchType(6)")
    ]

    for m in exported_matches:
        folder = m.get("sourceFolder")
        if folder:
            src = MATCHES_DIR / f"{folder}.json"
            if src.exists():
                shutil.copy2(src, RANKED_MATCHES_DIR / f"{folder}.json")

    RANKED_INDEX.write_text(json.dumps(exported_matches, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Export fertig: {len(exported_matches)} Matches -> {RANKED_INDEX}")
    print(f"Einzeldateien im Ordner: {RANKED_MATCHES_DIR}")

if __name__ == "__main__":
    main()
