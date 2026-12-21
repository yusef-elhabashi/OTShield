"""Run the pytest suite and write reports/TEST_REPORT.md + reports/TEST_RESULTS.json from the JUnit XML.

Numbers come exclusively from the executed run.
"""
from __future__ import annotations

import json
import platform
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
REPORTS.mkdir(exist_ok=True)
XML = REPORTS / "junit.xml"


def main() -> int:
    started = datetime.now()
    cmd = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", f"--junitxml={XML}", "-q", "tests"]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    print(proc.stdout[-3000:])
    if proc.returncode not in (0, 1):
        print(proc.stderr[-3000:])
    tree = ET.parse(XML)
    cases = []
    for tc in tree.iter("testcase"):
        status, detail = "passed", ""
        for tag in ("failure", "error", "skipped"):
            el = tc.find(tag)
            if el is not None:
                status = {"failure": "failed", "error": "error", "skipped": "skipped"}[tag]
                detail = (el.get("message") or "")[:500] + ("\n" + (el.text or "")[:1500] if tag != "skipped" else "")
        cls = tc.get("classname", "")
        layer = "unit" if ".unit." in f".{cls}." else "integration" if ".integration." in f".{cls}." else \
            "end_to_end" if ".end_to_end." in f".{cls}." else "other"
        cases.append({"name": tc.get("name"), "classname": cls, "layer": layer, "time_s": float(tc.get("time", 0)),
                      "status": status, "detail": detail})
    total = len(cases)
    passed = sum(c["status"] == "passed" for c in cases)
    failed = sum(c["status"] in ("failed", "error") for c in cases)
    skipped = sum(c["status"] == "skipped" for c in cases)
    executed = total - skipped
    summary = {
        "timestamp": started.strftime("%Y-%m-%d %H:%M:%S"),
        "duration_s": round((datetime.now() - started).total_seconds(), 1),
        "python": sys.version.split()[0], "platform": platform.platform(),
        "total": total, "passed": passed, "failed": failed, "skipped": skipped,
        "pass_percentage": round(100 * passed / executed, 1) if executed else 0.0,
        "by_layer": {l: {"total": sum(c["layer"] == l for c in cases),
                         "passed": sum(c["layer"] == l and c["status"] == "passed" for c in cases)}
                     for l in ("unit", "integration", "end_to_end")},
        "pytest_exit_code": proc.returncode,
        "cases": cases,
    }
    (REPORTS / "TEST_RESULTS.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    lines = [
        "# OTShield - Automated Test Report", "",
        f"*Generated from an actual pytest execution on {summary['timestamp']} "
        f"({summary['duration_s']} s, Python {summary['python']}, {summary['platform']}).*", "",
        "| Metric | Value |", "|---|---|",
        f"| Total tests | {total} |", f"| Passed | {passed} |", f"| Failed / errors | {failed} |",
        f"| Skipped | {skipped} |", f"| Pass percentage (of executed) | {summary['pass_percentage']}% |",
        f"| pytest exit code | {proc.returncode} |", "",
        "## Results by layer", "", "| Layer | Passed / Total |", "|---|---|",
    ]
    for l, v in summary["by_layer"].items():
        lines.append(f"| {l} | {v['passed']} / {v['total']} |")
    lines += ["", "## Failed tests", ""]
    fails = [c for c in cases if c["status"] in ("failed", "error")]
    lines += [f"- `{c['classname']}::{c['name']}`\n\n```\n{c['detail']}\n```" for c in fails] or ["None."]
    lines += ["", "## All test cases", "", "| Layer | Test | Status | Time (s) |", "|---|---|---|---|"]
    lines += [f"| {c['layer']} | `{c['classname'].split('.')[-1]}::{c['name']}` | {c['status'].upper()} | {c['time_s']:.2f} |"
              for c in cases]
    lines += ["", "## Known limitations", "",
              "- Tests exercise the application-level gateway on loopback; they do not test real network devices, "
              "VLANs or Windows Firewall.",
              "- Industrial protocols are simulated at message level (no real Modbus/S7 framing).",
              "- Integration tests use ephemeral loopback ports so they can run while the dashboard lab is running.", ""]
    (REPORTS / "TEST_REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"[tests] {passed}/{total} passed, {failed} failed, {skipped} skipped -> reports/TEST_REPORT.md")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
