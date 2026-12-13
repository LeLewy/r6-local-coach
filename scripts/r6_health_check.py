import json
from pathlib import Path

from r6_paths import get_data_dir
RANKED_PATH = get_data_dir() / "ranked_only.json"

def main() -> None:
    if not RANKED_PATH.exists():
        print(f"[WARN] Datei nicht gefunden: {RANKED_PATH}")
        return

    ranked = json.loads(RANKED_PATH.read_text(encoding="utf-8"))
    unk_ops = {}
    unk_maps = {}

    for m in ranked:
        unk_ops.update(m.get("unknownOperatorsSeen") or {})
        for k, v in (m.get("unknownMapsSeen") or {}).items():
            s = set(unk_maps.get(k) or [])
            s.update(v)
            unk_maps[k] = sorted(s)

    if unk_ops or unk_maps:
        print("\n[ACHTUNG] Neue unbenannte IDs gefunden:")
        if unk_ops:
            print("  Operatoren:", json.dumps(unk_ops, ensure_ascii=False))
        if unk_maps:
            print("  Maps:", json.dumps(unk_maps, ensure_ascii=False))
    else:
        print("\n[OK] Alle Operatoren und Maps in Ranked sauber aufgelöst.")

if __name__ == "__main__":
    main()
