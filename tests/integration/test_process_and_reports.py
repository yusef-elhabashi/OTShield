"""Lab as a separate OS process, persistence and report generation."""
import time

from otshield.core.seed import init_database
from otshield.database import Database
from otshield.reporting import generate_reports
from otshield.validation import ValidationEngine
from otshield.virtual_lab import control


def test_lab_process_start_validate_stop(tmp_path):
    dbp = tmp_path / "proc.db"
    state = tmp_path / "state.json"
    db = Database(dbp)
    init_database(db)
    r = control.start_lab(db_path=dbp, state_path=state, gateway_port=0, device_port_base=0, wait_s=40)
    assert r.get("started"), r
    st = control.read_state(state)
    try:
        assert control.ping(st["gateway_port"])["status"] == "ok"
        res = ValidationEngine(db, st["gateway_port"]).run_scenario("S01")
        assert res["passed"] and res["actual_action"] == "ALLOW"
    finally:
        stop = control.stop_lab(state_path=state)
    assert stop["stopped"] and stop["graceful"]
    assert control.ping(st["gateway_port"]) is None
    deadline = time.time() + 5
    while state.exists() and time.time() < deadline:
        time.sleep(0.1)
    assert not state.exists()  # a clean shutdown leaves no stale state behind
    assert db.get_attempt(res["request_id"]) is not None  # persisted after process exit
    assert any(a["action"] == "lab.stop" for a in db.list_audit(limit=20))


def test_persistence_across_connections(db, engine):
    res = engine.run_scenario("S03")
    path = db.path
    db.close()
    db2 = Database(path)
    assert db2.get_attempt(res["request_id"])["decision"] == "DENY"
    assert db2.query_one("SELECT COUNT(*) n FROM validation_results")["n"] == 1


def test_report_generation(db, engine, tmp_path):
    engine.run_all()
    out = generate_reports(db, out_dir=tmp_path, include_screenshots=False)
    pdf = (tmp_path / "OTShield_Technical_Report.pdf").read_bytes()
    md = (tmp_path / "OTShield_Technical_Report.md").read_text(encoding="utf-8")
    assert pdf[:4] == b"%PDF" and len(pdf) > 20000
    assert "## 22. Actual Test Results" in md and "| S03 |" in md and "PASS" in md
    assert "Scenario 10" in md and out["summary"].startswith("14/14")
    assert len(db.list_reports()) == 2
