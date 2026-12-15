import csv
import hashlib
import json
import re
import sys
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from r6_paths import CONFIG_FILE, get_data_dir

try:
    from r6_compress import MAP_MAP
except Exception:
    MAP_MAP = {}


def normalize_map_name(raw) -> str:
    s = str(raw or "").strip()
    m = re.match(r"^Map\((\d+)\)$", s, re.IGNORECASE) or re.match(r"^(\d+)$", s)
    if m:
        mid = int(m.group(1))
        if mid in MAP_MAP:
            return MAP_MAP[mid]
        if str(mid) in MAP_MAP:
            return MAP_MAP[str(mid)]
    return s or "Unknown"


UI_DIR = get_data_dir()
RANKED_FILE = UI_DIR / "ranked_only.json"
ROUNDS_CSV = UI_DIR / "r6_rounds_ml.csv"
MATCHES_CSV = UI_DIR / "r6_matches_ml.csv"
CACHE_DIR = UI_DIR / ".ml_cache"

HARD_BREACHERS = {"Thermite", "Hibana", "Ace", "Maverick", "Striker"}
WALL_DENIAL = {"Bandit", "Kaid", "Mute", "Tubarao"}
DEFENDER_OPS = {
    "Smoke", "Mute", "Castle", "Pulse", "Doc", "Rook", "Kapkan", "Tachanka",
    "Jager", "Bandit", "Frost", "Valkyrie", "Caveira", "Echo", "Mira", "Lesion",
    "Ela", "Vigil", "Maestro", "Alibi", "Clash", "Kaid", "Mozzie", "Warden",
    "Goyo", "Wamai", "Oryx", "Melusi", "Aruni", "Thunderbird", "Thorn",
    "Azami", "Solis", "Fenrir", "Tubarao", "Skopos",
}


def clean_feat_label(feat: str) -> str:
    for prefix in ("operator_", "map_", "effective_role_", "role_"):
        if feat.startswith(prefix):
            return feat[len(prefix):]
    mapping = {
        "early_death_lt45s": "Early death (<=45s)",
        "got_opening_kill": "Opening Kill",
        "stack_size": "Stack size",
        "team_has_hard_breach": "Hard-Breach im Team",
        "team_has_wall_denial": "Wall-Denial im Team",
        "revenge_traded_count": "Revenge-Trades",
        "is_overtime": "Overtime",
        "tracker_out_dmg": "Tracker Outgoing Damage",
        "tracker_in_dmg": "Tracker Incoming Damage",
        "tracker_dmg_diff": "Tracker Damage Diff",
        "tracker_out_hs_dmg": "Tracker Headshot Damage Out",
    }
    return mapping.get(feat, feat)


def _extract_tracker_round_metrics(r: dict) -> dict:
    td = r.get("trackerDamage")
    if not isinstance(td, dict):
        return {
            "has_tracker_dmg": 0,
            "tracker_out_dmg": 0,
            "tracker_in_dmg": 0,
            "tracker_dmg_diff": 0,
            "tracker_out_hs_dmg": 0,
            "tracker_in_hs_dmg": 0,
            "tracker_opp_count": 0,
        }

    out_dmg = int(td.get("outgoingDamage") or 0)
    in_dmg = int(td.get("incomingDamage") or 0)
    out_zones = td.get("outgoingHitZones") if isinstance(td.get("outgoingHitZones"), dict) else {}
    in_zones = td.get("incomingHitZones") if isinstance(td.get("incomingHitZones"), dict) else {}
    opps = td.get("opponents") if isinstance(td.get("opponents"), list) else []

    out_hs = int((out_zones.get("head") or {}).get("damage") or 0)
    in_hs = int((in_zones.get("head") or {}).get("damage") or 0)

    return {
        "has_tracker_dmg": 1 if (out_dmg > 0 or in_dmg > 0 or len(opps) > 0) else 0,
        "tracker_out_dmg": out_dmg,
        "tracker_in_dmg": in_dmg,
        "tracker_dmg_diff": out_dmg - in_dmg,
        "tracker_out_hs_dmg": out_hs,
        "tracker_in_hs_dmg": in_hs,
        "tracker_opp_count": len(opps),
    }


