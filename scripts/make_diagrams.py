"""Generate architecture and zones/conduits diagrams (PNG) + Mermaid sources into docs/diagrams/.

The zones/conduits diagram is drawn from the live SQLite database (zones, assets, conduits).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from media_common import (AMBER, BORDER, GREEN, MUTED, PANEL, RED, TEXT, ZONE_COLORS, arrow, box, brand_bar,  # noqa
                          canvas, font)
from otshield.database import Database  # noqa: E402
from otshield.utils.paths import DEFAULT_DB_PATH  # noqa: E402

OUT = ROOT / "docs" / "diagrams"
OUT.mkdir(parents=True, exist_ok=True)


def architecture():
    W, H = 1920, 1080
    img, d = canvas(W, H)
    d.text((80, 50), "OTShield - System Architecture", font=font(52, True), fill=TEXT)
    d.text((80, 120), "Windows-native Python  ·  loopback-only virtual lab  ·  every decision recorded in SQLite",
           font=font(26), fill=MUTED)
    B = {
        "dash": (80, 210, 520, 350), "val": (80, 420, 520, 560), "traffic": (80, 630, 520, 770),
        "peg": (740, 560, 1180, 840), "engine": (740, 210, 1180, 350), "analysis": (740, 400, 1100, 500),
        "db": (1400, 210, 1840, 470), "devices": (1400, 560, 1840, 840), "report": (80, 850, 520, 980),
    }
    box(d, B["dash"], "Streamlit Dashboard", "11 pages · guided demo · policy editor · localhost:8501")
    box(d, B["val"], "Security Validation Engine", "14 scenarios · 7 evidence checks per test")
    box(d, B["traffic"], "Traffic Generator", "real TCP from each asset's loopback alias (127.x.y.z)")
    box(d, B["peg"], "Policy Enforcement Gateway", "127.0.0.1:47100 · identifies source by TCP peer address · "
        "evaluates CURRENT policies · forwards ONLY if ALLOW · logs every decision + trace", color=AMBER)
    box(d, B["engine"], "Policy Engine", "priority → deny-overrides → default deny", color=(56, 189, 248))
    box(d, B["analysis"], "Misconfiguration Analyzer", "15 checks incl. NetworkX reachability", color=(56, 189, 248))
    box(d, B["db"], "SQLite (WAL, FK)", "zones · assets · conduits · policies · connection_attempts · "
        "policy_decisions · service_receipts · validation_results · findings · audit_logs", color=(167, 139, 250))
    box(d, B["devices"], "Simulated OT devices", "12 listeners on 127.0.0.1:472xx · PLC Modbus/502 · S7/102 · "
        "SCADA OPC-UA · HMI · Jump RDP/HTTPS · write their OWN receipts", color=GREEN)
    box(d, B["report"], "Reporting Engine", "Markdown + PDF from live data", color=(148, 163, 184))
    arrow(d, (300, 350), (300, 420), TEXT)
    arrow(d, (300, 560), (300, 630), TEXT)
    arrow(d, (520, 700), (740, 700), TEXT)
    d.text((540, 660), "connect request", font=font(18), fill=MUTED)
    arrow(d, (1140, 560), (1140, 350), (56, 189, 248))
    d.text((1150, 520), "evaluate", font=font(18), fill=MUTED)
    arrow(d, (1180, 650), (1400, 650), GREEN)
    d.text((1205, 610), "ALLOW → forward", font=font(20, True), fill=GREEN)
    d.line([(1180, 760), (1290, 760)], fill=RED, width=4)
    d.line([(1275, 745), (1305, 775)], fill=RED, width=5)
    d.line([(1305, 745), (1275, 775)], fill=RED, width=5)
    d.text((1192, 785), "DENY → not forwarded", font=font(18, True), fill=RED)
    arrow(d, (1180, 600), (1400, 440), (167, 139, 250))
    d.text((1255, 455), "attempt +", font=font(18), fill=MUTED)
    d.text((1255, 478), "decision", font=font(18), fill=MUTED)
    arrow(d, (1620, 560), (1620, 470), (167, 139, 250))
    d.text((1635, 500), "receipts", font=font(18), fill=MUTED)
    d.line([(300, 210), (300, 182), (1620, 182)], fill=(167, 139, 250), width=3)
    arrow(d, (1620, 182), (1620, 210), (167, 139, 250), width=3)
    d.text((1180, 152), "CRUD / results", font=font(18), fill=MUTED)
    arrow(d, (1100, 450), (1400, 380), (167, 139, 250), width=3)
    arrow(d, (300, 770), (300, 850), (148, 163, 184), width=3)
    brand_bar(d, W, H)
    img.save(OUT / "architecture.png")
    return OUT / "architecture.png"


def zones_conduits(db: Database):
    W, H = 1920, 1080
    img, d = canvas(W, H)
    d.text((80, 40), "Security Zones & Conduits (live from the database)", font=font(46, True), fill=TEXT)
    d.text((80, 104), "Assets → Zones → Conduits → Policies   ·   design reference: ISA/IEC 62443 zones & conduits "
           "(no compliance claimed)", font=font(23), fill=MUTED)
    zones = {z["zone_id"]: z for z in db.list_zones()}
    assets = db.list_assets()
    rect = {"Z1-ENT": (180, 170, 1300, 330), "Z2-DMZ": (180, 390, 1300, 550), "Z3-SCADA": (180, 610, 900, 770),
            "Z5-ENG": (980, 610, 1300, 770), "Z4-CTRL": (180, 830, 1300, 990)}
    for zid, r in rect.items():
        z = zones.get(zid)
        if not z:
            continue
        col = ZONE_COLORS.get(z["zone_type"], (100, 116, 139))
        d.rounded_rectangle(r, radius=16, fill=tuple(int(c * 0.16) + 10 for c in col), outline=col, width=3)
        d.text((r[0] + 18, r[1] + 10), "Engineering" if zid == "Z5-ENG" else z["name"], font=font(26, True), fill=col)
        d.text((r[0] + 18, r[1] + 44), f"{zid} · {z['purdue_level']} · SL-T {z['security_level_target']}",
               font=font(17), fill=MUTED)
        za = [a for a in assets if a["zone_id"] == zid]
        for i, a in enumerate(za):
            x = r[0] + 30 + i * 260 if zid not in ("Z5-ENG",) else r[0] + 30
            if zid == "Z1-ENT" or zid == "Z2-DMZ" or zid == "Z4-CTRL":
                x = r[0] + 330 + i * 330
            if zid == "Z3-SCADA":
                x = r[0] + 30 + i * 330
            bw = 270 if zid == "Z5-ENG" else 290
            d.rounded_rectangle((x, r[1] + 78, x + bw, r[1] + 145), radius=10, fill=PANEL, outline=BORDER, width=2)
            d.text((x + 12, r[1] + 84), a["asset_id"], font=font(20, True), fill=TEXT)
            svc = ", ".join(f"{s['service_name']}/{s['logical_port']}" for s in a["services"])
            d.text((x + 12, r[1] + 112), svc[:34], font=font(15), fill=MUTED)
    # conduits panel
    cx = 1370
    d.text((cx, 170), "Conduits (permitted services)", font=font(28, True), fill=AMBER)
    y = 220
    for c in db.list_conduits():
        d.rounded_rectangle((cx, y, 1850, y + 118), radius=12, fill=PANEL, outline=BORDER, width=2)
        d.text((cx + 16, y + 10), c["conduit_id"], font=font(22, True), fill=TEXT)
        d.text((cx + 16, y + 42), f"{c['source_zone']} → {c['dest_zone']}   {', '.join(c['permitted_services'])}",
               font=font(20, True), fill=GREEN)
        d.text((cx + 16, y + 76), c["name"][:46], font=font(17), fill=MUTED)
        y += 134
    # conduit arrows on the left margin
    def mid_y(zid):
        r = rect[zid]
        return (r[1] + r[3]) // 2
    arrow(d, (150, mid_y("Z1-ENT")), (150, mid_y("Z2-DMZ")), GREEN, 5)
    d.text((40, (mid_y("Z1-ENT") + mid_y("Z2-DMZ")) // 2 - 12), "TCP/443", font=font(18, True), fill=GREEN)
    arrow(d, (110, mid_y("Z2-DMZ")), (110, mid_y("Z4-CTRL")), GREEN, 5)
    d.text((14, mid_y("Z3-SCADA") + 20), "TCP/102", font=font(18, True), fill=GREEN)
    arrow(d, (160, mid_y("Z3-SCADA")), (160, mid_y("Z4-CTRL")), GREEN, 5)
    d.text((166, mid_y("Z3-SCADA") + 108), "TCP/502", font=font(18, True), fill=GREEN)
    arrow(d, (1140, 610), (1140, 550), GREEN, 5)
    d.text((1150, 565), "TCP/3389", font=font(18, True), fill=GREEN)
    arrow(d, (600, 610), (600, 550), GREEN, 5)
    d.text((610, 565), "TCP/443 (historian)", font=font(18, True), fill=GREEN)
    d.line([(1320, 250), (1320, 900)], fill=RED, width=3)
    d.text((1338, 900), "Enterprise ↔ Control: DENY", font=font(19, True), fill=RED)
    d.text((1338, 930), "Engineering → Control (direct): DENY", font=font(19, True), fill=RED)
    d.text((1338, 960), "Unknown assets / no match: DENY", font=font(19, True), fill=RED)
    brand_bar(d, W, H)
    img.save(OUT / "zones_conduits.png")
    return OUT / "zones_conduits.png"


MERMAID_ARCH = """flowchart LR
  UI[Streamlit Dashboard] --> VE[Validation Engine]
  VE --> TG[Traffic Generator<br/>bind 127.x alias]
  TG -- real TCP --> PEG{{Policy Enforcement Gateway<br/>127.0.0.1:47100}}
  PEG -- evaluate --> PE[Policy Engine<br/>priority / deny-overrides / default deny]
  PEG -- ALLOW: forward --> DEV[Simulated device listeners<br/>127.0.0.1:472xx]
  PEG -. DENY: never connects .-> DEV
  PEG -- attempt + decision + trace --> DB[(SQLite)]
  DEV -- own receipts --> DB
  VE -- evidence checks --> DB
  AN[Misconfiguration Analyzer] --> DB
  RP[Reporting Engine] --> DB
