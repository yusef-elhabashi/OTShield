"""Seed / reset the baseline demonstration configuration."""
from __future__ import annotations

from ..database import Database
from . import baseline


def seed_baseline(db: Database, actor: str = "system") -> None:
    for z in baseline.ZONES:
        db.upsert_zone(z, actor=actor)
    for a in baseline.ASSETS:
        db.upsert_asset(a, actor=actor)
    for c in baseline.CONDUITS:
        db.upsert_conduit(c, actor=actor)
    for p in baseline.POLICIES:
        db.upsert_policy(p, actor=actor)
    for src, dst, port, cid in baseline.EXPECTED_RELATIONSHIPS:
        db.add_relationship(src, dst, port, cid, description="Expected baseline flow")
    for s in baseline.SCENARIOS:
        db.upsert_scenario(s)
    db.set_setting("default_action", "DENY", actor=actor)
    db.set_setting("demo_mode", "true", actor=actor)
    db.set_setting("baseline_version", "1.0", actor=actor)
    db.audit("baseline.seed", "database", "", {"zones": len(baseline.ZONES), "assets": len(baseline.ASSETS),
                                               "policies": len(baseline.POLICIES)}, actor=actor)


def init_database(db: Database) -> bool:
    """Create schema; seed baseline if empty. Returns True if seeded now."""
    db.initialize()
    if not db.is_seeded():
        seed_baseline(db)
        return True
    return False


def reset_demo(db: Database, backup_first: bool = True) -> dict:
    """Restore the baseline configuration and clear runtime results.

    Source code, reports and audit history are kept. A DB backup is taken first.
    """
    backup = str(db.backup(label="pre_reset")) if backup_first else None
    db.clear_runtime_and_config()
    seed_baseline(db)
    return {"backup": backup, "counts": db.counts()}


def restore_baseline_policies(db: Database, actor: str = "user") -> None:
    """Restore only the baseline policy set (removes non-baseline policies)."""
    base_ids = {p.policy_id for p in baseline.POLICIES}
    for p in db.list_policies():
        if p.policy_id not in base_ids:
            db.delete_policy(p.policy_id, actor=actor)
    for p in baseline.POLICIES:
        db.upsert_policy(p, actor=actor)
    db.audit("policy.restore_baseline", "policy", "", None, actor=actor)


def load_misconfig_pack(db: Database, actor: str = "user") -> list:
    for p in baseline.MISCONFIG_PACK:
        db.upsert_policy(p, actor=actor)
    db.audit("policy.load_misconfig_pack", "policy", "", [p.policy_id for p in baseline.MISCONFIG_PACK], actor=actor)
    return [p.policy_id for p in baseline.MISCONFIG_PACK]
