import string
from pathlib import Path
import json
import os

REPO_ROOT = Path(__file__).resolve().parent.parent
APP_DATA_ROOT = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "R6-Local-Coach"
CONFIG_FILE = APP_DATA_ROOT / "config.json"

def load_config() -> dict:
    cfg = {
        "dataDir": str(APP_DATA_ROOT / "data"),
        "replayDir": "",
        "dissectExe": r"C:\Tools\r6-dissect\r6-dissect.exe",
        "gemini_api_key": "",
        "teammates": [],
    }
    if CONFIG_FILE.exists():
        try:
            loaded = json.loads(CONFIG_FILE.read_text(encoding="utf-8-sig"))
            if isinstance(loaded, dict):
                cfg.update({k: v for k, v in loaded.items() if v is not None})
        except Exception:
            pass
    if not cfg.get("gemini_api_key"):
        cfg["gemini_api_key"] = os.environ.get("GEMINI_API_KEY", "").strip()
    return cfg

def get_data_dir() -> Path:
    cfg = load_config()
    raw = str(cfg.get("dataDir") or "").strip()
    p = Path(os.path.expandvars(raw)) if raw else (APP_DATA_ROOT / "data")
    if not p.is_absolute():
        p = (APP_DATA_ROOT / p).resolve()
    p.mkdir(parents=True, exist_ok=True)
    return p

def get_ui_dir() -> Path:
    packaged_ui = REPO_ROOT / "ui"
    if packaged_ui.exists() and (packaged_ui / "dashboard.html").exists():
        return packaged_ui
    return get_data_dir()

def get_scripts_dir() -> Path:
    return Path(__file__).resolve().parent


def discover_replay_dirs():
    candidates = []
    rel_subpaths = [
        Path(r"SteamLibrary\steamapps\common\Tom Clancy's Rainbow Six Siege\MatchReplay"),
        Path(r"Program Files (x86)\Steam\steamapps\common\Tom Clancy's Rainbow Six Siege\MatchReplay"),
        Path(r"Program Files\Steam\steamapps\common\Tom Clancy's Rainbow Six Siege\MatchReplay"),
        Path(r"Program Files (x86)\Ubisoft\Ubisoft Game Launcher\games\Tom Clancy's Rainbow Six Siege\MatchReplay"),
        Path(r"Program Files\Ubisoft\Ubisoft Game Launcher\games\Tom Clancy's Rainbow Six Siege\MatchReplay"),
    ]
    drives = [Path(f"{d}:\\") for d in string.ascii_uppercase if Path(f"{d}:\\").exists()]

    for d in drives:
        for vdf in [
            d / "Program Files (x86)" / "Steam" / "steamapps" / "libraryfolders.vdf",
            d / "Program Files" / "Steam" / "steamapps" / "libraryfolders.vdf",
            d / "SteamLibrary" / "steamapps" / "libraryfolders.vdf",
        ]:
            if vdf.exists():
                try:
                    content = vdf.read_text(encoding="utf-8", errors="ignore")
                    for m in re.findall(r'"path"\s+"([^"]+)"', content):
                        lib = Path(m.replace("\\\\", "\\"))
                        cand = lib / "steamapps" / "common" / "Tom Clancy's Rainbow Six Siege" / "MatchReplay"
                        if cand not in candidates:
                            candidates.append(cand)
                except Exception:
                    pass

    for d in drives:
        for rel in rel_subpaths:
            cand = d / rel
            if cand not in candidates:
                candidates.append(cand)

    return [c for c in candidates if c.exists() and c.is_dir()]


def resolve_replay_dir(cfg=None):
    cfg_val = ""
    if isinstance(cfg, dict):
        cfg_val = str(cfg.get("replayDir") or "").strip()
    if cfg_val:
        p = Path(cfg_val)
        if p.exists() and p.is_dir():
            return p
    found = discover_replay_dirs()
    if found:
        found.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        return found[0]
    return Path(cfg_val) if cfg_val else Path("")
