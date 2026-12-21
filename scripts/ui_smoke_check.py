"""Visit every dashboard page in headless Edge and report Streamlit exceptions."""
import sys

from playwright.sync_api import sync_playwright

PAGES = ["overview", "demo", "topology", "zones", "assets", "policies", "analysis", "validation", "logs", "reports",
         "settings"]
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8501"

bad = 0
with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    pg = b.new_page(viewport={"width": 1600, "height": 1000})
    for name in PAGES:
        pg.goto(f"{BASE}/?page={name}")
        pg.wait_for_selector("text=OTShield", timeout=30000)
        pg.wait_for_timeout(3500)
        errs = pg.locator("[data-testid='stException']")
        n = errs.count()
        if n:
            bad += 1
            print(f"[FAIL] {name}: {errs.first.inner_text()[:800]}")
        else:
            print(f"[ OK ] {name}")
    b.close()
sys.exit(1 if bad else 0)
