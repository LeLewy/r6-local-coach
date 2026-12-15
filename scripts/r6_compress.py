from r6_paths import get_data_dir, load_config
import json
import sys
from pathlib import Path

PLAYER = str((load_config() or {}).get("player_name") or "").strip()

def get_friends_lower() -> dict[str, str]:
    merged: dict[str, str] = {}
    try:
        cfg_mates = (load_config() or {}).get("teammates") or []
        for m in cfg_mates:
            s = str(m or "").strip()
            if s:
                merged[s.lower()] = s
    except Exception:
        pass
    return merged

FRIENDS_LOWER = get_friends_lower()

DEFENDER_OPS = {
    "Smoke", "Mute", "Castle", "Pulse", "Doc", "Rook", "Kapkan", "Tachanka",
    "Jager", "Jäger", "Bandit", "Frost", "Valkyrie", "Caveira", "Echo", "Mira",
    "Lesion", "Ela", "Vigil", "Maestro", "Alibi", "Clash", "Kaid", "Mozzie",
    "Warden", "Goyo", "Wamai", "Oryx", "Melusi", "Aruni", "Thunderbird",
    "Thorn", "Azami", "Solis", "Fenrir", "Tubarao", "Tubarão", "Skopos",
    "Skopós", "Denari",
}

OPERATOR_MAP: dict[int, str] = {
    456757346397: "Noor",
    444310693746: "Solid Snake",
}

MAP_MAP: dict[int, str] = {
    398899676157: "Fortress",
    454245490351: "Tower",
    441842102525: "Emerald Plains",
    409325881472: "Villa",
    430788891316: "Theme Park",
    439976373310: "Lair",
    447442858240: "Coastline",
    453996545976: "Stadium Alpha",
    434715462383: "Oregon",
    441825219764: "Outback",
    436375283234: "Coastline",
    441408792952: "Kanal",
    446546313105: "House",
    419965653950: "Calypso Casino",
    459939189294: "Presidential Plane",
}

SITE_TO_MAP = {
    "1F Exposition Room, 1F Piano Room": "Consulate",
    "B Cafeteria, B Garage": "Consulate",
    "1F Lobby, 1F Press Room": "Consulate",
    "2F Consulate Office, 2F Meeting Room": "Consulate",
}

MATCH_TYPE_MAP: dict[int, str] = {
    22: "Ranked",
    7: "Unranked",
    6: "3v3",
}

def resolve_match_type(raw_mt: str | None) -> str | None:
    if not raw_mt:
        return raw_mt
    s = str(raw_mt).strip()
    if s.startswith("MatchType(") and s.endswith(")"):
        inner = s[10:-1]
        if inner.isdigit() and int(inner) in MATCH_TYPE_MAP:
            return MATCH_TYPE_MAP[int(inner)]
    return s

def resolve_map(raw_map_name: str, site: str) -> str:
    canonical = {
        "CalypsoCasino": "House",
        "Calypso Casino": "House",
        "House": "Calypso Casino",
        "ClubHouse": "Clubhouse",
        "Clubhouse": "Clubhouse",
        "KafeDostoyevsky": "Kafe Dostoyevsky",
        "Kafe Dostoyevsky": "Kafe Dostoyevsky",
        "NighthavenLabs": "Nighthaven Labs",
        "Nighthaven Labs": "Nighthaven Labs",
        "Plane": "Presidential Plane",
        "Presidential Plane": "Presidential Plane",
        "ThemePark": "Theme Park",
        "Theme Park": "Theme Park",
        "EmeraldPlains": "Emerald Plains",
        "Emerald Plains": "Emerald Plains",
        "HerefordBase": "Hereford Base",
        "Hereford Base": "Hereford Base",
        "StadiumAlpha": "Stadium Alpha",
        "Stadium Alpha": "Stadium Alpha",
        "StadiumBravo": "Stadium Bravo",
        "Stadium Bravo": "Stadium Bravo",
    }
    raw = (raw_map_name or "").strip()
    if raw.startswith("Map(") and raw.endswith(")"):
        inner = raw[4:-1]
        if inner.isdigit():
            mid = int(inner)
            if mid in MAP_MAP:
                return canonical.get(MAP_MAP[mid], MAP_MAP[mid])
    if raw:
        for suffix in ("Y10", "Y11"):
            if raw.endswith(suffix) and len(raw) > len(suffix):
                raw = raw[: -len(suffix)]
        return canonical.get(raw, raw)
    mapped_site = SITE_TO_MAP.get(site, "Unknown")
    return canonical.get(mapped_site, mapped_site)
