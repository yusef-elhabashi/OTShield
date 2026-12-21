# OTShield
## Industrial Network Segmentation & Security Validation Platform

*Technical Report*  
*Version 1.0.0 - generated 2026-12-20 17:43*  
*Educational / engineering demonstration. ISA/IEC 62443 zones-and-conduits concepts are used as a design reference only; no compliance or certification is claimed.*  

---

## 1. Executive Summary

OTShield is a Windows-native platform that models an industrial (OT/ICS) network as security zones, conduits and communication policies, enforces those policies through an application-level Policy Enforcement Gateway (PEG) inside an isolated loopback-only virtual lab, and verifies with real TCP connection attempts that the observed behaviour matches the intended policy.

| Item | Value |
|---|---|
| Security zones / assets | 5 / 9 (all simulated) |
| Conduits / policies | 5 / 12 (11 enabled) |
| Validation scenarios executed | 14 of 14 |
| Latest results | 14 passed, 0 failed |
| Gateway decisions recorded | 12 ALLOW / 9 DENY |
| Policy coverage | 100.0% (11/11) |
| Open analysis findings | 4 |
| Automated tests | 92 passed / 92 total (100.0%) |

## 2. Abstract

Flat industrial networks allow a single compromised IT endpoint to reach controllers directly. Segmentation into zones joined by controlled conduits is a widely used mitigation, but rule bases drift and are rarely verified against real traffic. This project implements a complete, reproducible workflow: inventory -> zones -> conduits -> policies -> enforcement -> validation -> analysis -> reporting. Each validation scenario sends a real TCP request from the simulated source asset's own loopback address through the gateway; destination listeners independently record receipts, so a scenario only passes when the logged decision, the destination reachability and the stored evidence all agree with expectations.

## 3. Introduction

Operational technology networks connect supervisory systems, HMIs and PLCs that control physical processes. Availability and safety dominate their requirements, and many protocols (e.g. Modbus TCP) have no authentication. Network segmentation is therefore a primary compensating control. OTShield demonstrates how segmentation intent can be expressed, enforced and continuously validated.

## 4. Problem Statement

- Segmentation policies are often documented but not verified against actual communication behaviour.
- Rule bases accumulate broad, duplicate, shadowed or conflicting rules over time.
- Direct IT-to-PLC and PLC-to-IT paths are frequently opened 'temporarily' and forgotten.
- Engineers need a safe environment to experiment with policy changes and observe their effect.

## 5. Project Objectives

- Build a realistic virtual OT/ICS network on a single Windows laptop (no Linux, no Docker).
- Model security zones, assets and conduits; manage them through a dashboard backed by SQLite.
- Implement a deterministic policy engine (priority, deny-overrides, default-deny).
- Enforce allow/deny decisions in a loopback-only gateway that forwards only allowed requests.
- Validate behaviour with real TCP connections and independent destination receipts.
- Detect misconfigurations and excessive permissions; generate evidence-based reports.

## 6. Scope and Limitations

In scope: logical zones/conduits, application-level enforcement, TCP connection validation, rule analysis, reporting and an interactive local demo. Out of scope: real PLCs, real industrial protocols on the wire, VLANs/switch configuration, Windows Firewall changes, production deployment, and any formal ISA/IEC 62443 assessment. Simulated logical IP addresses (10.x.x.x) are labels; the actual sockets use 127.0.0.0/8 loopback addresses only.

## 7. OT/ICS Security Background

The Purdue reference model arranges industrial systems in levels: Level 4 enterprise IT, Level 3.5 industrial DMZ, Level 3 site operations, Level 2 supervisory control (SCADA, HMI), Level 1 basic control (PLCs) and Level 0 physical process. Attacks frequently pivot from IT to OT through flat networks or over-permissive remote access; brokered access through a DMZ jump server and strict least-privilege conduits reduce this exposure.

## 8. Industrial Network Segmentation Concepts

- Security zone: a grouping of assets sharing common security requirements.
- Conduit: the controlled communication channel between two zones, with permitted services.
- Least privilege: only the specific source, destination and service required are permitted.
- Default deny: anything not explicitly allowed is blocked.
- Defense in depth: segmentation is one layer alongside identity, monitoring and hardening.

## 9. ISA/IEC 62443 Zones and Conduits - Design Reference

OTShield borrows the zones-and-conduits vocabulary of ISA/IEC 62443-3-2/3-3 as a design reference: each zone carries an illustrative target security level (SL-T) and conduits list permitted services. These values are educational annotations. The project does NOT perform risk assessment per 62443-3-2, does not assess foundational requirements, and does not claim compliance or certification.

## 10. System Requirements

