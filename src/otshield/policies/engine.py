"""Deterministic policy evaluation.

Evaluation algorithm (documented in docs/POLICY_EVALUATION.md):

1. Disabled policies are ignored (recorded as SKIPPED_DISABLED in the trace).
2. Enabled policies are grouped by priority. LOWER number = HIGHER priority.
3. Priority groups are examined from highest priority (lowest number) down.
4. The first priority group that contains at least one matching policy decides:
   - if any matching policy in that group is DENY  -> DENY  (deny-overrides)
   - otherwise                                     -> ALLOW
   The reported matched policy is the first DENY (or ALLOW) match in that group,
   ordered by policy_id, so the result is reproducible.
5. If no enabled policy matches, the default action applies (DENY by default).

Match semantics per field:
- source_zone / dest_zone : equal to the resolved zone, or ANY.
- source_asset / dest_asset: equal to the resolved asset id, or ANY.
  The special value UNKNOWN in source_asset matches only requests whose source
  identity is not present in the asset inventory.
- protocol : equal, or ANY.
- dest_port: equal (as string), or ANY.
A request from an UNKNOWN source never matches a rule that names a specific
source zone or asset.
"""
from __future__ import annotations

from itertools import groupby
from typing import Iterable, List, Tuple

from ..models import ANY, UNKNOWN, Action, ConnectionRequest, Decision, Policy, TraceStep


def match_reason(p: Policy, r: ConnectionRequest) -> Tuple[bool, str]:
    """Return (matched, human-readable reason)."""
    src_unknown = r.source_asset == UNKNOWN
    if p.source_asset == UNKNOWN:
        if not src_unknown:
            return False, "rule applies only to UNKNOWN sources; source is a registered asset"
    elif p.source_asset != ANY and p.source_asset != r.source_asset:
        return False, f"source asset {r.source_asset} != {p.source_asset}"
    if p.source_zone != ANY:
        if src_unknown or p.source_zone != r.source_zone:
            return False, f"source zone {r.source_zone} != {p.source_zone}"
    if p.dest_zone != ANY and p.dest_zone != r.dest_zone:
        return False, f"destination zone {r.dest_zone} != {p.dest_zone}"
    if p.dest_asset != ANY and p.dest_asset != r.dest_asset:
        return False, f"destination asset {r.dest_asset} != {p.dest_asset}"
    if p.protocol != ANY and p.protocol != r.protocol.upper():
        return False, f"protocol {r.protocol} != {p.protocol}"
    if p.dest_port != ANY and p.dest_port != str(r.dest_port):
        return False, f"port {r.dest_port} != {p.dest_port}"
    return True, "all selectors match"


def policy_matches(p: Policy, r: ConnectionRequest) -> bool:
    return match_reason(p, r)[0]


class PolicyEngine:
    def __init__(self, policies: Iterable[Policy], default_action: Action = Action.DENY):
        self.policies: List[Policy] = list(policies)
        self.default_action = Action(default_action)

    def ordered(self) -> List[Policy]:
        return sorted(self.policies, key=lambda p: (p.priority, p.policy_id))

    def evaluate(self, req: ConnectionRequest) -> Decision:
        trace: List[TraceStep] = []
        enabled = []
        for p in self.ordered():
            if not p.enabled:
                trace.append(TraceStep(policy_id=p.policy_id, priority=p.priority, action=p.action.value,
                                       outcome="SKIPPED_DISABLED", reason="policy disabled"))
            else:
                enabled.append(p)

        decision = None
        for prio, group_iter in groupby(enabled, key=lambda p: p.priority):
            group = list(group_iter)
            if decision is not None:
                for p in group:
                    trace.append(TraceStep(policy_id=p.policy_id, priority=p.priority, action=p.action.value,
                                           outcome="NOT_REACHED", reason="decision made at higher priority"))
                continue
            matches = []
            for p in group:
                ok, why = match_reason(p, req)
                trace.append(TraceStep(policy_id=p.policy_id, priority=p.priority, action=p.action.value,
                                       outcome="MATCH" if ok else "NO_MATCH", reason=why))
                if ok:
                    matches.append(p)
            if matches:
                denies = [m for m in matches if m.action == Action.DENY]
                if denies:
                    winner = denies[0]
                    if len(matches) > len(denies):
                        reason = (f"priority {prio}: {len(denies)} DENY and {len(matches) - len(denies)} ALLOW "
                                  f"match -> deny-overrides, {winner.policy_id} applied")
                    else:
                        reason = f"priority {prio}: {winner.policy_id} (DENY) matched"
                    decision = Decision(action=Action.DENY, matched_policy=winner.policy_id, is_default=False,
                                        reason=reason, trace=[])
                else:
                    winner = matches[0]
                    decision = Decision(action=Action.ALLOW, matched_policy=winner.policy_id, is_default=False,
                                        reason=f"priority {prio}: {winner.policy_id} (ALLOW) matched", trace=[])

        if decision is None:
            decision = Decision(action=self.default_action, matched_policy=None, is_default=True,
                                reason=f"no enabled policy matched -> default {self.default_action.value}", trace=[])
        decision.trace = sorted(trace, key=lambda t: (t.priority, t.policy_id))  # stable, priority order
        return decision
