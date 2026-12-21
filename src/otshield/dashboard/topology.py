"""Database-derived topology figure (Plotly)."""
from __future__ import annotations

from typing import Dict, List, Tuple

import plotly.graph_objects as go

from ..database import Database

LEVEL = {"enterprise": 4, "dmz": 3, "supervisory": 2, "engineering": 2, "control": 1, "other": 0}
EDGE_STYLE = {
    "validated": ("#22c55e", "solid", "Allowed - validated (real TCP)"),
    "allowed": ("#94a3b8", "dot", "Allowed by policy - unverified"),
    "blocked": ("#ef4444", "dash", "Blocked - tested (gateway DENY)"),
    "violation": ("#f97316", "solid", "Policy violation (validation FAIL)"),
    "disabled": ("#64748b", "longdashdot", "Disabled policy"),
}


def _zone_boxes(zones: List[Dict]) -> Dict[str, Tuple[float, float, float, float]]:
    rows: Dict[int, List[Dict]] = {}
    for z in zones:
        rows.setdefault(LEVEL.get(z["zone_type"], 0), []).append(z)
    boxes = {}
    width, gap = 10.0, 0.4
    for lvl, zs in rows.items():
        n = len(zs)
        w = (width - gap * (n - 1)) / n
        for i, z in enumerate(sorted(zs, key=lambda z: (z["zone_type"] != "supervisory", z["zone_id"]))):
            x0 = i * (w + gap)
            y0 = lvl * 1.6
            boxes[z["zone_id"]] = (x0, y0, x0 + w, y0 + 1.15)
    return boxes


