# OTShield - Security Review

Scope: the local application as shipped. Reviewed on 2026-12-19 against the source code and the automated tests.
This is a self-review, not an independent assessment.

## Isolation model

| Control | Where | Evidence |
|---|---|---|
| Gateway refuses any non-loopback bind address | `gateway/gateway.py` | `test_gateway_refuses_non_loopback_bind` |
| Device services bind to 127.0.0.1 only | `virtual_lab/devices.py` | `test_lab_starts_all_services_on_loopback_only` |
| A non-loopback `bind_host` in the config is replaced with 127.0.0.1 | `utils/paths.py` | Code review |
| Asset aliases must be inside 127.0.0.0/8 | `models/entities.py` | Code review of the validator |
| Dashboard listens on 127.0.0.1 | `.streamlit/config.toml`, `run.py` | Code review |
| No free-form targets: sources, destinations and ports come from the inventory | `dashboard/app.py` | Code review |
| Denied requests are never forwarded | `gateway/gateway.py` | `test_denied_connection_never_reaches_destination` |
| A claimed name that contradicts the source address is denied | `gateway/gateway.py` | `test_identity_spoofing_is_denied` |
| Lab shutdown and sync need a random token made at each start | `virtual_lab/runner.py` | `test_admin_requires_token` |
| The launcher only stops processes it can identify as its own | `virtual_lab/control.py` | `test_launcher_safety.py` |

The project does not scan networks, contact industrial devices, change Windows Firewall or need administrator rights.

## Assumptions

- The Windows account and the machine are trusted. There is one local user.
- The lab holds only synthetic data.

## Known weaknesses

| Weakness | Effect | Why accepted, or what to do |
|---|---|---|
| The dashboard has no login | Anyone who can open port 8501 on this PC can edit the lab | Loopback only. Add authentication before any other use |
| Any local process can bind a 127.x address and pose as an asset | Lab results could be falsified locally | Inherent to loopback simulation; documented as a limitation |
| The admin token is stored in clear text in `data/lab_state.json` | A local process under the same account could stop the lab | It only controls the lab and changes at each start |
| Lab traffic is not encrypted | Readable by local administrators | Synthetic data on loopback |
| SQLite data and logs are not tamper-proof | Evidence could be edited by the local user | Suitable for a demo, not for audit use |
| The gateway accepts requests without rate limiting | A local process could overload it | Loopback only; add limits before public hosting |

## Not covered

Real devices and protocols, network-layer enforcement, dependency vulnerability scanning, penetration testing, and any
ISA/IEC 62443 assessment.

For public hosting, read `PUBLIC_DEMO_SECURITY_REVIEW.md` first.
