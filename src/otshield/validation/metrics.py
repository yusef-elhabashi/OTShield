"""Metrics computed only from recorded executions (no seeded/fake history)."""
from __future__ import annotations

from typing import Dict

from ..database import Database

METRIC_DEFINITIONS = {
    "total_scenarios": "Number of defined validation scenarios (scenario_definitions).",
    "executed_scenarios": "Scenarios with at least one recorded validation result.",
    "passed_scenarios": "Scenarios whose MOST RECENT result passed all evidence checks.",
    "failed_scenarios": "Scenarios whose MOST RECENT result failed at least one evidence check.",
    "allowed_connections": "Gateway decisions = ALLOW recorded in connection_attempts.",
    "blocked_connections": "Gateway decisions = DENY recorded in connection_attempts.",
    "delivered_connections": "Allowed attempts that the gateway actually forwarded to the destination listener.",
    "device_receipts": "Requests recorded by destination device listeners themselves (service_receipts).",
    "enabled_policies": "Policies with enabled = 1.",
    "validated_policies": "Enabled policies that were the matched policy of >= 1 recorded validation result.",
    "policy_coverage_pct": "validated_policies / enabled_policies x 100 (0 when no enabled policy).",
    "default_deny_validations": "Validation results decided by the default action (no policy matched).",
    "findings_total": "Findings produced by the most recent policy analysis run.",
    "policy_conflicts": "Findings of check CONFLICT in the most recent analysis.",
}


def compute_metrics(db: Database) -> Dict:
    m: Dict = {}
    m["total_scenarios"] = db.query_one("SELECT COUNT(*) n FROM scenario_definitions")["n"]
    latest = db.latest_validation_per_scenario()
    m["executed_scenarios"] = len(latest)
    m["passed_scenarios"] = sum(1 for r in latest if r["passed"])
    m["failed_scenarios"] = sum(1 for r in latest if not r["passed"])
    m["allowed_connections"] = db.query_one("SELECT COUNT(*) n FROM connection_attempts WHERE decision='ALLOW'")["n"]
    m["blocked_connections"] = db.query_one("SELECT COUNT(*) n FROM connection_attempts WHERE decision='DENY'")["n"]
    m["delivered_connections"] = db.query_one("SELECT COUNT(*) n FROM connection_attempts WHERE forwarded=1")["n"]
    m["device_receipts"] = db.query_one("SELECT COUNT(*) n FROM service_receipts")["n"]
    enabled = [p.policy_id for p in db.list_policies() if p.enabled]
    m["enabled_policies"] = len(enabled)
    matched = {r["matched_policy"] for r in db.query(
        "SELECT DISTINCT matched_policy FROM validation_results WHERE matched_policy IS NOT NULL")}
    validated = sorted(set(enabled) & matched)
    m["validated_policies"] = len(validated)
    m["validated_policy_ids"] = validated
    m["unvalidated_policy_ids"] = sorted(set(enabled) - matched)
    m["policy_coverage_pct"] = round(100.0 * len(validated) / len(enabled), 1) if enabled else 0.0
    m["default_deny_validations"] = db.query_one(
        "SELECT COUNT(*) n FROM validation_results WHERE matched_policy IS NULL AND actual_action='DENY'")["n"]
    m["findings_total"] = db.query_one("SELECT COUNT(*) n FROM security_findings")["n"]
    m["policy_conflicts"] = db.query_one("SELECT COUNT(*) n FROM security_findings WHERE check_id='CONFLICT'")["n"]
    m["validation_results_total"] = db.query_one("SELECT COUNT(*) n FROM validation_results")["n"]
    return m
