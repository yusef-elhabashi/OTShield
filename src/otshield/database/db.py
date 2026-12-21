"""SQLite data access layer (CRUD, audit trail, backup/restore, migrations)."""
from __future__ import annotations

import json
import shutil
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from ..models import Asset, Conduit, Policy, Scenario, ServiceDef, Zone
from ..utils.paths import BACKUP_DIR, DEFAULT_DB_PATH
from .schema import MIGRATIONS, RESET_TABLES, SCHEMA_VERSION


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class IntegrityError(Exception):
    """Raised when an operation would break referential integrity."""


class Database:
    def __init__(self, path: Path | str = DEFAULT_DB_PATH):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._local = threading.local()

    # ------------------------------------------------------------------ core
    def _conn(self) -> sqlite3.Connection:
        c = getattr(self._local, "conn", None)
        if c is None:
            c = sqlite3.connect(self.path, timeout=15, check_same_thread=False)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA foreign_keys = ON")
            c.execute("PRAGMA journal_mode = WAL")
            c.execute("PRAGMA busy_timeout = 15000")
            self._local.conn = c
        return c

    @contextmanager
    def tx(self):
        c = self._conn()
        with self._lock:
            try:
                yield c
                c.commit()
            except Exception:
                c.rollback()
                raise

    def query(self, sql: str, params: Iterable = ()) -> List[Dict[str, Any]]:
        return [dict(r) for r in self._conn().execute(sql, tuple(params)).fetchall()]

    def query_one(self, sql: str, params: Iterable = ()) -> Optional[Dict[str, Any]]:
        r = self._conn().execute(sql, tuple(params)).fetchone()
        return dict(r) if r else None

    def close(self):
        c = getattr(self._local, "conn", None)
        if c is not None:
            c.close()
            self._local.conn = None

    # ------------------------------------------------------------ migrations
    def schema_version(self) -> int:
        try:
            r = self.query_one("SELECT MAX(version) AS v FROM schema_version")
            return int(r["v"] or 0) if r else 0
        except sqlite3.OperationalError:
            return 0

    def initialize(self) -> int:
        current = self.schema_version()
        for v in range(current + 1, SCHEMA_VERSION + 1):
            with self.tx() as c:
                c.executescript(MIGRATIONS[v])
                c.execute("INSERT INTO schema_version(version, applied_at) VALUES (?,?)", (v, now_iso()))
        if self.get_setting("default_action") is None:
            self.set_setting("default_action", "DENY", actor="system")
        return self.schema_version()

    def is_seeded(self) -> bool:
        r = self.query_one("SELECT COUNT(*) AS n FROM zones")
        return bool(r and r["n"])

    # ------------------------------------------------------------- audit log
    def audit(self, action: str, entity_type: str = "", entity_id: str = "", details: Any = None,
              actor: str = "user", conn: sqlite3.Connection | None = None):
        d = details if isinstance(details, str) else json.dumps(details, default=str) if details is not None else ""
        sql = "INSERT INTO audit_logs(timestamp, actor, action, entity_type, entity_id, details) VALUES (?,?,?,?,?,?)"
        args = (now_iso(), actor, action, entity_type, entity_id, d)
        if conn is not None:
            conn.execute(sql, args)
        else:
            with self.tx() as c:
                c.execute(sql, args)

    # -------------------------------------------------------------- settings
    def get_setting(self, key: str, default: Any = None) -> Any:
        try:
            r = self.query_one("SELECT value FROM system_settings WHERE key=?", (key,))
        except sqlite3.OperationalError:
            return default
        return r["value"] if r else default

    def set_setting(self, key: str, value: Any, actor: str = "user"):
        with self.tx() as c:
            c.execute("INSERT INTO system_settings(key,value,modified_at) VALUES (?,?,?) "
                      "ON CONFLICT(key) DO UPDATE SET value=excluded.value, modified_at=excluded.modified_at",
                      (key, str(value), now_iso()))
            self.audit("setting.update", "setting", key, {"value": str(value)}, actor=actor, conn=c)

    # ----------------------------------------------------------------- zones
    def list_zones(self) -> List[Dict[str, Any]]:
        return self.query("SELECT * FROM zones ORDER BY zone_id")

    def get_zone(self, zone_id: str) -> Optional[Dict[str, Any]]:
        return self.query_one("SELECT * FROM zones WHERE zone_id=?", (zone_id,))

    def upsert_zone(self, z: Zone, actor: str = "user"):
        ts = now_iso()
        existed = self.get_zone(z.zone_id) is not None
        with self.tx() as c:
            c.execute("""INSERT INTO zones(zone_id,name,zone_type,purdue_level,security_level_target,description,color,
                         created_at,modified_at) VALUES (?,?,?,?,?,?,?,?,?)
                         ON CONFLICT(zone_id) DO UPDATE SET name=excluded.name, zone_type=excluded.zone_type,
                         purdue_level=excluded.purdue_level, security_level_target=excluded.security_level_target,
                         description=excluded.description, color=excluded.color, modified_at=excluded.modified_at""",
                      (z.zone_id, z.name, z.zone_type, z.purdue_level, z.security_level_target, z.description,
                       z.color, ts, ts))
            self.audit("zone.update" if existed else "zone.create", "zone", z.zone_id, z.model_dump(), actor, c)

    def zone_dependencies(self, zone_id: str) -> Dict[str, List[str]]:
        return {
            "assets": [r["asset_id"] for r in self.query("SELECT asset_id FROM assets WHERE zone_id=?", (zone_id,))],
            "conduits": [r["conduit_id"] for r in self.query(
                "SELECT conduit_id FROM conduits WHERE source_zone=? OR dest_zone=?", (zone_id, zone_id))],
            "policies": [r["policy_id"] for r in self.query(
                "SELECT policy_id FROM policies WHERE source_zone=? OR dest_zone=?", (zone_id, zone_id))],
        }

    def delete_zone(self, zone_id: str, actor: str = "user"):
        deps = self.zone_dependencies(zone_id)
        if any(deps.values()):
            raise IntegrityError(f"Zone {zone_id} is still referenced: {deps}")
        with self.tx() as c:
            c.execute("DELETE FROM zones WHERE zone_id=?", (zone_id,))
            self.audit("zone.delete", "zone", zone_id, None, actor, c)

    # ---------------------------------------------------------------- assets
    def list_assets(self) -> List[Dict[str, Any]]:
        rows = self.query("SELECT a.*, z.name AS zone_name FROM assets a JOIN zones z ON z.zone_id=a.zone_id "
                          "ORDER BY a.zone_id, a.asset_id")
        svcs = self.query("SELECT * FROM service_registry ORDER BY logical_port")
        by_asset: Dict[str, list] = {}
        for s in svcs:
            by_asset.setdefault(s["asset_id"], []).append(s)
        for r in rows:
            r["services"] = by_asset.get(r["asset_id"], [])
        return rows

    def get_asset(self, asset_id: str) -> Optional[Dict[str, Any]]:
        r = self.query_one("SELECT * FROM assets WHERE asset_id=?", (asset_id,))
        if r:
            r["services"] = self.query("SELECT * FROM service_registry WHERE asset_id=? ORDER BY logical_port",
                                       (asset_id,))
        return r

    def find_asset_by_alias(self, alias: str) -> Optional[Dict[str, Any]]:
        return self.query_one("SELECT * FROM assets WHERE loopback_alias=? AND loopback_alias!=''", (alias,))

    def upsert_asset(self, a: Asset, actor: str = "user"):
        if not self.get_zone(a.zone_id):
            raise IntegrityError(f"Zone {a.zone_id} does not exist")
        ts = now_iso()
        existed = self.get_asset(a.asset_id) is not None
        with self.tx() as c:
            c.execute("""INSERT INTO assets(asset_id,name,device_type,zone_id,logical_ip,loopback_alias,security_role,
                         trust_classification,description,status,simulated,first_created,last_seen)
                         VALUES (?,?,?,?,?,?,?,?,?,?,?,?,NULL)
                         ON CONFLICT(asset_id) DO UPDATE SET name=excluded.name, device_type=excluded.device_type,
                         zone_id=excluded.zone_id, logical_ip=excluded.logical_ip,
                         loopback_alias=excluded.loopback_alias, security_role=excluded.security_role,
                         trust_classification=excluded.trust_classification, description=excluded.description,
                         status=excluded.status""",
                      (a.asset_id, a.name, a.device_type, a.zone_id, a.logical_ip, a.loopback_alias,
                       a.security_role, a.trust_classification, a.description, a.status, int(a.simulated), ts))
            keep = {s.logical_port for s in a.services}
            for s in a.services:
                c.execute("""INSERT INTO service_registry(asset_id,service_name,protocol,logical_port,description)
                             VALUES (?,?,?,?,?) ON CONFLICT(asset_id,logical_port) DO UPDATE SET
                             service_name=excluded.service_name, protocol=excluded.protocol,
                             description=excluded.description""",
                          (a.asset_id, s.name, s.protocol, s.logical_port, s.description))
            existing = [r[0] for r in c.execute("SELECT logical_port FROM service_registry WHERE asset_id=?",
                                                (a.asset_id,)).fetchall()]
            for lp in existing:
                if lp not in keep:
                    c.execute("DELETE FROM service_registry WHERE asset_id=? AND logical_port=?", (a.asset_id, lp))
            self.audit("asset.update" if existed else "asset.create", "asset", a.asset_id, a.model_dump(), actor, c)

    def asset_dependencies(self, asset_id: str) -> Dict[str, List[str]]:
        return {
            "policies": [r["policy_id"] for r in self.query(
                "SELECT policy_id FROM policies WHERE source_asset=? OR dest_asset=?", (asset_id, asset_id))],
            "scenarios": [r["scenario_id"] for r in self.query(
                "SELECT scenario_id FROM scenario_definitions WHERE source_asset=? OR dest_asset=?",
                (asset_id, asset_id))],
        }

    def delete_asset(self, asset_id: str, actor: str = "user"):
        deps = self.asset_dependencies(asset_id)
        if any(deps.values()):
            raise IntegrityError(f"Asset {asset_id} is still referenced: {deps}")
        with self.tx() as c:
            c.execute("DELETE FROM assets WHERE asset_id=?", (asset_id,))
            self.audit("asset.delete", "asset", asset_id, None, actor, c)

    def touch_asset(self, asset_id: str):
        with self.tx() as c:
            c.execute("UPDATE assets SET last_seen=? WHERE asset_id=?", (now_iso(), asset_id))

    # ------------------------------------------------------ service registry
    def list_services(self) -> List[Dict[str, Any]]:
        return self.query("SELECT * FROM service_registry ORDER BY asset_id, logical_port")

    def get_service(self, asset_id: str, logical_port: int) -> Optional[Dict[str, Any]]:
        return self.query_one("SELECT * FROM service_registry WHERE asset_id=? AND logical_port=?",
                              (asset_id, int(logical_port)))

    def set_service_local_port(self, asset_id: str, logical_port: int, local_port: Optional[int]):
        with self.tx() as c:
            c.execute("UPDATE service_registry SET local_port=?, local_host='127.0.0.1' "
                      "WHERE asset_id=? AND logical_port=?", (local_port, asset_id, int(logical_port)))

    def clear_local_ports(self):
        with self.tx() as c:
            c.execute("UPDATE service_registry SET local_port=NULL")

    # -------------------------------------------------------------- conduits
    def list_conduits(self) -> List[Dict[str, Any]]:
        rows = self.query("SELECT * FROM conduits ORDER BY conduit_id")
        for r in rows:
            r["permitted_services"] = json.loads(r["permitted_services"] or "[]")
        return rows

    def upsert_conduit(self, cd: Conduit, actor: str = "user"):
        for z in (cd.source_zone, cd.dest_zone):
            if not self.get_zone(z):
                raise IntegrityError(f"Zone {z} does not exist")
        ts = now_iso()
        existed = self.query_one("SELECT 1 FROM conduits WHERE conduit_id=?", (cd.conduit_id,)) is not None
        with self.tx() as c:
            c.execute("""INSERT INTO conduits(conduit_id,name,source_zone,dest_zone,direction,permitted_services,
                         description,created_at,modified_at) VALUES (?,?,?,?,?,?,?,?,?)
                         ON CONFLICT(conduit_id) DO UPDATE SET name=excluded.name, source_zone=excluded.source_zone,
                         dest_zone=excluded.dest_zone, direction=excluded.direction,
                         permitted_services=excluded.permitted_services, description=excluded.description,
                         modified_at=excluded.modified_at""",
                      (cd.conduit_id, cd.name, cd.source_zone, cd.dest_zone, cd.direction,
                       json.dumps(cd.permitted_services), cd.description, ts, ts))
            self.audit("conduit.update" if existed else "conduit.create", "conduit", cd.conduit_id,
                       cd.model_dump(), actor, c)

    def delete_conduit(self, conduit_id: str, actor: str = "user"):
        with self.tx() as c:
            c.execute("DELETE FROM conduits WHERE conduit_id=?", (conduit_id,))
            self.audit("conduit.delete", "conduit", conduit_id, None, actor, c)

    def list_relationships(self) -> List[Dict[str, Any]]:
        return self.query("SELECT * FROM topology_relationships ORDER BY id")

    def add_relationship(self, source_asset: str, dest_asset: str, logical_port: int, conduit_id: Optional[str],
                         description: str = "", relationship: str = "expected"):
        with self.tx() as c:
            c.execute("""INSERT OR REPLACE INTO topology_relationships(source_asset,dest_asset,logical_port,
                         relationship,conduit_id,description) VALUES (?,?,?,?,?,?)""",
                      (source_asset, dest_asset, int(logical_port), relationship, conduit_id, description))

    # -------------------------------------------------------------- policies
    @staticmethod
    def _row_to_policy(r: Dict[str, Any]) -> Policy:
        d = dict(r)
        d["enabled"] = bool(d["enabled"])
        return Policy(**d)

    def list_policies(self) -> List[Policy]:
        return [self._row_to_policy(r) for r in self.query("SELECT * FROM policies ORDER BY priority, policy_id")]

    def get_policy(self, policy_id: str) -> Optional[Policy]:
        r = self.query_one("SELECT * FROM policies WHERE policy_id=?", (policy_id,))
        return self._row_to_policy(r) if r else None

    def upsert_policy(self, p: Policy, actor: str = "user"):
        for z in (p.source_zone, p.dest_zone):
            if z not in ("ANY", "UNKNOWN") and not self.get_zone(z):
                raise IntegrityError(f"Zone {z} does not exist")
        for a in (p.source_asset, p.dest_asset):
            if a not in ("ANY", "UNKNOWN") and not self.query_one("SELECT 1 FROM assets WHERE asset_id=?", (a,)):
                raise IntegrityError(f"Asset {a} does not exist")
        ts = now_iso()
        old = self.get_policy(p.policy_id)
        with self.tx() as c:
            c.execute("""INSERT INTO policies(policy_id,name,source_zone,source_asset,dest_zone,dest_asset,protocol,
                         dest_port,action,priority,enabled,justification,owner,created_at,modified_at)
                         VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                         ON CONFLICT(policy_id) DO UPDATE SET name=excluded.name, source_zone=excluded.source_zone,
                         source_asset=excluded.source_asset, dest_zone=excluded.dest_zone,
                         dest_asset=excluded.dest_asset, protocol=excluded.protocol, dest_port=excluded.dest_port,
                         action=excluded.action, priority=excluded.priority, enabled=excluded.enabled,
                         justification=excluded.justification, owner=excluded.owner,
                         modified_at=excluded.modified_at""",
                      (p.policy_id, p.name, p.source_zone, p.source_asset, p.dest_zone, p.dest_asset, p.protocol,
                       p.dest_port, p.action.value, p.priority, int(p.enabled), p.justification, p.owner,
                       p.created_at or ts, ts))
            details = {"after": p.model_dump(mode="json", exclude={"created_at", "modified_at"})}
            if old:
                details["before"] = old.model_dump(mode="json", exclude={"created_at", "modified_at"})
            self.audit("policy.update" if old else "policy.create", "policy", p.policy_id, details, actor, c)

    def set_policy_enabled(self, policy_id: str, enabled: bool, actor: str = "user"):
        p = self.get_policy(policy_id)
        if not p:
            raise IntegrityError(f"Policy {policy_id} not found")
        self.upsert_policy(p.model_copy(update={"enabled": enabled}), actor=actor)

    def delete_policy(self, policy_id: str, actor: str = "user"):
        old = self.get_policy(policy_id)
        if not old:
            return
        with self.tx() as c:
            c.execute("DELETE FROM policies WHERE policy_id=?", (policy_id,))
            self.audit("policy.delete", "policy", policy_id, {"before": old.model_dump(mode="json")}, actor, c)

    # ------------------------------------------------------------- scenarios
    def list_scenarios(self) -> List[Scenario]:
        out = []
        for r in self.query("SELECT * FROM scenario_definitions ORDER BY scenario_id"):
            r["expected_reach"] = bool(r["expected_reach"])
            out.append(Scenario(**r))
        return out

    def get_scenario(self, scenario_id: str) -> Optional[Scenario]:
        r = self.query_one("SELECT * FROM scenario_definitions WHERE scenario_id=?", (scenario_id,))
        if not r:
            return None
        r["expected_reach"] = bool(r["expected_reach"])
        return Scenario(**r)

    def upsert_scenario(self, s: Scenario):
        with self.tx() as c:
            c.execute("""INSERT OR REPLACE INTO scenario_definitions(scenario_id,name,description,source_asset,
                         dest_asset,dest_port,protocol,expected_action,expected_reach,category,explanation)
                         VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                      (s.scenario_id, s.name, s.description, s.source_asset, s.dest_asset, s.dest_port, s.protocol,
                       s.expected_action.value, int(s.expected_reach), s.category, s.explanation))

    def create_run(self, scenario_id: str, batch_id: str = "", triggered_by: str = "user", note: str = "") -> int:
        with self.tx() as c:
            cur = c.execute("INSERT INTO scenario_runs(batch_id,scenario_id,started_at,status,triggered_by,note) "
                            "VALUES (?,?,?,?,?,?)", (batch_id, scenario_id, now_iso(), "RUNNING", triggered_by, note))
            return int(cur.lastrowid)

    def finish_run(self, run_id: int, status: str):
        with self.tx() as c:
            c.execute("UPDATE scenario_runs SET finished_at=?, status=? WHERE run_id=?", (now_iso(), status, run_id))

    # ------------------------------------------------ gateway evidence writes
    def record_attempt(self, rec: Dict[str, Any], decision: Dict[str, Any], policies_snapshot: List[Dict]):
        with self.tx() as c:
            c.execute("""INSERT INTO connection_attempts(request_id,timestamp,claimed_source,peer_address,
                         identity_basis,source_asset,source_zone,dest_asset,dest_zone,protocol,dest_port,service_name,
                         decision,matched_policy,forwarded,result,latency_ms,run_id,scenario_id)
                         VALUES (:request_id,:timestamp,:claimed_source,:peer_address,:identity_basis,:source_asset,
                         :source_zone,:dest_asset,:dest_zone,:protocol,:dest_port,:service_name,:decision,
                         :matched_policy,:forwarded,:result,:latency_ms,:run_id,:scenario_id)""", rec)
            c.execute("""INSERT INTO policy_decisions(request_id,timestamp,decision,matched_policy,is_default,reason,
                         trace_json,policy_snapshot_json) VALUES (?,?,?,?,?,?,?,?)""",
                      (rec["request_id"], rec["timestamp"], decision["action"], decision.get("matched_policy"),
                       int(decision["is_default"]), decision["reason"], json.dumps(decision["trace"]),
                       json.dumps(policies_snapshot)))

    def record_receipt(self, request_id: str, asset_id: str, service_name: str, logical_port: int, local_port: int,
                       payload: Any):
        with self.tx() as c:
            c.execute("""INSERT INTO service_receipts(request_id,asset_id,service_name,logical_port,local_port,
                         received_at,payload_json) VALUES (?,?,?,?,?,?,?)""",
                      (request_id, asset_id, service_name, logical_port, local_port, now_iso(),
                       json.dumps(payload, default=str)))
            c.execute("UPDATE assets SET last_seen=? WHERE asset_id=?", (now_iso(), asset_id))

    def get_attempt(self, request_id: str) -> Optional[Dict[str, Any]]:
        return self.query_one("SELECT * FROM connection_attempts WHERE request_id=?", (request_id,))

    def get_decision(self, request_id: str) -> Optional[Dict[str, Any]]:
        r = self.query_one("SELECT * FROM policy_decisions WHERE request_id=?", (request_id,))
        if r:
            r["trace"] = json.loads(r["trace_json"])
        return r

    def get_receipts(self, request_id: str) -> List[Dict[str, Any]]:
        return self.query("SELECT * FROM service_receipts WHERE request_id=?", (request_id,))

    def list_attempts(self, limit: int = 500) -> List[Dict[str, Any]]:
        return self.query("SELECT * FROM connection_attempts ORDER BY attempt_id DESC LIMIT ?", (limit,))

    def record_validation(self, row: Dict[str, Any]) -> int:
        with self.tx() as c:
            cur = c.execute("""INSERT INTO validation_results(run_id,scenario_id,request_id,timestamp,source_asset,
                         dest_asset,dest_port,service_name,expected_action,actual_action,expected_reach,actual_reach,
                         matched_policy,passed,evidence_json,phase) VALUES (:run_id,:scenario_id,:request_id,
                         :timestamp,:source_asset,:dest_asset,:dest_port,:service_name,:expected_action,
                         :actual_action,:expected_reach,:actual_reach,:matched_policy,:passed,:evidence_json,:phase)""",
                            row)
            return int(cur.lastrowid)

    def list_validation_results(self, limit: int = 1000) -> List[Dict[str, Any]]:
        return self.query("""SELECT v.*, s.name AS scenario_name FROM validation_results v
                             LEFT JOIN scenario_definitions s ON s.scenario_id=v.scenario_id
                             ORDER BY v.id DESC LIMIT ?""", (limit,))

    def latest_validation_per_scenario(self) -> List[Dict[str, Any]]:
        return self.query("""SELECT v.*, s.name AS scenario_name FROM validation_results v
                             JOIN (SELECT scenario_id, MAX(id) AS mid FROM validation_results
                                   WHERE phase IN ('','single','after') GROUP BY scenario_id) m ON m.mid=v.id
                             LEFT JOIN scenario_definitions s ON s.scenario_id=v.scenario_id
                             ORDER BY v.scenario_id""")

    # -------------------------------------------------------------- findings
    def replace_findings(self, analysis_id: str, findings: List[Dict[str, Any]]):
        with self.tx() as c:
            c.execute("DELETE FROM security_findings")
            for f in findings:
                c.execute("""INSERT INTO security_findings(analysis_id,finding_id,check_id,name,category,severity,
                             affected_policies,affected_zones,explanation,impact,remediation,evidence,
                             validation_status,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                          (analysis_id, f["finding_id"], f["check_id"], f["name"], f["category"], f["severity"],
                           ", ".join(f["affected_policies"]), ", ".join(f["affected_zones"]), f["explanation"],
                           f["impact"], f["remediation"], f["evidence"], f["validation_status"], now_iso()))

    def list_findings(self) -> List[Dict[str, Any]]:
        return self.query("SELECT * FROM security_findings ORDER BY id")

    # ---------------------------------------------------------------- audit
    def list_audit(self, limit: int = 300) -> List[Dict[str, Any]]:
        return self.query("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,))

    def add_report(self, report_type: str, path: str, summary: str = ""):
        with self.tx() as c:
            c.execute("INSERT INTO report_metadata(created_at,report_type,path,summary) VALUES (?,?,?,?)",
                      (now_iso(), report_type, path, summary))

    def list_reports(self) -> List[Dict[str, Any]]:
        return self.query("SELECT * FROM report_metadata ORDER BY id DESC")

    # -------------------------------------------------- backup/restore/reset
    def backup(self, dest_dir: Path = BACKUP_DIR, label: str = "backup") -> Path:
        dest_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        dest = dest_dir / f"otshield_{label}_{stamp}.db"
        with self._lock:
            tgt = sqlite3.connect(dest)
            self._conn().backup(tgt)
            tgt.close()
        self.audit("database.backup", "database", str(dest.name), None, actor="system")
        return dest

    def restore(self, src: Path):
        src = Path(src)
        if not src.exists():
            raise FileNotFoundError(src)
        with self._lock:
            s = sqlite3.connect(src)
            s.backup(self._conn())
            s.close()
        self.audit("database.restore", "database", src.name, None, actor="system")

    def clear_runtime_and_config(self):
        with self.tx() as c:
            for t in RESET_TABLES:
                c.execute(f"DELETE FROM {t}")
            self.audit("demo.reset", "database", "", {"cleared": RESET_TABLES}, actor="system", conn=c)

    def counts(self) -> Dict[str, int]:
        out = {}
        for t in ("zones", "assets", "conduits", "policies", "connection_attempts", "validation_results",
                  "security_findings", "service_receipts", "audit_logs", "scenario_definitions"):
            out[t] = self.query_one(f"SELECT COUNT(*) AS n FROM {t}")["n"]
        return out


def services_from_rows(rows: List[Dict[str, Any]]) -> List[ServiceDef]:
    return [ServiceDef(name=r["service_name"], protocol=r["protocol"], logical_port=r["logical_port"],
                       description=r.get("description", "")) for r in rows]
