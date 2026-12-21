from otshield.analysis import PolicyAnalyzer, run_analysis
from otshield.core.seed import load_misconfig_pack
from otshield.models import Policy


def checks(findings):
    return {f["check_id"] for f in findings}


def by_check(findings, cid):
    return [f for f in findings if f["check_id"] == cid]


def test_baseline_findings_are_limited_and_honest(db):
    f = run_analysis(db)
    c = checks(f)
    assert {"ANY_TO_ANY", "IT_TO_PLC", "CONFLICT", "SHADOWED", "DUPLICATE"}.isdisjoint(c)
    assert "NO_JUSTIFICATION" in c and "DISABLED" in c and "UNVALIDATED" in c
    assert all(f_["validation_status"].startswith("Configuration finding") for f_ in by_check(f, "NO_JUSTIFICATION"))
    assert len(db.list_findings()) == len(f)


def test_misconfig_pack_detected(db):
    load_misconfig_pack(db)
    f = run_analysis(db)
    c = checks(f)
    for expected in ("ANY_TO_ANY", "IT_TO_PLC", "DUPLICATE", "CONFLICT", "SHADOWED", "PLC_OUTBOUND",
                     "EXCESSIVE_SERVICE", "NO_CONDUIT", "NO_JUSTIFICATION"):
        assert expected in c, expected
    assert any(set(x["affected_policies"]) == {"P-010", "P-902"} for x in by_check(f, "DUPLICATE"))
    assert any(set(x["affected_policies"]) == {"P-012", "P-903"} for x in by_check(f, "CONFLICT"))
    assert any(x["affected_policies"][0] == "P-904" and "P-030" in x["affected_policies"] for x in by_check(f, "SHADOWED"))
    assert by_check(f, "ANY_TO_ANY")[0]["severity"] == "Critical"
    ids = [x["finding_id"] for x in f]
    assert ids == sorted(ids) and len(set(ids)) == len(ids)


def test_shadow_coverage_logic(db):
    a = PolicyAnalyzer(db)
    broad = Policy(policy_id="PA", name="broad", source_zone="Z1-ENT", dest_zone="Z4-CTRL", protocol="ANY",
                   action="DENY", priority=10)
    narrow = Policy(policy_id="PB", name="narrow", source_asset="IT-WS-01", dest_asset="PLC-02", dest_port="502",
                    action="ALLOW", priority=20)
    other = Policy(policy_id="PC", name="other", source_asset="HMI-01", dest_asset="PLC-02", dest_port="502",
                   action="ALLOW", priority=20)
    assert a.covers(broad, narrow)  # asset IT-WS-01 lives in Z1-ENT, PLC-02 in Z4-CTRL
    assert not a.covers(broad, other)
    assert not a.covers(narrow, broad)
    assert a.overlaps(broad, narrow) and not a.overlaps(broad, other)


def test_insecure_default_and_missing_unknown_deny(db):
    db.set_setting("default_action", "ALLOW")
    db.delete_policy("P-001")
    c = checks(run_analysis(db))
    assert "INSECURE_DEFAULT" in c and "NO_UNKNOWN_DENY" in c


def test_finding_fields_complete(db):
    load_misconfig_pack(db)
    for f in run_analysis(db):
        for k in ("finding_id", "name", "severity", "affected_policies", "affected_zones", "explanation", "impact",
                  "remediation", "evidence", "validation_status"):
            assert f[k] is not None and f[k] != "", (k, f)


def test_multi_hop_reachability_uses_engine_decisions(db):
    from otshield.analysis import PolicyAnalyzer
    a = PolicyAnalyzer(db)
    g = a.reachability_graph()
    assert g.has_edge("IT-WS-01", "DMZ-JUMP-01") and g.has_edge("DMZ-JUMP-01", "PLC-01")
    assert not g.has_edge("IT-WS-01", "PLC-01")  # denied by P-030
    f = [x for x in run_analysis(db) if x["check_id"] == "MULTI_HOP_PATH"]
    assert any("IT-WS-01" in x["evidence"] and "PLC-01" in x["evidence"] and x["severity"] == "Low" for x in f)
    # a non-brokered onward hop (via the HMI) is escalated
    db.upsert_policy(Policy(policy_id="P-950", name="IT to HMI web", source_asset="IT-WS-01", dest_asset="HMI-01",
                            dest_port="8080", action="ALLOW", justification="test"))
    f = [x for x in run_analysis(db) if x["check_id"] == "MULTI_HOP_PATH"]
    assert any("HMI-01" in x["evidence"] and x["severity"] == "High" for x in f)
