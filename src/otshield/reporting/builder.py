"""Technical report content builder.

Produces a renderer-neutral list of blocks from LIVE database data:
  ("h1"|"h2"|"h3", text) ("p", text) ("bullets", [..]) ("table", {"header":[..],"rows":[[..]],"widths":[..]})
  ("code", text) ("img", {"path":..., "caption":...}) ("pagebreak", None) ("kv", [(k, v), ...])
"""
from __future__ import annotations

import json
import platform
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .. import __version__
from ..database import Database
from ..validation.metrics import METRIC_DEFINITIONS, compute_metrics
from ..utils.paths import PROJECT_ROOT, SCREENSHOTS_DIR

Block = Tuple[str, Any]

SCREENSHOT_CAPTIONS = [
    ("01_overview.png", "Overview dashboard (live metrics from the database)"),
    ("02_topology.png", "Database-derived industrial network topology"),
    ("03_zones_conduits.png", "Security zones and conduits"),
    ("04_asset_inventory.png", "Industrial asset inventory (simulated assets)"),
    ("05_policy_manager.png", "Policy Manager with priorities and actions"),
    ("06_security_analysis.png", "Policy misconfiguration findings"),
    ("07_validation_lab.png", "Validation Lab - full scenario run"),
    ("08_allowed_connection.png", "Authorized HMI to PLC 01 connection (ALLOW, delivered)"),
    ("09_blocked_connection.png", "Unauthorized IT to PLC 01 connection (DENY, not delivered)"),
    ("10_gateway_decision.png", "Gateway decision path and matched policy"),
    ("11_connection_logs.png", "Connection logs"),
    ("12_pdf_report.png", "Generated PDF technical report"),
    ("13_test_results.png", "Automated test results"),
]


def _load_test_summary() -> Dict:
    p = PROJECT_ROOT / "reports" / "TEST_RESULTS.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            return {}
    return {}


