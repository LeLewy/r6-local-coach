import sys as _sys
from pathlib import Path as _Path
if str(_Path(__file__).resolve().parent) not in _sys.path:
    _sys.path.insert(0, str(_Path(__file__).resolve().parent))
from r6_paths import get_data_dir, get_ui_dir, get_scripts_dir, load_config, CONFIG_FILE
import json
import os
import socket
import subprocess
import threading
import time
import argparse
import sys
import time
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

UI_DIR = get_data_dir()
SERVE_DIR = get_ui_dir()
SCRIPTS_DIR = get_scripts_dir()
RANKED_FILE = UI_DIR / "ranked_only.json"
SYNC_SCRIPT = SCRIPTS_DIR / "r6_sync.ps1"
EXPORT_SCRIPT = SCRIPTS_DIR / "r6_export_ranked.py"
LOCAL_COACH_SCRIPT = SCRIPTS_DIR / "r6_local_coach.py"
COACH_CONFIG_FILE = CONFIG_FILE
TASK_NAME = "R6ReplaySyncWatcher"
HOST = "127.0.0.1"
LAST_HEARTBEAT = time.monotonic()
HAS_SEEN_CLIENT = False
BYE_REQUESTED_AT = 0.0
HB_LOCK = threading.Lock()
PORT = 8765

DEFAULT_CONFIG = {
    "gemini_api_key": "",
    "model": "gemini-3.8-flash",
    "player_name": "Player",
    "teammates": ["SquadMate.EU", "SquadMate.EU"],
}

def _no_window_flags() -> int:
    return 0x08000000 if os.name == "nt" else 0

def _pythonw_exe() -> str:
    exe = sys.executable or "python"
    if os.name == "nt" and exe.lower().endswith("python.exe"):
        pyw = Path(exe).with_name("pythonw.exe")
        if pyw.exists():
            return str(pyw)
    return exe


def run_ps(command: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-Command", command],
        capture_output=True,
        text=True,
        creationflags=_no_window_flags(),
    )

def load_coach_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    if COACH_CONFIG_FILE.exists():
        try:
            loaded = json.loads(COACH_CONFIG_FILE.read_text(encoding="utf-8-sig"))
            if isinstance(loaded, dict):
                cfg.update(loaded)
        except Exception:
            pass
    if not cfg.get("gemini_api_key"):
        cfg["gemini_api_key"] = os.environ.get("GEMINI_API_KEY", "").strip()
    if not isinstance(cfg.get("teammates"), list):
        cfg["teammates"] = list(DEFAULT_CONFIG["teammates"])
    return cfg

def save_coach_config(cfg: dict) -> None:
    clean = {
        "gemini_api_key": str(cfg.get("gemini_api_key", "")).strip(),
        "model": str(cfg.get("model", "gemini-3.8-flash")).strip() or "gemini-3.8-flash",
        "player_name": str(cfg.get("player_name", "Player")).strip() or "Player",
        "teammates": [str(t).strip() for t in (cfg.get("teammates") or []) if str(t).strip()],
    }
    COACH_CONFIG_FILE.write_text(json.dumps(clean, indent=2, ensure_ascii=False), encoding="utf-8")

def mask_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 10:
        return "*" * len(key)
    return f"{key[:6]}...{key[-4:]}"

def run_local_coach_module(filters: dict, selected_match_id: str | None) -> dict:
    import importlib.util
    spec = importlib.util.spec_from_file_location("r6_local_coach", str(LOCAL_COACH_SCRIPT))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.run_ml_analysis(filters=filters, selected_match_id=selected_match_id)

def get_watcher_status() -> dict:
    ps_cmd = (
        f"$t = Get-ScheduledTask -TaskName '{TASK_NAME}' -ErrorAction SilentlyContinue; "
        "$procs = Get-CimInstance Win32_Process -Filter \"Name = 'powershell.exe'\" -ErrorAction SilentlyContinue | "
        "Where-Object { $_.CommandLine -like '*r6_watcher.ps1*' }; "
        "[pscustomobject]@{"
        "  exists = ($null -ne $t); "
        "  state = if ($t) { [string]$t.State } else { 'Missing' }; "
        "  enabled = if ($t) { [bool]($t.State -ne 'Disabled') } else { $false }; "
        "  running = (@($procs).Count -gt 0)"
        "} | ConvertTo-Json -Compress"
    )
    res = run_ps(ps_cmd)
    if res.returncode == 0 and res.stdout.strip():
        try:
            return json.loads(res.stdout.strip())
        except Exception:
            pass
    return {"exists": False, "state": "Unknown", "enabled": False, "running": False}