def resolve_operator(op_obj: dict) -> str:
    oid = op_obj.get("id")
    if oid in OPERATOR_MAP:
        return OPERATOR_MAP[oid]
    name = op_obj.get("name")
    if name:
        return name
    return f"Operator({oid})"

def resolve_round_outcome(r: dict, my_team, my_op: str | None) -> tuple[str | None, bool | None]:
    teams = r.get("teams") or []
    your_obj = next((t for t in teams if t.get("name") == "YOUR TEAM"), None)
    enemy_obj = next((t for t in teams if t.get("name") == "ENEMY TEAM"), None)

    my_role = your_obj.get("role") if your_obj else None
    if not my_role and my_op and not my_op.startswith("Operator("):
        my_role = "Defense" if my_op in DEFENDER_OPS else "Attack"

    won_round = None
    if your_obj and enemy_obj:
        y_gain = (your_obj.get("score") or 0) - (your_obj.get("startingScore") or 0)
        e_gain = (enemy_obj.get("score") or 0) - (enemy_obj.get("startingScore") or 0)
        if y_gain > 0 and e_gain <= 0:
            won_round = True
        elif e_gain > 0 and y_gain <= 0:
            won_round = False
        elif your_obj.get("won") is not None and enemy_obj.get("won") is None:
            won_round = bool(your_obj.get("won"))
    elif your_obj and your_obj.get("won") is not None:
        won_round = bool(your_obj.get("won"))

    return my_role, won_round

def _load_tracker_damage_safe(match_timestamp) -> dict[int, dict]:
    try:
        try:
            from scripts.r6_tracker_enricher import load_round_damage_by_round
        except ImportError:
            from r6_tracker_enricher import load_round_damage_by_round

        ts_ms: int | None = None
        if isinstance(match_timestamp, (int, float)):
            ts_ms = int(match_timestamp * 1000) if match_timestamp < 1e12 else int(match_timestamp)
        elif isinstance(match_timestamp, str) and match_timestamp.strip():
            s = match_timestamp.strip()
            if s.isdigit():
                raw_i = int(s)
                ts_ms = raw_i * 1000 if raw_i < 1e12 else raw_i
            else:
                from datetime import datetime
                dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
                ts_ms = int(dt.timestamp() * 1000)

        res = load_round_damage_by_round(match_timestamp_ms=ts_ms)
        return res if isinstance(res, dict) else {}
    except Exception:
        return {}