def build_topology(db: Database, highlight: str | None = None, show_tested: bool = True) -> Tuple[go.Figure, Dict]:
    zones = db.list_zones()
    assets = db.list_assets()
    policies = db.list_policies()
    boxes = _zone_boxes(zones)
    pos: Dict[str, Tuple[float, float]] = {}
    for z in zones:
        za = [a for a in assets if a["zone_id"] == z["zone_id"]]
        x0, y0, x1, y1 = boxes[z["zone_id"]]
        lvl = LEVEL.get(z["zone_type"], 0)
        stagger = {4: 0.0, 3: 0.55, 2: -0.35, 1: 0.3}.get(lvl, 0.0)
        for i, a in enumerate(za):
            x = x0 + (x1 - x0) * (i + 1) / (len(za) + 1) + stagger
            pos[a["asset_id"]] = (min(max(x, x0 + 0.4), x1 - 0.4), y0 + 0.5)
    gw = (11.4, 4.0)
    pos["UNKNOWN"] = (11.4, 5.9)

    fig = go.Figure()
    shapes, ann = [], []
    for z in zones:
        x0, y0, x1, y1 = boxes[z["zone_id"]]
        col = z.get("color") or "#4b8bbe"
        shapes.append(dict(type="rect", x0=x0, y0=y0, x1=x1, y1=y1, line=dict(color=col, width=2),
                           fillcolor=col, opacity=0.13, layer="below"))
        ann.append(dict(x=x0 + 0.08, y=y1 - 0.08, text=f"<b>{z['name']}</b>  <span style='font-size:10px'>"
                                                          f"{z['zone_id']} · {z['purdue_level']} · SL-T {z['security_level_target']}</span>",
                        showarrow=False, xanchor="left", yanchor="top", font=dict(color=col, size=12)))
    # gateway
    shapes.append(dict(type="rect", x0=10.65, y0=1.4, x1=12.15, y1=7.4, line=dict(color="#f59e0b", width=1, dash="dot"),
                       fillcolor="rgba(245,158,11,0.05)", layer="below"))
    ann.append(dict(x=11.4, y=7.35, text="<b>Policy Enforcement<br>Gateway</b>", showarrow=False, yanchor="top",
                    font=dict(color="#f59e0b", size=11)))
    ann.append(dict(x=11.4, y=1.55, text="all lab flows traverse<br>127.0.0.1:gateway", showarrow=False,
                    yanchor="bottom", font=dict(color="#94a3b8", size=9)))

    # edges
    edges: Dict[Tuple[str, str, int], Dict] = {}
    for p in policies:
        if p.source_asset in pos and p.dest_asset in pos and p.dest_port != "ANY" and p.source_asset != "UNKNOWN":
            k = (p.source_asset, p.dest_asset, int(p.dest_port))
            if p.action.value == "ALLOW":
                edges[k] = {"kind": "allowed" if p.enabled else "disabled", "label": f"{p.policy_id} TCP/{p.dest_port}"}
    if show_tested:
        for r in db.latest_validation_per_scenario():
            src = r["source_asset"] if r["source_asset"] in pos else "UNKNOWN"
            if r["dest_asset"] not in pos:
                continue
            k = (src, r["dest_asset"], int(r["dest_port"]))
            if not r["passed"]:
                kind = "violation"
            elif r["actual_action"] == "ALLOW":
                kind = "validated"
            else:
                kind = "blocked"
            edges[k] = {"kind": kind, "label": f"{r['scenario_id']} TCP/{r['dest_port']} -> {r['actual_action']} "
                                               f"({r['matched_policy'] or 'default'})"}
    legend_done = set()
    pair_members: Dict[frozenset, List] = {}
    for k in edges:
        pair_members.setdefault(frozenset((k[0], k[1])), []).append(k)
    for (s, d, port), e in edges.items():
        col, dash, name = EDGE_STYLE[e["kind"]]
        (x0, y0), (x1, y1) = pos[s], pos[d]
        group = sorted(pair_members[frozenset((s, d))])
        if len(group) > 1:  # offset parallel edges between the same pair so they stay distinguishable
            j = group.index((s, d, port))
            off = (j - (len(group) - 1) / 2) * 0.22
            dx, dy = x1 - x0, y1 - y0
            ln = max((dx * dx + dy * dy) ** 0.5, 1e-6)
            px_, py_ = -dy / ln * off, dx / ln * off
            x0, y0, x1, y1 = x0 + px_, y0 + py_, x1 + px_, y1 + py_
        dim = highlight and highlight not in (s, d)
        fig.add_trace(go.Scatter(x=[x0, x1], y=[y0, y1], mode="lines", line=dict(color=col, width=1.4 if dim else 2.6,
                                 dash=dash), opacity=0.25 if dim else 0.95, hoverinfo="text",
                                 text=f"{s} -> {d} : TCP/{port}<br>{e['label']}", name=name,
                                 showlegend=e["kind"] not in legend_done, legendgroup=e["kind"]))
        legend_done.add(e["kind"])
        ann.append(dict(x=x1, y=y1, ax=x0, ay=y0, xref="x", yref="y", axref="x", ayref="y", showarrow=True,
                        arrowhead=3, arrowsize=1.2, arrowwidth=1.6, arrowcolor=col, opacity=0.25 if dim else 0.9,
                        standoff=14, startstandoff=10, text=""))
        mx, my = x0 + (x1 - x0) * 0.55, y0 + (y1 - y0) * 0.55
        fig.add_trace(go.Scatter(x=[mx], y=[my], mode="markers", marker=dict(size=6, color=col), hoverinfo="text",
                                 text=f"{s} -> {d} : TCP/{port}<br>{e['label']}", showlegend=False))
    for k in EDGE_STYLE:
        if k not in legend_done:
            col, dash, name = EDGE_STYLE[k]
            fig.add_trace(go.Scatter(x=[None], y=[None], mode="lines", line=dict(color=col, dash=dash, width=2.6),
                                     name=name))

    # nodes
    icon = {"Programmable Logic Controller": "square", "Operator HMI": "diamond", "SCADA Server": "hexagon",
            "Jump Host": "star"}
    xs, ys, txt, hov, sym, cols, sizes = [], [], [], [], [], [], []
    zc = {z["zone_id"]: z.get("color") or "#4b8bbe" for z in zones}
    for a in assets:
        x, y = pos[a["asset_id"]]
        xs.append(x); ys.append(y); txt.append(f"<b>{a['asset_id']}</b><br>{a['logical_ip']}")
        svcs = ", ".join(f"{s['service_name']}/{s['logical_port']}" for s in a["services"]) or "none"
        hov.append(f"<b>{a['name']}</b> ({a['asset_id']})<br>{a['device_type']}<br>Zone {a['zone_id']}<br>"
                   f"Logical IP {a['logical_ip']} (simulated)<br>Loopback {a['loopback_alias']}<br>Services: {svcs}")
        sym.append(icon.get(a["device_type"], "circle"))
        cols.append(zc.get(a["zone_id"]))
        sizes.append(26 if highlight == a["asset_id"] else 20)
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers+text", text=txt, textposition="bottom center",
                             textfont=dict(size=10, color="#e2e8f0"), hovertext=hov, hoverinfo="text",
                             marker=dict(size=sizes, symbol=sym, color=cols, line=dict(color="#e2e8f0", width=1.5)),
                             showlegend=False))
    fig.add_trace(go.Scatter(x=[gw[0]], y=[gw[1]], mode="markers+text", text=["<b>PEG</b>"], textposition="middle right",
                             marker=dict(size=34, symbol="diamond-wide", color="#f59e0b", line=dict(color="#fff", width=1)),
                             hovertext=["Policy Enforcement Gateway (127.0.0.1). Evaluates every request; "
                                        "forwards only ALLOW."], hoverinfo="text", showlegend=False))
    if any(k[0] == "UNKNOWN" for k in edges):
        fig.add_trace(go.Scatter(x=[pos["UNKNOWN"][0]], y=[pos["UNKNOWN"][1]], mode="markers+text",
                                 text=["UNKNOWN<br>127.66.6.66"], textposition="bottom center",
                                 textfont=dict(size=9, color="#fca5a5"),
                                 marker=dict(size=18, symbol="x", color="#ef4444"), hoverinfo="text",
                                 hovertext=["Unregistered device (not in inventory)"], showlegend=False))
    fig.update_layout(shapes=shapes, annotations=ann, height=640, margin=dict(l=10, r=10, t=10, b=10),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      xaxis=dict(visible=False, range=[-0.2, 12.4]), yaxis=dict(visible=False, range=[1.3, 7.6]),
                      legend=dict(orientation="h", yanchor="bottom", y=-0.08, font=dict(color="#cbd5e1", size=11)),
                      hoverlabel=dict(bgcolor="#0f172a", font_color="#e2e8f0"))
    return fig, {"edges": len(edges), "kinds": {k: sum(1 for e in edges.values() if e["kind"] == k) for k in EDGE_STYLE}}
