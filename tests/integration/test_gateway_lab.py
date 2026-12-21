import json
import socket

import pytest

from otshield.models import Asset, Policy, ServiceDef
from otshield.traffic import TrafficClient
from otshield.virtual_lab.protocol import recv_msg, send_msg


def test_lab_starts_all_services_on_loopback_only(db, lab):
    services = db.list_services()
    assert len(lab.devices) == len(services) == 12
    for dev in lab.devices.values():
        assert dev._sock.getsockname()[0] == "127.0.0.1"
    assert lab.gateway._sock.getsockname()[0] == "127.0.0.1"
    assert all(s["local_port"] for s in db.list_services())


def test_gateway_refuses_non_loopback_bind(db):
    from otshield.gateway import PolicyEnforcementGateway
    from otshield.virtual_lab.devices import DeviceService
    with pytest.raises(ValueError):
        PolicyEnforcementGateway(db, host="0.0.0.0")
    with pytest.raises(ValueError):
        DeviceService(db, "PLC-01", "PLC", "Modbus-TCP", 502, host="0.0.0.0")


def test_allowed_connection_reaches_destination(db, lab):
    c = TrafficClient(db, lab.gateway.port)
    r = c.send("HMI-01", "PLC-01", 502, payload={"start": 40001, "count": 2})
    assert r["status"] == "ok" and r["decision"] == "ALLOW" and r["matched_policy"] == "P-010"
    assert r["forwarded"] and r["result"] == "ALLOWED_DELIVERED"
    assert r["peer_address"] == "127.30.1.20" and r["identity_basis"] == "source_address"
    assert r["service_response"]["device"] == "PLC-01" and len(r["service_response"]["response"]["registers"]) == 2
    rec = db.get_receipts(r["request_id"])
    assert len(rec) == 1 and rec[0]["asset_id"] == "PLC-01"


def test_denied_connection_never_reaches_destination(db, lab):
    plc = lab.devices[("PLC-01", 502)]
    before = plc.received
    r = TrafficClient(db, lab.gateway.port).send("IT-WS-01", "PLC-01", 502)
    assert r["decision"] == "DENY" and r["matched_policy"] == "P-030" and not r["forwarded"]
    assert r["result"] == "DENIED_POLICY" and r["service_response"] is None
    assert db.get_receipts(r["request_id"]) == [] and plc.received == before


def test_decision_logging(db, lab):
    r = TrafficClient(db, lab.gateway.port).send("HMI-01", "PLC-01", 102)
    a = db.get_attempt(r["request_id"])
    d = db.get_decision(r["request_id"])
    assert a["decision"] == "DENY" and a["result"] == "DENIED_DEFAULT" and a["matched_policy"] is None
    assert d["is_default"] == 1 and isinstance(d["trace"], list) and len(d["trace"]) == len(db.list_policies())
    assert json.loads(d["policy_snapshot_json"])[0]["policy_id"]


def test_unknown_source_identity(db, lab):
    r = TrafficClient(db, lab.gateway.port).send("UNKNOWN:ROGUE", "PLC-01", 502)
    assert r["source_asset"] == "UNKNOWN" and r["peer_address"] == "127.66.6.66"
    assert r["decision"] == "DENY" and r["matched_policy"] == "P-001"
    assert db.get_attempt(r["request_id"])["claimed_source"] == "ROGUE-LAPTOP"


def test_identity_spoofing_is_denied(db, lab):
    # Connection comes from IT-WS-01's address but claims to be HMI-01.
    r = TrafficClient(db, lab.gateway.port).send("IT-WS-01", "PLC-01", 502, claimed_override="HMI-01")
    assert r["decision"] == "DENY" and r["result"] == "DENIED_IDENTITY_MISMATCH" and not r["forwarded"]


def test_claimed_identity_fallback_when_aliases_disabled(db, lab):
    r = TrafficClient(db, lab.gateway.port, use_aliases=False).send("HMI-01", "PLC-01", 502)
    assert r["identity_basis"] == "claimed_identity" and r["decision"] == "ALLOW"


