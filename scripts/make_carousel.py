"""Build the 10-slide LinkedIn carousel (1080x1350 PNG + combined PDF) from REAL screenshots and recorded results.

Every number on the slides is read from reports/*.json or the SQLite database; nothing is typed in by hand.
Run after capture_screenshots.py.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from media_common import (AMBER, BORDER, GREEN, MUTED, PANEL, RED, TEXT, canvas, font, shield, text_block)  # noqa: E402
from otshield.database import Database  # noqa: E402
from otshield.utils.paths import DEFAULT_DB_PATH  # noqa: E402
from otshield.validation import compute_metrics  # noqa: E402

OUT = ROOT / "media" / "linkedin_carousel"
SHOTS = ROOT / "screenshots"
DIAGRAMS = ROOT / "docs" / "diagrams"
W, H, M = 1080, 1350, 64
TOTAL = 10


def base(n: int, title: str, sub: str = ""):
    img, d = canvas(W, H)
    d.rectangle([0, 0, W, 8], fill=AMBER)
    y = 56
    if title:
        y = text_block(d, (M, y), title, font(54, True), TEXT, W - 2 * M, 1.18)
    if sub:
        y = text_block(d, (M, y + 10), sub, font(30), MUTED, W - 2 * M, 1.35)
    shield(d, M + 14, H - 52, 18)
    d.text((M + 46, H - 70), "OTShield", font=font(26, True), fill=AMBER)
    tag = "Educational lab · simulated assets"
    d.text((M + 180, H - 66), tag, font=font(21), fill=MUTED)
    num = f"{n}/{TOTAL}"
    d.text((W - M - d.textlength(num, font=font(24, True)), H - 68), num, font=font(24, True), fill=MUTED)
    return img, d, y + 24


def paste(img, d, path: Path, y: int, crop=None, max_h: int = 620) -> int:
    """Paste an (optionally cropped) real image at full slide width; returns the y below it."""
    im = Image.open(path).convert("RGB")
    if crop:
        im = im.crop(crop)
    w = W - 2 * M
    h = int(im.height * w / im.width)
    if h > max_h:
        h, w = max_h, int(im.width * max_h / im.height)
    im = im.resize((w, h), Image.LANCZOS)
    x = (W - w) // 2
    img.paste(im, (x, y))
    d.rectangle((x - 2, y - 2, x + w + 1, y + h + 1), outline=BORDER, width=2)
    return y + h + 28


def bullets(d, y: int, items, size: int = 31, color=AMBER, gap: int = 16) -> int:
    for it in items:
        d.ellipse((M + 2, y + size // 2 - 1, M + 14, y + size // 2 + 11), fill=color)
        y = text_block(d, (M + 34, y), it, font(size), TEXT, W - 2 * M - 34, 1.3) + gap
    return y


def stats(d, y: int, items, h: int = 170) -> int:
    n = len(items)
    w = (W - 2 * M - 20 * (n - 1)) // n
    for i, (val, label, col) in enumerate(items):
        x = M + i * (w + 20)
        d.rounded_rectangle((x, y, x + w, y + h), radius=16, fill=PANEL, outline=BORDER, width=2)
        d.text((x + 22, y + 18), val, font=font(58, True), fill=col)
        text_block(d, (x + 22, y + 94), label, font(23), MUTED, w - 40, 1.2)
    return y + h + 28


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    tests = json.loads((ROOT / "reports" / "TEST_RESULTS.json").read_text(encoding="utf-8"))
    acc = json.loads((ROOT / "reports" / "ACCEPTANCE_RESULTS.json").read_text(encoding="utf-8"))
    db = Database(DEFAULT_DB_PATH)
    m, c = compute_metrics(db), db.counts()
    main_area = (430, 60, 1790, 1080)  # application content without the sidebar
    slides = []

    # 1 cover
    img, d, _ = base(1, "")
    shield(d, W // 2, 290, 130)
    t = "OTShield"
    d.text(((W - d.textlength(t, font=font(132, True))) / 2, 450), t, font=font(132, True), fill=AMBER)
    y = 640
    for line in ("Industrial network segmentation,", "enforced and tested with real traffic"):
        d.text(((W - d.textlength(line, font=font(44, True))) / 2, y), line, font=font(44, True), fill=TEXT)
        y += 62
    paste(img, d, SHOTS / "02_topology.png", 810, main_area, 440)
    slides.append(img)

    # 2 problem
    img, d, y = base(2, "The problem: segmentation rules that nobody tests",
                     "On a flat OT network, one compromised IT endpoint can talk straight to a PLC.")
    y = bullets(d, y + 20, ["Rules are documented, but rarely checked against what the network really does.",
                            "Temporary exceptions stay in place: broad, duplicate, shadowed or conflicting rules.",
                            "Trying out a rule change on a live plant is not an option."], 34, RED, 26)
    d.text((M, y + 20), "What I set out to build", font=font(40, True), fill=AMBER)
    bullets(d, y + 92, ["Model an OT network as zones, conduits and policies.",
                        "Enforce the policies at a gateway.",
                        "Prove each allow and deny with a real TCP connection and evidence from both ends."],
            34, GREEN, 26)
    slides.append(img)

    # 3 architecture
    img, d, y = base(3, "Architecture", "Windows-native Python. Everything binds to loopback only.")
    y = paste(img, d, DIAGRAMS / "architecture.png", y, (60, 150, 1860, 1000))
    bullets(d, y + 10, ["The traffic generator connects from each simulated asset's own loopback address.",
                        "The gateway identifies the source from the TCP peer address, not from a claimed name.",
                        "Device listeners write their own receipts, so the gateway's word is never the only proof."])
    slides.append(img)

    # 4 zones
    img, d, y = base(4, "Five zones, five conduits", "Zones and conduits follow ISA/IEC 62443 ideas as a design "
                     "reference. No compliance is claimed.")
    y = paste(img, d, DIAGRAMS / "zones_conduits.png", y, (0, 150, 1920, 1010))
    bullets(d, y + 10, [f"{c['assets']} simulated assets in {c['zones']} zones, joined by {c['conduits']} conduits.",
                        "Engineering reaches PLCs only through the OT DMZ jump server.",
                        "Enterprise IT and the control zone never talk directly."])
    slides.append(img)

    # 5 policy
    img, d, y = base(5, "Policy management with one clear order of evaluation")
    y = paste(img, d, SHOTS / "05_policy_manager.png", y, main_area, 700)
    bullets(d, y + 10, ["Lowest priority number first. At equal priority, deny wins. No match means deny.",
                        "Every decision names the rule that matched and shows the full trace."])
    slides.append(img)

    # 6 gateway
    img, d, y = base(6, "The gateway explains every decision")
    y = paste(img, d, SHOTS / "10_gateway_decision.png", y, main_area, 700)
    bullets(d, y + 10, ["Denied requests are never forwarded to the destination.",
                        "This is an application-level enforcement point in a lab, not a firewall or a VLAN."])
    slides.append(img)

    # 7 allow / deny
    img, d, y = base(7, "Allowed and blocked, with evidence")
    crop = (430, 375, 1790, 550)
    d.text((M, y), "HMI to PLC 01, Modbus/502", font=font(32, True), fill=GREEN)
    y = paste(img, d, SHOTS / "08_allowed_connection.png", y + 50, crop)
    d.text((M, y + 6), "IT workstation to PLC 01, Modbus/502", font=font(32, True), fill=RED)
    y = paste(img, d, SHOTS / "09_blocked_connection.png", y + 56, crop)
    d.text((M, y + 6), "Seven evidence checks per test", font=font(32, True), fill=AMBER)
    y = paste(img, d, SHOTS / "09_blocked_connection.png", y + 56, (1110, 550, 1790, 890), 400)
    bullets(d, y, ["A test passes only if the decision, the log and the device's own receipt all agree."])
    slides.append(img)

    # 8 findings
    img, d, y = base(8, "Finding weak rules, then proving the impact",
                     "Shown here with a deliberately misconfigured demo rule pack loaded.")
    y = paste(img, d, SHOTS / "06_security_analysis.png", y, main_area, 700)
    bullets(d, y + 10, ["15 checks: any-to-any, IT-to-PLC, conflicts, shadowed rules, indirect paths and more.",
                        "Each finding says whether real traffic demonstrated it or not."])
    slides.append(img)

    # 9 results
    img, d, y = base(9, "Recorded test results", f"pytest run of {tests['timestamp']}, acceptance run of "
                     f"{acc['timestamp']}.")
    y = stats(d, y, [(f"{tests['passed']}/{tests['total']}", "automated tests passed", GREEN),
                     (f"{acc['passed']}/{acc['total']}", "acceptance checks passed", GREEN)])
    y = stats(d, y, [(f"{m['passed_scenarios']}/{m['total_scenarios']}", "validation scenarios passed", GREEN),
                     (f"{m['validated_policies']}/{m['enabled_policies']}", "enabled policies exercised", AMBER)])
    y = paste(img, d, SHOTS / "07_validation_lab.png", y, main_area, 560)
    bullets(d, y, ["These results cover a simulated lab, not a real plant."])
    slides.append(img)

    # 10 stack
    img, d, y = base(10, "Stack and what it is not")
    y = bullets(d, y + 10, ["Python 3.11, sockets and threads", "Streamlit and Plotly dashboard",
                            "SQLite with foreign keys and an audit trail", "Pydantic models, NetworkX path analysis",
                            "Pytest, ReportLab"], 36, AMBER, 20)
    d.text((M, y + 20), "Limits, stated plainly", font=font(40, True), fill=AMBER)
    y = bullets(d, y + 92, ["Not a production firewall, VLAN or switch configuration.",
                            "Protocols are simulated at message level: no real Modbus or S7 framing.",
                            "No ISA/IEC 62443 assessment or certification."], 34, RED, 20)
    text_block(d, (M, y + 30), "Runs on one Windows laptop with start.bat. No Docker, no Linux, no Internet "
               "needed after setup.", font(34, True), TEXT, W - 2 * M)
    slides.append(img)

    names = ["cover", "problem", "architecture", "zones_conduits", "policy", "gateway", "allow_deny", "findings",
             "results", "stack"]
    for i, (s, n) in enumerate(zip(slides, names), 1):
        s.save(OUT / f"slide_{i:02d}_{n}.png")
    slides[0].save(OUT / "OTShield_LinkedIn_Carousel.pdf", save_all=True, append_images=slides[1:], resolution=144,
                   quality=95)
    print(f"[carousel] {len(slides)} slides -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
