# R6-Local-Coach - Projektstand & Architektur

## Umgebungen & Pfade
- **Git-Repo:** `C:\Projects\r6-local-coach` (Branch: `main`, Remote: `origin`)
- **Sandbox:** `C:\Projects\r6-local-coach-sandbox` (Test-Port: `8766`, nutzt geteilte Assets unter `%LOCALAPPDATA%\R6-Local-Coach\data\assets\ops`)
- **Produktiv-App:** `%LOCALAPPDATA%\Programs\R6-Local-Coach` (Port: `8765`, gestartet ueber `start_coach.vbs`)
- **Daten & Config:** `%LOCALAPPDATA%\R6-Local-Coach` (`config.json`, `all_matches_index.json`, `ranked_matches`, `dashboard.html`, `data\dashboard.html`)

## Zentrale Komponenten
- `scripts/r6_paths.py`: Konfigurations- und Pfadlogik inkl. `discover_replay_dirs()` und `resolve_replay_dir()` (sucht ueber vorhandene Laufwerke und `libraryfolders.vdf` nach `MatchReplay`).
- `scripts/r6_batch.py`: Parst `.rec`-Replays via `r6-dissect.exe` inkl. Deduplizierung strikt nach `matchID` und automatischem Einzelrunden-Fallback (`_dissect_per_round_fallback`), falls ein Gesamt-Match-Ordner in `r6-dissect.exe` crasht.
- `scripts/r6_compress.py`: Normalisiert Roh-JSONs zu kompakten Match-Dateien mit 1-basierter Rundennummerierung, striktem `match_id`-Matching fuer Tracker-Daten und Mapping unbekannter IDs (`MAP_MAP` inkl. `434715462383: "Oregon"`, `441825219764: "Outback"` und `436375283234: "Coastline"`, `408127340483: "Yacht"`, `447445273533: "Stadium Alpha"`, `MATCH_TYPE_MAP` inkl. `6: "3v3"`).
- `scripts/r6_tracker_enricher.py`: Parst Tracker.gg `woof*.log`-Dateien (`match_id` und `round_damage_report`), ordnet Runden strikt ueber `match_id` zu und extrahiert Out/In-Schaden, Hit-Zonen sowie Gegner-Details (`playerName`, `operator`, `outgoingDamage`, `incomingDamage`, Hit-Locations).
- `scripts/r6_export_ranked.py`: Exportiert den Match-Index nach `ranked_only.json` / `ranked_matches` mit Match-Deduplizierung und filtert unvollstaendige `3v3`-/`MatchType(6)`-Matches heraus.
- `scripts/r6_local_coach.py`: Exportiert ML-CSVs (`r6_rounds_ml.csv`, `r6_matches_ml.csv`) inkl. Tracker.gg-Damage-Metriken (`tracker_out_dmg`, `tracker_in_dmg`, `tracker_dmg_diff`, `tracker_out_hs_dmg`, `tracker_in_hs_dmg`, `tracker_opp_count`) sowie verdichtetem `site_bucket`/`has_known_site`, trainiert den `RandomForestClassifier` (`n_jobs=1`, `n_repeats=4`), nutzt dateigroessen-/mtime-basiertes Caching (`.ml_cache`) und erzeugt lesbare Coaching-Saetze inkl. Site-Insights.
- `scripts/r6_sync.ps1`: Orchestriert Batch, Export (`r6_export_ranked.py`), Health-Check (`r6_health_check.py`) und Coach (`r6_local_coach.py` inkl. `normalize_map_name()` / `MAP_MAP` in der Match-Ausgabe).
- `scripts/r6_ui_server.py`: Lokaler HTTP-Server (u. a. `POST /api/sync`, `GET /api/ranked`, Autoshutdown aktiv).
- `ui/dashboard.html` & `data/dashboard.html`: Frontend inkl. `runSync()`, `isAbandonedMatch()`, `resolveRoundFriends()`, `MAP_ID_ALIASES`, `normalizeMapLabel()`, `renderCoachStructured()` (saubere Saetze & Match-Badge), chronologischer Kill/Death-Sortierung (`b.t - a.t`), Out/In-Chips, aufklappbarer Gegner-Tabelle (`Opponents`), Site-Breakdown (`#mapSiteBreakdownBox`) bei aktiver Einzel-Map sowie neutralem `Copy AI Prompt`-Export inkl. Tracker.gg-Schadensdaten.

## Bekannte Eigenheiten / Offene Punkte
- Beschaedigte/abgebrochene Replays oder einzelne Match-Header koennen in `r6-dissect.exe` (`PlayerStats` / `nil pointer dereference`) einen Panic ausloesen; `r6_batch.py` nutzt dann automatisch den Einzelrunden-Fallback und setzt parsebare Runden zusammen.
- Bei `3v3`-Arcade-Matches (`MatchType(6)`) kann `r6-dissect.exe` (`version: dev`) meist nur Runde 1 parsen (`R02`+ brechen mit ExitCode 2 ab); solche Matches werden zwar komprimiert, aber in `r6_export_ranked.py` aus der UI-Ansicht herausgefiltert, damit halbe Replays keine Statistiken verzerren.
- Tracker.gg-Damage-Reports werden ausschliesslich bei passender `match_id` / `match_session_id` zugeordnet; fehlende oder nicht eindeutige Matches bleiben leer statt fremde Reports einzublenden.
