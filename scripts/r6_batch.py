import shutil
import sys as _sys
from pathlib import Path as _Path
if str(_Path(__file__).resolve().parent) not in _sys.path:
    _sys.path.insert(0, str(_Path(__file__).resolve().parent))
from r6_paths import get_data_dir, load_config, resolve_replay_dir
_CFG = load_config()
import argparse



import json



import subprocess
import tempfile



import sys



from pathlib import Path



from r6_compress import build_summary







DISSECT_EXE = Path(_CFG.get("dissectExe") or r"C:\Tools\r6-dissect\r6-dissect.exe")
REPLAY_DIR = resolve_replay_dir(_CFG)
WORK_ROOT = get_data_dir()



RAW_JSON_DIR = WORK_ROOT / "raw_json"



COACHING_DIR = WORK_ROOT / "matches"



INDEX_FILE = WORK_ROOT / "all_matches_index.json"







def _dissect_per_round_fallback(mdir: Path, raw_json: Path) -> bool:
    rec_files = sorted(mdir.glob("*.rec"))
    if not rec_files:
        return False

    tmp_base = Path(tempfile.mkdtemp(prefix="r6_round_fb_"))
    merged_rounds = []
    merged_stats = None
    no_win_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    try:
        for rec in rec_files:
            sub = tmp_base / rec.stem
            sub.mkdir(parents=True, exist_ok=True)
            shutil.copy2(rec, sub / rec.name)
            out_round = tmp_base / f"{rec.stem}.json"
            res = subprocess.run(
                [str(DISSECT_EXE), str(sub), "-o", str(out_round)],
                creationflags=no_win_flags,
                capture_output=True,
                text=True,
            )
            if res.returncode == 0 and out_round.exists() and out_round.stat().st_size > 0:
                try:
                    obj = json.loads(out_round.read_text(encoding="utf-8", errors="ignore"))
                except Exception:
                    continue
                if isinstance(obj, dict):
                    rlist = obj.get("rounds") or []
                    if isinstance(rlist, list) and rlist:
                        merged_rounds.extend(rlist)
                    if merged_stats is None and obj.get("stats") is not None:
                        merged_stats = obj.get("stats")

        if not merged_rounds:
            return False

        raw_doc = {"rounds": merged_rounds}
        if merged_stats is not None:
            raw_doc["stats"] = merged_stats

        raw_json.parent.mkdir(parents=True, exist_ok=True)
        raw_json.write_text(json.dumps(raw_doc, ensure_ascii=False), encoding="utf-8")
        return raw_json.exists() and raw_json.stat().st_size > 0
    finally:
        shutil.rmtree(tmp_base, ignore_errors=True)


def main() -> None:



    parser = argparse.ArgumentParser(description="Batch-Parser für R6 Replays")



    parser.add_argument("--force", action="store_true", help="Alle Matches neu parsen, auch wenn schon vorhanden")



    args = parser.parse_args()







    RAW_JSON_DIR.mkdir(parents=True, exist_ok=True)



    COACHING_DIR.mkdir(parents=True, exist_ok=True)







    match_dirs = sorted(



        [p for p in REPLAY_DIR.iterdir() if p.is_dir()],



        key=lambda p: p.stat().st_mtime,



        reverse=True,



    )







    all_summaries = []



    parsed_count = 0



    skipped_count = 0







    for mdir in match_dirs:



        raw_json = RAW_JSON_DIR / f"{mdir.name}.json"



        out_json = COACHING_DIR / f"{mdir.name}.json"







        source_newer = False



        try:



            src_mtime = max(f.stat().st_mtime for f in mdir.rglob("*") if f.is_file())



            source_newer = src_mtime > out_json.stat().st_mtime



        except Exception:



            source_newer = False



        already_done = (not args.force) and (not source_newer) and raw_json.exists() and out_json.exists()



        if already_done:



            try:



                summary = json.loads(out_json.read_text(encoding="utf-8"))



                summary["sourceFolder"] = mdir.name



                all_summaries.append(summary)



                skipped_count += 1



                continue



            except Exception:



                pass







        proc = subprocess.run(



            [str(DISSECT_EXE), str(mdir), "-o", str(raw_json)], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),



            capture_output=True,



            text=True,



        )



        if proc.returncode != 0 or not raw_json.exists() or raw_json.stat().st_size == 0:
            if _dissect_per_round_fallback(mdir, raw_json):
                print(f"WARNUNG bei {mdir.name}: Gesamt-Dissect fehlgeschlagen, Einzelrunden-Fallback genutzt.")
            else:
                print(f"FEHLER bei {mdir.name}: {proc.stderr.strip()}")
                for stale in (raw_json, out_json):
                    try:
                        if stale.exists(): stale.unlink()
                    except Exception:
                        pass
                continue







        summary = build_summary(raw_json, out_json)



        summary["sourceFolder"] = mdir.name



        out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")



        all_summaries.append(summary)



        parsed_count += 1



        t = summary["totals"]



        print(



            f"NEU {mdir.name} | {summary.get('matchType')} | {summary.get('gameVersion')} | "



            f"Rounds: {t['rounds']} | K/D: {t['kills']}/{t['deaths']} | Untraded: {t['untradedDeaths']}"



        )







    # Bestehende Match-JSONs aus matches/ als Archiv mitf?hren (falls Siege Replays l?scht)
    archive_dir = INDEX_FILE.parent / "matches"
    if archive_dir.is_dir():
        by_key = {}
        def _match_key(item):
            mid = str(item.get("matchID") or "").strip()
            if mid:
                return ("mid", mid)
            return (
                "fallback",
                str(item.get("sourceFolder") or "").strip(),
                str(item.get("timestamp") or "").strip(),
            )

        for item in all_summaries:
            if not isinstance(item, dict):
                continue
            by_key[_match_key(item)] = item

        for mf in sorted(archive_dir.glob("*.json")):
            try:
                mdata = json.loads(mf.read_text(encoding="utf-8"))
            except Exception:
                continue
                continue
            k = _match_key(mdata)
            if k not in by_key:
                by_key[k] = mdata

        all_summaries = sorted(
            by_key.values(),
            key=lambda m: str(m.get("timestamp") or ""),
            reverse=True,
        )

    dedup_map = {}
    for item in all_summaries:
        if not isinstance(item, dict):
            continue
        mid = str(item.get("matchID") or "").strip()
        k = ("mid", mid) if mid else ("fb", str(item.get("sourceFolder") or "").strip(), str(item.get("timestamp") or "").strip())
        if k not in dedup_map:
            dedup_map[k] = item
    all_summaries = sorted(dedup_map.values(), key=lambda m: str(m.get("timestamp") or ""), reverse=True)
    INDEX_FILE.write_text(json.dumps(all_summaries, indent=2, ensure_ascii=False), encoding="utf-8")



    print(



        f"\nFertig: {len(all_summaries)} Matches im Index ({parsed_count} neu geparst, {skipped_count} übersprungen). "



        f"Index: {INDEX_FILE}"



    )







if __name__ == "__main__":



    sys.path.insert(0, str(Path(__file__).resolve().parent))



    main()











