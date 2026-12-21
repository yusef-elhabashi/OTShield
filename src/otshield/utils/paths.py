"""Central project paths. Everything stays inside the project root (D:\\OTShield)."""
from __future__ import annotations

import json
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = PROJECT_ROOT / "src"
CONFIG_DIR = PROJECT_ROOT / "config"
DATA_DIR = PROJECT_ROOT / "data"
DB_DIR = DATA_DIR / "database"
BACKUP_DIR = DATA_DIR / "backups"
SYNTHETIC_DIR = DATA_DIR / "synthetic"
LOG_DIR = PROJECT_ROOT / "logs"
REPORTS_DIR = PROJECT_ROOT / "reports"
SCREENSHOTS_DIR = PROJECT_ROOT / "screenshots"
MEDIA_DIR = PROJECT_ROOT / "media"
DOCS_DIR = PROJECT_ROOT / "docs"
FINAL_DIR = PROJECT_ROOT / "final_delivery"

DEFAULT_DB_PATH = DB_DIR / "otshield.db"
LAB_CONFIG_PATH = CONFIG_DIR / "lab_config.json"
LAB_STATE_PATH = DATA_DIR / "lab_state.json"

# Optional per-process overrides, e.g. to run beside another instance that already uses the default ports.
_PORT_ENV = {"gateway_port": "OTSHIELD_GATEWAY_PORT", "device_port_base": "OTSHIELD_DEVICE_PORT_BASE",
             "dashboard_port": "OTSHIELD_DASHBOARD_PORT"}

_DEFAULT_CONFIG = {
    "bind_host": "127.0.0.1",
    "gateway_port": 47100,
    "device_port_base": 47200,
    "connect_timeout_s": 3.0,
    "use_loopback_source_aliases": True,
    "dashboard_port": 8501,
    "log_level": "INFO",
}


def ensure_dirs() -> None:
    for d in (DB_DIR, BACKUP_DIR, SYNTHETIC_DIR, LOG_DIR, REPORTS_DIR, SCREENSHOTS_DIR, MEDIA_DIR):
        d.mkdir(parents=True, exist_ok=True)


def load_lab_config() -> dict:
    cfg = dict(_DEFAULT_CONFIG)
    if LAB_CONFIG_PATH.exists():
        cfg.update(json.loads(LAB_CONFIG_PATH.read_text(encoding="utf-8")))
    for key, var in _PORT_ENV.items():
        val = os.environ.get(var, "")
        if val.isdigit() and 1024 <= int(val) <= 65000:
            cfg[key] = int(val)
    # Safety: the lab is loopback-only regardless of what the file says.
    if cfg.get("bind_host") not in ("127.0.0.1", "localhost"):
        cfg["bind_host"] = "127.0.0.1"
    return cfg
