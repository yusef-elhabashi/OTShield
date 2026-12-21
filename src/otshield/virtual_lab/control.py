"""Start / stop / query the lab process from the dashboard or scripts."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Optional

from ..utils.paths import DEFAULT_DB_PATH, LAB_STATE_PATH, LOG_DIR, PROJECT_ROOT, SRC_DIR, load_lab_config
from .protocol import recv_msg, send_msg


def read_state(state_path: Path = LAB_STATE_PATH) -> Optional[dict]:
    try:
        return json.loads(Path(state_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def admin(action: str, port: int, token: str = "", timeout: float = 2.0) -> Optional[dict]:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout) as s:
            send_msg(s, {"type": "admin", "action": action, "token": token})
            return recv_msg(s)
    except OSError:
        return None
    except Exception:
        return None


def ping(port: Optional[int] = None) -> Optional[dict]:
    if port is None:
        st = read_state()
        port = st["gateway_port"] if st else load_lab_config()["gateway_port"]
    return admin("ping", int(port))


def is_running(state_path: Path = LAB_STATE_PATH) -> bool:
    """True only if the gateway in our state file answers AND accepts our token.

    A plain ping is not enough: another OTShield copy may be listening on the same port.
    """
    st = read_state(state_path)
    if not st:
        return False
    r = admin("verify", int(st["gateway_port"]), st.get("token", ""))
    return bool(r and r.get("status") == "ok")


def is_dashboard_process(pid: Optional[int]) -> bool:
    """True if pid is this project's Streamlit process (PIDs are recycled, so a stored PID is not proof)."""
    if not pid or os.name != "nt":
        return False
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command",
                              f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}').CommandLine"],
                             capture_output=True, text=True, timeout=30,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return False
    return "streamlit" in out and str(SRC_DIR / "otshield" / "dashboard" / "app.py").lower() in out.lower()


def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", int(port))) == 0


def start_lab(db_path: Path = DEFAULT_DB_PATH, wait_s: float = 20.0, state_path: Path = LAB_STATE_PATH,
              gateway_port: Optional[int] = None, device_port_base: Optional[int] = None) -> dict:
    custom = state_path != LAB_STATE_PATH
    if not custom and is_running():
        return {"started": False, "already_running": True, "state": read_state()}
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(SRC_DIR) + os.pathsep + env.get("PYTHONPATH", "")
    out = open(LOG_DIR / "lab_process.log", "a", encoding="utf-8")
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    if os.name == "nt":
        flags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)
    nonce = uuid.uuid4().hex
    cmd = [sys.executable, "-m", "otshield.virtual_lab.runner", "--db", str(db_path), "--nonce", nonce,
           "--state", str(state_path)]
    if gateway_port is not None:
        cmd += ["--gateway-port", str(gateway_port)]
    if device_port_base is not None:
        cmd += ["--device-port-base", str(device_port_base)]
    proc = subprocess.Popen(cmd,
                            cwd=str(PROJECT_ROOT), env=env, stdout=out, stderr=subprocess.STDOUT,
                            creationflags=flags)
    deadline = time.time() + wait_s
    while time.time() < deadline:
        if proc.poll() is not None:
            return {"started": False, "error": f"lab process exited with code {proc.returncode}; "
                                               f"see logs/lab_process.log"}
        st = read_state(state_path)
        # NB: on Windows the venv python.exe is a launcher, so the child PID differs from proc.pid.
        if st and st.get("nonce") == nonce and ping(st["gateway_port"]):
            return {"started": True, "state": st}
        time.sleep(0.25)
    return {"started": False, "error": "timeout waiting for lab"}


def stop_lab(wait_s: float = 8.0, state_path: Path = LAB_STATE_PATH) -> dict:
    st = read_state(state_path)
    if not st:
        return {"stopped": False, "reason": "no lab state file (not running?)"}
    if not is_running(state_path):
        other = ping(st["gateway_port"])
        Path(state_path).unlink(missing_ok=True)  # stale: our lab is gone
        return {"stopped": False, "reason": "another OTShield instance is using the gateway port; left running"
                if other else "lab was not running (stale state file removed)"}
    r = admin("shutdown", st["gateway_port"], st.get("token", ""))
    deadline = time.time() + wait_s
    while time.time() < deadline:
        if not ping(st["gateway_port"]):
            return {"stopped": True, "graceful": bool(r)}
        time.sleep(0.25)
    return {"stopped": False, "reason": "lab did not stop in time"}


def sync_lab() -> Optional[dict]:
    st = read_state()
    if not st:
        return None
    return admin("sync", st["gateway_port"], st.get("token", ""))