"""

MERMAID_ZONES = """flowchart TB
  subgraph Z1[Z1 Enterprise IT - L4]
    IT[IT-WS-01]; EC[ENT-CLIENT-01]
  end
  subgraph Z2[Z2 OT DMZ - L3.5]
    JS[DMZ-JUMP-01]; DS[DMZ-SVC-01]
  end
  subgraph Z3[Z3 SCADA / Supervisory - L2]
    SC[SCADA-SRV-01]; HMI[HMI-01]
  end
  subgraph Z5[Z5 Engineering]
    EW[ENG-WS-01]
  end
  subgraph Z4[Z4 Industrial Control - L1]
    P1[PLC-01]; P2[PLC-02]
  end
  IT -- C-ENT-DMZ TCP/443 --> JS
  EW -- C-ENG-DMZ TCP/3389 --> JS
  JS -- C-DMZ-CTRL TCP/102 --> P1
  HMI -- C-SCADA-CTRL TCP/502 --> P1
  SC -- C-SCADA-CTRL TCP/502 --> P1
  SC -- C-SCADA-CTRL TCP/502 --> P2
  SC -- C-SCADA-DMZ TCP/443 --> DS
  IT -. DENY P-030 .-x P1
  P1 -. DENY P-031 .-x IT
  EW -. DENY P-032 .-x P1
"""


if __name__ == "__main__":
    print(architecture())
    print(zones_conduits(Database(DEFAULT_DB_PATH)))
    (OUT / "architecture.mmd").write_text(MERMAID_ARCH, encoding="utf-8")
    (OUT / "zones_conduits.mmd").write_text(MERMAID_ZONES, encoding="utf-8")
    print("mermaid sources written")
