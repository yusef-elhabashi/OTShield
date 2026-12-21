"""Full project acceptance test (26 items) against the REAL application.

Starts OTShield through its normal startup script (start.bat), exercises the
running lab/gateway/dashboard, shuts down through `run.py --stop`, and verifies
demo reset. Writes reports/END_TO_END_TEST_REPORT.md, reports/ACCEPTANCE_RESULTS.json
and reports/VALIDATION_RESULTS.csv. Nothing is recorded as PASS unless it was observed.
"""
from __future__ import annotations

import csv
import json
import socket
import subprocess
import sys
import time
import traceback
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from otshield.analysis import run_analysis  # noqa: E402
from otshield.core import baseline  # noqa: E402
from otshield.core.seed import load_misconfig_pack, restore_baseline_policies  # noqa: E402
from otshield.dashboard.topology import build_topology  # noqa: E402
from otshield.database import Database  # noqa: E402
from otshield.reporting import generate_reports  # noqa: E402
from otshield.utils.paths import DEFAULT_DB_PATH, REPORTS_DIR, load_lab_config  # noqa: E402
from otshield.validation import ValidationEngine  # noqa: E402
from otshield.virtual_lab import control  # noqa: E402

PY = str(ROOT / ".venv" / "Scripts" / "python.exe")
BASE = f"http://localhost:{load_lab_config()['dashboard_port']}"
results = []
ctx: dict = {}


def record(tid, desc, expected, fn):
    ts = datetime.now().isoformat(timespec="seconds")
    try:
        ok, actual, evidence = fn()
    except Exception as e:  # recorded as FAIL with the error
        ok, actual, evidence = False, f"ERROR {type(e).__name__}: {e}", traceback.format_exc(limit=2)[-400:]
    results.append({"id": tid, "description": desc, "expected": expected, "actual": str(actual),
                    "result": "PASS" if ok else "FAIL", "evidence": str(evidence), "timestamp": ts})
    print(f"[{'PASS' if ok else 'FAIL'}] {tid} {desc} -> {actual}")


def http_ok(url, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=3) as r:
                if r.status == 200:
                    return True
        except OSError:
            time.sleep(1)
    return False


def scenario_item(sid):
    def fn():
        r = ctx["engine"].run_scenario(sid, triggered_by="acceptance")
        ctx.setdefault("runs", []).append(r)
        rc = ctx["db"].get_receipts(r["request_id"])
        ok = bool(r["passed"])
        return ok, (f"{r['actual_action']} via {r['matched_policy'] or 'DEFAULT'}; destination receipts={len(rc)}; "
                    f"{'PASS' if ok else 'FAIL'}"), f"request {r['request_id']} / validation_results.id={r['id']}"
    return fn


