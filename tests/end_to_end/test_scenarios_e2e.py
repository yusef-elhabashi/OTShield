"""End-to-end: every validation scenario through the real backend (real TCP via the gateway)."""
import json

import pytest

from otshield.analysis import run_analysis
from otshield.core import baseline
from otshield.core.seed import load_misconfig_pack, reset_demo
from otshield.validation import compute_metrics

EXPECTED = {
    "S01": ("ALLOW", True, "P-010"), "S02": ("ALLOW", True, "P-012"), "S03": ("DENY", False, "P-030"),
    "S04": ("DENY", False, "P-031"), "S05": ("DENY", False, "P-032"), "S06": ("ALLOW", True, "P-021"),
    "S07": ("DENY", False, "P-001"), "S08": ("DENY", False, None), "S09": ("DENY", False, None),
    "S11": ("ALLOW", True, "P-022"), "S12": ("ALLOW", True, "P-011"), "S13": ("ALLOW", True, "P-020"),
    "S14": ("ALLOW", True, "P-023"),
}


@pytest.mark.parametrize("sid", sorted(EXPECTED))
def test_scenario(db, engine, sid):
    action, reach, policy = EXPECTED[sid]
    r = engine.run_scenario(sid)
    # gateway decision + matched policy
    assert r["actual_action"] == action and r["matched_policy"] == policy
    # destination service behaviour (device-side receipts)
    receipts = db.get_receipts(r["request_id"])
    assert bool(receipts) is reach and bool(r["actual_reach"]) is reach
    # log record
    a = db.get_attempt(r["request_id"])
    assert a and a["decision"] == action and a["scenario_id"] == sid and a["forwarded"] == int(reach)
    # stored evidence
    stored = db.query_one("SELECT * FROM validation_results WHERE id=?", (r["id"],))
    ev = json.loads(stored["evidence_json"])
    assert all(c["ok"] for c in ev["checks"]) and len(ev["checks"]) == 7
    assert ev["trace"] and db.get_decision(r["request_id"]) is not None
    assert stored["passed"] == 1 and r["passed"]


def test_scenario10_policy_modification_and_restore(db, engine):
    r = engine.run_scenario("S10")
    seq = [(p["phase"], p["actual_action"], p["matched_policy"]) for p in r["phases"]]
    assert seq == [("before", "ALLOW", "P-010"), ("after_change", "DENY", None), ("after", "ALLOW", "P-010")]
    assert r["passed"] and db.get_policy("P-010").enabled
    assert all(db.get_receipts(p["request_id"]) for p in r["phases"] if p["actual_action"] == "ALLOW")
    assert not db.get_receipts(r["phases"][1]["request_id"])


def test_full_workflow_and_metrics(db, engine):
    res = engine.run_all()
    assert len(res) == len(baseline.SCENARIOS) and all(r["passed"] for r in res)
    m = compute_metrics(db)
    assert m["passed_scenarios"] == m["executed_scenarios"] == len(baseline.SCENARIOS)
    assert m["policy_coverage_pct"] == 100.0  # every enabled baseline policy exercised by a scenario
    assert m["allowed_connections"] == db.query_one("SELECT COUNT(*) n FROM service_receipts")["n"]
    findings = run_analysis(db)
    assert "UNVALIDATED" not in {f["check_id"] for f in findings}


def test_misconfiguration_is_caught_by_validation(db, engine):
    load_misconfig_pack(db)
    res = {r["scenario_id"]: r for r in engine.run_all(include_policy_change=False)}
    assert res["S03"]["actual_action"] == "ALLOW" and res["S03"]["matched_policy"] == "P-901" and not res["S03"]["passed"]
    assert res["S02"]["actual_action"] == "DENY" and res["S02"]["matched_policy"] == "P-903" and not res["S02"]["passed"]
    assert res["S09"]["matched_policy"] == "P-900" and not res["S09"]["passed"]
    assert res["S01"]["passed"] and res["S04"]["passed"]
    f = run_analysis(db)
    demonstrated = [x for x in f if x["check_id"] == "IT_TO_PLC" and x["validation_status"].startswith("Demonstrated")]
    assert demonstrated, "IT->PLC finding should reference the validation run that demonstrated it"
    assert any(x["check_id"] == "OBSERVED_UNEXPECTED" for x in f)


def test_demo_reset_restores_baseline(db, lab, engine):
    load_misconfig_pack(db)
    engine.run_all(include_policy_change=False)
    reset_demo(db, backup_first=False)
    lab.sync_services()  # what the dashboard / CLI do after a reset
    assert {p.policy_id for p in db.list_policies()} == {p.policy_id for p in baseline.POLICIES}
    assert compute_metrics(db)["executed_scenarios"] == 0
    assert all(engine.run_scenario(s)["passed"] for s in ("S01", "S03"))