def set_watcher_enabled(enable: bool) -> dict:
    if enable:
        ps_cmd = (
            f"Enable-ScheduledTask -TaskName '{TASK_NAME}' -ErrorAction Stop | Out-Null; "
            f"Start-ScheduledTask -TaskName '{TASK_NAME}' -ErrorAction Stop"
        )
    else:
        ps_cmd = (
            f"Disable-ScheduledTask -TaskName '{TASK_NAME}' -ErrorAction SilentlyContinue | Out-Null; "
            "Get-CimInstance Win32_Process -Filter \"Name = 'powershell.exe'\" -ErrorAction SilentlyContinue | "
            "Where-Object { $_.CommandLine -like '*r6_watcher.ps1*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
        )
    res = run_ps(ps_cmd)
    status = get_watcher_status()
    status["ok"] = (res.returncode == 0)
    status["stderr"] = res.stderr.strip()
    return status

class CoachingHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(SERVE_DIR), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _send_json(self, code: int, obj: dict) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/ranked":
            if not RANKED_FILE.exists():
                self._send_json(404, {"error": "ranked_only.json nicht gefunden"})
                return
            data = RANKED_FILE.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if parsed.path == "/api/watcher":
            self._send_json(200, get_watcher_status())
            return

        if parsed.path == "/api/settings":
            cfg = load_coach_config()
            key = cfg.get("gemini_api_key", "")
            self._send_json(200, {
                "hasKey": bool(key),
                "maskedKey": mask_key(key),
                "model": cfg.get("model", "gemini-3.8-flash"),
                "playerName": cfg.get("player_name", "Player"),
                "teammates": cfg.get("teammates", []),
            })
            return

        if parsed.path == "/api/map-assets":
            try:
                maps_dir = UI_DIR / "assets" / "maps"
                ext_map = {}
                if maps_dir.exists():
                    for f in maps_dir.iterdir():
                        if f.is_file() and f.suffix.lower() in {".jpg", ".jpeg", ".png", ".svg", ".webp"}:
                            ext_map[f.stem.lower()] = f.suffix.lower().lstrip(".")
                self._send_json(200, {"ok": True, "maps": ext_map})
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})
            return

        if parsed.path.startswith("/assets/"):
            rel_part = unquote(parsed.path[len("/assets/"):]).lstrip("/")
            assets_root = (UI_DIR / "assets").resolve()
            target = (assets_root / rel_part).resolve()
            if not str(target).startswith(str(assets_root) + "\\") and target != assets_root:
                self._send_json(403, {"error": "Ungueltiger Asset-Pfad"})
                return
            if not target.exists() or not target.is_file():
                self._send_json(404, {"error": "Asset nicht gefunden"})
                return
            ctype = self.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if parsed.path in ("/", ""):
            self.path = "/dashboard.html"
        return super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0") or "0")
        body_raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"

        if parsed.path == "/api/open-folder":
            try:
                subprocess.Popen(["explorer.exe", str(UI_DIR)], creationflags=subprocess.CREATE_NO_WINDOW)
                self._send_json(200, {"ok": True})
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})
            return

        if parsed.path == "/api/local-coach":
            try:
                req = json.loads(body_raw)
            except Exception:
                req = {}
            try:
                res = run_local_coach_module(
                    filters=req.get("filters") if isinstance(req.get("filters"), dict) else {},
                    selected_match_id=req.get("selectedMatchId"),
                )
                self._send_json(200 if res.get("ok") else 400, res)
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})
            return

        if parsed.path == "/api/settings":
            try:
                req = json.loads(body_raw)
            except Exception:
                req = {}
            cfg = load_coach_config()
            old_mates = list(cfg.get("teammates", []))

            if "newApiKey" in req and str(req["newApiKey"]).strip():
                cfg["gemini_api_key"] = str(req["newApiKey"]).strip()
            if req.get("clearApiKey"):
                cfg["gemini_api_key"] = ""
            if "model" in req and str(req["model"]).strip():
                cfg["model"] = str(req["model"]).strip()
            if "playerName" in req and str(req["playerName"]).strip():
                cfg["player_name"] = str(req["playerName"]).strip()
            if "teammates" in req and isinstance(req["teammates"], list):
                seen = set()
                cleaned = []
                for t in req["teammates"]:
                    name = str(t).strip()
                    if name and name.lower() not in seen:
                        seen.add(name.lower())
                        cleaned.append(name)
                cfg["teammates"] = cleaned

            save_coach_config(cfg)

            reexported = False
            if cfg["teammates"] != old_mates and EXPORT_SCRIPT.exists():
                proc = subprocess.run([_pythonw_exe(), str(EXPORT_SCRIPT)], capture_output=True, text=True, creationflags=_no_window_flags())
                reexported = (proc.returncode == 0)

            key = cfg.get("gemini_api_key", "")
            self._send_json(200, {
                "ok": True,
                "hasKey": bool(key),
                "maskedKey": mask_key(key),
                "model": cfg["model"],
                "playerName": cfg["player_name"],
                "teammates": cfg["teammates"],
                "reexported": reexported,
            })
            return

        if parsed.path == "/api/heartbeat":
            global LAST_HEARTBEAT, HAS_SEEN_CLIENT, BYE_REQUESTED_AT
            with HB_LOCK:
                LAST_HEARTBEAT = time.monotonic()
                HAS_SEEN_CLIENT = True
                BYE_REQUESTED_AT = 0.0
            self._send_json(200, {"ok": True})
            return

        if parsed.path == "/api/bye":
            with HB_LOCK:
                BYE_REQUESTED_AT = time.monotonic()
            self._send_json(200, {"ok": True})
            return

        if parsed.path == "/api/sync":
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", str(SYNC_SCRIPT)],
                capture_output=True,
                text=True,
        creationflags=_no_window_flags(),
    )
            self._send_json(
                200 if proc.returncode == 0 else 500,
                {
                    "ok": proc.returncode == 0,
                    "returncode": proc.returncode,
                    "stdout": proc.stdout,
                    "stderr": proc.stderr,
                },
            )
            return

        if parsed.path == "/api/watcher":
            try:
                req = json.loads(body_raw)
            except Exception:
                req = {}
            enable = bool(req.get("enabled", False))
            status = set_watcher_enabled(enable)
            self._send_json(200 if status.get("ok") else 500, status)
            return

        self._send_json(404, {"ok": False, "error": f"Unbekannter Pfad: {parsed.path}"})

    def log_message(self, format, *args):
        pass

