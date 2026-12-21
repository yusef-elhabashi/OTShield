"""Stand-alone lab process: `python -m otshield.virtual_lab.runner`.

Writes data/lab_state.json (pid, gateway port, admin token) and runs until it
receives an authenticated shutdown message or Ctrl+C.
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import signal
import sys
import time

from ..core.seed import init_database
from ..database import Database, now_iso
from ..utils.paths import DEFAULT_DB_PATH, LAB_STATE_PATH, ensure_dirs, load_lab_config
from .lab import VirtualLab


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="OTShield virtual OT lab (loopback only)")
    ap.add_argument("--db", default=str(DEFAULT_DB_PATH))
    ap.add_argument("--state", default=str(LAB_STATE_PATH))
    ap.add_argument("--nonce", default="")
    ap.add_argument("--gateway-port", type=int, default=None)
    ap.add_argument("--device-port-base", type=int, default=None)
    args = ap.parse_args(argv)

    ensure_dirs()
    cfg = load_lab_config()
    db = Database(args.db)
    init_database(db)
    token = secrets.token_hex(16)
    gw_port = int(cfg["gateway_port"]) if args.gateway_port is None else args.gateway_port
    dev_base = int(cfg["device_port_base"]) if args.device_port_base is None else args.device_port_base
    lab = VirtualLab(db, gateway_port=gw_port, device_port_base=dev_base,
                     connect_timeout=float(cfg["connect_timeout_s"]), admin_token=token)
    try:
        port = lab.start()
    except OSError as e:
        print(f"[lab] failed to start gateway on 127.0.0.1:{cfg['gateway_port']}: {e}", file=sys.stderr)
        return 2
    state = {"pid": os.getpid(), "gateway_host": "127.0.0.1", "gateway_port": port, "token": token,
             "started_at": now_iso(), "db": args.db, "nonce": args.nonce, "services": len(lab.devices)}
    with open(args.state, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
    print(f"[lab] gateway 127.0.0.1:{port} | {len(lab.devices)} simulated services | pid {os.getpid()}", flush=True)

    def _sig(*_):
        lab.stop()

    signal.signal(signal.SIGINT, _sig)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, _sig)
    try:
        while not lab.stopped.is_set():
            time.sleep(0.3)
    except KeyboardInterrupt:
        lab.stop()
    try:
        with open(args.state, encoding="utf-8") as f:
            ours = json.load(f).get("pid") == os.getpid()
        if ours:  # remove only after closing: Windows refuses to delete an open file
            os.remove(args.state)
    except (OSError, ValueError):
        pass
    print("[lab] stopped", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
