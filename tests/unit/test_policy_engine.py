from otshield.core import baseline
from otshield.models import UNKNOWN, Action, ConnectionRequest, Policy
from otshield.policies import PolicyEngine, policy_matches


def req(src="HMI-01", sz="Z3-SCADA", dst="PLC-01", dz="Z4-CTRL", port=502, proto="TCP"):
    return ConnectionRequest(request_id="T", source_asset=src, source_zone=sz, dest_asset=dst, dest_zone=dz,
                             dest_port=port, protocol=proto)


def P(pid, action, prio=100, **kw):
    return Policy(policy_id=pid, name=f"rule {pid}", action=action, priority=prio, **kw)


def test_default_deny_when_no_rule():
    d = PolicyEngine([]).evaluate(req())
    assert d.action == Action.DENY and d.is_default and d.matched_policy is None


def test_default_action_configurable():
    d = PolicyEngine([], default_action=Action.ALLOW).evaluate(req())
    assert d.action == Action.ALLOW and d.is_default


def test_specific_allow_matches():
    d = PolicyEngine([P("PA", "ALLOW", source_asset="HMI-01", dest_asset="PLC-01", dest_port="502")]).evaluate(req())
    assert d.action == Action.ALLOW and d.matched_policy == "PA" and not d.is_default


def test_port_mismatch_falls_to_default():
    d = PolicyEngine([P("PA", "ALLOW", source_asset="HMI-01", dest_asset="PLC-01", dest_port="502")]).evaluate(req(port=102))
    assert d.action == Action.DENY and d.is_default
    assert d.trace[0].outcome == "NO_MATCH" and "port" in d.trace[0].reason


def test_priority_lower_number_wins():
    pols = [P("ALLOW-LOW", "ALLOW", prio=200), P("DENY-HIGH", "DENY", prio=10)]
    d = PolicyEngine(pols).evaluate(req())
    assert d.action == Action.DENY and d.matched_policy == "DENY-HIGH"
    pols = [P("ALLOW-HIGH", "ALLOW", prio=5), P("DENY-LOW", "DENY", prio=10)]
    d = PolicyEngine(pols).evaluate(req())
    assert d.action == Action.ALLOW and d.matched_policy == "ALLOW-HIGH"
    assert [t.outcome for t in d.trace] == ["MATCH", "NOT_REACHED"]


def test_deny_overrides_at_equal_priority():
    pols = [P("A1", "ALLOW", prio=100), P("Z9", "DENY", prio=100)]
    d = PolicyEngine(pols).evaluate(req())
    assert d.action == Action.DENY and d.matched_policy == "Z9" and "deny-overrides" in d.reason


def test_disabled_rules_ignored():
    pols = [P("PD", "DENY", prio=1, enabled=False), P("PA", "ALLOW", prio=100)]
    d = PolicyEngine(pols).evaluate(req())
    assert d.action == Action.ALLOW and d.trace[0].outcome == "SKIPPED_DISABLED"


def test_deterministic_regardless_of_input_order():
    pols = [P("PB", "ALLOW", prio=50), P("PA", "ALLOW", prio=50), P("PC", "DENY", prio=60)]
    r1 = PolicyEngine(pols).evaluate(req())
    r2 = PolicyEngine(list(reversed(pols))).evaluate(req())
    assert r1.matched_policy == r2.matched_policy == "PA"


def test_unknown_source_semantics():
    unknown = req(src=UNKNOWN, sz=UNKNOWN)
    unk_rule = P("PU", "DENY", prio=10, source_asset="UNKNOWN")
    zone_rule = P("PZ", "ALLOW", prio=100, source_zone="Z3-SCADA")
    any_rule = P("ANY", "ALLOW", prio=100)
    assert policy_matches(unk_rule, unknown) and not policy_matches(unk_rule, req())
    assert not policy_matches(zone_rule, unknown)
    assert policy_matches(any_rule, unknown)
    assert PolicyEngine([unk_rule, any_rule]).evaluate(unknown).matched_policy == "PU"


def test_protocol_any_and_zone_selectors():
    r = P("PR", "DENY", source_zone="Z1-ENT", dest_zone="Z4-CTRL", protocol="ANY")
    assert policy_matches(r, req(src="IT-WS-01", sz="Z1-ENT", port=12345))
    assert not policy_matches(r, req())


def test_baseline_policy_decisions():
    eng = PolicyEngine(baseline.POLICIES)
    assert eng.evaluate(req()).matched_policy == "P-010"
    assert eng.evaluate(req(src="IT-WS-01", sz="Z1-ENT")).matched_policy == "P-030"
    assert eng.evaluate(req(src="PLC-01", sz="Z4-CTRL", dst="IT-WS-01", dz="Z1-ENT", port=445)).matched_policy == "P-031"
    assert eng.evaluate(req(src="ENG-WS-01", sz="Z5-ENG", port=102)).matched_policy == "P-032"
    assert eng.evaluate(req(port=102)).is_default
    assert eng.evaluate(req(src=UNKNOWN, sz=UNKNOWN)).matched_policy == "P-001"