def build_summary(input_path: Path, output_path: Path) -> dict:
    data = json.loads(input_path.read_text(encoding="utf-8"))
    rounds = data.get("rounds", [])
    match_id = rounds[0].get("matchID") if rounds else None
    game_version = rounds[0].get("gameVersion") if rounds else None
    match_type = resolve_match_type(rounds[0].get("matchType", {}).get("name")) if rounds else None
    timestamp = rounds[0].get("timestamp") if rounds else None

    compressed_rounds = []
    unknown_ops: dict[int, dict] = {}
    unknown_maps: dict[str, list[str]] = {}
    all_ops: dict[int, dict] = {}
    all_friends_seen: set[str] = set()


    tracker_by_round = _load_tracker_damage_safe(timestamp)
    enriched_rounds_count = 0
    tracker_out_total = 0
    tracker_inc_total = 0
    tracker_out_zones: dict[str, dict[str, int]] = {}
    tracker_inc_zones: dict[str, dict[str, int]] = {}

    for r in rounds:
        players = r.get("players", [])
        team_by_user = {p["username"]: p.get("teamIndex") for p in players}
        op_by_user = {p["username"]: resolve_operator(p.get("operator", {})) for p in players}

        friends_lower = get_friends_lower()
        for p in players:
            op_obj = p.get("operator", {})
            oid = op_obj.get("id")
            if oid is not None and oid not in all_ops:
                all_ops[oid] = {
                    "rawName": op_obj.get("name"),
                    "mappedName": resolve_operator(op_obj),
                    "teamIndex": p.get("teamIndex"),
                    "roleName": p.get("roleName"),
                }
            if oid not in OPERATOR_MAP and not op_obj.get("name"):
                unknown_ops[oid] = {
                    "teamIndex": p.get("teamIndex"),
                    "roleName": p.get("roleName"),
                }

        my_team = team_by_user.get(PLAYER)
        my_op = op_by_user.get(PLAYER)
        site = r.get("site", "")
        raw_map = r.get("map", {}).get("name", "")
        map_name = resolve_map(raw_map, site)
        if map_name.startswith("Map(") or map_name == "Unknown":
            sites_list = unknown_maps.setdefault(map_name, [])
            if site and site not in sites_list:
                sites_list.append(site)

        teammates = []
        friends_in_round = []
        for p in players:
            uname = p.get("username", "")
            if p.get("teamIndex") == my_team and uname != PLAYER:
                canonical_friend = friends_lower.get(uname.lower())
                is_friend = canonical_friend is not None
                if is_friend:
                    friends_in_round.append(canonical_friend)
                    all_friends_seen.add(canonical_friend)
                teammates.append({
                    "username": uname,
                    "operator": op_by_user.get(uname),
                    "isFriend": is_friend,
                })

        stack_num = 1 + len(friends_in_round)
        stack_label = "Solo" if stack_num == 1 else ("Duo" if stack_num == 2 else f"{stack_num}-Stack")

        my_role, won_round = resolve_round_outcome(r, my_team, my_op)

        kills_ev = [e for e in (r.get("matchFeedback") or []) if e.get("type", {}).get("name") == "Kill"]
        kills_ev.sort(key=lambda e: e.get("timeInSeconds", 0), reverse=True)

        my_kills = []
        my_deaths = []
        for ev in kills_ev:
            killer = ev.get("username")
            victim = ev.get("target")
            t_sec = ev.get("timeInSeconds") or 0
            hs = ev.get("headshot", False)

            if killer == PLAYER:
                my_kills.append({
                    "target": victim,
                    "timeInSeconds": t_sec,
                    "headshot": hs,
                })
            elif victim == PLAYER:
                revenge_by = None
                revenge_dt = None
                next_team_kill_by = None
                next_team_kill_dt = None

                for other_ev in kills_ev:
                    if other_ev is ev:
                        continue
                    other_killer = other_ev.get("username")
                    other_target = other_ev.get("target")
                    other_t = other_ev.get("timeInSeconds") or 0
                    # timeInSeconds zählt absteigend; Kill nach eigenem Tod hat other_t <= t_sec
                    if other_t > t_sec:
                        continue
                    dt_after = t_sec - other_t
                    if team_by_user.get(other_killer) == my_team and other_killer != PLAYER:
                        if next_team_kill_dt is None or dt_after < next_team_kill_dt:
                            next_team_kill_dt = dt_after
                            next_team_kill_by = other_killer
                        if other_target == killer and dt_after <= 8:
                            if revenge_dt is None or dt_after < revenge_dt:
                                revenge_dt = dt_after
                                revenge_by = other_killer

                my_deaths.append({
                    "by": killer,
                    "byOperator": op_by_user.get(killer),
                    "timeInSeconds": t_sec,
                    "headshot": hs,
                    "revengeTradedWithin8s": revenge_by is not None,
                    "revengeBy": revenge_by,
                    "revengeDeltaSec": revenge_dt,
                    "nextTeamKillBy": next_team_kill_by,
                    "nextTeamKillDeltaSec": next_team_kill_dt,
                })

        raw_rnd = r.get("roundNumber")
        has_zero_based = any(
            isinstance(x.get("roundNumber"), (int, float)) and int(x.get("roundNumber")) == 0
            for x in rounds if isinstance(x, dict)
        )
        if isinstance(raw_rnd, (int, float)):
            rnd_num = int(raw_rnd) + 1 if has_zero_based else int(raw_rnd)
        else:
            rnd_num = len(compressed_rounds) + 1
        if rnd_num <= 0:
            rnd_num = len(compressed_rounds) + 1
        rnd_tracker = tracker_by_round.get(rnd_num)
        if rnd_tracker:
            enriched_rounds_count += 1
            tracker_out_total += int(rnd_tracker.get("outgoingDamage") or 0)
            tracker_inc_total += int(rnd_tracker.get("incomingDamage") or 0)
            for z, info in (rnd_tracker.get("outgoingHitZones") or {}).items():
                b = tracker_out_zones.setdefault(str(z), {"hits": 0, "damage": 0})
                b["hits"] += int((info or {}).get("hits") or 0)
                b["damage"] += int((info or {}).get("damage") or 0)
            for z, info in (rnd_tracker.get("incomingHitZones") or {}).items():
                b = tracker_inc_zones.setdefault(str(z), {"hits": 0, "damage": 0})
                b["hits"] += int((info or {}).get("hits") or 0)
                b["damage"] += int((info or {}).get("damage") or 0)

        round_entry = {
            "roundNumber": rnd_num,
            "map": map_name,
            "site": site,
            "role": my_role,
            "operator": my_op,
            "wonRound": won_round,
            "stack": stack_label,
            "friendsInTeam": sorted(friends_in_round),
            "teammates": teammates,
            "kills": my_kills,
            "deaths": my_deaths,
            "untradedDeaths": sum(1 for d in my_deaths if not d["revengeTradedWithin8s"]),
        }
        if rnd_tracker:
            round_entry["trackerDamage"] = rnd_tracker
        compressed_rounds.append(round_entry)

    total_kills = sum(len(x["kills"]) for x in compressed_rounds)
    total_deaths = sum(len(x["deaths"]) for x in compressed_rounds)
    total_hs = sum(1 for x in compressed_rounds for k in x["kills"] if k["headshot"])
    total_untraded = sum(x["untradedDeaths"] for x in compressed_rounds)

    summary = {
        "player": PLAYER,
        "matchID": match_id,
        "timestamp": timestamp,
        "gameVersion": game_version,
        "matchType": match_type,
        "friendsSeen": sorted(all_friends_seen),
        "totals": {
            "rounds": len(compressed_rounds),
            "kills": total_kills,
            "deaths": total_deaths,
            "headshotPct": round((total_hs / total_kills) * 100, 1) if total_kills else 0.0,
            "untradedDeaths": total_untraded,
            **(
                {
                    "trackerRoundsEnriched": enriched_rounds_count,
                    "trackerOutgoingDamage": tracker_out_total,
                    "trackerIncomingDamage": tracker_inc_total,
                    "trackerHitZones": {
                        "outgoing": tracker_out_zones,
                        "incoming": tracker_inc_zones,
                    },
                }
                if enriched_rounds_count > 0
                else {}
            ),
        },
        "operatorsInMatch": all_ops,
        "unknownOperatorsSeen": unknown_ops,
        "unknownMapsSeen": unknown_maps,
        "rounds": compressed_rounds,
    }

    output_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary

if __name__ == "__main__":
    inp = Path(sys.argv[1]) if len(sys.argv) > 1 else get_data_dir() / "latest_match.json"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else get_data_dir() / "latest_coaching.json"
    res = build_summary(inp, out)
    print(f"Geschrieben: {out} | Rounds: {res['totals']['rounds']} | K/D: {res['totals']['kills']}/{res['totals']['deaths']}")
