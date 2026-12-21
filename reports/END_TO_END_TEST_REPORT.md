# OTShield - End-to-End Acceptance Test Report

*Executed 2026-12-19 00:23:10 against the real application started with `start.bat` (Streamlit dashboard + lab process + gateway on 127.0.0.1). Every result below was observed during this run.*

**Result: 26 / 26 acceptance items passed.**

| ID | Test | Expected | Actual | Result | Evidence | Timestamp |
|---|---|---|---|---|---|---|
| AT-01 | Application starts successfully (start.bat) | Dashboard HTTP 200 on http://localhost:8511 and lab ping OK | dashboard + lab up | PASS | http://localhost:8511 | 2026-12-19T00:22:24 |
| AT-02 | Database initializes correctly | schema v1, foreign keys on | schema v1 | PASS | D:\OTShield\data\database\otshield.db | 2026-12-19T00:22:31 |
| AT-03 | Baseline zones load | 5 zones | 5 zones | PASS | Z1-ENT, Z2-DMZ, Z3-SCADA, Z4-CTRL, Z5-ENG | 2026-12-19T00:22:31 |
| AT-04 | Baseline assets load | 9 simulated assets | 9 assets | PASS | ENT-CLIENT-01, IT-WS-01, DMZ-JUMP-01, DMZ-SVC-01, HMI-01, SCADA-SRV-01, PLC-01, PLC-02, ENG-WS-01 | 2026-12-19T00:22:31 |
| AT-05 | Topology is generated correctly | >= 7 policy edges derived from DB | 7 edges, 20 traces | PASS | {"validated": 0, "allowed": 7, "blocked": 0, "violation": 0, "disabled": 0} | 2026-12-19T00:22:31 |
| AT-06 | Policies load correctly | 12 baseline policies | 12 policies | PASS | P-001, P-030, P-031, P-032, P-010, P-011, P-012, P-020, P-021, P-022, P-023, P-090 | 2026-12-19T00:22:31 |
| AT-07 | Gateway starts correctly | admin ping OK on 127.0.0.1 | gateway 127.0.0.1:47110 | PASS | {"requests": 0, "allowed": 0, "denied": 0, "started_at": "2026-12-18T22:22:27.675+00:00"} | 2026-12-19T00:22:31 |
| AT-08 | Virtual services start correctly | 12/12 listeners reachable | 12/12 device listeners accepting on 127.0.0.1 | PASS | DMZ-JUMP-01:443->47300, DMZ-JUMP-01:3389->47301, DMZ-SVC-01:443->47302, ENG-WS-01:3389->47303, ENT-CLIENT-01:443->47304, HMI-01:8080->47305, IT-WS-01:445->47306, PLC-01:102->47307, PLC-01:502->47308, PLC-02:102->47309, P | 2026-12-19T00:22:31 |
| AT-09 | Authorized HMI-to-PLC traffic succeeds | ALLOW via P-010, PLC receipt | ALLOW via P-010; destination receipts=1; PASS | PASS | request S01-F889943FDE / validation_results.id=253 | 2026-12-19T00:22:31 |
| AT-10 | Authorized SCADA-to-PLC traffic succeeds | ALLOW via P-012, PLC receipt | ALLOW via P-012; destination receipts=1; PASS | PASS | request S02-BD83F12259 / validation_results.id=254 | 2026-12-19T00:22:31 |
| AT-11 | Unauthorized IT-to-PLC traffic is denied | DENY via P-030, no receipt | DENY via P-030; destination receipts=0; PASS | PASS | request S03-DA96F64173 / validation_results.id=255 | 2026-12-19T00:22:31 |
| AT-12 | Unauthorized PLC-to-IT traffic is denied | DENY via P-031, no receipt | DENY via P-031; destination receipts=0; PASS | PASS | request S04-B5FEF6C7C2 / validation_results.id=256 | 2026-12-19T00:22:31 |
| AT-13 | Direct Engineering-to-PLC traffic is denied | DENY via P-032, no receipt | DENY via P-032; destination receipts=0; PASS | PASS | request S05-EB27CBF44F / validation_results.id=257 | 2026-12-19T00:22:31 |
| AT-14 | Authorized Engineering-to-DMZ traffic succeeds | ALLOW via P-021, receipt | ALLOW via P-021; destination receipts=1; PASS | PASS | request S06-021B252808 / validation_results.id=258 | 2026-12-19T00:22:31 |
| AT-15 | Unknown asset traffic is denied | DENY via P-001, source UNKNOWN | DENY via P-001; destination receipts=0; PASS | PASS | request S07-275434D0DD / validation_results.id=259 | 2026-12-19T00:22:31 |
| AT-16 | Wrong service or port is denied | DENY (default), no receipt | DENY via DEFAULT; destination receipts=0; PASS | PASS | request S08-8091009472 / validation_results.id=260 | 2026-12-19T00:22:31 |
| AT-17 | Default-deny behavior works | DENY with no matching rule | DENY via DEFAULT; destination receipts=0; PASS | PASS | request S09-760208DE91 / validation_results.id=261 | 2026-12-19T00:22:31 |
| AT-18 | Policy changes affect actual test results | ALLOW -> DENY (P-010 disabled) -> ALLOW (restored) | before:ALLOW -> after_change:DENY -> after:ALLOW | PASS | run 232 | 2026-12-19T00:22:31 |
| AT-19 | Policy conflict detection works | CONFLICT finding for P-012/P-903 | 1 CONFLICT finding(s): ['P-012', 'P-903'] | PASS | misconfiguration pack loaded, analysed, baseline restored | 2026-12-19T00:22:32 |
| AT-20 | Shadowed rule detection works | SHADOWED finding for P-904 (by P-030) | 1 SHADOWED finding(s): ['P-904', 'P-030'] | PASS | misconfiguration pack loaded, analysed, baseline restored | 2026-12-19T00:22:32 |
| AT-21 | All decisions are logged | every attempt has a decision record | 16 attempts, 16 decision records, 0 without decision | PASS | connection_attempts JOIN policy_decisions | 2026-12-19T00:22:32 |
| AT-22 | All validation results are persisted | >= 16 passing rows (13 single + 3 S10 phases) | 16 validation_results rows (16 passing) read from a fresh connection | PASS | D:\OTShield\data\database\otshield.db | 2026-12-19T00:22:32 |
| AT-23 | Dashboard displays actual results | dashboard value == database value | Overview shows 7 blocked (DB: 7); logs page: '16 of 16 records. 'peer_address' is the actual TCP source ad' | PASS | headless Edge against http://localhost:8511 | 2026-12-19T00:22:32 |
| AT-24 | PDF report generation works | valid PDF with live results | 3150160 bytes PDF; 14/14 scenarios passed; 4 findings | PASS | D:\OTShield\reports\OTShield_Technical_Report.pdf | 2026-12-19T00:22:52 |
| AT-25 | Application can shut down cleanly | lab and dashboard ports closed | lab stopped=True, dashboard stopped=True | PASS | [run] database D:\OTShield\data\database\otshield.db schema v1 / [run] dashboard (pid 11332) stopped / [run] lab: {'stopped': True, 'graceful': True} | 2026-12-19T00:22:54 |
| AT-26 | Demo reset restores the baseline configuration | baseline policies only, results cleared | 12 baseline policies, 0 results after reset | PASS | [run] demo reset complete; backup D:\OTShield\data\backups\otshield_pre_reset_20261219_002309_903804.db; counts {'zones': 5, 'assets': 9, 'conduits': 5, 'policies': 12, 'connection_attempts': 0, 'vali | 2026-12-19T00:23:07 |

## Notes

- Scenario traffic consists of real TCP connections from each asset's loopback alias to the gateway; destination reachability is proven by receipts written by the destination listener itself.
- AT-19/AT-20 temporarily load the misconfiguration demonstration pack and restore the baseline afterwards.
- AT-26 leaves the database in the baseline state (validation results cleared, backup taken first).
- Detailed per-scenario results: `reports/VALIDATION_RESULTS.csv`.