def test_malformed_and_unsupported_messages(db, lab):
    with socket.create_connection(("127.0.0.1", lab.gateway.port), timeout=3) as s:
        s.sendall(b"this is not json\n")
        assert recv_msg(s)["status"] == "error"
    with socket.create_connection(("127.0.0.1", lab.gateway.port), timeout=3) as s:
        send_msg(s, {"type": "exec", "cmd": "whoami"})
        assert "unsupported" in recv_msg(s)["error"]
    with socket.create_connection(("127.0.0.1", lab.gateway.port), timeout=3) as s:
        send_msg(s, {"type": "connect", "dest_asset": "PLC-01", "dest_port": "abc"})
        assert recv_msg(s)["error"] == "invalid dest_port"


def test_admin_requires_token(db, lab):
    def admin(msg):
        with socket.create_connection(("127.0.0.1", lab.gateway.port), timeout=3) as s:
            send_msg(s, {"type": "admin", **msg})
            return recv_msg(s)
    assert admin({"action": "ping"})["status"] == "ok"
    assert admin({"action": "shutdown"})["status"] == "error"
    assert admin({"action": "shutdown", "token": "wrong"})["status"] == "error"
    assert not lab.stopped.is_set()


def test_policy_modification_changes_runtime_behaviour(db, lab):
    c = TrafficClient(db, lab.gateway.port)
    assert c.send("HMI-01", "PLC-01", 502)["decision"] == "ALLOW"
    db.set_policy_enabled("P-010", False)
    r = c.send("HMI-01", "PLC-01", 502)
    assert r["decision"] == "DENY" and r["is_default"]
    db.upsert_policy(Policy(policy_id="P-600", name="HMI to PLC02", source_asset="HMI-01", dest_asset="PLC-02",
                            dest_port="502", action="ALLOW", justification="test"))
    assert c.send("HMI-01", "PLC-02", 502)["matched_policy"] == "P-600"


def test_new_asset_and_zone_management_with_service_sync(db, lab):
    db.upsert_asset(Asset(asset_id="PLC-03", name="PLC 03", device_type="Programmable Logic Controller",
                          zone_id="Z4-CTRL", logical_ip="10.40.1.13", loopback_alias="127.40.1.13",
                          services=[ServiceDef(name="Modbus-TCP", logical_port=502)]))
    info = lab.sync_services()
    assert any(s.startswith("PLC-03:502") for s in info["started"])
    c = TrafficClient(db, lab.gateway.port)
    assert c.send("SCADA-SRV-01", "PLC-03", 502)["decision"] == "DENY"  # default deny for new asset
    db.upsert_policy(Policy(policy_id="P-610", name="SCADA to PLC03", source_asset="SCADA-SRV-01", dest_asset="PLC-03",
                            dest_port="502", action="ALLOW", justification="new line"))
    r = c.send("SCADA-SRV-01", "PLC-03", 502)
    assert r["result"] == "ALLOWED_DELIVERED" and db.get_receipts(r["request_id"])[0]["asset_id"] == "PLC-03"
    # moving the source asset to another zone changes zone-based decisions immediately
    hmi = db.get_asset("HMI-01")
    db.upsert_asset(Asset(**{k: hmi[k] for k in ("asset_id", "name", "device_type", "logical_ip", "loopback_alias")},
                          zone_id="Z1-ENT", services=[ServiceDef(name="HMI-Web", logical_port=8080)]))
    r = c.send("HMI-01", "PLC-01", 502)
    assert r["source_zone"] == "Z1-ENT" and r["decision"] == "DENY" and r["matched_policy"] == "P-030"


def test_allowed_but_service_down_is_reported(db, lab):
    lab.devices.pop(("PLC-02", 502)).stop()
    r = TrafficClient(db, lab.gateway.port).send("SCADA-SRV-01", "PLC-02", 502)
    assert r["decision"] == "ALLOW" and r["result"] == "ALLOWED_SERVICE_UNREACHABLE" and not r["forwarded"]