| Item | Value |
|---|---|
| Operating system | Windows 11 (developed on Windows 11 Pro); PowerShell 5.1+ |
| Runtime | Python 3.11 in an isolated .venv (report generated with Python 3.11.9) |
| Hardware | Any modern laptop; no GPU required; < 200 MB RAM for the lab |
| Network | None. The lab binds only to 127.0.0.1 / 127.x loopback aliases |
| Privileges | Standard user; no firewall or system settings are modified |

## 11. System Architecture

The application is a modular Python package (src/otshield) with independently testable components:

| Component | Module | Responsibility |
|---|---|---|
| Virtual OT Lab | virtual_lab/lab.py, devices.py | Starts one loopback listener per asset service |
| Lab process | virtual_lab/runner.py, control.py | Stand-alone process, PID/state file, graceful stop |
| Topology / Zones / Assets / Conduits | database/db.py, dashboard | CRUD with dependency validation |
| Policy Management Engine | policies/engine.py | Deterministic evaluation with decision trace |
| Policy Enforcement Gateway | gateway/gateway.py | Identify, evaluate, forward-or-block, log |
| Traffic Generator | traffic/generator.py | Real TCP from the source asset's loopback alias |
| Security Validation Engine | validation/engine.py | Scenario execution and evidence checks |
| Misconfiguration Analyzer | analysis/analyzer.py | 15 rule-base and segmentation checks (incl. NetworkX reachability) |
| Audit & Event Logger | audit_logs table, logs/*.log | Configuration changes and runs |
| Database | SQLite (WAL, foreign keys) | 16 tables, schema versioning, backup/restore |
| Dashboard | dashboard/app.py (Streamlit) | 11 pages incl. guided demo |
| Reporting | reporting/*.py | Markdown + PDF from live data |

```
Visitor/Dashboard --> Validation Engine --> Traffic Client (bind 127.30.1.20)
        |                                    | real TCP
        v                                    v
     SQLite  <---- records ----  Policy Enforcement Gateway 127.0.0.1:47100
        ^                         | evaluates current policies
        |                         | ALLOW -> forwards   DENY -> never connects
        +---- receipts -----  Device listener (e.g. PLC-01 Modbus 502 -> 127.0.0.1:472xx)
```

## 12. Virtual OT Lab Design

Every registered service of every active asset gets its own TCP listener bound to 127.0.0.1 on a high-numbered port (base 47200). Logical industrial ports (502, 102, 3389, 443, 4840...) are kept in the service registry and shown everywhere; the mapping to local ports is runtime data. Each simulated asset also owns a loopback alias (e.g. HMI-01 = 127.30.1.20) used as the source address of its connections, so the gateway identifies the source from the TCP peer address rather than trusting a claimed name. Unregistered source addresses resolve to UNKNOWN; a claimed name that contradicts the peer address is denied as an identity mismatch.

| Asset | Service | Logical | Local listener |
|---|---|---|---|
| DMZ-JUMP-01 | HTTPS | TCP/443 | 127.0.0.1:47200 |
| DMZ-JUMP-01 | RDP | TCP/3389 | 127.0.0.1:47201 |
| DMZ-SVC-01 | HTTPS | TCP/443 | 127.0.0.1:47202 |
| ENG-WS-01 | RDP | TCP/3389 | 127.0.0.1:47203 |
| ENT-CLIENT-01 | HTTPS | TCP/443 | 127.0.0.1:47204 |
| HMI-01 | HMI-Web | TCP/8080 | 127.0.0.1:47205 |
| IT-WS-01 | SMB | TCP/445 | 127.0.0.1:47206 |
| PLC-01 | S7-ISO-TSAP | TCP/102 | 127.0.0.1:47207 |
| PLC-01 | Modbus-TCP | TCP/502 | 127.0.0.1:47208 |
| PLC-02 | S7-ISO-TSAP | TCP/102 | 127.0.0.1:47209 |
| PLC-02 | Modbus-TCP | TCP/502 | 127.0.0.1:47210 |
| SCADA-SRV-01 | OPC-UA | TCP/4840 | 127.0.0.1:47211 |

## 13. Network Zones and Asset Inventory

| Zone | Name | Type | Purdue | SL-T* | Assets |
|---|---|---|---|---|---|
| Z1-ENT | Enterprise IT | enterprise | L4 | 1 | ENT-CLIENT-01, IT-WS-01 |
| Z2-DMZ | OT DMZ | dmz | L3.5 | 2 | DMZ-JUMP-01, DMZ-SVC-01 |
| Z3-SCADA | SCADA / Supervisory | supervisory | L2 | 2 | HMI-01, SCADA-SRV-01 |
| Z4-CTRL | Industrial Control | control | L1 | 3 | PLC-01, PLC-02 |
| Z5-ENG | Engineering / Maintenance | engineering | L2/L3 | 2 | ENG-WS-01 |

*SL-T values are illustrative design annotations, not assessed security levels.

| Asset | Name | Type | Zone | Logical IP | Loopback | Services |
|---|---|---|---|---|---|---|
| ENT-CLIENT-01 | Enterprise Client | Business Application Client | Z1-ENT | 10.10.1.21 | 127.10.1.21 | HTTPS/443 |
| IT-WS-01 | IT Workstation | Windows Workstation | Z1-ENT | 10.10.1.11 | 127.10.1.11 | SMB/445 |
| DMZ-JUMP-01 | OT DMZ Jump Server | Jump Host | Z2-DMZ | 10.20.1.10 | 127.20.1.10 | HTTPS/443, RDP/3389 |
| DMZ-SVC-01 | OT DMZ Services | Historian Replica / Patch Server | Z2-DMZ | 10.20.1.20 | 127.20.1.20 | HTTPS/443 |
| HMI-01 | HMI Station | Operator HMI | Z3-SCADA | 10.30.1.20 | 127.30.1.20 | HMI-Web/8080 |
| SCADA-SRV-01 | SCADA Server | SCADA Server | Z3-SCADA | 10.30.1.10 | 127.30.1.10 | OPC-UA/4840 |
| PLC-01 | PLC 01 | Programmable Logic Controller | Z4-CTRL | 10.40.1.11 | 127.40.1.11 | S7-ISO-TSAP/102, Modbus-TCP/502 |
| PLC-02 | PLC 02 | Programmable Logic Controller | Z4-CTRL | 10.40.1.12 | 127.40.1.12 | S7-ISO-TSAP/102, Modbus-TCP/502 |
| ENG-WS-01 | Engineering Workstation | Engineering Workstation | Z5-ENG | 10.50.1.10 | 127.50.1.10 | RDP/3389 |

## 14. Conduit Design

| Conduit | From | To | Direction | Permitted |
|---|---|---|---|---|
| C-DMZ-CTRL | Z2-DMZ | Z4-CTRL | unidirectional | TCP/102 |
| C-ENG-DMZ | Z5-ENG | Z2-DMZ | unidirectional | TCP/3389 |
| C-ENT-DMZ | Z1-ENT | Z2-DMZ | unidirectional | TCP/443 |
| C-SCADA-CTRL | Z3-SCADA | Z4-CTRL | unidirectional | TCP/502 |
| C-SCADA-DMZ | Z3-SCADA | Z2-DMZ | unidirectional | TCP/443 |

## 15. Policy Management Engine

- Disabled policies are ignored (shown as SKIPPED_DISABLED in the trace).
- Enabled policies are grouped by priority; a LOWER number means HIGHER priority.
- The first priority group containing a match decides. If any match in that group is DENY the result is DENY (deny-overrides); otherwise ALLOW.
- The reported matched policy is the first DENY (or ALLOW) match by policy ID - fully reproducible.
- No match: the default action applies (DENY unless an administrator changes it, which is itself flagged as a Critical finding).
- Source UNKNOWN never matches rules that name a specific source zone/asset; the special selector UNKNOWN matches only unregistered sources.

| ID | Name | Source | Destination | Service | Action | Prio | On |
|---|---|---|---|---|---|---|---|
| P-001 | Deny unknown assets | ANY/UNKNOWN | ANY/ANY | ANY/ANY | DENY | 10 | yes |
| P-030 | Deny Enterprise to Control | Z1-ENT/ANY | Z4-CTRL/ANY | ANY/ANY | DENY | 50 | yes |
| P-031 | Deny Control to Enterprise | Z4-CTRL/ANY | Z1-ENT/ANY | ANY/ANY | DENY | 50 | yes |
| P-032 | Deny direct Engineering to Control | Z5-ENG/ENG-WS-01 | Z4-CTRL/ANY | ANY/ANY | DENY | 50 | yes |
| P-010 | HMI to PLC 01 Modbus | Z3-SCADA/HMI-01 | Z4-CTRL/PLC-01 | TCP/502 | ALLOW | 100 | yes |
| P-011 | SCADA to PLC 01 Modbus | Z3-SCADA/SCADA-SRV-01 | Z4-CTRL/PLC-01 | TCP/502 | ALLOW | 100 | yes |
| P-012 | SCADA to PLC 02 Modbus | Z3-SCADA/SCADA-SRV-01 | Z4-CTRL/PLC-02 | TCP/502 | ALLOW | 100 | yes |
| P-020 | IT to Jump Server HTTPS | Z1-ENT/IT-WS-01 | Z2-DMZ/DMZ-JUMP-01 | TCP/443 | ALLOW | 100 | yes |
| P-021 | Engineering to Jump Server RDP | Z5-ENG/ENG-WS-01 | Z2-DMZ/DMZ-JUMP-01 | TCP/3389 | ALLOW | 100 | yes |
| P-022 | Jump Server to PLC 01 maintenance | Z2-DMZ/DMZ-JUMP-01 | Z4-CTRL/PLC-01 | TCP/102 | ALLOW | 100 | yes |
| P-023 | Historian replication to DMZ | Z3-SCADA/SCADA-SRV-01 | Z2-DMZ/DMZ-SVC-01 | TCP/443 | ALLOW | 100 | yes |
| P-090 | Legacy vendor access to Control | Z5-ENG/ANY | Z4-CTRL/ANY | ANY/ANY | ALLOW | 900 | no |

## 16. Policy Enforcement Gateway

The gateway listens on 127.0.0.1 only. For each request it identifies the source from the peer address, resolves the destination asset and logical service from the inventory, loads the CURRENT policy set from SQLite (so edits take effect immediately), evaluates it, and only for ALLOW opens a second TCP connection to the destination listener. DENY decisions never open a connection to the destination. Every request produces a connection_attempts row and a policy_decisions row containing the full evaluation trace and a snapshot of the policies used. This is an application-level enforcement point in a lab - not a Windows firewall, VLAN or production firewall.

## 17. Security Validation Methodology

A scenario passes only when all seven evidence checks succeed:

- gateway_response_ok - the gateway returned a well-formed response;
- attempt_logged - a connection_attempts row exists for the request ID;
- decision_evidence_stored - a policy_decisions row with the trace exists;
- decision_matches_expected - the logged decision equals the expected action;
- reachability_matches_expected - destination receipts (written by the device, not the gateway) match;
- no_leak_on_deny - a denied request produced no receipt;
- response_consistent_with_log - the response and the log agree.

| Metric | Definition |
|---|---|
| total_scenarios | Number of defined validation scenarios (scenario_definitions). |
| executed_scenarios | Scenarios with at least one recorded validation result. |
| passed_scenarios | Scenarios whose MOST RECENT result passed all evidence checks. |
| failed_scenarios | Scenarios whose MOST RECENT result failed at least one evidence check. |
| allowed_connections | Gateway decisions = ALLOW recorded in connection_attempts. |
| blocked_connections | Gateway decisions = DENY recorded in connection_attempts. |
| delivered_connections | Allowed attempts that the gateway actually forwarded to the destination listener. |
| device_receipts | Requests recorded by destination device listeners themselves (service_receipts). |
| enabled_policies | Policies with enabled = 1. |
| validated_policies | Enabled policies that were the matched policy of >= 1 recorded validation result. |
| policy_coverage_pct | validated_policies / enabled_policies x 100 (0 when no enabled policy). |
| default_deny_validations | Validation results decided by the default action (no policy matched). |
| findings_total | Findings produced by the most recent policy analysis run. |
| policy_conflicts | Findings of check CONFLICT in the most recent analysis. |

## 18. Policy Misconfiguration Analysis

The analyzer runs 15 checks: Any-to-Any, broad source, broad destination, direct IT-to-Control, PLC outbound, excessive service, cross-zone without conduit / service outside conduit, DMZ-to-Control, duplicates, same-priority conflicts, shadowed rules, disabled/unused/unvalidated policies, missing justifications, insecure default, unexpected observed communications and multi-hop Enterprise-to-Control reachability (a NetworkX graph built from the policy engine's own decision for every asset/service pair). Findings are configuration observations; the validation status field states whether a validation run actually demonstrated the behaviour.

## 19. Database Architecture

SQLite with WAL journaling and enforced foreign keys. Tables: zones, assets, service_registry, conduits, topology_relationships, policies, scenario_definitions, scenario_runs, connection_attempts, policy_decisions, service_receipts, validation_results, security_findings, audit_logs, system_settings, report_metadata, schema_version. Deletions are dependency-checked (e.g. an asset referenced by a policy cannot be removed). Backups use the SQLite online backup API; demo reset takes a backup first.

| Item | Value |
|---|---|
| zones | 5 |
| assets | 9 |
| conduits | 5 |
| policies | 12 |
| connection_attempts | 21 |
| validation_results | 21 |
| security_findings | 4 |
| service_receipts | 12 |
| audit_logs | 1192 |
| scenario_definitions | 14 |

## 20. Dashboard Explanation

| Page | Purpose |
|---|---|
| Overview | Live KPIs, recent decisions, validation and findings charts |
| Guided Demo | Step-by-step hands-on walkthrough for reviewers |
| Network Topology | Zones, assets, gateway and policy/validation edges derived from the DB |
| Security Zones | Create/edit/delete zones, assign assets, manage conduits |
| Asset Inventory | Search, filter, create, edit, delete (dependency-checked) |
| Policy Manager | Create/edit/enable/disable/delete policies, dry-run decision simulator |
| Security Analysis | Findings with severity, evidence and remediation |
| Validation Lab | Run scenarios, ad-hoc tests, policy change & retest, evidence viewer |
| Connection Logs | Every gateway decision with matched rule and result |
| Reports | Generate Markdown/PDF reports and CSV exports |
| Settings | Lab control, default action, misconfiguration pack, backup/restore, demo reset, logs |

## 21. Practical Test Scenarios

| ID | Scenario | Src -> Dst : port | Expected |
|---|---|---|---|
| S01 | Authorized HMI to PLC 01 | HMI-01 -> PLC-01 : 502 | ALLOW + reach |
| S02 | Authorized SCADA to PLC 02 | SCADA-SRV-01 -> PLC-02 : 502 | ALLOW + reach |
| S03 | Unauthorized IT to PLC 01 | IT-WS-01 -> PLC-01 : 502 | DENY |
| S04 | Unauthorized PLC to IT | PLC-01 -> IT-WS-01 : 445 | DENY |
| S05 | Direct Engineering to PLC 01 | ENG-WS-01 -> PLC-01 : 102 | DENY |
| S06 | Authorized Engineering to Jump Server | ENG-WS-01 -> DMZ-JUMP-01 : 3389 | ALLOW + reach |
| S07 | Unknown asset to PLC 01 | UNKNOWN:ROGUE-LAPTOP -> PLC-01 : 502 | DENY |
| S08 | Wrong service: HMI to PLC 01 TCP/102 | HMI-01 -> PLC-01 : 102 | DENY |
| S09 | Default deny: Enterprise Client to SCADA | ENT-CLIENT-01 -> SCADA-SRV-01 : 4840 | DENY |
| S10 | Policy modification and retest (HMI to PLC 01) | HMI-01 -> PLC-01 : 502 | ALLOW + reach |
| S11 | Brokered maintenance: Jump Server to PLC 01 | DMZ-JUMP-01 -> PLC-01 : 102 | ALLOW + reach |
| S12 | Authorized SCADA to PLC 01 | SCADA-SRV-01 -> PLC-01 : 502 | ALLOW + reach |
| S13 | Authorized IT to Jump Server portal | IT-WS-01 -> DMZ-JUMP-01 : 443 | ALLOW + reach |
| S14 | Historian replication to OT DMZ | SCADA-SRV-01 -> DMZ-SVC-01 : 443 | ALLOW + reach |

## 22. Actual Test Results

Most recent recorded result per scenario (14 passed, 0 failed). Data is read from validation_results.

| ID | Expected | Actual | Reached | Policy | Result | Timestamp (UTC) |
|---|---|---|---|---|---|---|
| S01 | ALLOW | ALLOW | yes | P-010 | PASS | 2026-12-20T15:40:22.785+00:00 |
| S02 | ALLOW | ALLOW | yes | P-012 | PASS | 2026-12-18T22:23:13.409+00:00 |
| S03 | DENY | DENY | no | P-030 | PASS | 2026-12-20T15:40:22.809+00:00 |
| S04 | DENY | DENY | no | P-031 | PASS | 2026-12-18T22:23:13.491+00:00 |
| S05 | DENY | DENY | no | P-032 | PASS | 2026-12-18T22:23:13.520+00:00 |
| S06 | ALLOW | ALLOW | yes | P-021 | PASS | 2026-12-18T22:23:13.578+00:00 |
| S07 | DENY | DENY | no | P-001 | PASS | 2026-12-18T22:23:13.617+00:00 |
| S08 | DENY | DENY | no | DEFAULT | PASS | 2026-12-18T22:23:13.651+00:00 |
| S09 | DENY | DENY | no | DEFAULT | PASS | 2026-12-18T22:23:13.687+00:00 |
| S10 | ALLOW | ALLOW | yes | P-010 | PASS | 2026-12-20T15:40:22.903+00:00 |
| S11 | ALLOW | ALLOW | yes | P-022 | PASS | 2026-12-18T22:23:13.832+00:00 |
| S12 | ALLOW | ALLOW | yes | P-011 | PASS | 2026-12-18T22:23:13.870+00:00 |
| S13 | ALLOW | ALLOW | yes | P-020 | PASS | 2026-12-18T22:23:13.909+00:00 |
| S14 | ALLOW | ALLOW | yes | P-023 | PASS | 2026-12-18T22:23:13.958+00:00 |

#### Scenario 10 - policy modification and retest (before / after)

| Phase | Decision | Policy | Pass | Timestamp |
|---|---|---|---|---|
| before | ALLOW | P-010 | PASS | 2026-12-20T15:40:22.844+00:00 |
| after_change | DENY | DEFAULT | PASS | 2026-12-20T15:40:22.872+00:00 |
| after | ALLOW | P-010 | PASS | 2026-12-20T15:40:22.903+00:00 |

#### Automated test suite

| Item | Value |
|---|---|
| Executed | 2026-12-19 00:21:10 |
| Total | 92 |
| Passed | 92 |
| Failed | 0 |
| Skipped | 0 |
| Pass percentage | 100.0% |

## 23. Evidence and Audit Records

Recent gateway decisions (connection_attempts):

| Request | Source (peer) | Dest:port | Decision | Policy | Result |
|---|---|---|---|---|---|
| S10-D5320FFE31 | HMI-01 (127.30.1.20) | PLC-01:502 | ALLOW | P-010 | ALLOWED_DELIVERED |
| S10-C137385238 | HMI-01 (127.30.1.20) | PLC-01:502 | DENY | DEFAULT | DENIED_DEFAULT |
| S10-11BCE3531A | HMI-01 (127.30.1.20) | PLC-01:502 | ALLOW | P-010 | ALLOWED_DELIVERED |
| S03-F032C42DBE | IT-WS-01 (127.10.1.11) | PLC-01:502 | DENY | P-030 | DENIED_POLICY |
| S01-ED37FE1657 | HMI-01 (127.30.1.20) | PLC-01:502 | ALLOW | P-010 | ALLOWED_DELIVERED |
| S14-2B344A0ADF | SCADA-SRV-01 (127.30.1.10) | DMZ-SVC-01:443 | ALLOW | P-023 | ALLOWED_DELIVERED |
| S13-7FA46CB33D | IT-WS-01 (127.10.1.11) | DMZ-JUMP-01:443 | ALLOW | P-020 | ALLOWED_DELIVERED |
| S12-5821096C20 | SCADA-SRV-01 (127.30.1.10) | PLC-01:502 | ALLOW | P-011 | ALLOWED_DELIVERED |
| S11-7C9F6D9F5F | DMZ-JUMP-01 (127.20.1.10) | PLC-01:102 | ALLOW | P-022 | ALLOWED_DELIVERED |
| S10-AE3C9F4EAB | HMI-01 (127.30.1.20) | PLC-01:502 | ALLOW | P-010 | ALLOWED_DELIVERED |
| S10-5E863DD1FE | HMI-01 (127.30.1.20) | PLC-01:502 | DENY | DEFAULT | DENIED_DEFAULT |
| S10-8176BB8156 | HMI-01 (127.30.1.20) | PLC-01:502 | ALLOW | P-010 | ALLOWED_DELIVERED |
| S09-C25BFE42EE | ENT-CLIENT-01 (127.10.1.21) | SCADA-SRV-01:4840 | DENY | DEFAULT | DENIED_DEFAULT |
| S08-31DA8C2688 | HMI-01 (127.30.1.20) | PLC-01:102 | DENY | DEFAULT | DENIED_DEFAULT |
| S07-42C61B17DF | UNKNOWN (127.66.6.66) | PLC-01:502 | DENY | P-001 | DENIED_POLICY |
| S06-3A8C169BCC | ENG-WS-01 (127.50.1.10) | DMZ-JUMP-01:3389 | ALLOW | P-021 | ALLOWED_DELIVERED |
| S05-066A1D9513 | ENG-WS-01 (127.50.1.10) | PLC-01:102 | DENY | P-032 | DENIED_POLICY |
| S04-9B2ADCC008 | PLC-01 (127.40.1.11) | IT-WS-01:445 | DENY | P-031 | DENIED_POLICY |
| S03-54E3369FFD | IT-WS-01 (127.10.1.11) | PLC-01:502 | DENY | P-030 | DENIED_POLICY |
| S02-AE5B28151F | SCADA-SRV-01 (127.30.1.10) | PLC-02:502 | ALLOW | P-012 | ALLOWED_DELIVERED |

Recent audit trail entries (audit_logs):

| Timestamp (UTC) | Actor | Action | Entity |
|---|---|---|---|
| 2026-12-20T15:40:22.906+00:00 | demo | validation.policy_change | scenario S10 |
| 2026-12-20T15:40:22.874+00:00 | demo:scenario-S10-restore | policy.update | policy P-010 |
| 2026-12-20T15:40:22.846+00:00 | demo:scenario-S10 | policy.update | policy P-010 |
| 2026-12-20T15:40:22.811+00:00 | demo | validation.run | scenario S03 |
| 2026-12-20T15:40:22.788+00:00 | demo | validation.run | scenario S01 |
| 2026-12-20T15:39:46.161+00:00 | system | lab.start | lab  |
| 2026-12-20T15:37:28.809+00:00 | system | lab.stop | lab  |
| 2026-12-20T15:37:19.034+00:00 | system | lab.start | lab  |
| 2026-12-18T22:23:26.933+00:00 | user | report.generate | report OTShield_Technical_Report |
| 2026-12-18T22:23:25.137+00:00 | user | report.generate | report OTShield_Technical_Report |
| 2026-12-18T22:23:18.828+00:00 | system | lab.stop | lab  |
| 2026-12-18T22:23:16.405+00:00 | system | analysis.run | analysis  |
| 2026-12-18T22:23:13.961+00:00 | cli | validation.run | scenario S14 |
| 2026-12-18T22:23:13.912+00:00 | cli | validation.run | scenario S13 |
| 2026-12-18T22:23:13.872+00:00 | cli | validation.run | scenario S12 |
| 2026-12-18T22:23:13.838+00:00 | cli | validation.run | scenario S11 |
| 2026-12-18T22:23:13.794+00:00 | cli | validation.policy_change | scenario S10 |
| 2026-12-18T22:23:13.770+00:00 | cli:scenario-S10-restore | policy.update | policy P-010 |
| 2026-12-18T22:23:13.742+00:00 | cli:scenario-S10 | policy.update | policy P-010 |
| 2026-12-18T22:23:13.689+00:00 | cli | validation.run | scenario S09 |
| 2026-12-18T22:23:13.653+00:00 | cli | validation.run | scenario S08 |
| 2026-12-18T22:23:13.619+00:00 | cli | validation.run | scenario S07 |
| 2026-12-18T22:23:13.580+00:00 | cli | validation.run | scenario S06 |
| 2026-12-18T22:23:13.522+00:00 | cli | validation.run | scenario S05 |
| 2026-12-18T22:23:13.493+00:00 | cli | validation.run | scenario S04 |

#### Evidence sample - S03 Unauthorized IT to PLC 01

```
{
 "request_id": "S03-F032C42DBE",
 "client_bound_address": "127.10.1.11",
 "gateway_result": "DENIED_POLICY",
 "gateway_reason": "priority 50: P-030 (DENY) matched",
 "identity_basis": "source_address",
 "receipts": [],
 "checks": [
  {
   "check": "gateway_response_ok",
   "ok": true,
   "detail": ""
  },
  {
   "check": "attempt_logged",
   "ok": true,
   "detail": "S03-F032C42DBE"
  },
  {
   "check": "decision_evidence_stored",
   "ok": true,
   "detail": "priority 50: P-030 (DENY) matched"
  },
  {
   "check": "decision_matches_expected",
   "ok": true,
   "detail": "expected DENY, actual DENY"
  },
  {
   "check": "reachability_matches_expected",
   "ok": true,
   "detail": "expected reach=False, device receipts=0"
  },
  {
   "check": "no_leak_on_deny",
   "ok": true,
   "detail": "denied request must not reach the destination"
  },
  {
   "check": "response_consistent_with_log",
   "ok": true,
   "detail": "response=DENY log=DENY"
  }
 ]
}
```

## 24. Screenshots

![Overview dashboard (live metrics from the database)](../screenshots/01_overview.png)
*Overview dashboard (live metrics from the database)*

![Database-derived industrial network topology](../screenshots/02_topology.png)
*Database-derived industrial network topology*

![Security zones and conduits](../screenshots/03_zones_conduits.png)
*Security zones and conduits*

![Industrial asset inventory (simulated assets)](../screenshots/04_asset_inventory.png)
*Industrial asset inventory (simulated assets)*

![Policy Manager with priorities and actions](../screenshots/05_policy_manager.png)
*Policy Manager with priorities and actions*

![Policy misconfiguration findings](../screenshots/06_security_analysis.png)
*Policy misconfiguration findings*

![Validation Lab - full scenario run](../screenshots/07_validation_lab.png)
*Validation Lab - full scenario run*

![Authorized HMI to PLC 01 connection (ALLOW, delivered)](../screenshots/08_allowed_connection.png)
*Authorized HMI to PLC 01 connection (ALLOW, delivered)*

![Unauthorized IT to PLC 01 connection (DENY, not delivered)](../screenshots/09_blocked_connection.png)
*Unauthorized IT to PLC 01 connection (DENY, not delivered)*

![Gateway decision path and matched policy](../screenshots/10_gateway_decision.png)
*Gateway decision path and matched policy*

![Connection logs](../screenshots/11_connection_logs.png)
*Connection logs*

![Generated PDF technical report](../screenshots/12_pdf_report.png)
*Generated PDF technical report*

![Automated test results](../screenshots/13_test_results.png)
*Automated test results*

## 25. Security Findings

| ID | Sev. | Finding | Policies | Validation status |
|---|---|---|---|---|
| F-001 | Medium | Missing policy justification | P-023 | Configuration finding (rule-base analysis); related traffic observed via P-023 |
| F-002 | Low | OT DMZ reaches Control zone | P-022 | Demonstrated by validation run #247 (S11): gateway ALLOW via P-022 |
| F-003 | Low | Indirect Enterprise-to-Control path | P-020, P-022 | Configuration finding (rule-base analysis); related traffic observed via P-020, P-022 |
| F-004 | Info | Disabled policy retained | P-090 | Configuration finding (rule-base analysis, not traffic-tested) |

#### F-001 Missing policy justification (Medium)

The policy has no documented business/operational justification. Impact: Unjustified permissions cannot be reviewed or recertified. Remediation: Document the justification and owner, or remove the rule.

Evidence: P-023 [ALLOW, prio 100, enabled] Z3-SCADA/SCADA-SRV-01 -> Z2-DMZ/DMZ-SVC-01 TCP/443

#### F-002 OT DMZ reaches Control zone (Low)

A conduit exists and the rule is justified, but the DMZ reaches Level 1 directly. Impact: If the jump server is compromised it can reach PLC programming services. Remediation: Keep it scoped to one asset/service, require MFA and session recording on the jump server, and consider routing via the supervisory zone.

Evidence: P-022 [ALLOW, prio 100, enabled] Z2-DMZ/DMZ-JUMP-01 -> Z4-CTRL/PLC-01 TCP/102

#### F-003 Indirect Enterprise-to-Control path (Low)

IT-WS-01 cannot reach PLC-01 directly, but can through 1 multi-hop path(s) via DMZ-JUMP-01. Impact: Compromise of an intermediate host gives Enterprise IT an onward path to the PLC. All paths are brokered by the OT DMZ (expected design). Remediation: Harden and monitor intermediate hosts (MFA, session recording, application allow-listing); remove onward hops that are not required.

Evidence: IT-WS-01 [TCP/443 via P-020] -> DMZ-JUMP-01 [TCP/102 via P-022] -> PLC-01

#### F-004 Disabled policy retained (Info)

The policy is disabled and is ignored by the engine. Impact: Accidental re-enabling would restore the access (broad access to Control). Remediation: Delete disabled rules that are no longer needed.

Evidence: P-090 [ALLOW, prio 900, disabled] Z5-ENG/ANY -> Z4-CTRL/ANY ANY/ANY

## 26. Recommendations

- Keep every allow rule specific (single source asset, single destination asset, single service).
- Document a justification and owner for every rule; recertify periodically.
- Route all engineering/vendor access through the OT DMZ jump server with MFA and session recording.
- Never allow PLC-initiated connections to higher levels; PLCs should only answer supervisory polling.
- Re-run the validation suite after every policy change and keep the evidence.
- Remove disabled, duplicate and shadowed rules to keep the rule base reviewable.

## 27. Technical Limitations

- Enforcement is application-level inside a loopback lab; it is not a network firewall or VLAN.
- Industrial protocols are simulated at the message level (no real Modbus/S7 framing).
- Source identity relies on loopback aliases; in real networks addresses can be spoofed without further controls (802.1X, MACsec, authenticated protocols).
- Only TCP services are modelled; UDP, broadcast and routing are out of scope.
- Results demonstrate the configured policy logic, not the security of any real plant.

## 28. Installation Instructions

```
cd D:\OTShield
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
powershell -ExecutionPolicy Bypass -File scripts\verify_environment.ps1
```

## 29. Application Execution Instructions

```
start.bat                       (or)  .venv\Scripts\python.exe run.py
Open http://localhost:8501  -  Ctrl+C stops the dashboard and the lab
scripts\run_tests.ps1           run the automated test suite
scripts\reset_demo.ps1          restore the baseline lab
```

## 30. Future Improvements

- Real protocol parsing (Modbus function-code allow-lists, read-only vs write policies).
- Time-bound policies and approval workflow for maintenance windows.
- Import/export of rule bases from common firewall formats for offline analysis.
- Continuous validation scheduler and drift alerts.

## 31. Conclusion

OTShield shows end to end how segmentation intent can be modelled, enforced and verified with real, recorded TCP evidence on a standard Windows laptop. It is an educational engineering demonstration suitable for discussion of zones-and-conduits design, least privilege and policy validation.

Environment: Windows-10-10.0.26300-SP0 | Python 3.11.9 | OTShield 1.0.0