def export_csvs() -> tuple[list[dict], list[dict]]:
    if not RANKED_FILE.exists():
        return [], []

    matches = json.loads(RANKED_FILE.read_text(encoding="utf-8-sig"))
    round_rows = []
    match_rows = []

    for m_idx, m in enumerate(matches):
        mid = m.get("sourceFolder") or m.get("matchID") or m.get("timestamp") or f"match_{m_idx}"
        ts = str(m.get("timestamp") or "")
        m_type = str(m.get("matchType") or m.get("playlist") or "Unknown").strip() or "Unknown"
        rounds = m.get("rounds") or []
        if not rounds:
            continue

        m_wins = 0
        m_kills = 0
        m_deaths = 0
        m_hs = 0
        m_untraded = 0
        m_tr_rounds = 0
        m_tr_out = 0
        m_tr_in = 0

        for r in rounds:
            kills = r.get("kills") or []
            deaths = r.get("deaths") or []
            teammates = r.get("teammates") or []
            friends = r.get("friendsInTeam") or []

            op_name = r.get("operator") or "Unknown"
            team_ops = {op_name} | {t.get("operator") for t in teammates if t.get("operator")}
            kill_times = [k.get("timeInSeconds") for k in kills if isinstance(k.get("timeInSeconds"), (int, float))]
            death_times = [d.get("timeInSeconds") for d in deaths if isinstance(d.get("timeInSeconds"), (int, float))]
            next_tk_dts = [d.get("nextTeamKillDeltaSec") for d in deaths if isinstance(d.get("nextTeamKillDeltaSec"), (int, float))]

            first_kill_sec = min(kill_times) if kill_times else -1
            first_death_sec = min(death_times) if death_times else -1
            min_next_tk = round(min(next_tk_dts), 1) if next_tk_dts else -1
            rev_count = sum(1 for d in deaths if d.get("revengeTradedWithin8s"))
            hs_count = sum(1 for k in kills if k.get("headshot"))
            untraded = int(r.get("untradedDeaths", 0))
            won = 1 if r.get("wonRound") else 0
            rnum = int(r.get("roundNumber", 0))

            inferred_role = "Defense" if op_name in DEFENDER_OPS else ("Attack" if op_name != "Unknown" else (r.get("role") or "Unknown"))
            raw_role = r.get("role") or inferred_role
            tr = _extract_tracker_round_metrics(r)

            row = {
                "match_id": mid,
                "timestamp": ts,
                "round_number": rnum,
                "is_overtime": 1 if rnum >= 6 else 0,
                "map": r.get("map") or "Unknown",
                "match_type": str(r.get("matchType") or m_type).strip() or m_type,
                "site": r.get("site") or "Unknown",
                "role": raw_role,
                "effective_role": inferred_role,
                "operator": op_name,
                "stack": r.get("stack") or "Solo",
                "stack_size": 1 + len(friends),
                "friends_info": ";".join(friends),
                "kills": len(kills),
                "deaths": len(deaths),
                "kd_diff": len(kills) - len(deaths),
                "headshots": hs_count,
                "first_kill_sec": first_kill_sec,
                "got_opening_kill": 1 if (first_kill_sec >= 0 and (first_death_sec < 0 or first_kill_sec < first_death_sec)) else 0,
                "first_death_sec": first_death_sec,
                "early_death_lt45s": 1 if (0 <= first_death_sec <= 45) else 0,
                "late_death_gt120s": 1 if (first_death_sec >= 120) else 0,
                "untraded_deaths": untraded,
                "untraded_ratio": round(untraded / max(1, len(deaths)), 3),
                "revenge_traded_count": rev_count,
                "min_next_team_kill_sec": min_next_tk,
                "team_has_hard_breach": 1 if (team_ops & HARD_BREACHERS) else 0,
                "team_has_wall_denial": 1 if (team_ops & WALL_DENIAL) else 0,
                "killer_operator": deaths[0].get("byOperator") if deaths else "",
                "has_tracker_dmg": tr["has_tracker_dmg"],
                "tracker_out_dmg": tr["tracker_out_dmg"],
                "tracker_in_dmg": tr["tracker_in_dmg"],
                "tracker_dmg_diff": tr["tracker_dmg_diff"],
                "tracker_out_hs_dmg": tr["tracker_out_hs_dmg"],
                "tracker_in_hs_dmg": tr["tracker_in_hs_dmg"],
                "tracker_opp_count": tr["tracker_opp_count"],
                "won_round": won,
            }
            round_rows.append(row)

            m_wins += won
            m_kills += len(kills)
            m_deaths += len(deaths)
            m_hs += hs_count
            m_untraded += untraded
            m_tr_rounds += tr["has_tracker_dmg"]
            m_tr_out += tr["tracker_out_dmg"]
            m_tr_in += tr["tracker_in_dmg"]

        total_r = len(rounds)
        match_rows.append({
            "match_id": mid,
            "timestamp": ts,
            "map": rounds[0].get("map") or "Unknown",
            "match_type": m_type,
            "stack": rounds[0].get("stack") or "Solo",
            "stack_size": 1 + len(rounds[0].get("friendsInTeam") or []),
            "rounds_played": total_r,
            "rounds_won": m_wins,
            "rounds_lost": total_r - m_wins,
            "win_rate": round(m_wins / total_r, 4) if total_r else 0.0,
            "kills": m_kills,
            "deaths": m_deaths,
            "kd_ratio": round(m_kills / max(1, m_deaths), 3),
            "headshots": m_hs,
            "untraded_deaths": m_untraded,
            "tracker_rounds": m_tr_rounds,
            "tracker_out_dmg": m_tr_out,
            "tracker_in_dmg": m_tr_in,
            "tracker_dmg_diff": m_tr_out - m_tr_in,
            "won_match": 1 if m_wins > (total_r - m_wins) else 0,
        })

    if round_rows:
        with ROUNDS_CSV.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(round_rows[0].keys()), delimiter=";")
            writer.writeheader()
            writer.writerows(round_rows)

    if match_rows:
        with MATCHES_CSV.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(match_rows[0].keys()), delimiter=";")
            writer.writeheader()
            writer.writerows(match_rows)

    return round_rows, match_rows


