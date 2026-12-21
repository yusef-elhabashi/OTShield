"""Security Validation Engine.

A scenario PASSES only if ALL of the following hold:
  1. the gateway returned a well-formed response;
  2. a connection_attempts row exists for the request_id (logged);
  3. a policy_decisions row with the evaluation trace exists (evidence);
  4. the logged gateway decision equals the expected action;
  5. destination reachability, proven by the destination device's own
     service_receipts (written by the device, not the gateway), equals the
     expected reachability;
  6. no denied request produced a receipt (no leak).
"""
from __future__ import annotations

import json
import uuid
from typing import Dict, List, Optional

from ..database import Database, now_iso
from ..models import Action, Scenario
from ..traffic import TrafficClient

MODBUS_READ = {"function": "read_holding_registers", "start": 40001, "count": 4}


class ValidationEngine:
    def __init__(self, db: Database, gateway_port: int, use_aliases: bool = True):
        self.db = db
        self.client = TrafficClient(db, gateway_port, use_aliases=use_aliases)

    # ------------------------------------------------------------ primitive
    def _execute(self, sc: Scenario, run_id: int, phase: str = "single") -> Dict:
        payload = MODBUS_READ if sc.dest_port == 502 else {"probe": "validation"}
        rid = f"{sc.scenario_id}-{uuid.uuid4().hex[:10].upper()}"
        resp = self.client.send(sc.source_asset, sc.dest_asset, sc.dest_port, sc.protocol, payload,
                                run_id=run_id, scenario_id=sc.scenario_id, request_id=rid)
        attempt = self.db.get_attempt(rid)
        decision = self.db.get_decision(rid)
        receipts = self.db.get_receipts(rid)

        actual_action = attempt["decision"] if attempt else None
        actual_reach = len(receipts) > 0
        checks = [
            {"check": "gateway_response_ok", "ok": resp.get("status") == "ok", "detail": resp.get("error", "")},
            {"check": "attempt_logged", "ok": attempt is not None, "detail": rid},
            {"check": "decision_evidence_stored", "ok": decision is not None and isinstance(decision.get("trace"), list),
             "detail": (decision or {}).get("reason", "")},
            {"check": "decision_matches_expected", "ok": actual_action == sc.expected_action.value,
             "detail": f"expected {sc.expected_action.value}, actual {actual_action}"},
            {"check": "reachability_matches_expected", "ok": actual_reach == sc.expected_reach,
             "detail": f"expected reach={sc.expected_reach}, device receipts={len(receipts)}"},
            {"check": "no_leak_on_deny", "ok": not (actual_action == "DENY" and actual_reach),
             "detail": "denied request must not reach the destination"},
            {"check": "response_consistent_with_log", "ok": (attempt is None) or resp.get("decision") == actual_action,
             "detail": f"response={resp.get('decision')} log={actual_action}"},
        ]
        passed = all(c["ok"] for c in checks)
        evidence = {
            "request_id": rid,
            "client_bound_address": resp.get("client_bound_address"),
            "gateway_result": resp.get("result"),
            "gateway_reason": resp.get("reason"),
            "identity_basis": resp.get("identity_basis"),
            "peer_address": resp.get("peer_address"),
            "service_response": resp.get("service_response"),
            "latency_ms": resp.get("latency_ms"),
            "attempt_id": attempt["attempt_id"] if attempt else None,
            "receipts": [{"asset_id": r["asset_id"], "service": r["service_name"], "local_port": r["local_port"],
                          "received_at": r["received_at"]} for r in receipts],
            "trace": (decision or {}).get("trace", []),
            "checks": checks,
        }
        row = {
            "run_id": run_id, "scenario_id": sc.scenario_id, "request_id": rid, "timestamp": now_iso(),
            "source_asset": attempt["source_asset"] if attempt else sc.source_asset,
            "dest_asset": sc.dest_asset, "dest_port": sc.dest_port,
            "service_name": attempt["service_name"] if attempt else f"TCP/{sc.dest_port}",
            "expected_action": sc.expected_action.value, "actual_action": actual_action,
            "expected_reach": int(sc.expected_reach), "actual_reach": int(actual_reach),
            "matched_policy": attempt["matched_policy"] if attempt else None, "passed": int(passed),
            "evidence_json": json.dumps(evidence, default=str), "phase": phase,
        }
        row["id"] = self.db.record_validation(row)
        row["evidence"] = evidence
        row["scenario_name"] = sc.name
        return row

    # ------------------------------------------------------------ scenarios
    def run_scenario(self, scenario_id: str, batch_id: str = "", triggered_by: str = "user") -> Dict:
        sc = self.db.get_scenario(scenario_id)
        if sc is None:
            raise KeyError(f"unknown scenario {scenario_id}")
        if sc.category == "policy-change":
            return self.run_policy_change(sc, batch_id=batch_id, triggered_by=triggered_by)
        run_id = self.db.create_run(sc.scenario_id, batch_id, triggered_by)
        row = self._execute(sc, run_id)
        self.db.finish_run(run_id, "PASS" if row["passed"] else "FAIL")
        self.db.audit("validation.run", "scenario", sc.scenario_id,
                      {"run_id": run_id, "passed": bool(row["passed"]), "actual": row["actual_action"]},
                      actor=triggered_by)
        return row

    def run_all(self, triggered_by: str = "user", include_policy_change: bool = True) -> List[Dict]:
        batch = f"BATCH-{uuid.uuid4().hex[:8].upper()}"
        out = []
        for sc in self.db.list_scenarios():
            if sc.category == "policy-change" and not include_policy_change:
                continue
            out.append(self.run_scenario(sc.scenario_id, batch_id=batch, triggered_by=triggered_by))
        return out

    def run_adhoc(self, source_asset: str, dest_asset: str, dest_port: int, expected_action: Action,
                  triggered_by: str = "user") -> Dict:
        """Ad-hoc test between INVENTORY assets/registered services only (no free-form targets)."""
        if not source_asset.upper().startswith("UNKNOWN") and not self.db.get_asset(source_asset):
            raise ValueError("source must be an inventory asset")
        if not self.db.get_asset(dest_asset):
            raise ValueError("destination must be an inventory asset")
        if not self.db.get_service(dest_asset, int(dest_port)):
            raise ValueError("destination port must be a registered service of the destination asset")
        exp = Action(expected_action)
        sc = Scenario(scenario_id="ADHOC", name=f"Ad-hoc {source_asset} -> {dest_asset}:{dest_port}",
                      description="Ad-hoc validation from the Validation Lab", source_asset=source_asset,
                      dest_asset=dest_asset, dest_port=int(dest_port), expected_action=exp,
                      expected_reach=exp == Action.ALLOW, category="adhoc")
        run_id = self.db.create_run("ADHOC", "", triggered_by, note=sc.name)
        row = self._execute(sc, run_id, phase="adhoc")
        self.db.finish_run(run_id, "PASS" if row["passed"] else "FAIL")
        return row

    def run_policy_change(self, sc: Scenario, policy_id: str = "P-010", batch_id: str = "",
                          triggered_by: str = "user") -> Dict:
        """Scenario 10: before -> disable policy -> after -> restore -> restored."""
        run_id = self.db.create_run(sc.scenario_id, batch_id, triggered_by, note=f"modify {policy_id}")
        original = self.db.get_policy(policy_id)
        if original is None:
            raise KeyError(f"policy {policy_id} not found")
        phases = []
        try:
            phases.append(self._execute(sc, run_id, phase="before"))
            self.db.set_policy_enabled(policy_id, False, actor=f"{triggered_by}:scenario-S10")
            changed = sc.model_copy(update={"expected_action": Action.DENY, "expected_reach": False})
            phases.append(self._execute(changed, run_id, phase="after_change"))
        finally:
            self.db.upsert_policy(original, actor=f"{triggered_by}:scenario-S10-restore")
        phases.append(self._execute(sc, run_id, phase="after"))
        passed = all(p["passed"] for p in phases)
        self.db.finish_run(run_id, "PASS" if passed else "FAIL")
        self.db.audit("validation.policy_change", "scenario", sc.scenario_id,
                      {"run_id": run_id, "policy": policy_id,
                       "sequence": [p["actual_action"] for p in phases], "passed": passed}, actor=triggered_by)
        summary = dict(phases[-1])
        summary["phases"] = phases
        summary["passed"] = int(passed)
        summary["policy_modified"] = policy_id
        return summary


def latest_run_summary(db: Database) -> Optional[Dict]:
    rows = db.latest_validation_per_scenario()
    if not rows:
        return None
    return {"total": len(rows), "passed": sum(r["passed"] for r in rows),
            "failed": sum(1 for r in rows if not r["passed"])}
