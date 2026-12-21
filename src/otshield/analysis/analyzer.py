"""Policy misconfiguration & segmentation analysis.

Findings are CONFIGURATION observations (misconfiguration, excessive
permission, policy conflict, segmentation weakness, unnecessary exposure,
unvalidated path). They are not claims of exploitable vulnerabilities. When a
validation run actually exercised the affected policy, the finding's
validation_status says so explicitly.
"""
from __future__ import annotations

import uuid
from itertools import combinations
from typing import Dict, List, Optional

from ..database import Database
from ..models import ANY, UNKNOWN, Action, Policy

SEVERITY_ORDER = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3, "Info": 4}


class PolicyAnalyzer:
    def __init__(self, db: Database):
        self.db = db
        self.zones = {z["zone_id"]: z for z in db.list_zones()}
        self.assets = {a["asset_id"]: a for a in db.list_assets()}
        self.conduits = db.list_conduits()
        self.policies: List[Policy] = db.list_policies()
        self.findings: List[Dict] = []

    # ------------------------------------------------------------- helpers
    def _eff_zone(self, zone: str, asset: str) -> str:
        if zone != ANY:
            return zone
        if asset not in (ANY, UNKNOWN) and asset in self.assets:
            return self.assets[asset]["zone_id"]
        return ANY

    def _ztype(self, zone: str) -> Optional[str]:
        return self.zones.get(zone, {}).get("zone_type")

    def _src_types(self, p: Policy) -> set:
        z = self._eff_zone(p.source_zone, p.source_asset)
        return {"*"} if z == ANY else {self._ztype(z)}

    def _dst_types(self, p: Policy) -> set:
        z = self._eff_zone(p.dest_zone, p.dest_asset)
        return {"*"} if z == ANY else {self._ztype(z)}

    @staticmethod
    def _sel_covers(a: str, b: str) -> bool:
        return a == ANY or a == b

    def covers(self, a: Policy, b: Policy) -> bool:
        """True if every request matched by b is also matched by a."""
        # Source
        if a.source_asset == UNKNOWN or b.source_asset == UNKNOWN:
            if not (a.source_asset == UNKNOWN and b.source_asset == UNKNOWN) and not (
                    a.source_asset == ANY and a.source_zone == ANY):
                return False
        if not self._sel_covers(a.source_asset, b.source_asset):
            return False
        if a.source_zone != ANY and a.source_zone != self._eff_zone(b.source_zone, b.source_asset):
            return False
        # Destination
        if not self._sel_covers(a.dest_asset, b.dest_asset):
            return False
        if a.dest_zone != ANY and a.dest_zone != self._eff_zone(b.dest_zone, b.dest_asset):
            return False
        return self._sel_covers(a.protocol, b.protocol) and self._sel_covers(a.dest_port, b.dest_port)

    def overlaps(self, a: Policy, b: Policy) -> bool:
        def compat(x, y):
            return x == ANY or y == ANY or x == y

        if UNKNOWN in (a.source_asset, b.source_asset) and a.source_asset != b.source_asset:
            other = b if a.source_asset == UNKNOWN else a
            if other.source_asset != ANY or other.source_zone != ANY:
                return False
        sa = self._eff_zone(a.source_zone, a.source_asset)
        sb = self._eff_zone(b.source_zone, b.source_asset)
        da = self._eff_zone(a.dest_zone, a.dest_asset)
        dbz = self._eff_zone(b.dest_zone, b.dest_asset)
        return (compat(a.source_asset, b.source_asset) and compat(sa, sb) and compat(a.dest_asset, b.dest_asset)
                and compat(da, dbz) and compat(a.protocol, b.protocol) and compat(a.dest_port, b.dest_port))

    def _zones_of(self, *ps: Policy) -> List[str]:
        out = []
        for p in ps:
            for z in (self._eff_zone(p.source_zone, p.source_asset), self._eff_zone(p.dest_zone, p.dest_asset)):
                if z not in out:
                    out.append(z)
        return out

    def _conduit_for(self, src: str, dst: str) -> Optional[Dict]:
        for c in self.conduits:
            if c["source_zone"] == src and c["dest_zone"] == dst:
                return c
            if c["direction"] == "bidirectional" and c["source_zone"] == dst and c["dest_zone"] == src:
                return c
        return None

    def _validation_status(self, policy_ids: List[str], action: Optional[str]) -> str:
        """'Demonstrated' is used ONLY when real traffic matched the affected (single-rule) permission itself.

        For multi-rule findings (duplicate, conflict, shadow, multi-hop, ...) action is None: traffic through one
        of the rules does not demonstrate the finding, so the status only mentions related observed traffic.
        """
        if not policy_ids:
            return "Configuration finding (not traffic-tested)"
        q = ",".join("?" * len(policy_ids))
        if action:
            rows = self.db.query(f"SELECT run_id, scenario_id, actual_action, matched_policy FROM validation_results "
                                 f"WHERE matched_policy IN ({q}) AND actual_action=? ORDER BY id DESC LIMIT 1",
                                 list(policy_ids) + [action])
            if rows:
                r = rows[0]
                return (f"Demonstrated by validation run #{r['run_id']} ({r['scenario_id']}): gateway "
                        f"{r['actual_action']} via {r['matched_policy']}")
            att = self.db.query(f"SELECT request_id, decision, matched_policy FROM connection_attempts "
                                f"WHERE matched_policy IN ({q}) AND decision=? ORDER BY attempt_id DESC LIMIT 1",
                                list(policy_ids) + [action])
            if att:
                return (f"Observed in connection log ({att[0]['request_id']}: {att[0]['decision']} via "
                        f"{att[0]['matched_policy']})")
            return "Configuration finding (not traffic-tested)"
        att = self.db.query(f"SELECT DISTINCT matched_policy FROM connection_attempts WHERE matched_policy IN ({q})",
                            list(policy_ids))
        if att:
            return ("Configuration finding (rule-base analysis); related traffic observed via "
                    + ", ".join(sorted(a["matched_policy"] for a in att)))
        return "Configuration finding (rule-base analysis, not traffic-tested)"

    def _add(self, check_id: str, name: str, category: str, severity: str, policies: List[Policy], explanation: str,
             impact: str, remediation: str, evidence: str, status_action: Optional[str] = "ALLOW",
             zones: Optional[List[str]] = None):
        pids = [p.policy_id for p in policies]
        self.findings.append({
            "check_id": check_id, "name": name, "category": category, "severity": severity,
            "affected_policies": pids, "affected_zones": zones if zones is not None else self._zones_of(*policies),
            "explanation": explanation, "impact": impact, "remediation": remediation, "evidence": evidence,
            "validation_status": self._validation_status(pids, status_action) if pids
            else "Configuration finding (not traffic-tested)",
        })

    @staticmethod
    def _desc(p: Policy) -> str:
        return (f"{p.policy_id} [{p.action.value}, prio {p.priority}, {'enabled' if p.enabled else 'disabled'}] "
                f"{p.source_zone}/{p.source_asset} -> {p.dest_zone}/{p.dest_asset} {p.protocol}/{p.dest_port}")

    def reachability_graph(self):
        """Directed graph of asset->asset flows the CURRENT policy set would ALLOW (evaluated by the engine)."""
        import networkx as nx

        from ..models import ConnectionRequest
        from ..policies import PolicyEngine
        default = Action(self.db.get_setting("default_action", "DENY"))
        eng = PolicyEngine(self.policies, default)
        g = nx.DiGraph()
        for a in self.assets.values():
            g.add_node(a["asset_id"], zone=a["zone_id"], ztype=self._ztype(a["zone_id"]))
        for s in self.assets.values():
            for d in self.assets.values():
                if s["asset_id"] == d["asset_id"]:
                    continue
                for svc in d["services"]:
                    req = ConnectionRequest(request_id="graph", source_asset=s["asset_id"], source_zone=s["zone_id"],
                                            dest_asset=d["asset_id"], dest_zone=d["zone_id"],
                                            dest_port=int(svc["logical_port"]))
                    dec = eng.evaluate(req)
                    if dec.action == Action.ALLOW:
                        ports = g.edges[s["asset_id"], d["asset_id"]]["ports"] if g.has_edge(
                            s["asset_id"], d["asset_id"]) else []
                        g.add_edge(s["asset_id"], d["asset_id"], ports=ports + [svc["logical_port"]],
                                   policy=dec.matched_policy or "DEFAULT")
        return g

    def _multi_hop_paths(self):
        import networkx as nx
        g = self.reachability_graph()
        srcs = [n for n, a in g.nodes(data=True) if a["ztype"] == "enterprise"]
        dsts = [n for n, a in g.nodes(data=True) if a["ztype"] == "control"]
        for s in srcs:
            for d in dsts:
                if g.has_edge(s, d):
                    continue  # direct paths are covered by IT_TO_PLC
                paths = sorted(nx.all_simple_paths(g, s, d, cutoff=4), key=len)[:5]
                if not paths:
                    continue

                def fmt(path):
                    return " -> ".join(f"{a}" + (f" [TCP/{','.join(map(str, g.edges[a, b]['ports']))} via "
                                                 f"{g.edges[a, b]['policy']}]" if b else "")
                                       for a, b in zip(path, path[1:] + [None]))

                def is_brokered(path):
                    return all(self._ztype(self.assets[n]["zone_id"]) == "dmz" for n in path[1:-1])

                brokered = all(is_brokered(p) for p in paths)
                pids = []
                for path in paths:
                    for a, b in zip(path, path[1:]):
                        pid = g.edges[a, b]["policy"]
                        if pid != "DEFAULT" and pid not in pids:
                            pids.append(pid)
                pols = [p for p in (self.db.get_policy(x) for x in pids) if p]
                via = sorted({n for p in paths for n in p[1:-1]})
                self._add("MULTI_HOP_PATH", "Indirect Enterprise-to-Control path", "Segmentation Weakness",
                          "Low" if brokered else "High", pols,
                          f"{s} cannot reach {d} directly, but can through {len(paths)} multi-hop path(s) via "
                          f"{', '.join(via)}.",
                          "Compromise of an intermediate host gives Enterprise IT an onward path to the PLC."
                          + (" All paths are brokered by the OT DMZ (expected design)." if brokered else
                             " At least one path is NOT brokered by the OT DMZ."),
                          "Harden and monitor intermediate hosts (MFA, session recording, application allow-listing);"
                          " remove onward hops that are not required.", " | ".join(fmt(p) for p in paths),
                          status_action=None)

    # -------------------------------------------------------------- checks
    def run(self, persist: bool = True) -> List[Dict]:
        self.findings = []
        enabled = [p for p in self.policies if p.enabled]
        allows = [p for p in enabled if p.action == Action.ALLOW]

        for p in allows:
            src_any = p.source_zone == ANY and p.source_asset == ANY
            dst_any = p.dest_zone == ANY and p.dest_asset == ANY
            # 1. Any-to-Any
            if src_any and dst_any:
                self._add("ANY_TO_ANY", "Any-to-Any allow rule", "Excessive Permission", "Critical", [p],
                          "The rule permits every source to reach every destination"
                          + (" on every service." if p.dest_port == ANY else f" on TCP/{p.dest_port}."),
                          "Collapses all zone boundaries; any compromised asset can reach PLCs and every other zone.",
                          "Remove the rule or replace it with specific source/destination/service rules backed by "
                          "a conduit.", self._desc(p))
                continue
            # 2/3. Broad source / destination
            if src_any:
                self._add("BROAD_SOURCE", "Overly broad source", "Excessive Permission", "High", [p],
                          "Source zone and source asset are both ANY.",
                          "Assets from every zone (including Enterprise IT) inherit this access.",
                          "Restrict the source to the specific zone and asset(s) that require the flow.", self._desc(p))
            elif p.source_asset == ANY and "control" in self._dst_types(p):
                self._add("BROAD_SOURCE", "Zone-wide source into Control zone", "Excessive Permission", "Medium", [p],
                          f"Every asset in {p.source_zone} may initiate this flow into the control zone.",
                          "New or compromised assets in the source zone automatically gain PLC access.",
                          "Name the specific source asset(s).", self._desc(p))
            if dst_any:
                self._add("BROAD_DEST", "Overly broad destination", "Excessive Permission", "High", [p],
                          "Destination zone and destination asset are both ANY.",
                          "The source can reach every zone, including the control zone.",
                          "Restrict the destination to specific assets.", self._desc(p))
            elif p.dest_asset == ANY and "control" in self._dst_types(p):
                self._add("BROAD_DEST", "Zone-wide destination in Control zone", "Excessive Permission", "Medium", [p],
                          "The rule targets every asset in the control zone.",
                          "All PLCs are exposed instead of only the controller that requires access.",
                          "Name the specific PLC(s).", self._desc(p))
            # 5. IT -> PLC
            if "enterprise" in self._src_types(p) and self._dst_types(p) & {"control"}:
                self._add("IT_TO_PLC", "Direct Enterprise IT to Control access", "Segmentation Weakness", "Critical",
                          [p], "Enterprise IT is permitted to reach the control zone directly, bypassing the OT DMZ.",
                          "IT-borne malware or a phished user could reach PLC services directly.",
                          "Remove the rule. Broker any required access through the OT DMZ jump server.", self._desc(p))
            elif src_any and dst_any is False and self._dst_types(p) & {"control"}:
                self._add("IT_TO_PLC", "Control zone reachable from any zone (incl. Enterprise)",
                          "Segmentation Weakness", "High", [p],
                          "Source ANY includes Enterprise IT, so IT can reach the control zone.",
                          "Same exposure as a direct IT-to-PLC rule.", "Restrict the source.", self._desc(p))
            # 6. PLC -> IT / outbound
            if "control" in self._src_types(p) and (self._dst_types(p) & {"enterprise", "*", "dmz"}):
                sev = "High" if self._dst_types(p) & {"enterprise", "*"} else "Medium"
                self._add("PLC_OUTBOUND", "Control zone initiates outbound connections", "Unnecessary Exposure", sev,
                          [p], "PLCs are permitted to initiate connections towards higher-level zones.",
                          "Provides an exfiltration / command-and-control path out of the control zone.",
                          "PLCs should only respond to supervisory polling. Remove or tightly scope the rule.",
                          self._desc(p))
            # 13. Excessive service permission
            if (p.dest_port == ANY or p.protocol == ANY) and not (src_any and dst_any):
                sev = "High" if self._dst_types(p) & {"control", "*"} else "Medium"
                self._add("EXCESSIVE_SERVICE", "Excessive service permission", "Excessive Permission", sev, [p],
                          "The allow rule does not restrict the destination service (port/protocol ANY).",
                          "Every service on the destination is exposed, including programming/management services.",
                          "Specify the exact service (e.g. TCP/502) required.", self._desc(p))
            # 4 / 14. Cross-zone without conduit, or service outside conduit
            sz = self._eff_zone(p.source_zone, p.source_asset)
            dz = self._eff_zone(p.dest_zone, p.dest_asset)
            if ANY not in (sz, dz) and UNKNOWN not in (sz, dz) and sz != dz:
                c = self._conduit_for(sz, dz)
                if c is None:
                    self._add("NO_CONDUIT", "Cross-zone access without a defined conduit", "Segmentation Weakness",
                              "High" if "control" in (self._ztype(sz), self._ztype(dz)) else "Medium", [p],
                              f"No conduit is defined from {sz} to {dz}, yet the policy permits traffic.",
                              "Unexpected communication relationship outside the zones-and-conduits design.",
                              "Define and review a conduit for this flow, or remove the policy.", self._desc(p))
                elif p.dest_port == ANY or f"TCP/{p.dest_port}" not in c["permitted_services"]:
                    self._add("SERVICE_OUTSIDE_CONDUIT", "Service not permitted by conduit", "Segmentation Weakness",
                              "Medium", [p],
                              f"Conduit {c['conduit_id']} permits {c['permitted_services']}, the policy allows "
                              f"{p.protocol}/{p.dest_port}.",
                              "The policy grants more than the conduit design intends.",
                              "Align the policy service with the conduit or update the conduit design.", self._desc(p))
                elif self._ztype(sz) == "dmz" and self._ztype(dz) == "control":
                    self._add("DMZ_TO_CONTROL", "OT DMZ reaches Control zone", "Segmentation Weakness", "Low", [p],
                              "A conduit exists and the rule is justified, but the DMZ reaches Level 1 directly.",
                              "If the jump server is compromised it can reach PLC programming services.",
                              "Keep it scoped to one asset/service, require MFA and session recording on the jump "
                              "server, and consider routing via the supervisory zone.", self._desc(p))

        # 7/8/9. Pairwise: duplicate, conflict, shadow
        ordered = sorted(enabled, key=lambda p: (p.priority, p.policy_id))
        dup_seen = set()
        for a, b in combinations(ordered, 2):
            same_sel = (a.source_zone, a.source_asset, a.dest_zone, a.dest_asset, a.protocol, a.dest_port) == \
                       (b.source_zone, b.source_asset, b.dest_zone, b.dest_asset, b.protocol, b.dest_port)
            if same_sel and a.action == b.action:
                dup_seen.add((a.policy_id, b.policy_id))
                self._add("DUPLICATE", "Duplicate policies", "Misconfiguration", "Low", [a, b],
                          "Two enabled policies have identical selectors and action.",
                          "Rule-base noise: removing one copy later may not change behaviour as expected.",
                          "Delete the redundant copy.", f"{self._desc(a)} | {self._desc(b)}", status_action=None)
                continue
            if a.priority == b.priority and a.action != b.action and self.overlaps(a, b):
                deny = a if a.action == Action.DENY else b
                self._add("CONFLICT", "Conflicting policies (same priority)", "Policy Conflict", "Medium", [a, b],
                          f"Overlapping rules with opposite actions at priority {a.priority}. Deny-overrides makes "
                          f"{deny.policy_id} win where they overlap.",
                          "The ALLOW rule's intended traffic is silently blocked (or the intent is unclear).",
                          "Resolve the intent: delete one rule or give them distinct priorities.",
                          f"{self._desc(a)} | {self._desc(b)}", status_action=None)
            if a.priority < b.priority and self.covers(a, b):
                same = a.action == b.action
                self._add("SHADOWED", "Shadowed policy", "Misconfiguration", "Low" if same else "Medium", [b, a],
                          f"{b.policy_id} can never decide: {a.policy_id} (higher priority {a.priority}) matches every "
                          f"request {b.policy_id} matches" + (" with the same action." if same else
                                                              f" and applies {a.action.value}."),
                          "Redundant rule" if same else f"The intended {b.action.value} of {b.policy_id} never "
                                                         f"takes effect; reviewers may misread the rule base.",
                          f"Remove {b.policy_id} or re-order priorities to reflect the intended behaviour.",
                          f"shadowed: {self._desc(b)} | by: {self._desc(a)}", status_action=None)

        # 10. Disabled / unused
        for p in self.policies:
            if not p.enabled:
                self._add("DISABLED", "Disabled policy retained", "Misconfiguration", "Info", [p],
                          "The policy is disabled and is ignored by the engine.",
                          "Accidental re-enabling would restore the access" +
                          (" (broad access to Control)." if p.action == Action.ALLOW else "."),
                          "Delete disabled rules that are no longer needed.", self._desc(p), status_action=None)
        used = {r["matched_policy"] for r in self.db.query(
            "SELECT DISTINCT matched_policy FROM connection_attempts WHERE matched_policy IS NOT NULL")}
        validated = {r["matched_policy"] for r in self.db.query(
            "SELECT DISTINCT matched_policy FROM validation_results WHERE matched_policy IS NOT NULL")}
        has_traffic = bool(self.db.query_one("SELECT 1 x FROM connection_attempts LIMIT 1"))
        for p in allows:
            if p.policy_id not in validated:
                self._add("UNVALIDATED", "Unvalidated communication path", "Unvalidated Communication Path", "Info",
                          [p], "No validation scenario has exercised this allow policy yet.",
                          "Its real behaviour has not been confirmed by a test.",
                          "Add or run a validation scenario that covers this policy.", self._desc(p),
                          status_action=None)
            if has_traffic and p.policy_id not in used:
                self._add("UNUSED", "Unused allow policy", "Misconfiguration", "Low", [p],
                          "No recorded connection attempt has matched this allow policy.",
                          "Unused permissions increase attack surface without operational benefit.",
                          "Confirm the business need; remove if not required.", self._desc(p), status_action=None)

        # 11. Missing justification
        for p in enabled:
            if not p.justification.strip():
                self._add("NO_JUSTIFICATION", "Missing policy justification", "Misconfiguration",
                          "Medium" if p.action == Action.ALLOW else "Low", [p],
                          "The policy has no documented business/operational justification.",
                          "Unjustified permissions cannot be reviewed or recertified.",
                          "Document the justification and owner, or remove the rule.", self._desc(p), status_action=None)

        # 12. Insecure default
        default = self.db.get_setting("default_action", "DENY")
        if default != "DENY":
            self._add("INSECURE_DEFAULT", "Insecure default action", "Misconfiguration", "Critical", [],
                      f"The gateway default action is {default}: unmatched traffic is permitted.",
                      "Every path not explicitly denied is open; default-deny is lost.",
                      "Set the default action to DENY (Settings page).", f"system_settings.default_action={default}",
                      zones=["ALL"])
        if not any(p.source_asset == UNKNOWN and p.action == Action.DENY and p.enabled for p in self.policies):
            self._add("NO_UNKNOWN_DENY", "No explicit deny for unknown assets", "Misconfiguration", "Low", [],
                      "Unknown identities are only handled by the default action.",
                      "An ANY-source allow rule would also admit unregistered devices.",
                      "Add a high-priority DENY rule for UNKNOWN sources.", "no enabled UNKNOWN-source DENY rule",
                      zones=["ALL"])

        # Multi-hop reachability (NetworkX): which assets can reach control assets in >1 hop?
        self._multi_hop_paths()

        # Observed relationships not covered by any conduit
        for r in self.db.query("""SELECT source_zone, dest_zone, dest_port, COUNT(*) n, MAX(request_id) rid
                                  FROM connection_attempts WHERE decision='ALLOW' AND source_zone!=dest_zone
                                  GROUP BY source_zone, dest_zone, dest_port"""):
            c = self._conduit_for(r["source_zone"], r["dest_zone"])
            if c is None or f"TCP/{r['dest_port']}" not in c["permitted_services"]:
                self.findings.append({
                    "check_id": "OBSERVED_UNEXPECTED", "name": "Unexpected observed communication",
                    "category": "Unexpected Communication Relationship", "severity": "High",
                    "affected_policies": [], "affected_zones": [r["source_zone"], r["dest_zone"]],
                    "explanation": f"{r['n']} allowed connection(s) {r['source_zone']} -> {r['dest_zone']} TCP/"
                                   f"{r['dest_port']} were recorded, but no conduit permits this service.",
                    "impact": "Traffic is flowing outside the intended segmentation design.",
                    "remediation": "Identify the permitting policy, remove it or formally add the conduit.",
                    "evidence": f"connection_attempts e.g. {r['rid']}",
                    "validation_status": "Demonstrated by recorded gateway traffic",
                })

        self.findings.sort(key=lambda f: (SEVERITY_ORDER[f["severity"]], f["check_id"]))
        for i, f in enumerate(self.findings, 1):
            f["finding_id"] = f"F-{i:03d}"
        if persist:
            self.db.replace_findings(f"AN-{uuid.uuid4().hex[:8].upper()}", self.findings)
            self.db.audit("analysis.run", "analysis", "", {"findings": len(self.findings)}, actor="system")
        return self.findings


def run_analysis(db: Database, persist: bool = True) -> List[Dict]:
    return PolicyAnalyzer(db).run(persist=persist)
