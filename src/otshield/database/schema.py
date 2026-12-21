"""SQLite schema with versioned migrations."""

SCHEMA_VERSION = 1

MIGRATIONS = {
    1: r"""
CREATE TABLE IF NOT EXISTS zones (
    zone_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    zone_type TEXT NOT NULL,
    purdue_level TEXT DEFAULT '',
    security_level_target INTEGER DEFAULT 1 CHECK (security_level_target BETWEEN 0 AND 4),
    description TEXT DEFAULT '',
    color TEXT DEFAULT '#4b8bbe',
    created_at TEXT NOT NULL,
    modified_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS assets (
    asset_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    device_type TEXT NOT NULL,
    zone_id TEXT NOT NULL REFERENCES zones(zone_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    logical_ip TEXT NOT NULL UNIQUE,
    loopback_alias TEXT DEFAULT '',
    security_role TEXT DEFAULT '',
    trust_classification TEXT DEFAULT 'trusted',
    description TEXT DEFAULT '',
    status TEXT DEFAULT 'active',
    simulated INTEGER NOT NULL DEFAULT 1,
    first_created TEXT NOT NULL,
    last_seen TEXT
);
CREATE INDEX IF NOT EXISTS ix_assets_zone ON assets(zone_id);

CREATE TABLE IF NOT EXISTS service_registry (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id TEXT NOT NULL REFERENCES assets(asset_id) ON DELETE CASCADE,
    service_name TEXT NOT NULL,
    protocol TEXT NOT NULL DEFAULT 'TCP',
    logical_port INTEGER NOT NULL,
    local_host TEXT NOT NULL DEFAULT '127.0.0.1',
    local_port INTEGER,
    description TEXT DEFAULT '',
    UNIQUE(asset_id, logical_port)
);
CREATE INDEX IF NOT EXISTS ix_service_asset ON service_registry(asset_id);

CREATE TABLE IF NOT EXISTS conduits (
    conduit_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    source_zone TEXT NOT NULL REFERENCES zones(zone_id) ON DELETE RESTRICT,
    dest_zone TEXT NOT NULL REFERENCES zones(zone_id) ON DELETE RESTRICT,
    direction TEXT NOT NULL DEFAULT 'unidirectional',
    permitted_services TEXT NOT NULL DEFAULT '[]',
    description TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    modified_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS topology_relationships (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_asset TEXT NOT NULL REFERENCES assets(asset_id) ON DELETE CASCADE,
    dest_asset TEXT NOT NULL REFERENCES assets(asset_id) ON DELETE CASCADE,
    logical_port INTEGER NOT NULL,
    relationship TEXT NOT NULL DEFAULT 'expected',
    conduit_id TEXT REFERENCES conduits(conduit_id) ON DELETE SET NULL,
    description TEXT DEFAULT '',
    UNIQUE(source_asset, dest_asset, logical_port)
);

CREATE TABLE IF NOT EXISTS policies (
    policy_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    source_zone TEXT NOT NULL DEFAULT 'ANY',
    source_asset TEXT NOT NULL DEFAULT 'ANY',
    dest_zone TEXT NOT NULL DEFAULT 'ANY',
    dest_asset TEXT NOT NULL DEFAULT 'ANY',
    protocol TEXT NOT NULL DEFAULT 'TCP',
    dest_port TEXT NOT NULL DEFAULT 'ANY',
    action TEXT NOT NULL CHECK (action IN ('ALLOW','DENY')),
    priority INTEGER NOT NULL DEFAULT 100,
    enabled INTEGER NOT NULL DEFAULT 1,
    justification TEXT DEFAULT '',
    owner TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    modified_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_policies_prio ON policies(priority, policy_id);

CREATE TABLE IF NOT EXISTS scenario_definitions (
    scenario_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    source_asset TEXT NOT NULL,
    dest_asset TEXT NOT NULL,
    dest_port INTEGER NOT NULL,
    protocol TEXT NOT NULL DEFAULT 'TCP',
    expected_action TEXT NOT NULL CHECK (expected_action IN ('ALLOW','DENY')),
    expected_reach INTEGER NOT NULL,
    category TEXT DEFAULT 'baseline',
    explanation TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS scenario_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id TEXT,
    scenario_id TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL DEFAULT 'RUNNING',
    triggered_by TEXT DEFAULT 'user',
    note TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_runs_scenario ON scenario_runs(scenario_id);

CREATE TABLE IF NOT EXISTS connection_attempts (
    attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT NOT NULL UNIQUE,
    timestamp TEXT NOT NULL,
    claimed_source TEXT,
    peer_address TEXT,
    identity_basis TEXT,
    source_asset TEXT,
    source_zone TEXT,
    dest_asset TEXT,
    dest_zone TEXT,
    protocol TEXT,
    dest_port INTEGER,
    service_name TEXT,
    decision TEXT NOT NULL,
    matched_policy TEXT,
    forwarded INTEGER NOT NULL DEFAULT 0,
    result TEXT NOT NULL,
    latency_ms REAL,
    run_id INTEGER REFERENCES scenario_runs(run_id) ON DELETE SET NULL,
    scenario_id TEXT
);
CREATE INDEX IF NOT EXISTS ix_attempts_ts ON connection_attempts(timestamp);
CREATE INDEX IF NOT EXISTS ix_attempts_policy ON connection_attempts(matched_policy);

CREATE TABLE IF NOT EXISTS policy_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT NOT NULL REFERENCES connection_attempts(request_id) ON DELETE CASCADE,
    timestamp TEXT NOT NULL,
    decision TEXT NOT NULL,
    matched_policy TEXT,
    is_default INTEGER NOT NULL,
    reason TEXT,
    trace_json TEXT NOT NULL,
    policy_snapshot_json TEXT
);
CREATE INDEX IF NOT EXISTS ix_decisions_req ON policy_decisions(request_id);

CREATE TABLE IF NOT EXISTS service_receipts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT NOT NULL,
    asset_id TEXT NOT NULL,
    service_name TEXT,
    logical_port INTEGER,
    local_port INTEGER,
    received_at TEXT NOT NULL,
    payload_json TEXT
);
CREATE INDEX IF NOT EXISTS ix_receipts_req ON service_receipts(request_id);

CREATE TABLE IF NOT EXISTS validation_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES scenario_runs(run_id) ON DELETE CASCADE,
    scenario_id TEXT NOT NULL,
    request_id TEXT,
    timestamp TEXT NOT NULL,
    source_asset TEXT,
    dest_asset TEXT,
    dest_port INTEGER,
    service_name TEXT,
    expected_action TEXT,
    actual_action TEXT,
    expected_reach INTEGER,
    actual_reach INTEGER,
    matched_policy TEXT,
    passed INTEGER NOT NULL,
    evidence_json TEXT,
    phase TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_vr_scenario ON validation_results(scenario_id);

CREATE TABLE IF NOT EXISTS security_findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    analysis_id TEXT NOT NULL,
    finding_id TEXT NOT NULL,
    check_id TEXT NOT NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    severity TEXT NOT NULL,
    affected_policies TEXT,
    affected_zones TEXT,
    explanation TEXT,
    impact TEXT,
    remediation TEXT,
    evidence TEXT,
    validation_status TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    entity_type TEXT,
    entity_id TEXT,
    details TEXT
);
CREATE INDEX IF NOT EXISTS ix_audit_ts ON audit_logs(timestamp);

CREATE TABLE IF NOT EXISTS system_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    modified_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS report_metadata (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    report_type TEXT NOT NULL,
    path TEXT NOT NULL,
    summary TEXT
);

CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER NOT NULL,
    applied_at TEXT NOT NULL
);
"""
}

# Tables cleared by a demo reset (configuration is re-seeded afterwards).
RESET_TABLES = [
    "validation_results", "service_receipts", "policy_decisions", "connection_attempts",
    "scenario_runs", "security_findings", "topology_relationships", "service_registry",
    "policies", "conduits", "assets", "zones", "scenario_definitions",
]