def main() -> int:
    # Clean baseline first (the reset itself is verified again in item 26).
    subprocess.run([PY, "run.py", "--stop"], cwd=ROOT, capture_output=True)
    subprocess.run([PY, "run.py", "--reset"], cwd=ROOT, capture_output=True, text=True)

    log = open(ROOT / "logs" / "acceptance_app.log", "w", encoding="utf-8")
    app = subprocess.Popen(["cmd", "/c", str(ROOT / "start.bat"), "--no-browser"], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                           creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    ctx["app"] = app

    record("AT-01", "Application starts successfully (start.bat)", f"Dashboard HTTP 200 on {BASE} and lab ping OK",
           lambda: (lambda ok: (ok, "dashboard + lab up" if ok else "not reachable", BASE))(
               http_ok(BASE, 90) and control.is_running()))
    st = control.read_state() or {}
    db = Database(DEFAULT_DB_PATH)
    ctx["db"] = db
    ctx["engine"] = ValidationEngine(db, st.get("gateway_port", 47100))

    record("AT-02", "Database initializes correctly", "schema v1, foreign keys on",
           lambda: (db.schema_version() == 1 and db.query_one("PRAGMA foreign_keys")["foreign_keys"] == 1,
                    f"schema v{db.schema_version()}", str(db.path)))
    record("AT-03", "Baseline zones load", "5 zones",
           lambda: (len(db.list_zones()) == 5, f"{len(db.list_zones())} zones",
                    ", ".join(z["zone_id"] for z in db.list_zones())))
    record("AT-04", "Baseline assets load", "9 simulated assets",
           lambda: (len(db.list_assets()) == 9, f"{len(db.list_assets())} assets",
                    ", ".join(a["asset_id"] for a in db.list_assets())))

    def topo():
        fig, info = build_topology(db)
        ok = info["edges"] >= len(baseline.EXPECTED_RELATIONSHIPS) and len(fig.data) > 5
        return ok, f"{info['edges']} edges, {len(fig.data)} traces", json.dumps(info["kinds"])
    record("AT-05", "Topology is generated correctly", ">= 7 policy edges derived from DB", topo)
    record("AT-06", "Policies load correctly", f"{len(baseline.POLICIES)} baseline policies",
           lambda: (len(db.list_policies()) == len(baseline.POLICIES), f"{len(db.list_policies())} policies",
                    ", ".join(p.policy_id for p in db.list_policies())))
    record("AT-07", "Gateway starts correctly", "admin ping OK on 127.0.0.1",
           lambda: (lambda p: (bool(p and p["status"] == "ok"), f"gateway 127.0.0.1:{st.get('gateway_port')}",
                               json.dumps(p.get("stats") if p else None)))(control.ping()))

    def services():
        svc = db.list_services()
        up = 0
        for s in svc:
            try:
                with socket.create_connection(("127.0.0.1", int(s["local_port"])), timeout=2):
                    up += 1
            except (OSError, TypeError):
                pass
        return up == len(svc) == 12, f"{up}/{len(svc)} device listeners accepting on 127.0.0.1", \
            ", ".join(f"{s['asset_id']}:{s['logical_port']}->{s['local_port']}" for s in svc)
    record("AT-08", "Virtual services start correctly", "12/12 listeners reachable", services)

    record("AT-09", "Authorized HMI-to-PLC traffic succeeds", "ALLOW via P-010, PLC receipt", scenario_item("S01"))
    record("AT-10", "Authorized SCADA-to-PLC traffic succeeds", "ALLOW via P-012, PLC receipt", scenario_item("S02"))
    record("AT-11", "Unauthorized IT-to-PLC traffic is denied", "DENY via P-030, no receipt", scenario_item("S03"))
    record("AT-12", "Unauthorized PLC-to-IT traffic is denied", "DENY via P-031, no receipt", scenario_item("S04"))
    record("AT-13", "Direct Engineering-to-PLC traffic is denied", "DENY via P-032, no receipt", scenario_item("S05"))
    record("AT-14", "Authorized Engineering-to-DMZ traffic succeeds", "ALLOW via P-021, receipt", scenario_item("S06"))
    record("AT-15", "Unknown asset traffic is denied", "DENY via P-001, source UNKNOWN", scenario_item("S07"))
    record("AT-16", "Wrong service or port is denied", "DENY (default), no receipt", scenario_item("S08"))
    record("AT-17", "Default-deny behavior works", "DENY with no matching rule", scenario_item("S09"))

    def s10():
        r = ctx["engine"].run_scenario("S10", triggered_by="acceptance")
        ctx.setdefault("runs", []).append(r)
        seq = " -> ".join(f"{p['phase']}:{p['actual_action']}" for p in r["phases"])
        return bool(r["passed"]) and [p["actual_action"] for p in r["phases"]] == ["ALLOW", "DENY", "ALLOW"], seq, \
            f"run {r['run_id']}"
    record("AT-18", "Policy changes affect actual test results", "ALLOW -> DENY (P-010 disabled) -> ALLOW (restored)", s10)
    for sid in ("S11", "S12", "S13", "S14"):
        ctx["runs"].append(ctx["engine"].run_scenario(sid, triggered_by="acceptance"))

    with open(REPORTS_DIR / "VALIDATION_RESULTS.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["scenario_id", "scenario", "source", "destination", "service", "port", "expected", "actual",
                    "expected_reach", "actual_reach", "matched_policy", "passed", "request_id", "timestamp"])
        for r in sorted(ctx["runs"], key=lambda r: r["scenario_id"]):
            w.writerow([r["scenario_id"], r["scenario_name"], r["source_asset"], r["dest_asset"], r["service_name"],
                        r["dest_port"], r["expected_action"], r["actual_action"], bool(r["expected_reach"]),
                        bool(r["actual_reach"]), r["matched_policy"] or "DEFAULT", bool(r["passed"]), r["request_id"],
                        r["timestamp"]])

    def misconfig(check):
        def fn():
            load_misconfig_pack(db, actor="acceptance")
            f = [x for x in run_analysis(db) if x["check_id"] == check]
            restore_baseline_policies(db, actor="acceptance")
            run_analysis(db)
            return bool(f), f"{len(f)} {check} finding(s): " + "; ".join(str(x["affected_policies"]) for x in f), \
                "misconfiguration pack loaded, analysed, baseline restored"
        return fn
    record("AT-19", "Policy conflict detection works", "CONFLICT finding for P-012/P-903", misconfig("CONFLICT"))
    record("AT-20", "Shadowed rule detection works", "SHADOWED finding for P-904 (by P-030)", misconfig("SHADOWED"))

    def logged():
        a = db.query_one("SELECT COUNT(*) n FROM connection_attempts")["n"]
        d = db.query_one("SELECT COUNT(*) n FROM policy_decisions")["n"]
        orphan = db.query_one("SELECT COUNT(*) n FROM connection_attempts c LEFT JOIN policy_decisions p "
                              "ON p.request_id=c.request_id WHERE p.id IS NULL")["n"]
        return a > 0 and a == d and orphan == 0, f"{a} attempts, {d} decision records, {orphan} without decision", \
            "connection_attempts JOIN policy_decisions"
    record("AT-21", "All decisions are logged", "every attempt has a decision record", logged)

    def persisted():
        d2 = Database(DEFAULT_DB_PATH)
        n = d2.query_one("SELECT COUNT(*) n FROM validation_results")["n"]
        ok_n = d2.query_one("SELECT COUNT(*) n FROM validation_results WHERE passed=1 AND request_id IS NOT NULL")["n"]
        return n >= 16 and ok_n == n, f"{n} validation_results rows ({ok_n} passing) read from a fresh connection", \
            str(DEFAULT_DB_PATH)
    record("AT-22", "All validation results are persisted", ">= 16 passing rows (13 single + 3 S10 phases)", persisted)

    def dashboard():
        from playwright.sync_api import sync_playwright
        blocked = db.query_one("SELECT COUNT(*) n FROM connection_attempts WHERE decision='DENY'")["n"]
        with sync_playwright() as p:
            b = p.chromium.launch(channel="msedge", headless=True)
            pg = b.new_page(viewport={"width": 1600, "height": 1000})
            pg.goto(f"{BASE}/?page=overview")
            pg.wait_for_selector("text=Blocked connections", timeout=60000)
            pg.wait_for_timeout(2500)
            metric = pg.locator("[data-testid='stMetric']", has_text="Blocked connections").inner_text()
            pg.goto(f"{BASE}/?page=logs")
            pg.wait_for_selector("text=Connection Logs", timeout=60000)
            pg.wait_for_timeout(2500)
            logs_txt = pg.locator("[data-testid='stCaptionContainer']", has_text="records").first.inner_text()
            b.close()
        shown = int(metric.split()[-1])
        return shown == blocked, f"Overview shows {shown} blocked (DB: {blocked}); logs page: '{logs_txt[:60]}'", \
            f"headless Edge against {BASE}"
    record("AT-23", "Dashboard displays actual results", "dashboard value == database value", dashboard)

    def report():
        r = generate_reports(db)
        pdf = Path(r["pdf"]).read_bytes()
        return pdf[:4] == b"%PDF" and len(pdf) > 20000, f"{len(pdf)} bytes PDF; {r['summary']}", r["pdf"]
    record("AT-24", "PDF report generation works", "valid PDF with live results", report)

    def shutdown():
        out = subprocess.run([PY, "run.py", "--stop"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        time.sleep(3)
        lab_down = not control.port_in_use(st["gateway_port"])
        try:
            urllib.request.urlopen(BASE, timeout=2)
            dash_down = False
        except OSError:
            dash_down = True
        try:
            app.wait(timeout=15)
        except subprocess.TimeoutExpired:
            pass
        return lab_down and dash_down, f"lab stopped={lab_down}, dashboard stopped={dash_down}", out.replace("\n", " | ")
    record("AT-25", "Application can shut down cleanly", "lab and dashboard ports closed", shutdown)

    def reset():
        load_misconfig_pack(db, actor="acceptance")
        out = subprocess.run([PY, "run.py", "--reset"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        ids = {p.policy_id for p in Database(DEFAULT_DB_PATH).list_policies()}
        vr = Database(DEFAULT_DB_PATH).query_one("SELECT COUNT(*) n FROM validation_results")["n"]
        ok = ids == {p.policy_id for p in baseline.POLICIES} and vr == 0
        return ok, f"{len(ids)} baseline policies, {vr} results after reset", out.splitlines()[-1][:200]
    record("AT-26", "Demo reset restores the baseline configuration", "baseline policies only, results cleared", reset)

    passed = sum(r["result"] == "PASS" for r in results)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    (REPORTS_DIR / "ACCEPTANCE_RESULTS.json").write_text(json.dumps({"timestamp": stamp, "total": len(results),
                                                                     "passed": passed, "items": results}, indent=2),
                                                         encoding="utf-8")
    md = ["# OTShield - End-to-End Acceptance Test Report", "",
          f"*Executed {stamp} against the real application started with `start.bat` (Streamlit dashboard + lab "
          f"process + gateway on 127.0.0.1). Every result below was observed during this run.*", "",
          f"**Result: {passed} / {len(results)} acceptance items passed.**", "",
          "| ID | Test | Expected | Actual | Result | Evidence | Timestamp |", "|---|---|---|---|---|---|---|"]
    for r in results:
        md.append("| " + " | ".join(str(r[k]).replace("|", "/").replace("\n", " ")[:220] for k in
                                    ("id", "description", "expected", "actual", "result", "evidence", "timestamp")) + " |")
    md += ["", "## Notes", "",
           "- Scenario traffic consists of real TCP connections from each asset's loopback alias to the gateway; "
           "destination reachability is proven by receipts written by the destination listener itself.",
           "- AT-19/AT-20 temporarily load the misconfiguration demonstration pack and restore the baseline afterwards.",
           "- AT-26 leaves the database in the baseline state (validation results cleared, backup taken first).",
           "- Detailed per-scenario results: `reports/VALIDATION_RESULTS.csv`.", ""]
    (REPORTS_DIR / "END_TO_END_TEST_REPORT.md").write_text("\n".join(md), encoding="utf-8")
    print(f"[acceptance] {passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
