import pytest
from pydantic import ValidationError

from otshield.models import Action, Asset, Conduit, Policy, ServiceDef, Zone


def test_zone_valid_and_id_normalized():
    z = Zone(zone_id="z9-test", name="Test zone", zone_type="Control")
    assert z.zone_id == "Z9-TEST" and z.zone_type == "control"


@pytest.mark.parametrize("bad", ["", "a", "bad id", "x" * 41, "-LEAD"])
def test_zone_rejects_bad_ids(bad):
    with pytest.raises(ValidationError):
        Zone(zone_id=bad, name="Zone", zone_type="control")


def test_zone_rejects_bad_type_and_sl():
    with pytest.raises(ValidationError):
        Zone(zone_id="Z1", name="Zone", zone_type="cloud")
    with pytest.raises(ValidationError):
        Zone(zone_id="Z1", name="Zone", zone_type="control", security_level_target=5)


def test_asset_valid():
    a = Asset(asset_id="PLC-09", name="PLC 9", device_type="PLC", zone_id="Z4-CTRL", logical_ip="10.40.1.99",
              loopback_alias="127.40.1.99", services=[ServiceDef(name="Modbus-TCP", logical_port=502)])
    assert a.simulated is True and a.services[0].protocol == "TCP"


def test_asset_rejects_invalid_ip_and_non_loopback_alias():
    with pytest.raises(ValidationError):
        Asset(asset_id="A-1", name="Asset", device_type="x", zone_id="Z1", logical_ip="999.1.1.1")
    with pytest.raises(ValidationError):
        Asset(asset_id="A-1", name="Asset", device_type="x", zone_id="Z1", logical_ip="10.0.0.1",
              loopback_alias="192.168.1.10")


def test_service_tcp_only_and_port_range():
    with pytest.raises(ValidationError):
        ServiceDef(name="DNS", protocol="UDP", logical_port=53)
    with pytest.raises(ValidationError):
        ServiceDef(name="Bad", logical_port=70000)


def test_conduit_validation():
    c = Conduit(conduit_id="C-1", name="Conduit", source_zone="Z1", dest_zone="Z2", permitted_services=["tcp/502"])
    assert c.permitted_services == ["TCP/502"]
    with pytest.raises(ValidationError):
        Conduit(conduit_id="C-1", name="Conduit", source_zone="Z1", dest_zone="Z1")
    with pytest.raises(ValidationError):
        Conduit(conduit_id="C-1", name="Conduit", source_zone="Z1", dest_zone="Z2", permitted_services=["502"])


def test_policy_defaults_and_validation():
    p = Policy(policy_id="p-1", name="Rule", action="ALLOW")
    assert p.source_zone == "ANY" and p.dest_port == "ANY" and p.action == Action.ALLOW and p.enabled
    assert Policy(policy_id="P-2", name="Rule", action="DENY", dest_port=" 0502 ").dest_port == "502"
    for bad in ({"dest_port": "0"}, {"dest_port": "abc"}, {"protocol": "UDP"}, {"priority": 0}, {"action": "DROP"}):
        with pytest.raises(ValidationError):
            Policy(policy_id="P-3", name="Rule", **{"action": "ALLOW", **bad})
