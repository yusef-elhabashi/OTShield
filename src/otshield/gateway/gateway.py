"""Policy Enforcement Gateway (application-level, loopback-only).

Every validation connection is sent to the gateway. The gateway:
 1. accepts the TCP connection and reads one controlled JSON request;
 2. identifies the SOURCE from the TCP peer address (each simulated asset
    connects from its own 127.x.y.z loopback alias) and cross-checks the
    claimed identity; unregistered addresses resolve to UNKNOWN;
 3. resolves the DESTINATION asset and logical service from the inventory;
 4. loads the current policies from SQLite and evaluates them;
 5. forwards to the destination device listener ONLY when allowed;
 6. records the attempt, decision, matched policy, trace and result.

This is NOT a Windows firewall, VLAN or production perimeter firewall. It is
an application-level enforcement point inside an isolated virtual lab.
"""
from __future__ import annotations

import socket
import threading
import time
from typing import Callable, Optional

from ..database import Database, now_iso
from ..models import UNKNOWN, Action, ConnectionRequest
from ..policies import PolicyEngine
from ..utils.logging_setup import get_logger
from ..virtual_lab.protocol import ProtocolError, recv_msg, send_msg

log = get_logger("otshield.gateway", filename="gateway.log")


class PolicyEnforcementGateway:
    def __init__(self, db: Database, host: str = "127.0.0.1", port: int = 0, connect_timeout: float = 3.0,
                 admin_token: str = "", on_sync: Optional[Callable[[], dict]] = None,
                 on_shutdown: Optional[Callable[[], None]] = None):
        if host not in ("127.0.0.1", "localhost"):
            raise ValueError("The gateway may only bind to loopback (127.0.0.1)")
        self.db = db
        self.host = "127.0.0.1"
        self.requested_port = port
        self.port: Optional[int] = None
        self.connect_timeout = connect_timeout
        self.admin_token = admin_token
        self.on_sync = on_sync
        self.on_shutdown = on_shutdown
        self._sock: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self.stats = {"requests": 0, "allowed": 0, "denied": 0, "started_at": None}

    # ------------------------------------------------------------ lifecycle
    def start(self) -> int:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        s.bind((self.host, self.requested_port))
        s.listen(64)
        s.settimeout(0.5)
        self._sock = s
        self.port = s.getsockname()[1]
        self.stats["started_at"] = now_iso()
        self._thread = threading.Thread(target=self._serve, name="gateway", daemon=True)
        self._thread.start()
        log.info("gateway listening on 127.0.0.1:%s", self.port)
        return self.port

    def stop(self):
        self._stop.set()
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=2)
        log.info("gateway stopped")

    def _serve(self):
        while not self._stop.is_set():
            try:
                conn, addr = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._handle, args=(conn, addr), daemon=True).start()

    # -------------------------------------------------------------- handling
    def _handle(self, conn: socket.socket, addr):
        with conn:
            conn.settimeout(10)
            try:
                msg = recv_msg(conn)
            except (ProtocolError, OSError) as e:
                try:
                    send_msg(conn, {"status": "error", "error": str(e)})
                except OSError:
                    pass
                return
            mtype = msg.get("type")
            try:
                if mtype == "connect":
                    send_msg(conn, self.process_connect(msg, addr[0]))
                elif mtype == "admin":
                    send_msg(conn, self._admin(msg))
                else:
                    send_msg(conn, {"status": "error", "error": "unsupported message type"})
            except Exception as e:  # never crash the listener
                log.exception("gateway error")
                try:
                    send_msg(conn, {"status": "error", "error": f"gateway internal error: {type(e).__name__}"})
                except OSError:
                    pass

    def _admin(self, msg: dict) -> dict:
        action = msg.get("action")
        if action == "ping":
            return {"status": "ok", "gateway": "OTShield PEG", "port": self.port, "stats": self.stats}
        if not self.admin_token or msg.get("token") != self.admin_token:
            return {"status": "error", "error": "admin token required"}
        if action == "verify":
            return {"status": "ok"}
        if action == "sync" and self.on_sync:
            return {"status": "ok", "sync": self.on_sync()}
        if action == "shutdown":
            if self.on_shutdown:
                threading.Thread(target=self.on_shutdown, daemon=True).start()
            return {"status": "ok", "shutdown": True}
        return {"status": "error", "error": "unknown admin action"}

    def _resolve_source(self, peer: str, claimed: str):
        """Returns (asset_row|None, identity_basis, mismatch:bool)."""
        claimed = (claimed or "").strip().upper()
        if peer != "127.0.0.1":
            row = self.db.find_asset_by_alias(peer)
            if row is None:
                return None, "source_address(unregistered)", False
            if claimed and claimed != row["asset_id"] and self.db.get_asset(claimed) is not None:
                return row, "source_address", True
            return row, "source_address", False
        # Source aliases disabled: fall back to the claimed identity (lower assurance, recorded as such).
        row = self.db.get_asset(claimed) if claimed else None
        return row, "claimed_identity", False

    def process_connect(self, msg: dict, peer: str) -> dict:
        t0 = time.perf_counter()
        self.stats["requests"] += 1
        rid = str(msg.get("request_id", ""))[:64] or f"gw-{time.time_ns()}"
        claimed = str(msg.get("claimed_source", ""))[:64]
        protocol = str(msg.get("protocol", "TCP")).upper()[:8]
        try:
            dport = int(msg.get("dest_port"))
            if not 1 <= dport <= 65535:
                raise ValueError
        except (TypeError, ValueError):
            return {"status": "error", "request_id": rid, "error": "invalid dest_port"}

        src_row, basis, mismatch = self._resolve_source(peer, claimed)
        dest_row = None
        if msg.get("dest_asset"):
            dest_row = self.db.get_asset(str(msg["dest_asset"]).upper()[:40])
        elif msg.get("dest_ip"):
            dest_row = self.db.query_one("SELECT * FROM assets WHERE logical_ip=?", (str(msg["dest_ip"])[:15],))

        src_asset = src_row["asset_id"] if src_row else UNKNOWN
        src_zone = src_row["zone_id"] if src_row else UNKNOWN
        dst_asset = dest_row["asset_id"] if dest_row else UNKNOWN
        dst_zone = dest_row["zone_id"] if dest_row else UNKNOWN
        svc = self.db.get_service(dst_asset, dport) if dest_row else None
        svc_name = svc["service_name"] if svc else f"TCP/{dport}"

        policies = self.db.list_policies()
        default = Action(self.db.get_setting("default_action", "DENY"))
        req = ConnectionRequest(request_id=rid, source_asset=src_asset, source_zone=src_zone, dest_asset=dst_asset,
                                dest_zone=dst_zone, protocol=protocol, dest_port=dport)
        if mismatch:
            decision = {"action": "DENY", "matched_policy": None, "is_default": False,
                        "reason": f"identity mismatch: source address {peer} belongs to {src_asset}, "
                                  f"claimed {claimed.upper()} (possible spoofing)", "trace": []}
        else:
            d = PolicyEngine(policies, default).evaluate(req)
            decision = d.model_dump(mode="json")
            decision["action"] = d.action.value

        forwarded = False
        service_response = None
        if decision["action"] == "ALLOW":
            if svc and svc.get("local_port"):
                try:
                    with socket.create_connection(("127.0.0.1", int(svc["local_port"])),
                                                  timeout=self.connect_timeout) as ds:
                        send_msg(ds, {"type": "service_request", "request_id": rid, "source_asset": src_asset,
                                      "payload": msg.get("payload") or {}})
                        service_response = recv_msg(ds)
                        forwarded = True
                    result = "ALLOWED_DELIVERED"
                except (OSError, ProtocolError) as e:
                    result = "ALLOWED_SERVICE_UNREACHABLE"
                    service_response = {"status": "error", "error": str(e)}
            else:
                result = "ALLOWED_NO_SUCH_SERVICE"
            self.stats["allowed"] += 1
        else:
            if mismatch:
                result = "DENIED_IDENTITY_MISMATCH"
            elif decision["is_default"]:
                result = "DENIED_DEFAULT"
            else:
                result = "DENIED_POLICY"
            self.stats["denied"] += 1

        latency = round((time.perf_counter() - t0) * 1000, 2)
        rec = {
            "request_id": rid, "timestamp": now_iso(), "claimed_source": claimed, "peer_address": peer,
            "identity_basis": basis, "source_asset": src_asset, "source_zone": src_zone, "dest_asset": dst_asset,
            "dest_zone": dst_zone, "protocol": protocol, "dest_port": dport, "service_name": svc_name,
            "decision": decision["action"], "matched_policy": decision.get("matched_policy"),
            "forwarded": int(forwarded), "result": result, "latency_ms": latency,
            "run_id": msg.get("run_id"), "scenario_id": msg.get("scenario_id"),
        }
        snapshot = [p.model_dump(mode="json", exclude={"created_at", "modified_at"}) for p in policies]
        self.db.record_attempt(rec, decision, snapshot)
        if src_row:
            self.db.touch_asset(src_asset)
        log.info("%s %s(%s)->%s:%s %s by %s [%s]", rid, src_asset, peer, dst_asset, dport, decision["action"],
                 decision.get("matched_policy") or "DEFAULT", result)
        return {
            "status": "ok", "request_id": rid, "decision": decision["action"],
            "matched_policy": decision.get("matched_policy"), "is_default": decision["is_default"],
            "reason": decision["reason"], "trace": decision["trace"], "forwarded": forwarded, "result": result,
            "source_asset": src_asset, "source_zone": src_zone, "identity_basis": basis, "peer_address": peer,
            "dest_asset": dst_asset, "dest_zone": dst_zone, "service_name": svc_name,
            "service_response": service_response, "latency_ms": latency,
        }
