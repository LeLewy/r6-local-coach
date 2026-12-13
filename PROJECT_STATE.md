# R6-Local-Coach - Projektstand & Architektur

## Umgebungen & Pfade
- **Git-Repo:** `C:\Projects\r6-local-coach` (Branch: `main`, Remote: `origin`)
- **Sandbox:** `C:\Projects\r6-local-coach-sandbox` (Test-Port: `8766`)
- **Produktiv-App:** `%LOCALAPPDATA%\Programs\R6-Local-Coach` (Port: `8765`)
- **Daten & Config:** `%LOCALAPPDATA%\R6-Local-Coach` (`config.json`, `all_matches_index.json`, `ranked_matches`)

## Zentrale Komponenten
- `scripts/r6_paths.py`: Konfigurations- und Pfadlogik inkl. `discover_replay_dirs()` und `resolve_replay_dir()` (sucht ueber vorhandene Laufwerke und `libraryfolders.vdf` nach `MatchReplay`).
- `scripts/r6_batch.py`: Parst `.rec`-Replays via `r6-dissect.exe` inkl. automatischem Einzelrunden-Fallback (`_dissect_per_round_fallback`), falls ein Gesamt-Match-Ordner in `r6-dissect.exe` crasht.
- `scripts/r6_compress.py`: Normalisiert Roh-JSONs zu kompakten Match-Dateien und mappt unbekannte IDs (`MAP_MAP` inkl. `434715462383: "Oregon"`, `441825219764: "Outback"` und `436375283234: "Coastline"`, `MATCH_TYPE_MAP` inkl. `6: "3v3"`).
- `scripts/r6_export_ranked.py`: Exportiert den Match-Index nach `ranked_only.json` / `ranked_matches` und filtert unvollstaendige `3v3`-/`MatchType(6)`-Matches heraus.
- `scripts/r6_sync.ps1`: Orchestriert Batch, Export (`r6_export_ranked.py`), Health-Check (`r6_health_check.py`) und Coach (`r6_local_coach.py` inkl. `normalize_map_name()` / `MAP_MAP` in der Match-Ausgabe).
- `scripts/r6_ui_server.py`: Lokaler HTTP-Server (u. a. `POST /api/sync`, `GET /api/ranked`, Autoshutdown aktiv).
- `ui/dashboard.html`: Frontend inkl. `runSync()`, `isAbandonedMatch()`, `resolveRoundFriends()`, `MAP_ID_ALIASES` (`441825219764: "Outback"`, `436375283234: "Coastline"`) und `normalizeMapLabel()` in Listen, Filter, Dropdown und Round-Timeline.

## Bekannte Eigenheiten / Offene Punkte
- Beschaedigte/abgebrochene Replays oder einzelne Match-Header koennen in `r6-dissect.exe` (`PlayerStats` / `nil pointer dereference`) einen Panic ausloesen; `r6_batch.py` nutzt dann automatisch den Einzelrunden-Fallback und setzt parsebare Runden zusammen.
- Bei `3v3`-Arcade-Matches (`MatchType(6)`) kann `r6-dissect.exe` (`version: dev`) meist nur Runde 1 parsen (`R02`+ brechen mit ExitCode 2 ab); solche Matches werden zwar komprimiert, aber in `r6_export_ranked.py` aus der UI-Ansicht herausgefiltert, damit halbe Replays keine Statistiken verzerren.