def _file_sig(p: Path) -> tuple[str, int, int]:
    try:
        st = p.stat()
        return (str(p), int(st.st_size), int(st.st_mtime_ns))
    except OSError:
        return (str(p), 0, 0)


def _compute_ml_cache_key(filters: dict | None, selected_match_id: str | None) -> str:
    h = hashlib.sha256()
    for path in (RANKED_FILE, CONFIG_FILE, Path(__file__)):
        h.update(json.dumps(_file_sig(path)).encode("utf-8"))
    payload = json.dumps(
        {"filters": filters or {}, "selected_match_id": selected_match_id},
        sort_keys=True,
        ensure_ascii=False,
    ).encode("utf-8")
    h.update(payload)
    return h.hexdigest()


def run_ml_analysis(filters: dict | None = None, selected_match_id: str | None = None) -> dict:
    force_recalc = "--force" in sys.argv
    cache_key = _compute_ml_cache_key(filters, selected_match_id)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE_DIR / f"{cache_key}.json"
    if not force_recalc and cache_file.exists():
        try:
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            if isinstance(cached, dict) and cached.get("ok") and cached.get("summary"):
                cached["cached"] = True
                return cached
        except Exception:
            pass

    round_rows, match_rows = export_csvs()
    if not round_rows:
        return {"ok": False, "error": "No rounds found in ranked_only.json."}

    filters = filters or {}
    pl_f = str(filters.get("playlist", "ALL") or "ALL").strip()
    st_f = filters.get("stack", "ALL")
    rl_f = filters.get("role", "ALL")
    mp_f = filters.get("map", "ALL")

    sub = [
        r for r in round_rows
        if (pl_f.upper() == "ALL" or str(r.get("match_type") or "").lower() == pl_f.lower())
        and (st_f == "ALL" or r["stack"] == st_f)
        and (rl_f == "ALL" or r["effective_role"] == rl_f or r["role"] == rl_f)
        and (mp_f == "ALL" or r["map"] == mp_f)
    ]
    if len(sub) < 4:
        sub = round_rows

    n = len(sub)
    base_wr = round(sum(r["won_round"] for r in sub) / n * 100, 1)

    top_feature_clean = ""
    try:
        import pandas as pd
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.inspection import permutation_importance

        df = pd.DataFrame(sub)
        raw_site = df["site"].fillna("").astype(str).str.strip() if "site" in df.columns else pd.Series([""] * len(df))
        known_mask = raw_site.ne("") & raw_site.str.lower().ne("unknown")
        df["has_known_site"] = known_mask.astype(int)
        site_combo = df["map"].astype(str) + " | " + df["effective_role"].astype(str) + " | " + raw_site
        site_combo = site_combo.where(known_mask, "NoSite")
        site_counts = site_combo.value_counts()
        df["site_bucket"] = site_combo.where(site_combo.map(site_counts) >= 5, "Other")

        cat_cols = ["map", "effective_role", "operator", "site_bucket"]
        num_cols = [
            "is_overtime", "stack_size", "got_opening_kill", "early_death_lt45s",
            "revenge_traded_count", "team_has_hard_breach", "team_has_wall_denial",
            "has_known_site", "tracker_out_dmg", "tracker_in_dmg", "tracker_dmg_diff",
        ]
        present_num = [c for c in num_cols if c in df.columns]
        X = pd.get_dummies(df[cat_cols + present_num], columns=cat_cols, drop_first=False)
        y = df["won_round"].astype(int)
        if y.nunique() == 2 and len(df) >= 12:
            clf = RandomForestClassifier(
                n_estimators=120,
                max_depth=4,
                min_samples_leaf=3,
                n_jobs=1,
                random_state=42,
                class_weight="balanced",
            )
            clf.fit(X, y)
            perm = permutation_importance(
                clf,
                X,
                y,
                n_repeats=4,
                n_jobs=1,
                random_state=42,
                scoring="roc_auc",
            )
            best_feat, best_imp = max(zip(X.columns, perm.importances_mean), key=lambda x: x[1])
            if best_imp > 0.002:
                top_feature_clean = clean_feat_label(best_feat)
    except Exception:
        pass

    def _wr(rows: list[dict]) -> float:
        return round(sum(r["won_round"] for r in rows) / len(rows) * 100, 1) if rows else 0.0

    improve_candidates: list[tuple[float, str]] = []
    keep_candidates: list[tuple[float, str]] = []

    early_yes = [r for r in sub if r.get("early_death_lt45s") == 1]
    early_no = [r for r in sub if r.get("early_death_lt45s") == 0]
    if len(early_yes) >= 3 and len(early_no) >= 3:
        wr_ey = _wr(early_yes)
        wr_en = _wr(early_no)
        freq = len(early_yes) / n
        deficit = max(0.0, wr_en - wr_ey)
        if deficit > 0:
            improve_candidates.append((
                freq * deficit,
                f"Improve: Dying within the first 45 seconds drops win rate to {wr_ey}% compared to {wr_en}% otherwise ({len(early_yes)}/{n} rounds). Drone before peeking or anchor longer early on.",
            ))
        gain = max(0.0, wr_en - base_wr)
        if (len(early_no) / n) >= 0.5 and gain >= 0:
            keep_candidates.append((
                (len(early_no) / n) * max(gain, 3.0),
                f"Keep: Surviving past 45 seconds wins {wr_en}% of rounds ({len(early_no)}/{n} rounds). Keep playing into mid-round before taking risky duels.",
            ))

    atk_rounds = [r for r in sub if r.get("effective_role") == "Attack"]
    atk_no_hb = [r for r in atk_rounds if r.get("team_has_hard_breach") == 0]
    atk_with_hb = [r for r in atk_rounds if r.get("team_has_hard_breach") == 1]
    if len(atk_no_hb) >= 3 and len(atk_with_hb) >= 3:
        wr_no_hb = _wr(atk_no_hb)
        wr_hb = _wr(atk_with_hb)
        deficit = max(0.0, wr_hb - wr_no_hb)
        if deficit > 0:
            improve_candidates.append((
                (len(atk_no_hb) / max(len(atk_rounds), 1)) * deficit,
                f"Improve: Attack rounds without hard breach win {wr_no_hb}% versus {wr_hb}% with hard breach. Lock hard breach yourself whenever the lineup lacks it.",
            ))
    if len(atk_with_hb) >= 3:
        wr_hb = _wr(atk_with_hb)
        if wr_hb >= base_wr:
            keep_candidates.append((
                (len(atk_with_hb) / max(len(atk_rounds), 1)) * max(wr_hb - base_wr, 4.0),
                f"Keep: Attack rounds with hard breach convert at {wr_hb}% across {len(atk_with_hb)} rounds. Keep consistent breach support in your attack comps.",
            ))

    def_rounds = [r for r in sub if r.get("effective_role") == "Defense"]
    def_no_wd = [r for r in def_rounds if r.get("team_has_wall_denial") == 0]
    def_with_wd = [r for r in def_rounds if r.get("team_has_wall_denial") == 1]
    if len(def_no_wd) >= 3 and len(def_with_wd) >= 3:
        wr_no_wd = _wr(def_no_wd)
        wr_wd = _wr(def_with_wd)
        deficit = max(0.0, wr_wd - wr_no_wd)
        if deficit > 0:
            improve_candidates.append((
                (len(def_no_wd) / max(len(def_rounds), 1)) * deficit,
                f"Improve: Defense rounds without wall denial win {wr_no_wd}% versus {wr_wd}% with wall denial. Bring wall denial yourself if the site setup misses it.",
            ))
    if len(def_with_wd) >= 3:
        wr_wd = _wr(def_with_wd)
        if wr_wd >= base_wr:
            keep_candidates.append((
                (len(def_with_wd) / max(len(def_rounds), 1)) * max(wr_wd - base_wr, 4.0),
                f"Keep: Defense rounds with wall denial win {wr_wd}% across {len(def_with_wd)} rounds. Keep that wall-denial structure intact.",
            ))

    opk_yes = [r for r in sub if r.get("got_opening_kill") == 1]
    opk_no = [r for r in sub if r.get("got_opening_kill") == 0]
    if len(opk_yes) >= 3:
        wr_opk = _wr(opk_yes)
        if wr_opk >= base_wr:
            keep_candidates.append((
                (len(opk_yes) / n) * max(wr_opk - base_wr, 5.0),
                f"Keep: Getting the opening kill wins {wr_opk}% of rounds ({len(opk_yes)} rounds). Keep winning early duels and convert man advantages calmly.",
            ))
        elif len(opk_no) >= 3:
            wr_nopk = _wr(opk_no)
            improve_candidates.append((
                (len(opk_yes) / n) * max(wr_nopk - wr_opk, 3.0),
                f"Improve: Rounds with an opening kill win {wr_opk}%. Slow down after the first pick and avoid overpeeking man advantages.",
            ))

    rev_yes = [r for r in sub if (r.get("revenge_traded_count") or 0) > 0]
    if len(rev_yes) >= 3:
        wr_rev = _wr(rev_yes)
        if wr_rev >= base_wr:
            keep_candidates.append((
                (len(rev_yes) / n) * max(wr_rev - base_wr, 4.0),
                f"Keep: Trade and refrag presence wins {wr_rev}% of rounds ({len(rev_yes)} rounds). Stay close to teammates so follow-up trades happen fast.",
            ))

    tr_sub = [r for r in sub if r.get("has_tracker_dmg") == 1]
    if len(tr_sub) >= 3:
        tr_pos = [r for r in tr_sub if (r.get("tracker_dmg_diff") or 0) > 0]
        tr_neg = [r for r in tr_sub if (r.get("tracker_dmg_diff") or 0) < 0]
        if len(tr_pos) >= 2 and _wr(tr_pos) >= base_wr:
            keep_candidates.append((
                (len(tr_pos) / n) * max(_wr(tr_pos) - base_wr, 2.5),
                f"Keep: You win {_wr(tr_pos)}% of tracked rounds when your tracker damage differential is positive across {len(tr_pos)} rounds. Keep winning your damage exchanges and trading cleanly.",
            ))
        if len(tr_neg) >= 2 and _wr(tr_neg) < base_wr:
            improve_candidates.append((
                (len(tr_neg) / n) * (base_wr - _wr(tr_neg)),
                f"Improve: Your win rate drops to {_wr(tr_neg)}% in tracked rounds with a negative damage differential across {len(tr_neg)} rounds. Avoid taking unfavored damage trades and disengage when losing an exchange.",
            ))

    by_map = {}
    for r in sub:
        by_map.setdefault(r["map"], []).append(r)
    map_rates = [
        (mp, len(rs), _wr(rs))
        for mp, rs in by_map.items() if len(rs) >= 4
    ]
    map_rates.sort(key=lambda x: x[2])
    if len(map_rates) >= 2:
        w_mp, w_n, w_wr = map_rates[0]
        b_mp, b_n, b_wr = map_rates[-1]
        if w_wr < base_wr:
            improve_candidates.append((
                (w_n / n) * (base_wr - w_wr),
                f"Improve: {w_mp} is at {w_wr}% across {w_n} rounds. Run structured site takes and clear push plans on {w_mp} rather than taking improvised duels.",
            ))
        if b_wr > base_wr:
            keep_candidates.append((
                (b_n / n) * (b_wr - base_wr),
                f"Keep: {b_mp} is strong at {b_wr}% across {b_n} rounds. Stick with the setups that already work on {b_mp}.",
            ))

    by_site = {}
    for r in sub:
        s_name = str(r.get("site") or "").strip()
        if not s_name or s_name.lower() == "unknown":
            continue
        role_name = str(r.get("effective_role") or "")
        if role_name not in ("Attack", "Defense"):
            continue
        by_site.setdefault((r["map"], role_name, s_name), []).append(r)

    site_rates = [
        (mp, rl, sn, len(rs), _wr(rs))
        for (mp, rl, sn), rs in by_site.items() if len(rs) >= 4
    ]
    if site_rates:
        worst_site = min(site_rates, key=lambda x: x[4])
        best_site = max(site_rates, key=lambda x: x[4])
        w_mp, w_rl, w_sn, w_n, w_wr = worst_site
        b_mp, b_rl, b_sn, b_n, b_wr = best_site
        if w_wr < base_wr - 5.0:
            improve_candidates.append((
                (w_n / n) * (base_wr - w_wr),
                f"Improve: On {w_mp} ({w_rl}), {w_sn} sits at {w_wr}% across {w_n} rounds. Review utility timing and entry or hold angles on that site.",
            ))
        if b_wr > base_wr + 5.0:
            keep_candidates.append((
                (b_n / n) * (b_wr - base_wr),
                f"Keep: On {b_mp} ({b_rl}), {b_sn} performs well at {b_wr}% across {b_n} rounds. Keep executing your proven plan on that site.",
            ))

    notes = []
    if improve_candidates:
        improve_candidates.sort(key=lambda x: x[0], reverse=True)
        notes.append(improve_candidates[0][1])
    if keep_candidates:
        keep_candidates.sort(key=lambda x: x[0], reverse=True)
        notes.append(keep_candidates[0][1])

    if not notes and top_feature_clean:
        notes.append(f"Key signal: {top_feature_clean}.")

    summary = f"Assessment ({n} rounds, {base_wr}% win rate): " + (" | ".join(notes) if notes else "Not enough data yet to draw reliable recommendations.")

    if selected_match_id:
        m_sub = [r for r in round_rows if r["match_id"] == selected_match_id]
        if m_sub:
            m_early = sum(r["early_death_lt45s"] for r in m_sub)
            m_untr = sum(r["untraded_deaths"] for r in m_sub)
            early_txt = f"{m_early} early death (<=45s)" if m_early == 1 else f"{m_early} early deaths (<=45s)"
            untr_txt = f"{m_untr} Untraded Death" if m_untr == 1 else f"{m_untr} Untraded Deaths"
            tr_out = sum(r.get("tracker_out_dmg", 0) for r in m_sub if r.get("has_tracker_dmg") == 1)
            tr_in = sum(r.get("tracker_in_dmg", 0) for r in m_sub if r.get("has_tracker_dmg") == 1)
            tr_sent = (
                f" Tracker damage came to {tr_out} outgoing versus {tr_in} incoming."
                if (tr_out > 0 or tr_in > 0)
                else ""
            )
            summary += f" | Selected match: On {normalize_map_name(m_sub[0]['map'])}, you had {early_txt} and {untr_txt}.{tr_sent}"

    result = {
        "ok": True,
        "summary": summary,
        "roundsCsv": str(ROUNDS_CSV),
        "matchesCsv": str(MATCHES_CSV),
        "roundCount": len(round_rows),
        "matchCount": len(match_rows),
        "cached": False,
    }
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        tmp_file = cache_file.with_suffix(".json.tmp")
        tmp_file.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        tmp_file.replace(cache_file)
    except Exception:
        pass
    return result


if __name__ == "__main__":
    res = run_ml_analysis()
    if res.get("ok"):
        print(res["summary"])
    else:
        print(res.get("error"), file=sys.stderr)
        sys.exit(1)
