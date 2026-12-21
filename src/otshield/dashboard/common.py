"""Shared dashboard helpers: cached DB, lab status, styling."""
from __future__ import annotations

import streamlit as st

from ..core.seed import init_database
from ..database import Database
from ..utils.paths import DEFAULT_DB_PATH, ensure_dirs, load_lab_config
from ..virtual_lab import control

CSS = """
<style>
:root { --amber:#f59e0b; --panel:#111827; --border:#1f2937; }
.block-container { padding-top: 3.2rem; padding-bottom: 2rem; max-width: 1500px; }
h1, h2, h3 { letter-spacing: .2px; }
.ots-header { display:flex; align-items:center; gap:14px; border-bottom:1px solid var(--border); padding-bottom:10px;
  margin-bottom:14px; }
.ots-header .t { font-size:1.6rem; font-weight:700; color:#f8fafc; }
.ots-header .s { color:#94a3b8; font-size:.92rem; }
.ots-badge { display:inline-block; padding:2px 10px; border-radius:999px; font-size:.78rem; font-weight:600;
  border:1px solid; margin-right:6px; }
.ots-allow { color:#22c55e; border-color:#22c55e55; background:#22c55e14; }
.ots-deny { color:#ef4444; border-color:#ef444455; background:#ef444414; }
.ots-warn { color:#f59e0b; border-color:#f59e0b55; background:#f59e0b14; }
.ots-info { color:#38bdf8; border-color:#38bdf855; background:#38bdf814; }
.ots-sim { color:#a78bfa; border-color:#a78bfa55; background:#a78bfa14; }
div[data-testid="stMetric"] { background: var(--panel); border:1px solid var(--border); border-radius:10px;
  padding:12px 14px; }
div[data-testid="stMetricLabel"] p { color:#94a3b8 !important; font-size:.8rem; text-transform:uppercase;
  letter-spacing:.6px; }
.ots-card { background: var(--panel); border:1px solid var(--border); border-radius:12px; padding:16px 18px;
  margin-bottom:10px; }
.ots-big { font-size:2.0rem; font-weight:800; }
.ots-muted { color:#94a3b8; font-size:.86rem; }
.ots-step { border-left:3px solid var(--amber); padding:4px 12px; margin:6px 0 10px 0; }
</style>
"""


@st.cache_resource
def get_db() -> Database:
    ensure_dirs()
    db = Database(DEFAULT_DB_PATH)
    init_database(db)
    return db


def lab_state() -> dict:
    st_ = control.read_state()
    port = st_["gateway_port"] if st_ else load_lab_config()["gateway_port"]
    ping = control.ping(port)
    return {"running": control.is_running(), "port": port, "ping": ping, "state": st_}


def ensure_lab() -> dict:
    s = lab_state()
    if not s["running"]:
        r = control.start_lab()
        s = lab_state()
        s["start_result"] = r
    return s


def header(title: str, subtitle: str = ""):
    st.markdown(f"<div class='ots-header'><div><div class='t'>{title}</div><div class='s'>{subtitle}</div></div></div>",
                unsafe_allow_html=True)


def badge(text: str, kind: str = "info") -> str:
    return f"<span class='ots-badge ots-{kind}'>{text}</span>"


def decision_badge(action: str | None) -> str:
    if action == "ALLOW":
        return badge("ALLOW", "allow")
    if action == "DENY":
        return badge("DENY", "deny")
    return badge(str(action), "warn")


SEV_COLORS = {"Critical": "#dc2626", "High": "#f97316", "Medium": "#f59e0b", "Low": "#38bdf8", "Info": "#94a3b8"}
