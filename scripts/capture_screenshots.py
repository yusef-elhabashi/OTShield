"""Capture the portfolio screenshots from the RUNNING OTShield application (headless Edge, 1920x1080).

All data shown is produced by real actions performed through the UI during this script
(Run all scenarios, Run S01, Run S03, Run policy analysis). Writes screenshots/*.png.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
OUT = ROOT / "screenshots"
OUT.mkdir(exist_ok=True)
from otshield.utils.paths import load_lab_config  # noqa: E402

BASE = f"http://localhost:{load_lab_config()['dashboard_port']}"


def goto(pg, page, wait="text=OTShield"):
    pg.goto(f"{BASE}/?page={page}")
    pg.wait_for_selector(wait, timeout=60000)
    pg.wait_for_timeout(3000)


def shot(pg, name):
    pg.mouse.move(5, 1075)
    pg.wait_for_timeout(600)
    pg.screenshot(path=str(OUT / name))
    print("captured", name)


def scroll_main(pg, y):
    pg.evaluate("(y) => { const m = document.querySelector('section.stMain, [data-testid=\"stMain\"]'); "
                "if (m) m.scrollTo(0, y); else window.scrollTo(0, y); }", y)
    pg.wait_for_timeout(700)


def select_scenario(pg, sid):
    inp = pg.locator("[data-testid='stSelectbox'] input[role='combobox']").first
    inp.click()
    pg.keyboard.press("Control+A")
    pg.keyboard.type(f"{sid} -")
    pg.wait_for_timeout(500)
    pg.get_by_role("option", name=f"{sid} -").first.click()
    pg.wait_for_timeout(1500)
    if not inp.input_value().startswith(f"{sid} -"):
        raise RuntimeError(f"could not select {sid}: {inp.input_value()}")


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=True)
        pg = b.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)

        # --- real validation run through the UI
        goto(pg, "validation", "text=Run all scenarios")
        pg.get_by_role("button", name="Run all scenarios").click()
        pg.wait_for_selector("text=scenarios passed", timeout=120000)
        pg.wait_for_timeout(1500)
        shot(pg, "07_validation_lab.png")

        # --- analysis (baseline)
        goto(pg, "analysis", "text=Run policy analysis")
        pg.get_by_role("button", name="Run policy analysis").click()
        pg.wait_for_timeout(4000)

        goto(pg, "overview", "text=Blocked connections")
        pg.wait_for_timeout(2000)
        shot(pg, "01_overview.png")
        goto(pg, "topology", "text=Edges drawn")
        scroll_main(pg, 120)
        shot(pg, "02_topology.png")
        goto(pg, "zones", "text=Conduits")
        shot(pg, "03_zones_conduits.png")
        goto(pg, "assets", "text=Asset Inventory")
        shot(pg, "04_asset_inventory.png")
        goto(pg, "policies", "text=Policy Manager")
        shot(pg, "05_policy_manager.png")

        # --- allowed connection S01
        goto(pg, "validation", "text=Run all scenarios")
        select_scenario(pg, "S01")
        pg.get_by_role("button", name="Run scenario").click()
        pg.wait_for_selector("text=Destination reached", timeout=60000)
        pg.wait_for_timeout(2000)
        scroll_main(pg, 230)
        shot(pg, "08_allowed_connection.png")

        # --- blocked connection S03 + gateway decision
        select_scenario(pg, "S03")
        pg.get_by_role("button", name="Run scenario").click()
        pg.wait_for_selector("text=NO - no receipt", timeout=60000)
        pg.wait_for_timeout(2000)
        scroll_main(pg, 230)
        shot(pg, "09_blocked_connection.png")

        goto(pg, "logs", "text=Connection Logs")
        shot(pg, "11_connection_logs.png")
        # The newest record is the S03 denial: show its full decision record (matched rule + trace + receipts).
        scroll_main(pg, 5000)
        pg.wait_for_selector("text=Destination receipts for this request: 0", timeout=30000)
        shot(pg, "10_gateway_decision.png")

        # --- findings with the misconfiguration demonstration pack (restored afterwards)
        goto(pg, "settings", "text=Load misconfiguration pack")
        pg.get_by_role("button", name="Load misconfiguration pack").click()
        pg.wait_for_timeout(2500)
        goto(pg, "validation", "text=Run all scenarios")
        pg.get_by_role("button", name="Run all scenarios").click()
        pg.wait_for_selector("text=scenarios passed", timeout=120000)
        pg.wait_for_timeout(1500)
        scroll_main(pg, 260)
        shot(pg, "14_misconfig_caught_by_validation.png")
        goto(pg, "analysis", "text=Run policy analysis")
        pg.get_by_role("button", name="Run policy analysis").click()
        pg.wait_for_timeout(4500)
        shot(pg, "06_security_analysis.png")

        # --- restore the baseline and leave a clean, fully passing state
        goto(pg, "settings", "text=Load misconfiguration pack")
        pg.get_by_role("button", name="Restore baseline policies").last.click()
        pg.wait_for_timeout(2500)
        goto(pg, "validation", "text=Run all scenarios")
        pg.get_by_role("button", name="Run all scenarios").click()
        pg.wait_for_selector("text=14 / 14 scenarios passed", timeout=120000)
        goto(pg, "analysis", "text=Run policy analysis")
        pg.get_by_role("button", name="Run policy analysis").click()
        pg.wait_for_timeout(4000)
        goto(pg, "topology", "text=Edges drawn")
        scroll_main(pg, 120)
        shot(pg, "02_topology.png")

        # --- generate the technical report through the UI, then picture the real PDF and the real test report
        goto(pg, "reports", "text=Generate technical report")
        pg.get_by_role("button", name="Generate technical report").click()
        pg.wait_for_selector("text=Generated:", timeout=120000)
        pdf_preview(OUT / "12_pdf_report.png")
        test_results_page(b, OUT / "13_test_results.png")
        b.close()


def reports_only():
    """Rebuild the report and images 12 and 13 from the current results, without driving the dashboard."""
    from otshield.database import Database
    from otshield.reporting import generate_reports
    from otshield.utils.paths import DEFAULT_DB_PATH
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=True)
        test_results_page(b, OUT / "13_test_results.png")
        b.close()
    db = Database(DEFAULT_DB_PATH)
    generate_reports(db)
    pdf_preview(OUT / "12_pdf_report.png")
    print(generate_reports(db)["summary"])  # second pass so the report contains the refreshed image 12


def pdf_preview(out: Path):
    """Render three pages of the generated PDF side by side (cover, scenario results, findings)."""
    import pymupdf
    from PIL import Image
    doc = pymupdf.open(ROOT / "reports" / "OTShield_Technical_Report.pdf")

    def page_with(text):
        return next((i for i, pg in enumerate(doc) if i and text in pg.get_text()), 1)
    picks = [0, page_with("22. Actual Test Results"), page_with("25. Security Findings")]
    canvas = Image.new("RGB", (1920, 1080), (30, 36, 48))
    for n, i in enumerate(picks):
        pix = doc[i].get_pixmap(dpi=200)
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        im.thumbnail((600, 1000), Image.LANCZOS)
        canvas.paste(im, (30 + n * 630 + (600 - im.width) // 2, (1080 - im.height) // 2))
    canvas.save(out)
    print("captured", out.name, "pages", [i + 1 for i in picks], "of", len(doc))


def test_results_page(browser, out: Path):
    """Display reports/TEST_RESULTS.json + ACCEPTANCE_RESULTS.json (written by the real runs) in the browser."""
    import html
    import json
    t = json.loads((ROOT / "reports" / "TEST_RESULTS.json").read_text(encoding="utf-8"))
    a = json.loads((ROOT / "reports" / "ACCEPTANCE_RESULTS.json").read_text(encoding="utf-8"))

    def rows(items):
        return "".join(f"<tr><td>{html.escape(x)}</td><td class='{'ok' if ok else 'ko'}'>{'PASS' if ok else 'FAIL'}"
                       f"</td></tr>" for x, ok in items)
    tests = [(f"{c['classname'].split('.')[-1]}::{c['name']}"[:62], c["status"] == "passed") for c in t["cases"]]
    cut = (len(tests) + 2) // 3
    cols = "".join(f"<table>{rows(tests[i:i + cut])}</table>" for i in range(0, len(tests), cut))
    acc = rows([(f"{i['id']}  {i['description']}", i["result"] == "PASS") for i in a["items"]])
    layers = " · ".join(f"{k} {v['passed']}/{v['total']}" for k, v in t["by_layer"].items())
    pg = browser.new_page(viewport={"width": 1920, "height": 1080})
    pg.set_content(f"""<style>body{{background:#0b1220;color:#e5e7eb;font:15px Segoe UI;margin:34px 44px}}
      h1{{color:#f59e0b;margin:0 0 4px;font-size:34px}}h2{{font-size:20px;margin:0 0 8px}}p{{color:#94a3b8;margin:0 0 18px}}
      .g{{display:grid;grid-template-columns:3fr 1fr;gap:28px}}.c{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px}}
      table{{border-collapse:collapse;width:100%;align-self:start}}td{{padding:5px 6px;border-bottom:1px solid #1f2937;
      font-size:12px;overflow-wrap:anywhere}}td.ok{{color:#22c55e;font-weight:700}}td.ko{{color:#ef4444;font-weight:700}}</style>
      <h1>OTShield - automated test results</h1>
      <p>Source: reports/TEST_RESULTS.json ({t['timestamp']}, Python {t['python']}) and
      reports/ACCEPTANCE_RESULTS.json ({a['timestamp']})</p><div class=g>
      <div><h2>pytest: {t['passed']}/{t['total']} passed, {t['failed']} failed, {t['skipped']} skipped ({layers})</h2>
      <div class=c>{cols}</div></div>
      <div><h2>Acceptance: {a['passed']}/{a['total']} passed</h2><table>{acc}</table></div></div>""")
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(out))
    print("captured", out.name)


if __name__ == "__main__":
    t = time.time()
    reports_only() if "--reports-only" in sys.argv else main()
    print(f"done in {time.time() - t:.0f}s")
