"""Virtual OT lab manager: starts device listeners + the gateway (loopback only)."""
from __future__ import annotations

import threading
from typing import Dict, Optional, Tuple

from ..database import Database
from ..gateway import PolicyEnforcementGateway
from ..utils.logging_setup import get_logger
from .devices import DeviceService

log = get_logger("otshield.lab", filename="lab.log")


class VirtualLab:
    def __init__(self, db: Database, gateway_port: int = 0, device_port_base: int = 0, connect_timeout: float = 3.0,
                 admin_token: str = ""):
        self.db = db
        self.gateway_port = gateway_port
        self.device_port_base = device_port_base
        self.connect_timeout = connect_timeout
        self.admin_token = admin_token
        self.devices: Dict[Tuple[str, int], DeviceService] = {}
        self.gateway: Optional[PolicyEnforcementGateway] = None
        self.stopped = threading.Event()
        self._lock = threading.Lock()

    def _preferred_port(self, index: int) -> int:
        return self.device_port_base + index if self.device_port_base else 0

    def sync_services(self) -> dict:
        """Start listeners for registered services that are not running; stop removed ones."""
        with self._lock:
            assets = {a["asset_id"]: a for a in self.db.list_assets()}
            wanted = {}
            for svc in self.db.list_services():
                a = assets.get(svc["asset_id"])
                if a and a.get("status", "active") == "active":
                    wanted[(svc["asset_id"], int(svc["logical_port"]))] = (svc, a)
            started, stopped = [], []
            for key in list(self.devices):
                if key not in wanted:
                    self.devices.pop(key).stop()
                    stopped.append(f"{key[0]}:{key[1]}")
            used = {d.port for d in self.devices.values()}
            idx = 0
            for key in sorted(wanted):
                svc, a = wanted[key]
                if key in self.devices:
                    # re-register the running listener (e.g. after a demo reset rebuilt the registry)
                    if svc.get("local_port") != self.devices[key].port:
                        self.db.set_service_local_port(key[0], key[1], self.devices[key].port)
                    continue
                port = self._preferred_port(idx)
                while port and port in used:
                    idx += 1
                    port = self._preferred_port(idx)
                dev = DeviceService(self.db, a["asset_id"], a["name"], svc["service_name"], key[1], port=port)
                real = dev.start()
                used.add(real)
                self.devices[key] = dev
                self.db.set_service_local_port(key[0], key[1], real)
                started.append(f"{key[0]}:{key[1]}->{real}")
                idx += 1
            return {"started": started, "stopped": stopped, "running": len(self.devices)}

    def start(self) -> int:
        self.db.clear_local_ports()
        info = self.sync_services()
        self.gateway = PolicyEnforcementGateway(self.db, port=self.gateway_port, connect_timeout=self.connect_timeout,
                                                admin_token=self.admin_token, on_sync=self.sync_services,
                                                on_shutdown=self.stop)
        port = self.gateway.start()
        self.db.audit("lab.start", "lab", "", {"gateway_port": port, **info}, actor="system")
        log.info("virtual lab started: gateway %s, %s services", port, len(self.devices))
        return port

    def stop(self):
        if self.stopped.is_set():
            return
        if self.gateway:
            self.gateway.stop()
        for d in self.devices.values():
            d.stop()
        self.devices.clear()
        try:
            self.db.clear_local_ports()
            self.db.audit("lab.stop", "lab", "", None, actor="system")
        except Exception:  # DB may already be closed in tests
            pass
        self.stopped.set()
        log.info("virtual lab stopped")

    def status(self) -> dict:
        return {
            "gateway_port": self.gateway.port if self.gateway else None,
            "services": [{"asset_id": k[0], "logical_port": k[1], "service": d.service_name, "local_port": d.port,
                          "received": d.received} for k, d in sorted(self.devices.items())],
        }
