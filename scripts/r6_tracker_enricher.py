from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class DamageReportEntry:
    time_ms: int | None
    round_number: int
    match_session_id: str | None
    opponents: list[dict[str, Any]] = field(default_factory=list)


def default_woof_roots() -> list[Path]:
    roots: list[Path] = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        roots.append(Path(appdata) / "Tracker.gg - Data" / "logs")
    home_roaming = Path.home() / "AppData" / "Roaming" / "Tracker.gg - Data" / "logs"
    if home_roaming not in roots:
        roots.append(home_roaming)
    return roots


def discover_woof_logs(roots: list[Path] | None = None) -> list[Path]:
    search_roots = roots if roots is not None else default_woof_roots()
    found: list[Path] = []
    seen: set[Path] = set()
    for root in search_roots:
        try:
            if not root.exists() or not root.is_dir():
                continue
            for p in root.rglob("woof*.log"):
                try:
                    resolved = p.resolve()
                    if p.is_file() and resolved not in seen:
                        seen.add(resolved)
                        found.append(p)
                except OSError:
                    continue
        except OSError:
            continue
    found.sort(key=lambda f: f.stat().st_mtime if f.exists() else 0.0, reverse=True)
    return found


def parse_woof_log(log_path: Path) -> list[DamageReportEntry]:
    entries: list[DamageReportEntry] = []
    current_match_id: str | None = None

    try:
        raw_text = log_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return entries

    for line in raw_text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        if not isinstance(obj, dict):
            continue

        key = obj.get("key")
        val = obj.get("value")
        time_val = obj.get("time")
        time_ms = int(time_val) if isinstance(time_val, (int, float)) else None

        if key == "match_id" and isinstance(val, str) and val.strip():
            current_match_id = val.strip()
            continue

        if key != "round_damage_report" or not val:
            continue

        payload: Any = val
        if isinstance(val, str):
            try:
                payload = json.loads(val)
            except Exception:
                continue

        if not isinstance(payload, dict):
            continue

        rnd_raw = payload.get("round_number")
        if not isinstance(rnd_raw, (int, float)):
            continue
        round_num = int(rnd_raw)
        if round_num <= 0:
            continue

        opponents_raw = payload.get("opponents")
        opponents = opponents_raw if isinstance(opponents_raw, list) else []
        clean_opps: list[dict[str, Any]] = [o for o in opponents if isinstance(o, dict)]

        entries.append(
            DamageReportEntry(
                time_ms=time_ms,
                round_number=round_num,
                match_session_id=current_match_id,
                opponents=clean_opps,
            )
        )

    return entries


def _extract_hit_zone_summary(opponents: list[dict[str, Any]]) -> dict[str, Any]:
    outgoing_total = 0
    incoming_total = 0
    outgoing_zones: dict[str, dict[str, int]] = {}
    incoming_zones: dict[str, dict[str, int]] = {}
    opponent_rows: list[dict[str, Any]] = []

    for opp in opponents:
        player_name = opp.get("player_name")
        operator = opp.get("operator")

        out_obj = opp.get("outgoing") if isinstance(opp.get("outgoing"), dict) else {}
        inc_obj = opp.get("incoming") if isinstance(opp.get("incoming"), dict) else {}

        out_dmg = int(out_obj.get("total_damage") or 0)
        inc_dmg = int(inc_obj.get("total_damage") or 0)
        outgoing_total += out_dmg
        incoming_total += inc_dmg

        out_locs = out_obj.get("hit_locations") if isinstance(out_obj.get("hit_locations"), dict) else {}
        inc_locs = inc_obj.get("hit_locations") if isinstance(inc_obj.get("hit_locations"), dict) else {}

        for zone, info in out_locs.items():
            if not isinstance(info, dict):
                continue
            z_key = str(zone)
            bucket = outgoing_zones.setdefault(z_key, {"hits": 0, "damage": 0})
            bucket["hits"] += int(info.get("hits") or 0)
            bucket["damage"] += int(info.get("damage") or 0)

        for zone, info in inc_locs.items():
            if not isinstance(info, dict):
                continue
            z_key = str(zone)
            bucket = incoming_zones.setdefault(z_key, {"hits": 0, "damage": 0})
            bucket["hits"] += int(info.get("hits") or 0)
            bucket["damage"] += int(info.get("damage") or 0)

        opponent_rows.append(
            {
                "playerName": player_name,
                "operator": operator,
                "outgoingDamage": out_dmg,
                "incomingDamage": inc_dmg,
                "outgoingHitLocations": out_locs,
                "incomingHitLocations": inc_locs,
            }
        )

    return {
        "outgoingDamage": outgoing_total,
        "incomingDamage": incoming_total,
        "outgoingHitZones": outgoing_zones,
        "incomingHitZones": incoming_zones,
        "opponents": opponent_rows,
    }


def load_round_damage_by_round(
    match_timestamp_ms: int | None = None,
    roots: list[Path] | None = None,
    match_id: str | None = None,
) -> dict[int, dict[str, Any]]:
    """
    Liefert pro Rundennummer (1..N) angereicherte Schadens- & Trefferzonendaten.
    Gibt bei fehlenden oder unlesbaren Tracker-Logs sicher {} zurueck.
    """
    try:
        logs = discover_woof_logs(roots=roots)
        if not logs:
            return {}

        norm_mid = str(match_id or "").strip().lower()
        if not norm_mid:
            return {}

        matched_entries: list[tuple[str, DamageReportEntry]] = []
        for lf in logs:
            entries = parse_woof_log(lf)
            for entry in entries:
                sid = str(entry.match_session_id or "").strip().lower()
                if sid == norm_mid:
                    matched_entries.append((lf.name, entry))

        if not matched_entries:
            return {}

        by_round: dict[int, dict[str, Any]] = {}
        for log_name, entry in matched_entries:
            summary = _extract_hit_zone_summary(entry.opponents)
            summary["sourceLog"] = log_name
            summary["timeMs"] = entry.time_ms
            summary["matchSessionId"] = entry.match_session_id
            by_round[entry.round_number] = summary

        return by_round
    except Exception:
        return {}
