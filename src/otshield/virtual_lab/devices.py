"""Simulated device services (one loopback TCP listener per asset service).

Each listener records a receipt in the database for every request that
actually arrives. Validation uses these receipts to prove reachability
independently from the gateway's own claim.
"""
from __future__ import annotations

import random
import socket
import threading
from datetime import datetime, timezone
from typing import Callable, Dict, Optional

from ..database import Database
from ..utils.logging_setup import get_logger
from .protocol import ProtocolError, recv_msg, send_msg

log = get_logger("otshield.lab", filename="lab.log")


def _modbus_response(asset_id: str, payload: dict) -> dict:
    # Simulated Modbus "read holding registers" (FC03). Values are synthetic.
    start = int(payload.get("start", 40001)) if isinstance(payload, dict) else 40001
    count = max(1, min(int(payload.get("count", 4)) if isinstance(payload, dict) else 4, 16))
    rnd = random.Random(f"{asset_id}-{start}")
    regs = {str(start + i): rnd.randint(0, 1000) for i in range(count)}
    return {"function": "FC03 read_holding_registers (simulated)", "registers": regs}


RESPONDERS: Dict[str, Callable[[str, dict], dict]] = {
    "Modbus-TCP": _modbus_response,
    "S7-ISO-TSAP": lambda a, p: {"session": "programming session accepted (simulated)", "cpu_state": "RUN"},
    "RDP": lambda a, p: {"session": "RDP session banner (simulated)", "host": a},
    "HTTPS": lambda a, p: {"http_status": 200, "body": f"{a} portal (simulated)"},
    "OPC-UA": lambda a, p: {"endpoint": f"opc.tcp://{a} (simulated)", "nodes": 128},
    "HMI-Web": lambda a, p: {"http_status": 200, "screen": "Overview (simulated)"},
    "SMB": lambda a, p: {"dialect": "SMB 3.1.1 negotiate (simulated)"},
}


class DeviceService:
    """A single simulated service endpoint bound to 127.0.0.1."""

    def __init__(self, db: Database, asset_id: str, asset_name: str, service_name: str, logical_port: int,
                 host: str = "127.0.0.1", port: int = 0):
        if host not in ("127.0.0.1", "localhost"):
            raise ValueError("Device services may only bind to loopback")
        self.db = db
        self.asset_id = asset_id
        self.asset_name = asset_name
        self.service_name = service_name
        self.logical_port = logical_port
        self.host = "127.0.0.1"
        self.requested_port = port
        self.port: Optional[int] = None
        self._sock: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self.received = 0

    def start(self) -> int:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1) if hasattr(socket, "SO_EXCLUSIVEADDRUSE") else None
        try:
            s.bind((self.host, self.requested_port))
        except OSError:
            s.bind((self.host, 0))  # fall back to an ephemeral port
        s.listen(16)
        s.settimeout(0.5)
        self._sock = s
        self.port = s.getsockname()[1]
        self._thread = threading.Thread(target=self._serve, name=f"dev-{self.asset_id}-{self.logical_port}",
                                        daemon=True)
        self._thread.start()
        log.info("device %s %s logical %s listening on 127.0.0.1:%s", self.asset_id, self.service_name,
                 self.logical_port, self.port)
        return self.port

    def _serve(self):
        while not self._stop.is_set():
            try:
                conn, addr = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._handle, args=(conn, addr), daemon=True).start()

    def _handle(self, conn: socket.socket, addr):
        with conn:
            conn.settimeout(5)
            try:
                msg = recv_msg(conn)
                if msg.get("type") != "service_request":
                    send_msg(conn, {"status": "error", "error": "unsupported message type"})
                    return
                rid = str(msg.get("request_id", ""))[:64]
                payload = msg.get("payload") or {}
                self.received += 1
                self.db.record_receipt(rid, self.asset_id, self.service_name, self.logical_port, self.port,
                                       {"via": addr[0], "payload": payload})
                responder = RESPONDERS.get(self.service_name, lambda a, p: {"echo": True})
                send_msg(conn, {
                    "status": "ok",
                    "request_id": rid,
                    "device": self.asset_id,
                    "device_name": self.asset_name,
                    "service": self.service_name,
                    "logical_port": self.logical_port,
                    "received_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                    "response": responder(self.asset_id, payload if isinstance(payload, dict) else {}),
                })
            except (ProtocolError, OSError, ValueError) as e:
                log.warning("device %s handler error: %s", self.asset_id, e)

    def stop(self):
        self._stop.set()
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
        if self._thread:
            self._thread.join(timeout=2)
