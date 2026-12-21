import sqlite3

import pytest

from otshield.core import baseline
from otshield.core.seed import reset_demo, restore_baseline_policies
from otshield.database import IntegrityError
from otshield.models import Asset, Conduit, Policy, ServiceDef, Zone
from otshield.validation import compute_metrics


def test_schema_and_seed(db):
    assert db.schema_version() == 1
    c = db.counts()
    assert c["zones"] == 5 and c["assets"] == 9 and c["policies"] == len(baseline.POLICIES)
    assert c["conduits"] == 5 and c["scenario_definitions"] == len(baseline.SCENARIOS)
    assert db.get_setting("default_action") == "DENY"
    assert db.query_one("PRAGMA foreign_keys")["foreign_keys"] == 1


def test_initialize_idempotent(db):
    assert db.initialize() == 1
    assert db.counts()["zones"] == 5


def test_zone_crud_and_dependency_validation(db):
    db.upsert_zone(Zone(zone_id="Z6-LAB", name="Lab", zone_type="other"))
    assert db.get_zone("Z6-LAB")["name"] == "Lab"
    db.upsert_zone(Zone(zone_id="Z6-LAB", name="Lab renamed", zone_type="other"))
    assert db.get_zone("Z6-LAB")["name"] == "Lab renamed"
    db.delete_zone("Z6-LAB")
    assert db.get_zone("Z6-LAB") is None
    with pytest.raises(IntegrityError):
        db.delete_zone("Z4-CTRL")


def test_asset_crud_services_and_dependencies(db):
    a = Asset(asset_id="PLC-03", name="PLC 03", device_type="PLC", zone_id="Z4-CTRL", logical_ip="10.40.1.13",
              loopback_alias="127.40.1.13", services=[ServiceDef(name="Modbus-TCP", logical_port=502),
                                                      ServiceDef(name="Web", logical_port=80)])
    db.upsert_asset(a)
    assert {s["logical_port"] for s in db.get_asset("PLC-03")["services"]} == {502, 80}
    db.upsert_asset(a.model_copy(update={"services": [ServiceDef(name="Modbus-TCP", logical_port=502)]}))
    assert {s["logical_port"] for s in db.get_asset("PLC-03")["services"]} == {502}
    db.delete_asset("PLC-03")
    assert db.get_asset("PLC-03") is None
    with pytest.raises(IntegrityError):
        db.delete_asset("PLC-01")  # referenced by policies and scenarios
    with pytest.raises(IntegrityError):
        db.upsert_asset(a.model_copy(update={"zone_id": "Z9-NOPE"}))


def test_duplicate_logical_ip_rejected(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.upsert_asset(Asset(asset_id="DUP-1", name="Dup", device_type="Workstation", zone_id="Z1-ENT", logical_ip="10.10.1.11"))


def test_conduit_crud(db):
    db.upsert_conduit(Conduit(conduit_id="C-TEST", name="Test", source_zone="Z1-ENT", dest_zone="Z5-ENG",
                              permitted_services=["TCP/443"]))
    assert any(c["conduit_id"] == "C-TEST" and c["permitted_services"] == ["TCP/443"] for c in db.list_conduits())
    db.delete_conduit("C-TEST")
    assert not any(c["conduit_id"] == "C-TEST" for c in db.list_conduits())
    with pytest.raises(IntegrityError):
        db.upsert_conduit(Conduit(conduit_id="C-X", name="Bad conduit", source_zone="Z1-ENT", dest_zone="NOPE"))


def test_policy_crud_and_audit_before_after(db):
    p = Policy(policy_id="P-500", name="New", source_asset="HMI-01", dest_asset="PLC-02", dest_port="502",
               action="ALLOW", justification="test")
    db.upsert_policy(p)
    db.set_policy_enabled("P-500", False)
    assert db.get_policy("P-500").enabled is False
    last = db.list_audit(limit=1)[0]
    assert last["action"] == "policy.update" and '"before"' in last["details"]
    db.delete_policy("P-500")
    assert db.get_policy("P-500") is None
    with pytest.raises(IntegrityError):
        db.upsert_policy(p.model_copy(update={"dest_asset": "NOPE-99"}))


def test_restore_baseline_policies(db):
    db.upsert_policy(Policy(policy_id="P-777", name="extra", action="ALLOW"))
    db.set_policy_enabled("P-010", False)
    restore_baseline_policies(db)
    ids = {p.policy_id for p in db.list_policies()}
    assert ids == {p.policy_id for p in baseline.POLICIES}
    assert db.get_policy("P-010").enabled


def test_backup_restore_and_reset(db, tmp_path):
    b = db.backup(dest_dir=tmp_path, label="t")
    db.delete_policy("P-010")
    db.restore(b)
    assert db.get_policy("P-010") is not None
    db.delete_policy("P-010")
    r = reset_demo(db, backup_first=False)
    assert db.get_policy("P-010") is not None and r["counts"]["validation_results"] == 0
    assert any(a["action"] == "demo.reset" for a in db.list_audit(limit=50))


def test_metrics_empty_are_zero_not_fabricated(db):
    m = compute_metrics(db)
    assert m["executed_scenarios"] == 0 and m["allowed_connections"] == 0 and m["policy_coverage_pct"] == 0.0
    assert m["total_scenarios"] == len(baseline.SCENARIOS)