def main() -> None:
    parser = argparse.ArgumentParser(description="Siege Coach UI Server")
    parser.add_argument("--port", type=int, default=8765, help="Listen port")
    parser.add_argument("--no-autoshutdown", action="store_true", help="Disable auto-shutdown on browser close")
    args = parser.parse_args()
    listen_port = args.port

    UI_DIR.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer((HOST, listen_port), CoachingHandler)

    if not args.no_autoshutdown:
        def _watchdog() -> None:
            start_ts = time.monotonic()
            while True:
                time.sleep(1.5)
                now = time.monotonic()
                with HB_LOCK:
                    seen = HAS_SEEN_CLIENT
                    idle = now - LAST_HEARTBEAT
                    bye_age = (now - BYE_REQUESTED_AT) if BYE_REQUESTED_AT > 0 else -1.0
                if not seen and (now - start_ts) > 30.0:
                    server.shutdown()
                    return
                if seen and (idle > 10.0 or (bye_age >= 3.5 and idle >= 3.5)):
                    server.shutdown()
                    return
        threading.Thread(target=_watchdog, daemon=True).start()

    print(f"Siege Coach UI laeuft unter http://{HOST}:{listen_port}/dashboard.html")
    print("Beenden mit Strg+C.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__ == "__main__":
    main()