def build_report(db: Database, include_screenshots: bool = True) -> Tuple[List[Block], Dict]:
    m = compute_metrics(db)
    zones = db.list_zones()
    assets = db.list_assets()
    conduits = db.list_conduits()
    policies = db.list_policies()
    scenarios = db.list_scenarios()
    latest = db.latest_validation_per_scenario()
    findings = db.list_findings()
    attempts = db.list_attempts(limit=40)
    audit = db.list_audit(limit=25)
    tests = _load_test_summary()
    gen = datetime.now().strftime("%Y-%m-%d %H:%M")
    B: List[Block] = []
    add = B.append

    # 1. Cover
    add(("title", {"title": "OTShield", "subtitle": "Industrial Network Segmentation & Security Validation Platform",
                   "lines": ["Technical Report", f"Version {__version__} - generated {gen}",
                             "Educational / engineering demonstration. ISA/IEC 62443 zones-and-conduits concepts are "
                             "used as a design reference only; no compliance or certification is claimed."]}))
    add(("pagebreak", None))

    # 2. Executive summary
    add(("h1", "1. Executive Summary"))
    add(("p", "OTShield is a Windows-native platform that models an industrial (OT/ICS) network as security zones, "
              "conduits and communication policies, enforces those policies through an application-level Policy "
              "Enforcement Gateway (PEG) inside an isolated loopback-only virtual lab, and verifies with real TCP "
              "connection attempts that the observed behaviour matches the intended policy."))
    add(("kv", [
        ("Security zones / assets", f"{len(zones)} / {len(assets)} (all simulated)"),
        ("Conduits / policies", f"{len(conduits)} / {len(policies)} ({m['enabled_policies']} enabled)"),
        ("Validation scenarios executed", f"{m['executed_scenarios']} of {m['total_scenarios']}"),
        ("Latest results", f"{m['passed_scenarios']} passed, {m['failed_scenarios']} failed"),
        ("Gateway decisions recorded", f"{m['allowed_connections']} ALLOW / {m['blocked_connections']} DENY"),
        ("Policy coverage", f"{m['policy_coverage_pct']}% ({m['validated_policies']}/{m['enabled_policies']})"),
        ("Open analysis findings", str(m["findings_total"])),
        ("Automated tests", f"{tests.get('passed', 'n/a')} passed / {tests.get('total', 'n/a')} total"
                            + (f" ({tests.get('pass_percentage')}%)" if tests else " (not yet executed)")),
    ]))

    add(("h1", "2. Abstract"))
    add(("p", "Flat industrial networks allow a single compromised IT endpoint to reach controllers directly. "
              "Segmentation into zones joined by controlled conduits is a widely used mitigation, but rule bases "
              "drift and are rarely verified against real traffic. This project implements a complete, reproducible "
              "workflow: inventory -> zones -> conduits -> policies -> enforcement -> validation -> analysis -> "
              "reporting. Each validation scenario sends a real TCP request from the simulated source asset's own "
              "loopback address through the gateway; destination listeners independently record receipts, so a "
              "scenario only passes when the logged decision, the destination reachability and the stored evidence "
              "all agree with expectations."))

    add(("h1", "3. Introduction"))
    add(("p", "Operational technology networks connect supervisory systems, HMIs and PLCs that control physical "
              "processes. Availability and safety dominate their requirements, and many protocols (e.g. Modbus TCP) "
              "have no authentication. Network segmentation is therefore a primary compensating control. OTShield "
              "demonstrates how segmentation intent can be expressed, enforced and continuously validated."))

    add(("h1", "4. Problem Statement"))
    add(("bullets", [
        "Segmentation policies are often documented but not verified against actual communication behaviour.",
        "Rule bases accumulate broad, duplicate, shadowed or conflicting rules over time.",
        "Direct IT-to-PLC and PLC-to-IT paths are frequently opened 'temporarily' and forgotten.",
        "Engineers need a safe environment to experiment with policy changes and observe their effect.",
    ]))

    add(("h1", "5. Project Objectives"))
    add(("bullets", [
        "Build a realistic virtual OT/ICS network on a single Windows laptop (no Linux, no Docker).",
        "Model security zones, assets and conduits; manage them through a dashboard backed by SQLite.",
        "Implement a deterministic policy engine (priority, deny-overrides, default-deny).",
        "Enforce allow/deny decisions in a loopback-only gateway that forwards only allowed requests.",
        "Validate behaviour with real TCP connections and independent destination receipts.",
        "Detect misconfigurations and excessive permissions; generate evidence-based reports.",
    ]))

    add(("h1", "6. Scope and Limitations"))
    add(("p", "In scope: logical zones/conduits, application-level enforcement, TCP connection validation, rule "
              "analysis, reporting and an interactive local demo. Out of scope: real PLCs, real industrial protocols "
              "on the wire, VLANs/switch configuration, Windows Firewall changes, production deployment, and any "
              "formal ISA/IEC 62443 assessment. Simulated logical IP addresses (10.x.x.x) are labels; the actual "
              "sockets use 127.0.0.0/8 loopback addresses only."))

    add(("h1", "7. OT/ICS Security Background"))
    add(("p", "The Purdue reference model arranges industrial systems in levels: Level 4 enterprise IT, Level 3.5 "
              "industrial DMZ, Level 3 site operations, Level 2 supervisory control (SCADA, HMI), Level 1 basic "
              "control (PLCs) and Level 0 physical process. Attacks frequently pivot from IT to OT through flat "
              "networks or over-permissive remote access; brokered access through a DMZ jump server and strict "
              "least-privilege conduits reduce this exposure."))

    add(("h1", "8. Industrial Network Segmentation Concepts"))
    add(("bullets", [
        "Security zone: a grouping of assets sharing common security requirements.",
        "Conduit: the controlled communication channel between two zones, with permitted services.",
        "Least privilege: only the specific source, destination and service required are permitted.",
        "Default deny: anything not explicitly allowed is blocked.",
        "Defense in depth: segmentation is one layer alongside identity, monitoring and hardening.",
    ]))

    add(("h1", "9. ISA/IEC 62443 Zones and Conduits - Design Reference"))
    add(("p", "OTShield borrows the zones-and-conduits vocabulary of ISA/IEC 62443-3-2/3-3 as a design reference: each "
              "zone carries an illustrative target security level (SL-T) and conduits list permitted services. "
              "These values are educational annotations. The project does NOT perform risk assessment per "
              "62443-3-2, does not assess foundational requirements, and does not claim compliance or certification."))

    add(("h1", "10. System Requirements"))
    add(("kv", [
        ("Operating system", "Windows 11 (developed on Windows 11 Pro); PowerShell 5.1+"),
        ("Runtime", f"Python 3.11 in an isolated .venv (report generated with Python {sys.version.split()[0]})"),
        ("Hardware", "Any modern laptop; no GPU required; < 200 MB RAM for the lab"),
        ("Network", "None. The lab binds only to 127.0.0.1 / 127.x loopback aliases"),
        ("Privileges", "Standard user; no firewall or system settings are modified"),
    ]))

    add(("h1", "11. System Architecture"))
    add(("p", "The application is a modular Python package (src/otshield) with independently testable components:"))
    add(("table", {"header": ["Component", "Module", "Responsibility"], "widths": [0.25, 0.3, 0.45], "rows": [
        ["Virtual OT Lab", "virtual_lab/lab.py, devices.py", "Starts one loopback listener per asset service"],
        ["Lab process", "virtual_lab/runner.py, control.py", "Stand-alone process, PID/state file, graceful stop"],
        ["Topology / Zones / Assets / Conduits", "database/db.py, dashboard", "CRUD with dependency validation"],
        ["Policy Management Engine", "policies/engine.py", "Deterministic evaluation with decision trace"],
        ["Policy Enforcement Gateway", "gateway/gateway.py", "Identify, evaluate, forward-or-block, log"],
        ["Traffic Generator", "traffic/generator.py", "Real TCP from the source asset's loopback alias"],
        ["Security Validation Engine", "validation/engine.py", "Scenario execution and evidence checks"],
        ["Misconfiguration Analyzer", "analysis/analyzer.py", "15 rule-base and segmentation checks (incl. NetworkX reachability)"],
        ["Audit & Event Logger", "audit_logs table, logs/*.log", "Configuration changes and runs"],
        ["Database", "SQLite (WAL, foreign keys)", "16 tables, schema versioning, backup/restore"],
        ["Dashboard", "dashboard/app.py (Streamlit)", "11 pages incl. guided demo"],
        ["Reporting", "reporting/*.py", "Markdown + PDF from live data"],
    ]}))
    add(("code", "Visitor/Dashboard --> Validation Engine --> Traffic Client (bind 127.30.1.20)\n"
                 "        |                                    | real TCP\n"
                 "        v                                    v\n"
                 "     SQLite  <---- records ----  Policy Enforcement Gateway 127.0.0.1:47100\n"
                 "        ^                         | evaluates current policies\n"
                 "        |                         | ALLOW -> forwards   DENY -> never connects\n"
                 "        +---- receipts -----  Device listener (e.g. PLC-01 Modbus 502 -> 127.0.0.1:472xx)"))

    add(("h1", "12. Virtual OT Lab Design"))
    add(("p", "Every registered service of every active asset gets its own TCP listener bound to 127.0.0.1 on a "
              "high-numbered port (base 47200). Logical industrial ports (502, 102, 3389, 443, 4840...) are kept in "
              "the service registry and shown everywhere; the mapping to local ports is runtime data. Each simulated "
              "asset also owns a loopback alias (e.g. HMI-01 = 127.30.1.20) used as the source address of its "
              "connections, so the gateway identifies the source from the TCP peer address rather than trusting a "
              "claimed name. Unregistered source addresses resolve to UNKNOWN; a claimed name that contradicts the "
              "peer address is denied as an identity mismatch."))
    svc_rows = [[s["asset_id"], s["service_name"], f"TCP/{s['logical_port']}",
                 f"127.0.0.1:{s['local_port']}" if s.get("local_port") else "(lab not running)"]
                for s in db.list_services()]
    add(("table", {"header": ["Asset", "Service", "Logical", "Local listener"], "rows": svc_rows,
                   "widths": [0.25, 0.25, 0.2, 0.3]}))

    add(("h1", "13. Network Zones and Asset Inventory"))
    add(("table", {"header": ["Zone", "Name", "Type", "Purdue", "SL-T*", "Assets"], "widths": [0.14, 0.26, 0.15, 0.12, 0.1, 0.23],
                   "rows": [[z["zone_id"], z["name"], z["zone_type"], z["purdue_level"], z["security_level_target"],
                             ", ".join(a["asset_id"] for a in assets if a["zone_id"] == z["zone_id"])] for z in zones]}))
    add(("p", "*SL-T values are illustrative design annotations, not assessed security levels."))
    add(("table", {"header": ["Asset", "Name", "Type", "Zone", "Logical IP", "Loopback", "Services"],
                   "widths": [0.13, 0.17, 0.18, 0.1, 0.12, 0.12, 0.18],
                   "rows": [[a["asset_id"], a["name"], a["device_type"], a["zone_id"], a["logical_ip"],
                             a["loopback_alias"], ", ".join(f"{s['service_name']}/{s['logical_port']}" for s in a["services"])]
                            for a in assets]}))

    add(("h1", "14. Conduit Design"))
    add(("table", {"header": ["Conduit", "From", "To", "Direction", "Permitted"], "widths": [0.2, 0.15, 0.15, 0.2, 0.3],
                   "rows": [[c["conduit_id"], c["source_zone"], c["dest_zone"], c["direction"],
                             ", ".join(c["permitted_services"])] for c in conduits]}))

    add(("h1", "15. Policy Management Engine"))
    add(("bullets", [
        "Disabled policies are ignored (shown as SKIPPED_DISABLED in the trace).",
        "Enabled policies are grouped by priority; a LOWER number means HIGHER priority.",
        "The first priority group containing a match decides. If any match in that group is DENY the result is "
        "DENY (deny-overrides); otherwise ALLOW.",
        "The reported matched policy is the first DENY (or ALLOW) match by policy ID - fully reproducible.",
        "No match: the default action applies (DENY unless an administrator changes it, which is itself flagged "
        "as a Critical finding).",
        "Source UNKNOWN never matches rules that name a specific source zone/asset; the special selector UNKNOWN "
        "matches only unregistered sources.",
    ]))
    add(("table", {"header": ["ID", "Name", "Source", "Destination", "Service", "Action", "Prio", "On"],
                   "widths": [0.08, 0.24, 0.17, 0.17, 0.1, 0.08, 0.07, 0.09],
                   "rows": [[p.policy_id, p.name, f"{p.source_zone}/{p.source_asset}", f"{p.dest_zone}/{p.dest_asset}",
                             f"{p.protocol}/{p.dest_port}", p.action.value, p.priority, "yes" if p.enabled else "no"]
                            for p in policies]}))

    add(("h1", "16. Policy Enforcement Gateway"))
    add(("p", "The gateway listens on 127.0.0.1 only. For each request it identifies the source from the peer "
              "address, resolves the destination asset and logical service from the inventory, loads the CURRENT "
              "policy set from SQLite (so edits take effect immediately), evaluates it, and only for ALLOW opens a "
              "second TCP connection to the destination listener. DENY decisions never open a connection to the "
              "destination. Every request produces a connection_attempts row and a policy_decisions row containing "
              "the full evaluation trace and a snapshot of the policies used. This is an application-level "
              "enforcement point in a lab - not a Windows firewall, VLAN or production firewall."))

    add(("h1", "17. Security Validation Methodology"))
    add(("p", "A scenario passes only when all seven evidence checks succeed:"))
    add(("bullets", [
        "gateway_response_ok - the gateway returned a well-formed response;",
        "attempt_logged - a connection_attempts row exists for the request ID;",
        "decision_evidence_stored - a policy_decisions row with the trace exists;",
        "decision_matches_expected - the logged decision equals the expected action;",
        "reachability_matches_expected - destination receipts (written by the device, not the gateway) match;",
        "no_leak_on_deny - a denied request produced no receipt;",
        "response_consistent_with_log - the response and the log agree.",
    ]))
    add(("table", {"header": ["Metric", "Definition"], "widths": [0.3, 0.7],
                   "rows": [[k, v] for k, v in METRIC_DEFINITIONS.items()]}))

    add(("h1", "18. Policy Misconfiguration Analysis"))
    add(("p", "The analyzer runs 15 checks: Any-to-Any, broad source, broad destination, direct IT-to-Control, "
              "PLC outbound, excessive service, cross-zone without conduit / service outside conduit, DMZ-to-Control, "
              "duplicates, same-priority conflicts, shadowed rules, disabled/unused/unvalidated policies, missing "
              "justifications, insecure default, unexpected observed communications and multi-hop Enterprise-to-Control reachability (a NetworkX graph built from the policy engine's own decision for every asset/service pair). Findings are configuration "
              "observations; the validation status field states whether a validation run actually demonstrated the "
              "behaviour."))

    add(("h1", "19. Database Architecture"))
    add(("p", "SQLite with WAL journaling and enforced foreign keys. Tables: zones, assets, service_registry, conduits, "
              "topology_relationships, policies, scenario_definitions, scenario_runs, connection_attempts, "
              "policy_decisions, service_receipts, validation_results, security_findings, audit_logs, system_settings, "
              "report_metadata, schema_version. Deletions are dependency-checked (e.g. an asset referenced by a "
              "policy cannot be removed). Backups use the SQLite online backup API; demo reset takes a backup first."))
    add(("kv", [(k, str(v)) for k, v in db.counts().items()]))

    add(("h1", "20. Dashboard Explanation"))
    add(("table", {"header": ["Page", "Purpose"], "widths": [0.25, 0.75], "rows": [
        ["Overview", "Live KPIs, recent decisions, validation and findings charts"],
        ["Guided Demo", "Step-by-step hands-on walkthrough for reviewers"],
        ["Network Topology", "Zones, assets, gateway and policy/validation edges derived from the DB"],
        ["Security Zones", "Create/edit/delete zones, assign assets, manage conduits"],
        ["Asset Inventory", "Search, filter, create, edit, delete (dependency-checked)"],
        ["Policy Manager", "Create/edit/enable/disable/delete policies, dry-run decision simulator"],
        ["Security Analysis", "Findings with severity, evidence and remediation"],
        ["Validation Lab", "Run scenarios, ad-hoc tests, policy change & retest, evidence viewer"],
        ["Connection Logs", "Every gateway decision with matched rule and result"],
        ["Reports", "Generate Markdown/PDF reports and CSV exports"],
        ["Settings", "Lab control, default action, misconfiguration pack, backup/restore, demo reset, logs"],
    ]}))

    add(("h1", "21. Practical Test Scenarios"))
    add(("table", {"header": ["ID", "Scenario", "Src -> Dst : port", "Expected"], "widths": [0.07, 0.38, 0.38, 0.17],
                   "rows": [[s.scenario_id, s.name, f"{s.source_asset} -> {s.dest_asset} : {s.dest_port}",
                             f"{s.expected_action.value}{' + reach' if s.expected_reach else ''}"] for s in scenarios]}))

    add(("h1", "22. Actual Test Results"))
    if latest:
        add(("p", f"Most recent recorded result per scenario ({m['passed_scenarios']} passed, "
                  f"{m['failed_scenarios']} failed). Data is read from validation_results."))
        add(("table", {"header": ["ID", "Expected", "Actual", "Reached", "Policy", "Result", "Timestamp (UTC)"],
                       "widths": [0.07, 0.12, 0.11, 0.1, 0.13, 0.1, 0.37],
                       "rows": [[r["scenario_id"], r["expected_action"], r["actual_action"] or "-",
                                 "yes" if r["actual_reach"] else "no", r["matched_policy"] or "DEFAULT",
                                 "PASS" if r["passed"] else "FAIL", r["timestamp"]] for r in latest]}))
        s10 = db.query("SELECT phase, actual_action, matched_policy, passed, timestamp FROM validation_results "
                       "WHERE scenario_id='S10' AND run_id=(SELECT MAX(run_id) FROM validation_results "
                       "WHERE scenario_id='S10') ORDER BY id")
        if s10:
            add(("h3", "Scenario 10 - policy modification and retest (before / after)"))
            add(("table", {"header": ["Phase", "Decision", "Policy", "Pass", "Timestamp"],
                           "widths": [0.2, 0.15, 0.15, 0.1, 0.4],
                           "rows": [[r["phase"], r["actual_action"], r["matched_policy"] or "DEFAULT",
                                     "PASS" if r["passed"] else "FAIL", r["timestamp"]] for r in s10]}))
    else:
        add(("p", "No validation has been executed yet - no results are reported."))
    if tests:
        add(("h3", "Automated test suite"))
        add(("kv", [("Executed", tests.get("timestamp", "")), ("Total", tests.get("total")),
                    ("Passed", tests.get("passed")), ("Failed", tests.get("failed")),
                    ("Skipped", tests.get("skipped")), ("Pass percentage", f"{tests.get('pass_percentage')}%")]))

    add(("h1", "23. Evidence and Audit Records"))
    add(("p", "Recent gateway decisions (connection_attempts):"))
    add(("table", {"header": ["Request", "Source (peer)", "Dest:port", "Decision", "Policy", "Result"],
                   "widths": [0.2, 0.22, 0.2, 0.1, 0.1, 0.18],
                   "rows": [[a["request_id"], f"{a['source_asset']} ({a['peer_address']})",
                             f"{a['dest_asset']}:{a['dest_port']}", a["decision"], a["matched_policy"] or "DEFAULT",
                             a["result"]] for a in attempts[:20]]}))
    add(("p", "Recent audit trail entries (audit_logs):"))
    add(("table", {"header": ["Timestamp (UTC)", "Actor", "Action", "Entity"], "widths": [0.3, 0.2, 0.25, 0.25],
                   "rows": [[a["timestamp"], a["actor"], a["action"], f"{a['entity_type']} {a['entity_id']}"]
                            for a in audit]}))
    ev = db.query_one("SELECT evidence_json FROM validation_results WHERE scenario_id='S03' ORDER BY id DESC LIMIT 1")
    if ev:
        e = json.loads(ev["evidence_json"])
        add(("h3", "Evidence sample - S03 Unauthorized IT to PLC 01"))
        add(("code", json.dumps({k: e.get(k) for k in ("request_id", "client_bound_address", "gateway_result",
                                                        "gateway_reason", "identity_basis", "receipts", "checks")},
                                indent=1)[:2500]))

    if include_screenshots:
        shots = [(SCREENSHOTS_DIR / f, c) for f, c in SCREENSHOT_CAPTIONS if (SCREENSHOTS_DIR / f).exists()]
        add(("h1", "24. Screenshots"))
        if shots:
            for p, c in shots:
                add(("img", {"path": str(p), "caption": c}))
        else:
            add(("p", "Screenshots are captured from the running application in the portfolio phase."))

    add(("h1", "25. Security Findings"))
    if findings:
        add(("table", {"header": ["ID", "Sev.", "Finding", "Policies", "Validation status"],
                       "widths": [0.08, 0.1, 0.3, 0.17, 0.35],
                       "rows": [[f["finding_id"], f["severity"], f["name"], f["affected_policies"] or "-",
                                 f["validation_status"]] for f in findings]}))
        for f in findings[:12]:
            add(("h3", f"{f['finding_id']} {f['name']} ({f['severity']})"))
            add(("p", f"{f['explanation']} Impact: {f['impact']} Remediation: {f['remediation']}"))
            add(("p", f"Evidence: {f['evidence']}"))
    else:
        add(("p", "No analysis has been run yet."))

    add(("h1", "26. Recommendations"))
    add(("bullets", [
        "Keep every allow rule specific (single source asset, single destination asset, single service).",
        "Document a justification and owner for every rule; recertify periodically.",
        "Route all engineering/vendor access through the OT DMZ jump server with MFA and session recording.",
        "Never allow PLC-initiated connections to higher levels; PLCs should only answer supervisory polling.",
        "Re-run the validation suite after every policy change and keep the evidence.",
        "Remove disabled, duplicate and shadowed rules to keep the rule base reviewable.",
    ]))

    add(("h1", "27. Technical Limitations"))
    add(("bullets", [
        "Enforcement is application-level inside a loopback lab; it is not a network firewall or VLAN.",
        "Industrial protocols are simulated at the message level (no real Modbus/S7 framing).",
        "Source identity relies on loopback aliases; in real networks addresses can be spoofed without further "
        "controls (802.1X, MACsec, authenticated protocols).",
        "Only TCP services are modelled; UDP, broadcast and routing are out of scope.",
        "Results demonstrate the configured policy logic, not the security of any real plant.",
    ]))

    add(("h1", "28. Installation Instructions"))
    add(("code", "cd D:\\OTShield\npowershell -ExecutionPolicy Bypass -File scripts\\setup.ps1\n"
                 "powershell -ExecutionPolicy Bypass -File scripts\\verify_environment.ps1"))
    add(("h1", "29. Application Execution Instructions"))
    add(("code", "start.bat                       (or)  .venv\\Scripts\\python.exe run.py\n"
                 "Open http://localhost:8501  -  Ctrl+C stops the dashboard and the lab\n"
                 "scripts\\run_tests.ps1           run the automated test suite\n"
                 "scripts\\reset_demo.ps1          restore the baseline lab"))

    add(("h1", "30. Future Improvements"))
    add(("bullets", [
        "Real protocol parsing (Modbus function-code allow-lists, read-only vs write policies).",
        "Time-bound policies and approval workflow for maintenance windows.",
        "Import/export of rule bases from common firewall formats for offline analysis.",
        "Continuous validation scheduler and drift alerts.",
    ]))

    add(("h1", "31. Conclusion"))
    add(("p", "OTShield shows end to end how segmentation intent can be modelled, enforced and verified with real, "
              "recorded TCP evidence on a standard Windows laptop. It is an educational engineering demonstration "
              "suitable for discussion of zones-and-conduits design, least privilege and policy validation."))
    add(("p", f"Environment: {platform.platform()} | Python {sys.version.split()[0]} | OTShield {__version__}"))
    return B, m
