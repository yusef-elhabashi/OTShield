"""Traffic / connection generator.

Opens a real TCP connection from the simulated source asset's loopback alias
(e.g. 127.30.1.20 for HMI-01) to the gateway and submits one controlled
connection request. Only inventory assets and registered identities can be
used as sources; arbitrary IPs/ports from users are never accepted.
"""
from __future__ import annotations

import socket
import time
import uuid
from typing import Optional

from ..database import Database
from ..virtual_lab.protocol import ProtocolError, recv_msg, send_msg


class TrafficClient:
    def __init__(self, db: Database, gateway_port: int, use_aliases: bool = True, timeout: float = 8.0):
        self.db = db
        self.gateway_port = int(gateway_port)
        self.use_aliases = use_aliases
        self.timeout = timeout

    def _source_alias(self, source: str) -> tuple[str, str]:
        """Returns (claimed identity, loopback alias to bind)."""
        from ..core.baseline import UNKNOWN_IDENTITY
        if source.upper().startswith("UNKNOWN"):
            return UNKNOWN_IDENTITY["identity"], UNKNOWN_IDENTITY["loopback_alias"]
        a = self.db.get_asset(source)
        if not a:
            raise ValueError(f"source asset {source} not in inventory")
        return a["asset_id"], a["loopback_alias"] or "127.0.0.1"

    def send(self, source: str, dest_asset: str, dest_port: int, protocol: str = "TCP", payload: Optional[dict] = None,
             run_id: Optional[int] = None, scenario_id: Optional[str] = None,
             request_id: Optional[str] = None, claimed_override: Optional[str] = None) -> dict:
        claimed, alias = self._source_alias(source)
        if claimed_override:
            claimed = claimed_override
        rid = request_id or f"REQ-{uuid.uuid4().hex[:12].upper()}"
        t0 = time.perf_counter()
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(self.timeout)
        bound = "127.0.0.1"
        try:
            if self.use_aliases and alias != "127.0.0.1":
                try:
                    s.bind((alias, 0))
                    bound = alias
                except OSError:
                    bound = "127.0.0.1"
            s.connect(("127.0.0.1", self.gateway_port))
            send_msg(s, {"type": "connect", "request_id": rid, "claimed_source": claimed, "dest_asset": dest_asset,
                         "protocol": protocol, "dest_port": int(dest_port), "payload": payload or {},
                         "run_id": run_id, "scenario_id": scenario_id})
            resp = recv_msg(s)
        except (OSError, ProtocolError) as e:
            resp = {"status": "error", "request_id": rid, "error": f"{type(e).__name__}: {e}"}
        finally:
            s.close()
        resp.setdefault("request_id", rid)
        resp["client_bound_address"] = bound
        resp["client_elapsed_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        return resp
