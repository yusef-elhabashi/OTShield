"""OTShield Streamlit dashboard. Run via run.py (adds src/ to sys.path)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parents[2]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

import pandas as pd  # noqa: E402
import plotly.express as px  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from otshield import __version__  # noqa: E402
from otshield.analysis import SEVERITY_ORDER, run_analysis  # noqa: E402
from otshield.core import baseline  # noqa: E402
from otshield.core.seed import load_misconfig_pack, reset_demo, restore_baseline_policies  # noqa: E402
from otshield.dashboard.common import (CSS, SEV_COLORS, badge, decision_badge, ensure_lab, get_db,  # noqa: E402
                                       header, lab_state)
from otshield.dashboard.topology import build_topology  # noqa: E402
from otshield.database import IntegrityError  # noqa: E402
from otshield.models import ANY, UNKNOWN, Action, Asset, Conduit, ConnectionRequest, Policy, ServiceDef, Zone  # noqa: E402
from otshield.policies import PolicyEngine  # noqa: E402
from otshield.reporting import generate_reports  # noqa: E402
from otshield.utils.paths import BACKUP_DIR, LOG_DIR, REPORTS_DIR, load_lab_config  # noqa: E402
from otshield.validation import ValidationEngine, compute_metrics  # noqa: E402
from otshield.validation.metrics import METRIC_DEFINITIONS  # noqa: E402
from otshield.virtual_lab import control  # noqa: E402

st.set_page_config(page_title="OTShield", page_icon="🛡️", layout="wide", initial_sidebar_state="expanded")
st.markdown(CSS, unsafe_allow_html=True)

PAGES = {
    "overview": "Overview",
    "demo": "Guided Demo",
    "topology": "Network Topology",
    "zones": "Security Zones",
    "assets": "Asset Inventory",
    "policies": "Policy Manager",
    "analysis": "Security Analysis",
    "validation": "Validation Lab",
    "logs": "Connection Logs",
    "reports": "Reports",
    "settings": "Settings",
}
ICONS = {"overview": "📊", "demo": "🧭", "topology": "🕸️", "zones": "🧱", "assets": "🏭", "policies": "📜",
         "analysis": "🔍", "validation": "🧪", "logs": "📡", "reports": "📄", "settings": "⚙️"}

# Restricted mode for shared demos: no editing, no settings, no local paths (see docs/portfolio/demo).
PUBLIC = os.environ.get("OTSHIELD_PUBLIC_DEMO") == "1"
if PUBLIC:
    PAGES.pop("settings")

db = get_db()


def read_only_here() -> bool:
    """In public mode, tell the visitor that editing is off; callers then skip their edit controls."""
    if PUBLIC:
        st.info("Public demo: this page is read-only. The full version, with editing, runs locally.")
    return PUBLIC


def engine() -> ValidationEngine | None:
    s = lab_state()
    if not s["running"]:
        return None
    return ValidationEngine(db, s["port"], use_aliases=bool(load_lab_config()["use_loopback_source_aliases"]))


def df(rows, cols=None) -> pd.DataFrame:
    d = pd.DataFrame(rows)
    if cols and not d.empty:
        d = d[[c for c in cols if c in d.columns]]
    return d


def asset_ids():
    return [a["asset_id"] for a in db.list_assets()]


def zone_ids():
    return [z["zone_id"] for z in db.list_zones()]


# --------------------------------------------------------------------------- sidebar
qp = st.query_params.get("page", "overview")
if qp not in PAGES:
    qp = "overview"
with st.sidebar:
    st.markdown("<div style='font-size:1.5rem;font-weight:800;color:#f59e0b'>🛡️ OTShield</div>"
                "<div class='ots-muted'>Industrial Network Segmentation<br>& Security Validation Platform</div>",
                unsafe_allow_html=True)
    st.write("")
    keys = list(PAGES)
    page = st.radio("Navigation", keys, index=keys.index(qp), format_func=lambda k: f"{ICONS[k]}  {PAGES[k]}",
                    label_visibility="collapsed")
    if page != qp:
        st.query_params["page"] = page
    st.divider()
    ls = ensure_lab() if "lab_checked" not in st.session_state else lab_state()
    st.session_state["lab_checked"] = True
    if ls["running"]:
        stats = (ls["ping"] or {}).get("stats", {})
        st.markdown(badge("LAB RUNNING", "allow") + badge("SIMULATED", "sim"), unsafe_allow_html=True)
        st.caption(f"Gateway 127.0.0.1:{ls['port']} · loopback only\n\nSince start: {stats.get('requests', 0)} "
                   f"requests · {stats.get('allowed', 0)} allowed · {stats.get('denied', 0)} denied")
    else:
        st.markdown(badge("LAB STOPPED", "deny"), unsafe_allow_html=True)
        if ls.get("start_result", {}).get("error"):
            st.caption(ls["start_result"]["error"])
        if st.button("Start virtual lab", use_container_width=True):
            r = control.start_lab()
            st.toast(f"Lab: {r}")
            st.rerun()
    st.caption(f"Demo Mode · synthetic assets only · v{__version__}")


# --------------------------------------------------------------------------- pages
def page_overview():
    header("Overview", "Live state of the virtual OT lab - every number below is read from the SQLite database")
    m = compute_metrics(db)
    counts = db.counts()
    c = st.columns(4)
    c[0].metric("Assets (simulated)", counts["assets"])
    c[1].metric("Security zones", counts["zones"])
    c[2].metric("Active policies", m["enabled_policies"], help=METRIC_DEFINITIONS["enabled_policies"])
    c[3].metric("Security findings", m["findings_total"], help=METRIC_DEFINITIONS["findings_total"])
    c = st.columns(4)
    c[0].metric("Validation (latest)", f"{m['passed_scenarios']} / {m['executed_scenarios']} pass",
                help=METRIC_DEFINITIONS["passed_scenarios"])
    c[1].metric("Allowed connections", m["allowed_connections"], help=METRIC_DEFINITIONS["allowed_connections"])
    c[2].metric("Blocked connections", m["blocked_connections"], help=METRIC_DEFINITIONS["blocked_connections"])
    c[3].metric("Policy coverage", f"{m['policy_coverage_pct']}%", help=METRIC_DEFINITIONS["policy_coverage_pct"])
    if m["executed_scenarios"] == 0:
        st.info("No validation has been executed since the last reset - open **Validation Lab** and run the scenarios. "
                "Metrics are never pre-populated.")

    left, right = st.columns([1.35, 1])
    with left:
        st.subheader("Network overview")
        fig, _ = build_topology(db)
        fig.update_layout(height=430, showlegend=False)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    with right:
        st.subheader("Validation performance")
        latest = db.latest_validation_per_scenario()
        if latest:
            d = pd.DataFrame(latest)
            d["Result"] = d["passed"].map({1: "PASS", 0: "FAIL"})
            d["Decision"] = d["actual_action"].fillna("ERROR")
            g = d.groupby(["Decision", "Result"]).size().reset_index(name="Scenarios")
            f = px.bar(g, x="Decision", y="Scenarios", color="Result", barmode="group", text="Scenarios",
                       color_discrete_map={"PASS": "#22c55e", "FAIL": "#ef4444"})
            f.update_layout(height=200, margin=dict(l=0, r=0, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)",
                            plot_bgcolor="rgba(0,0,0,0)", legend_title=None)
            st.plotly_chart(f, use_container_width=True, config={"displayModeBar": False})
        else:
            st.caption("No validation results yet.")
        st.subheader("Security findings distribution")
        fnd = db.list_findings()
        if fnd:
            d = pd.DataFrame(fnd).groupby("severity").size().reset_index(name="Findings")
            d["o"] = d["severity"].map(SEVERITY_ORDER)
            d = d.sort_values("o")
            f = px.bar(d, x="Findings", y="severity", orientation="h", color="severity", text="Findings",
                       color_discrete_map=SEV_COLORS)
            f.update_layout(height=200, margin=dict(l=0, r=0, t=10, b=0), showlegend=False, yaxis_title=None,
                            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(f, use_container_width=True, config={"displayModeBar": False})
        else:
            st.caption("Run the analysis on the Security Analysis page.")
    a, b = st.columns(2)
    with a:
        st.subheader("Recent policy decisions")
        d = df(db.list_attempts(limit=12), ["timestamp", "source_asset", "dest_asset", "dest_port", "decision",
                                           "matched_policy", "result"])
        st.dataframe(d, use_container_width=True, hide_index=True, height=300)
    with b:
        st.subheader("Recent activity (audit trail)")
        d = df(db.list_audit(limit=12), ["timestamp", "actor", "action", "entity_type", "entity_id"])
        st.dataframe(d, use_container_width=True, hide_index=True, height=300)


def page_demo():
    header("Guided Demo", "A hands-on walkthrough for reviewers - every step uses the real backend")
    st.markdown(badge("DEMO MODE", "sim") + badge("Synthetic assets", "sim") + badge("Loopback only", "info"),
                unsafe_allow_html=True)
    steps = [
        ("Explore the topology", "topology", "Open **Network Topology**: five zones from Enterprise IT (L4) to "
         "Industrial Control (L1). Hover assets to see simulated addresses and services."),
        ("Inspect zones and conduits", "zones", "Conduits define which services may cross zone boundaries, e.g. "
         "C-SCADA-CTRL permits only TCP/502."),
        ("Inspect policies", "policies", "Lower priority number = evaluated first. Equal priority conflicts resolve "
         "to DENY. Unmatched traffic is denied by default."),
        ("Run a scenario", "validation", "In **Validation Lab** run *S01 Authorized HMI to PLC 01*: a real TCP "
         "connection from 127.30.1.20 goes through the gateway to the PLC listener."),
        ("Inspect the decision", "validation", "Check the gateway decision, the matched policy, the full decision path "
         "and the PLC's own receipt proving it received the request."),
        ("Run a denied scenario", "validation", "Run *S03 Unauthorized IT to PLC 01*: the gateway denies it via P-030 and "
         "the PLC records no receipt."),
        ("Modify a policy and retest", "validation", "Use **Policy change & retest**: disable P-010, re-run S01 and "
         "observe ALLOW -> DENY, then restore the baseline."),
        ("Review findings", "analysis", "Run the analyzer; optionally load the misconfiguration pack (Settings) to see "
         "Any-to-Any, shadowed and conflicting rules and failing validations."),
        ("Generate a report", "reports", "Create the Markdown/PDF technical report from the live data."),
    ]
    for i, (t, pg, txt) in enumerate(steps, 1):
        c1, c2 = st.columns([5, 1])
        c1.markdown(f"<div class='ots-step'><b>Step {i} - {t}</b><br><span class='ots-muted'>{txt}</span></div>",
                    unsafe_allow_html=True)
        if c2.button(f"Open {PAGES[pg]}", key=f"demo{i}"):
            st.query_params["page"] = pg
            st.rerun()
    st.divider()
    st.subheader("Quick run: three key scenarios")
    eng = engine()
    if eng is None:
        st.warning("Start the virtual lab first (sidebar).")
        return
    if st.button("Run S01 (allow), S03 (deny) and S10 (policy change)", type="primary"):
        res = [eng.run_scenario(s, triggered_by="demo") for s in ("S01", "S03", "S10")]
        st.session_state["demo_res"] = res
    for r in st.session_state.get("demo_res", []):
        reach = "PLC received request" if r["actual_reach"] else "destination NOT reached"
        st.markdown(f"<div class='ots-card'><b>{r['scenario_id']} - {r['scenario_name']}</b><br>"
                    f"{decision_badge(r['actual_action'])} {badge('PASS' if r['passed'] else 'FAIL', 'allow' if r['passed'] else 'deny')}"
                    f" matched <b>{r['matched_policy'] or 'DEFAULT DENY'}</b> · {reach}</div>", unsafe_allow_html=True)
        if "phases" in r:
            st.caption("Phases: " + "  →  ".join(f"{p['phase']}: {p['actual_action']}" for p in r["phases"]))


def page_topology():
    header("Network Topology", "Derived live from zones, assets, policies and the latest validation results")
    c1, c2, c3 = st.columns([2, 1, 1])
    sel = c1.selectbox("Inspect / highlight a component", ["(none)"] + asset_ids() + zone_ids())
    show = c2.toggle("Overlay validation results", True)
    fig, info = build_topology(db, highlight=None if sel == "(none)" else sel, show_tested=show)
    c3.metric("Edges drawn", info["edges"])
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    st.caption("Edges: green = allowed and validated with real TCP · grey dotted = allowed by policy, not yet validated · "
               "red dashed = tested and blocked by the gateway · orange = validation FAIL (behaviour differs from "
               "expectation) · slate dash-dot = disabled policy. Zone-wide rules (asset ANY) are listed in the Policy Manager.")
    if sel != "(none)":
        if sel in asset_ids():
            a = db.get_asset(sel)
            st.markdown(f"#### {a['name']} ({a['asset_id']}) " + badge("SIMULATED", "sim"), unsafe_allow_html=True)
            c = st.columns(4)
            c[0].write(f"**Zone**  \n{a['zone_id']}")
            c[1].write(f"**Logical IP (simulated)**  \n{a['logical_ip']}")
            c[2].write(f"**Loopback source alias**  \n{a['loopback_alias']}")
            c[3].write(f"**Last seen**  \n{a['last_seen'] or 'never'}")
            st.dataframe(df(a["services"], ["service_name", "protocol", "logical_port", "local_host", "local_port"]),
                         hide_index=True, use_container_width=True)
            pol = [p.model_dump(mode="json") for p in db.list_policies()
                   if sel in (p.source_asset, p.dest_asset) or a["zone_id"] in (p.source_zone, p.dest_zone)]
            st.markdown("**Policies referencing this asset or its zone**")
            st.dataframe(df(pol, ["policy_id", "name", "source_zone", "source_asset", "dest_zone", "dest_asset",
                                  "dest_port", "action", "priority", "enabled"]), hide_index=True, use_container_width=True)
        else:
            z = db.get_zone(sel)
            st.markdown(f"#### {z['name']} ({z['zone_id']})")
            st.write(z["description"])
            st.dataframe(df([a for a in db.list_assets() if a["zone_id"] == sel],
                            ["asset_id", "name", "device_type", "logical_ip"]), hide_index=True, use_container_width=True)


def page_zones():
    header("Security Zones & Conduits", "Assets → Zones → Conduits → Policies")
    zones = db.list_zones()
    assets = db.list_assets()
    zd = pd.DataFrame(zones)
    zd["assets"] = zd["zone_id"].map(lambda z: ", ".join(a["asset_id"] for a in assets if a["zone_id"] == z))
    st.dataframe(zd[["zone_id", "name", "zone_type", "purdue_level", "security_level_target", "assets", "description"]],
                 hide_index=True, use_container_width=True)
    st.caption("SL-T = illustrative target security level used as a design annotation (ISA/IEC 62443 reference only).")
    st.subheader("Conduits")
    cd = pd.DataFrame(db.list_conduits())
    if not cd.empty:
        cd["permitted_services"] = cd["permitted_services"].map(", ".join)
        st.dataframe(cd[["conduit_id", "name", "source_zone", "dest_zone", "direction", "permitted_services",
                         "description"]], hide_index=True, use_container_width=True)
    if read_only_here():
        return
    t1, t2, t3, t4 = st.tabs(["Create / edit zone", "Delete zone", "Assign asset to zone", "Create / edit / delete conduit"])
    with t1:
        ids = ["(new)"] + zone_ids()
        pick = st.selectbox("Zone", ids, key="zpick")
        cur = db.get_zone(pick) if pick != "(new)" else {}
        with st.form("zone_form"):
            zid = st.text_input("Zone ID", cur.get("zone_id", "Z6-NEW"), disabled=pick != "(new)")
            name = st.text_input("Name", cur.get("name", ""))
            types = ["enterprise", "dmz", "supervisory", "control", "engineering", "other"]
            ztype = st.selectbox("Zone type", types, index=types.index(cur.get("zone_type", "other")))
            purdue = st.text_input("Purdue level", cur.get("purdue_level", ""))
            sl = st.slider("Target security level (SL-T, reference)", 0, 4, int(cur.get("security_level_target", 1)))
            color = st.color_picker("Color", cur.get("color", "#64748b"))
            desc = st.text_area("Description", cur.get("description", ""))
            if st.form_submit_button("Save zone", type="primary"):
                try:
                    db.upsert_zone(Zone(zone_id=zid, name=name, zone_type=ztype, purdue_level=purdue,
                                        security_level_target=sl, color=color, description=desc))
                    st.success(f"Zone {zid} saved")
                    st.rerun()
                except Exception as e:
                    st.error(str(e))
    with t2:
        z = st.selectbox("Zone to delete", zone_ids(), key="zdel")
        deps = db.zone_dependencies(z)
        st.write("Dependencies:", deps)
        if st.button("Delete zone", disabled=any(deps.values())):
            try:
                db.delete_zone(z)
                st.success("Deleted")
                st.rerun()
            except IntegrityError as e:
                st.error(str(e))
        if any(deps.values()):
            st.caption("A zone can only be deleted when no asset, conduit or policy references it.")
    with t3:
        a = st.selectbox("Asset", asset_ids(), key="zassign_a")
        z = st.selectbox("Target zone", zone_ids(), key="zassign_z")
        if st.button("Assign"):
            row = db.get_asset(a)
            asset = Asset(**{**{k: row[k] for k in ("asset_id", "name", "device_type", "logical_ip", "loopback_alias",
                                                    "security_role", "trust_classification", "description", "status")},
                             "zone_id": z, "services": [ServiceDef(name=s["service_name"], logical_port=s["logical_port"],
                                                                   description=s["description"]) for s in row["services"]]})
            db.upsert_asset(asset)
            st.success(f"{a} assigned to {z}. Policies are evaluated against the new zone immediately.")
            st.rerun()
    with t4:
        cids = ["(new)"] + [c["conduit_id"] for c in db.list_conduits()]
        pick = st.selectbox("Conduit", cids, key="cpick")
        cur = next((c for c in db.list_conduits() if c["conduit_id"] == pick), {})
        with st.form("conduit_form"):
            cid = st.text_input("Conduit ID", cur.get("conduit_id", "C-NEW"), disabled=pick != "(new)")
            name = st.text_input("Name", cur.get("name", ""))
            zs = zone_ids()
            src = st.selectbox("Source zone", zs, index=zs.index(cur["source_zone"]) if cur else 0)
            dst = st.selectbox("Destination zone", zs, index=zs.index(cur["dest_zone"]) if cur else min(1, len(zs) - 1))
            direction = st.selectbox("Direction", ["unidirectional", "bidirectional"],
                                     index=1 if cur.get("direction") == "bidirectional" else 0)
            svcs = st.text_input("Permitted services (comma separated, e.g. TCP/502)", ", ".join(cur.get("permitted_services", [])))
            desc = st.text_area("Description", cur.get("description", ""))
            c1, c2 = st.columns(2)
            save = c1.form_submit_button("Save conduit", type="primary")
            delete = c2.form_submit_button("Delete conduit", disabled=pick == "(new)")
            if save:
                try:
                    db.upsert_conduit(Conduit(conduit_id=cid, name=name, source_zone=src, dest_zone=dst,
                                              direction=direction, description=desc,
                                              permitted_services=[s for s in (x.strip() for x in svcs.split(",")) if s]))
                    st.success("Conduit saved")
                    st.rerun()
                except Exception as e:
                    st.error(str(e))
            if delete:
                db.delete_conduit(pick)
                st.success("Conduit deleted")
                st.rerun()


def page_assets():
    header("Asset Inventory", "All assets are SIMULATED - logical addresses are labels inside the virtual lab")
    assets = db.list_assets()
    c1, c2, c3 = st.columns([2, 1, 1])
    q = c1.text_input("Search (ID, name, type, IP)", "")
    zf = c2.multiselect("Zone", zone_ids())
    tf = c3.multiselect("Trust", ["trusted", "restricted", "critical", "untrusted"])
    rows = []
    for a in assets:
        blob = f"{a['asset_id']} {a['name']} {a['device_type']} {a['logical_ip']}".lower()
        if q and q.lower() not in blob:
            continue
        if zf and a["zone_id"] not in zf:
            continue
        if tf and a["trust_classification"] not in tf:
            continue
        rows.append({**a, "services": ", ".join(f"{s['service_name']} TCP/{s['logical_port']}" for s in a["services"]),
                     "protocols": "TCP", "data_origin": "simulated" if a["simulated"] else "discovered"})
    st.dataframe(df(rows, ["asset_id", "name", "device_type", "zone_id", "logical_ip", "loopback_alias", "services",
                           "protocols", "security_role", "trust_classification", "status", "first_created", "last_seen",
                           "data_origin", "description"]), hide_index=True, use_container_width=True, height=360)
    st.caption(f"{len(rows)} of {len(assets)} assets shown. 'last_seen' is updated only by real lab traffic.")
    if read_only_here():
        return
    t1, t2 = st.tabs(["Create / edit asset", "Remove asset"])
    with t1:
        pick = st.selectbox("Asset", ["(new)"] + asset_ids(), key="apick")
        cur = db.get_asset(pick) if pick != "(new)" else {}
        with st.form("asset_form"):
            c = st.columns(3)
            aid = c[0].text_input("Asset ID", cur.get("asset_id", "PLC-03"), disabled=pick != "(new)")
            name = c[1].text_input("Name", cur.get("name", ""))
            dtype = c[2].text_input("Device type", cur.get("device_type", "Programmable Logic Controller"))
            c = st.columns(3)
            zs = zone_ids()
            zone = c[0].selectbox("Zone", zs, index=zs.index(cur["zone_id"]) if cur else 0)
            ip = c[1].text_input("Logical IP (simulated label)", cur.get("logical_ip", "10.40.1.13"))
            alias = c[2].text_input("Loopback source alias (127.x.x.x)", cur.get("loopback_alias", "127.40.1.13"))
            c = st.columns(3)
            role = c[0].text_input("Security role", cur.get("security_role", ""))
            trusts = ["trusted", "restricted", "critical", "untrusted"]
            trust = c[1].selectbox("Trust classification", trusts, index=trusts.index(cur.get("trust_classification", "trusted")))
            status = c[2].selectbox("Status", ["active", "inactive"], index=0 if cur.get("status", "active") == "active" else 1)
            svc_txt = st.text_input("Services (Name:port, comma separated)", ", ".join(
                f"{s['service_name']}:{s['logical_port']}" for s in cur.get("services", [])) or "Modbus-TCP:502")
            desc = st.text_area("Description", cur.get("description", ""))
            if st.form_submit_button("Save asset", type="primary"):
                try:
                    svcs = []
                    for part in [x.strip() for x in svc_txt.split(",") if x.strip()]:
                        n, p = part.rsplit(":", 1)
                        svcs.append(ServiceDef(name=n.strip(), logical_port=int(p)))
                    db.upsert_asset(Asset(asset_id=aid, name=name, device_type=dtype, zone_id=zone, logical_ip=ip,
                                          loopback_alias=alias, security_role=role, trust_classification=trust,
                                          status=status, services=svcs, description=desc))
                    r = control.sync_lab()
                    st.success(f"Asset saved. Lab service sync: {(r or {}).get('sync', 'lab not running')}")
                    st.rerun()
                except Exception as e:
                    st.error(str(e))
    with t2:
        a = st.selectbox("Asset to remove", asset_ids(), key="adel")
        deps = db.asset_dependencies(a)
        st.write("Dependencies:", deps)
        if st.button("Remove asset", disabled=any(deps.values())):
            db.delete_asset(a)
            control.sync_lab()
            st.success("Removed")
            st.rerun()
        if any(deps.values()):
            st.caption("Remove or edit referencing policies/scenarios first (dependency validation).")


def _policy_table(policies):
    rows = [p.model_dump(mode="json") for p in policies]
    d = df(rows, ["priority", "policy_id", "name", "source_zone", "source_asset", "dest_zone", "dest_asset",
                  "protocol", "dest_port", "action", "enabled", "justification", "owner", "modified_at"])
    return d


def page_policies():
    header("Policy Manager", "Deterministic evaluation: priority (low number first) → deny-overrides → default deny")
    policies = db.list_policies()
    default = db.get_setting("default_action", "DENY")
    st.markdown(badge(f"Default action: {default}", "allow" if default == "DENY" else "deny") +
                badge(f"{sum(p.enabled for p in policies)} enabled / {len(policies)} total", "info"),
                unsafe_allow_html=True)
    d = _policy_table(policies)

    def _style(row):
        col = "#22c55e22" if row["action"] == "ALLOW" else "#ef444422"
        if not row["enabled"]:
            col = "#47556933"
        return [f"background-color: {col}"] * len(row)

    st.dataframe(d.style.apply(_style, axis=1), hide_index=True, use_container_width=True, height=420)
    with st.expander("How rules are evaluated", expanded=False):
        st.markdown("1. Disabled rules are ignored.  \n2. Rules are grouped by priority - **lower number = higher "
                    "priority**.  \n3. The first priority group with a matching rule decides; if any matching rule in "
                    "that group is **DENY** the result is DENY (*deny-overrides*), otherwise ALLOW.  \n4. If nothing "
                    "matches, the **default action** (DENY) applies.  \n5. `UNKNOWN` as source asset matches only "
                    "unregistered identities; unknown sources never match rules that name a specific zone/asset.")
    if read_only_here():
        return
    t1, t2, t3 = st.tabs(["Create / edit policy", "Enable · disable · delete", "Decision simulator (dry-run)"])
    with t1:
        pick = st.selectbox("Policy", ["(new)"] + [p.policy_id for p in policies], key="ppick")
        cur = db.get_policy(pick) if pick != "(new)" else None
        zs = [ANY] + zone_ids()
        srcs = [ANY, UNKNOWN] + asset_ids()
        dsts = [ANY] + asset_ids()
        with st.form("policy_form"):
            c = st.columns(3)
            pid = c[0].text_input("Policy ID", cur.policy_id if cur else "P-100", disabled=cur is not None)
            name = c[1].text_input("Name", cur.name if cur else "")
            owner = c[2].text_input("Owner", cur.owner if cur else "OT Security Team")
            c = st.columns(4)
            sz = c[0].selectbox("Source zone", zs, index=zs.index(cur.source_zone) if cur and cur.source_zone in zs else 0)
            sa = c[1].selectbox("Source asset", srcs, index=srcs.index(cur.source_asset) if cur and cur.source_asset in srcs else 0)
            dz = c[2].selectbox("Destination zone", zs, index=zs.index(cur.dest_zone) if cur and cur.dest_zone in zs else 0)
            da = c[3].selectbox("Destination asset", dsts, index=dsts.index(cur.dest_asset) if cur and cur.dest_asset in dsts else 0)
            c = st.columns(5)
            proto = c[0].selectbox("Protocol", ["TCP", ANY], index=0 if not cur or cur.protocol == "TCP" else 1)
            port = c[1].text_input("Destination port / ANY", cur.dest_port if cur else "502")
            action = c[2].selectbox("Action", ["ALLOW", "DENY"], index=0 if not cur or cur.action == Action.ALLOW else 1)
            prio = c[3].number_input("Priority", 1, 10000, cur.priority if cur else 100)
            enabled = c[4].checkbox("Enabled", cur.enabled if cur else True)
            just = st.text_area("Justification", cur.justification if cur else "")
            if st.form_submit_button("Save policy", type="primary"):
                try:
                    p = Policy(policy_id=pid, name=name, source_zone=sz, source_asset=sa, dest_zone=dz, dest_asset=da,
                               protocol=proto, dest_port=port, action=action, priority=int(prio), enabled=enabled,
                               justification=just, owner=owner, created_at=cur.created_at if cur else None)
                    db.upsert_policy(p)
                    st.success(f"Policy {p.policy_id} saved - it is effective for the next gateway request.")
                    st.rerun()
                except Exception as e:
                    st.error(str(e))
    with t2:
        pid = st.selectbox("Policy", [p.policy_id for p in policies], key="pact")
        p = db.get_policy(pid)
        st.json(p.model_dump(mode="json"), expanded=False)
        c = st.columns(4)
        if c[0].button("Enable", disabled=p.enabled):
            db.set_policy_enabled(pid, True)
            st.rerun()
        if c[1].button("Disable", disabled=not p.enabled):
            db.set_policy_enabled(pid, False)
            st.rerun()
        confirm = c[2].checkbox("Confirm delete")
        if c[3].button("Delete policy", disabled=not confirm):
            db.delete_policy(pid)
            st.success("Policy deleted (recorded in the audit trail)")
            st.rerun()
        if st.button("Restore baseline policy set"):
            restore_baseline_policies(db)
            st.success("Baseline policies restored")
            st.rerun()
    with t3:
        st.caption("Evaluates the current rule set WITHOUT sending traffic. Use the Validation Lab for real tests.")
        c = st.columns(3)
        src = c[0].selectbox("Source asset", asset_ids() + [UNKNOWN], key="sim_s")
        dst = c[1].selectbox("Destination asset", asset_ids(), key="sim_d")
        svc = db.get_asset(dst)["services"]
        port = c[2].selectbox("Service", [s["logical_port"] for s in svc] or [502], key="sim_p",
                              format_func=lambda p: f"TCP/{p}")
        srow = db.get_asset(src) if src != UNKNOWN else None
        req = ConnectionRequest(request_id="DRY-RUN", source_asset=src, source_zone=srow["zone_id"] if srow else UNKNOWN,
                                dest_asset=dst, dest_zone=db.get_asset(dst)["zone_id"], dest_port=int(port))
        dec = PolicyEngine(policies, Action(default)).evaluate(req)
        st.markdown(f"Decision: {decision_badge(dec.action.value)} **{dec.matched_policy or 'DEFAULT'}** — {dec.reason}",
                    unsafe_allow_html=True)
        st.dataframe(pd.DataFrame([t.model_dump() for t in dec.trace]), hide_index=True, use_container_width=True)


def page_analysis():
    header("Security Analysis", "Configuration findings - misconfigurations, excessive permissions, conflicts, "
                                "segmentation weaknesses")
    c1, c2 = st.columns([1, 3])
    if c1.button("Run policy analysis", type="primary"):
        run_analysis(db)
        st.rerun()
    fnd = db.list_findings()
    if not fnd:
        st.info("No analysis results yet. Click **Run policy analysis**.")
        return
    c2.caption(f"Last analysis: {fnd[0]['created_at']} · {len(fnd)} findings. A finding is a configuration observation; "
               f"'Validation status' states whether real traffic demonstrated it.")
    sev = pd.DataFrame(fnd).groupby("severity").size().to_dict()
    cols = st.columns(5)
    for i, s in enumerate(["Critical", "High", "Medium", "Low", "Info"]):
        cols[i].metric(s, sev.get(s, 0))
    fs = st.multiselect("Severity filter", list(SEVERITY_ORDER), default=list(SEVERITY_ORDER))
    d = pd.DataFrame(fnd)
    d = d[d["severity"].isin(fs)]
    st.dataframe(d[["finding_id", "severity", "name", "category", "affected_policies", "affected_zones",
                    "validation_status"]], hide_index=True, use_container_width=True, height=330)
    for _, f in d.iterrows():
        with st.expander(f"{f['finding_id']} · {f['severity']} · {f['name']} · {f['affected_policies'] or '-'}"):
            st.markdown(f"<span style='color:{SEV_COLORS[f['severity']]};font-weight:700'>{f['severity']}</span> · "
                        f"{f['category']} · check `{f['check_id']}`", unsafe_allow_html=True)
            st.markdown(f"**Technical explanation:** {f['explanation']}  \n**Potential impact:** {f['impact']}  \n"
                        f"**Recommended remediation:** {f['remediation']}  \n**Affected zones:** {f['affected_zones']}")
            st.code(f["evidence"], language=None)
            st.caption(f"Validation status: {f['validation_status']}")


def _result_card(r: dict):
    ev = r.get("evidence") or json.loads(r.get("evidence_json") or "{}")
    reach = bool(r["actual_reach"])
    st.markdown(
        f"<div class='ots-card'><div class='ots-muted'>{r['scenario_id']} · {r.get('scenario_name', '')}</div>"
        f"<div style='display:flex;gap:28px;align-items:center;margin-top:6px'>"
        f"<div><div class='ots-muted'>Gateway decision</div><div class='ots-big'>{decision_badge(r['actual_action'])}</div></div>"
        f"<div><div class='ots-muted'>Matched policy</div><div class='ots-big' style='font-size:1.3rem'>"
        f"{r['matched_policy'] or 'DEFAULT DENY'}</div></div>"
        f"<div><div class='ots-muted'>Destination reached</div><div class='ots-big' style='font-size:1.3rem;color:"
        f"{'#22c55e' if reach else '#ef4444'}'>{'YES - device receipt' if reach else 'NO - no receipt'}</div></div>"
        f"<div><div class='ots-muted'>Validation</div><div class='ots-big'>"
        f"{badge('PASS', 'allow') if r['passed'] else badge('FAIL', 'deny')}</div></div></div>"
        f"<div class='ots-muted' style='margin-top:8px'>Expected {r['expected_action']} / reach="
        f"{bool(r['expected_reach'])} · source bound to {ev.get('client_bound_address')} · identity "
        f"{ev.get('identity_basis')} · request <code>{r['request_id']}</code> · {ev.get('latency_ms')} ms</div></div>",
        unsafe_allow_html=True)
    a, b = st.columns(2)
    with a:
        st.markdown("**Decision path (gateway trace)**")
        st.caption(ev.get("gateway_reason"))
        st.dataframe(pd.DataFrame(ev.get("trace", [])), hide_index=True, use_container_width=True, height=260)
    with b:
        st.markdown("**Evidence checks**")
        st.dataframe(pd.DataFrame(ev.get("checks", [])), hide_index=True, use_container_width=True, height=290)
        st.markdown("**Destination service response**")
        st.json(ev.get("service_response") or {"forwarded": False, "note": "gateway never connected to destination"},
                expanded=True)


def _manual_retest(eng, scen):
    sid2 = st.selectbox("Connection to retest", [s.scenario_id for s in scen if s.category != "policy-change"],
                        format_func=lambda i: f"{i} - {next(s.name for s in scen if s.scenario_id == i)}", key="pc_s")
    pol = db.list_policies()
    pid = st.selectbox("Policy to modify", [p.policy_id for p in pol],
                       index=[p.policy_id for p in pol].index("P-010") if any(p.policy_id == "P-010" for p in pol) else 0,
                       format_func=lambda i: f"{i} - {next(p.name for p in pol if p.policy_id == i)} "
                                             f"({'enabled' if next(p.enabled for p in pol if p.policy_id == i) else 'disabled'})")
    sc2 = db.get_scenario(sid2)
    c = st.columns(4)
    if c[0].button("1 · Run (before)"):
        st.session_state.setdefault("pc", [])
        r = eng.run_scenario(sid2)
        st.session_state["pc"].append(("before" if not st.session_state["pc"] else "run", r))
    p = db.get_policy(pid)
    if c[1].button(f"2 · {'Disable' if p.enabled else 'Enable'} {pid}"):
        db.set_policy_enabled(pid, not p.enabled)
        st.session_state.setdefault("pc", []).append(("change", {"policy": pid, "enabled": not p.enabled}))
        st.rerun()
    if c[2].button("3 · Re-run (after)"):
        r = eng.run_scenario(sid2)
        st.session_state.setdefault("pc", []).append(("after", r))
    if c[3].button("4 · Restore baseline policies"):
        restore_baseline_policies(db)
        st.session_state.setdefault("pc", []).append(("change", {"restored": "baseline"}))
        st.rerun()
    rows = []
    for kind, r in st.session_state.get("pc", []):
        if kind == "change":
            rows.append({"step": "policy change", "detail": json.dumps(r), "decision": "", "policy": "", "reached": "",
                         "matches expectation": ""})
        else:
            rows.append({"step": kind, "detail": f"{sc2.source_asset}->{sc2.dest_asset}:{sc2.dest_port}",
                         "decision": r["actual_action"], "policy": r["matched_policy"] or "DEFAULT",
                         "reached": bool(r["actual_reach"]), "matches expectation": bool(r["passed"])})
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        st.caption("'matches expectation' compares against the scenario's BASELINE expectation, so a deliberate "
                   "policy change is expected to show a mismatch.")
        if st.button("Clear sequence"):
            st.session_state["pc"] = []
            st.rerun()


def page_validation():
    header("Validation Lab", "Real TCP connections from each simulated asset's loopback address through the gateway")
    eng = engine()
    if eng is None:
        st.error("The virtual lab is not running. Start it from the sidebar.")
        return
    scen = db.list_scenarios()
    t1, t2, t3, t4 = st.tabs(["Run scenarios", "Policy change & retest", "Ad-hoc test (inventory only)", "History"])
    with t1:
        c1, c2, c3 = st.columns([3, 1, 1])
        sid = c1.selectbox("Scenario", [s.scenario_id for s in scen],
                           format_func=lambda i: f"{i} - {next(s.name for s in scen if s.scenario_id == i)}")
        sc = db.get_scenario(sid)
        c2.write("")
        c2.write("")
        run1 = c2.button("▶ Run scenario", type="primary", use_container_width=True)
        c3.write("")
        c3.write("")
        runall = c3.button("▶▶ Run all scenarios", use_container_width=True)
        st.markdown(f"<div class='ots-step'><b>{sc.name}</b> · {sc.source_asset} → {sc.dest_asset} : TCP/{sc.dest_port} · "
                    f"expected {decision_badge(sc.expected_action.value)}<br><span class='ots-muted'>{sc.description} "
                    f"{sc.explanation}</span></div>", unsafe_allow_html=True)
        if run1:
            with st.spinner("Sending real TCP request through the gateway..."):
                st.session_state["last_result"] = eng.run_scenario(sid)
        if runall:
            prog = st.progress(0.0, "Running scenarios")
            out = []
            for i, s in enumerate(scen):
                out.append(eng.run_scenario(s.scenario_id, batch_id="UI-BATCH"))
                prog.progress((i + 1) / len(scen), f"{s.scenario_id} done")
            st.session_state["batch"] = out
            st.session_state.pop("last_result", None)
        if st.session_state.get("batch"):
            out = st.session_state["batch"]
            npass = sum(r["passed"] for r in out)
            (st.success if npass == len(out) else st.error)(
                f"{npass} / {len(out)} scenarios passed" + ("" if npass == len(out) else
                                                           " - behaviour differs from the expected security policy"))
            st.dataframe(pd.DataFrame([{
                "scenario": r["scenario_id"], "name": r["scenario_name"], "source": r["source_asset"],
                "destination": r["dest_asset"], "service": f"{r['service_name']} TCP/{r['dest_port']}",
                "expected": r["expected_action"], "actual": r["actual_action"], "matched_policy": r["matched_policy"] or "DEFAULT",
                "reached": bool(r["actual_reach"]), "result": "PASS" if r["passed"] else "FAIL",
                "timestamp": r["timestamp"], "evidence": r["request_id"]} for r in out]),
                hide_index=True, use_container_width=True)
        if st.session_state.get("last_result"):
            r = st.session_state["last_result"]
            _result_card(r)
            if "phases" in r:
                st.dataframe(pd.DataFrame([{"phase": p["phase"], "decision": p["actual_action"],
                                            "policy": p["matched_policy"] or "DEFAULT", "reached": bool(p["actual_reach"]),
                                            "pass": bool(p["passed"])} for p in r["phases"]]), hide_index=True)
    with t2:
        st.markdown("Change a policy and observe the **real** gateway behaviour change for the same connection.")
        if not PUBLIC:
            _manual_retest(eng, scen)
            st.divider()
        if st.button("Run automated Scenario 10 (before → disable P-010 → after → restore)"):
            st.session_state["last_result"] = eng.run_scenario("S10")
            r = st.session_state["last_result"]
            st.dataframe(pd.DataFrame([{"phase": x["phase"], "decision": x["actual_action"],
                                        "policy": x["matched_policy"] or "DEFAULT", "reached": bool(x["actual_reach"]),
                                        "pass": bool(x["passed"])} for x in r["phases"]]), hide_index=True)
    with t3:
        st.caption("Sources and destinations are restricted to inventory assets and their registered services - "
                   "no free-form IPs or ports are accepted.")
        c = st.columns(4)
        src = c[0].selectbox("Source", asset_ids() + ["UNKNOWN:ROGUE-LAPTOP"], key="ah_s")
        dst = c[1].selectbox("Destination", asset_ids(), key="ah_d")
        ports = [s["logical_port"] for s in db.get_asset(dst)["services"]]
        if not ports:
            st.warning("Destination has no registered services.")
            return
        port = c[2].selectbox("Service", ports, format_func=lambda p: f"TCP/{p}", key="ah_p")
        exp = c[3].selectbox("Expected", ["DENY", "ALLOW"], key="ah_e")
        if st.button("▶ Send ad-hoc connection", type="primary"):
            st.session_state["last_adhoc"] = eng.run_adhoc(src, dst, int(port), Action(exp))
        if st.session_state.get("last_adhoc"):
            r = dict(st.session_state["last_adhoc"])
            r.setdefault("scenario_name", "ad-hoc")
            _result_card(r)
    with t4:
        res = db.list_validation_results(limit=300)
        d = df(res, ["id", "run_id", "scenario_id", "scenario_name", "phase", "source_asset", "dest_asset", "dest_port",
                     "service_name", "expected_action", "actual_action", "matched_policy", "expected_reach",
                     "actual_reach", "passed", "timestamp", "request_id"])
        st.dataframe(d, hide_index=True, use_container_width=True, height=420)
        if res:
            vid = st.selectbox("Inspect evidence of result #", [r["id"] for r in res])
            r = next(x for x in res if x["id"] == vid)
            _result_card(r)


def page_logs():
    header("Connection Logs", "Every request processed by the Policy Enforcement Gateway")
    rows = db.list_attempts(limit=2000)
    c = st.columns(4)
    dec = c[0].multiselect("Decision", ["ALLOW", "DENY"], default=["ALLOW", "DENY"])
    srcf = c[1].multiselect("Source", sorted({r["source_asset"] for r in rows}))
    pf = c[2].multiselect("Matched rule", sorted({r["matched_policy"] or "DEFAULT" for r in rows}))
    scf = c[3].multiselect("Scenario", sorted({r["scenario_id"] or "-" for r in rows}))
    out = [r for r in rows if r["decision"] in dec and (not srcf or r["source_asset"] in srcf)
           and (not pf or (r["matched_policy"] or "DEFAULT") in pf) and (not scf or (r["scenario_id"] or "-") in scf)]
    for r in out:
        r["matched_rule"] = r["matched_policy"] or "DEFAULT"
        r["forwarded"] = bool(r["forwarded"])
    st.dataframe(df(out, ["timestamp", "request_id", "source_asset", "peer_address", "identity_basis", "source_zone",
                          "dest_asset", "dest_zone", "service_name", "protocol", "dest_port", "decision", "matched_rule",
                          "scenario_id", "forwarded", "result", "latency_ms"]),
                 hide_index=True, use_container_width=True, height=520)
    st.caption(f"{len(out)} of {len(rows)} records. 'peer_address' is the actual TCP source address observed by the gateway.")
    if out:
        st.download_button("Export CSV", pd.DataFrame(out).to_csv(index=False), "otshield_connection_logs.csv", "text/csv")
        rid = st.selectbox("Inspect decision record", [r["request_id"] for r in out[:200]])
        d = db.get_decision(rid)
        if d:
            st.write(d["reason"])
            st.dataframe(pd.DataFrame(d["trace"]), hide_index=True, use_container_width=True)
            rc = db.get_receipts(rid)
            st.caption(f"Destination receipts for this request: {len(rc)}")


def page_reports():
    header("Reports", "Markdown and PDF reports generated from live database content")
    c1, c2 = st.columns([1, 3])
    if c1.button("Generate technical report", type="primary"):
        with st.spinner("Building report from live data..."):
            r = generate_reports(db)
        st.success(f"Generated: {r['summary']}")
        st.session_state["report"] = r
    md = REPORTS_DIR / "OTShield_Technical_Report.md"
    pdf = REPORTS_DIR / "OTShield_Technical_Report.pdf"
    c = st.columns(3)
    if pdf.exists():
        c[0].download_button("Download PDF", pdf.read_bytes(), pdf.name, "application/pdf")
    if md.exists():
        c[1].download_button("Download Markdown", md.read_text(encoding="utf-8"), md.name, "text/markdown")
    res = db.list_validation_results(limit=5000)
    if res:
        c[2].download_button("Export validation results CSV",
                             df(res).drop(columns=["evidence_json"], errors="ignore").to_csv(index=False),
                             "VALIDATION_RESULTS.csv", "text/csv")
    st.subheader("Report history")
    st.dataframe(df(db.list_reports(), ["created_at", "report_type", "summary"] if PUBLIC else
                    ["created_at", "report_type", "path", "summary"]), hide_index=True,
                 use_container_width=True)
    if md.exists():
        with st.expander("Preview Markdown report", expanded=True):
            st.markdown(md.read_text(encoding="utf-8")[:20000])


def page_settings():
    header("Settings", "Lab control, gateway configuration, demo reset, backups and logs")
    cfg = load_lab_config()
    ls = lab_state()
    a, b = st.columns(2)
    with a:
        st.subheader("Virtual lab")
        st.json({"running": ls["running"], "gateway": f"127.0.0.1:{ls['port']}", "config": cfg,
                 "state": {k: v for k, v in (ls["state"] or {}).items() if k != "token"}}, expanded=False)
        c = st.columns(3)
        if c[0].button("Start lab", disabled=ls["running"]):
            st.write(control.start_lab())
        if c[1].button("Stop lab", disabled=not ls["running"]):
            st.write(control.stop_lab())
        if c[2].button("Sync services", disabled=not ls["running"]):
            st.write(control.sync_lab())
        if ls["running"]:
            st.dataframe(df(db.list_services(), ["asset_id", "service_name", "logical_port", "local_host", "local_port"]),
                         hide_index=True, use_container_width=True, height=250)
    with b:
        st.subheader("Gateway configuration")
        cur = db.get_setting("default_action", "DENY")
        new = st.radio("Default action when no policy matches", ["DENY", "ALLOW"], index=0 if cur == "DENY" else 1,
                       horizontal=True)
        if new == "ALLOW":
            st.warning("Default ALLOW removes default-deny. Use only to demonstrate the insecure-default finding.")
        if new != cur and st.button("Apply default action"):
            db.set_setting("default_action", new)
            st.rerun()
        st.subheader("Demonstration packs")
        st.caption("Adds intentionally weak rules (Any-to-Any, IT→PLC, duplicate, conflict, shadowed, PLC outbound).")
        if st.button("Load misconfiguration pack"):
            st.success(f"Loaded {load_misconfig_pack(db)}")
        if st.button("Restore baseline policies"):
            restore_baseline_policies(db)
            st.success("Baseline policies restored")
    st.divider()
    a, b = st.columns(2)
    with a:
        st.subheader("Demo reset")
        st.caption("Restores the baseline zones/assets/conduits/policies/scenarios and clears runtime results. "
                   "Source code, reports and the audit trail are kept. A database backup is taken first.")
        ok = st.checkbox("I understand that validation results and connection logs will be cleared")
        if st.button("Reset demo to baseline", disabled=not ok, type="primary"):
            r = reset_demo(db)
            control.sync_lab()
            st.session_state.clear()
            st.success(f"Reset complete. Backup: {r['backup']}")
    with b:
        st.subheader("Database backup")
        if st.button("Create backup now"):
            st.success(str(db.backup(label="manual")))
        backups = sorted(BACKUP_DIR.glob("*.db"), reverse=True)
        if backups:
            pick = st.selectbox("Restore from backup", [p.name for p in backups])
            if st.checkbox("Confirm restore (overwrites current data)") and st.button("Restore"):
                db.restore(BACKUP_DIR / pick)
                st.success("Restored")
    st.divider()
    st.subheader("Logs")
    logs = sorted(LOG_DIR.glob("*.log"))
    if logs:
        lf = st.selectbox("Log file", [p.name for p in logs])
        txt = (LOG_DIR / lf).read_text(encoding="utf-8", errors="replace").splitlines()[-200:]
        st.code("\n".join(txt) or "(empty)", language=None)
    st.subheader("Application information")
    st.write(f"OTShield v{__version__} · Python {sys.version.split()[0]} · schema v{db.schema_version()} · "
             f"database `{db.path}`")
    st.caption("Educational/engineering demonstration. Loopback-only virtual lab with an application-level enforcement "
               "gateway. Not a production firewall. ISA/IEC 62443 used as a design reference only - no compliance or "
               "certification claimed.")


{"overview": page_overview, "demo": page_demo, "topology": page_topology, "zones": page_zones, "assets": page_assets,
 "policies": page_policies, "analysis": page_analysis, "validation": page_validation, "logs": page_logs,
 "reports": page_reports, "settings": page_settings}[page]()
