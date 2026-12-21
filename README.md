# OTShield

**Industrial Network Segmentation & Security Validation Platform**

OTShield models an industrial (OT/ICS) network as security zones, conduits and policies, enforces the policies at a
gateway inside an isolated virtual lab, and checks each rule with a real TCP connection. It runs natively on Windows
with Python. No Linux, Docker or real industrial hardware is needed.

> Educational demonstration. The gateway is an application-level enforcement point on loopback. It is not a production
> firewall, a VLAN or a switch configuration. ISA/IEC 62443 zones and conduits are a design reference only; no
> compliance or certification is claimed. All assets are simulated.

## What it does

- **Virtual OT lab:** 9 simulated assets in 5 zones, 12 TCP services, all bound to 127.0.0.1.
- **Policy engine:** priority order, deny wins at equal priority, deny by default, full decision trace.
- **Policy Enforcement Gateway:** identifies the source from its TCP address, forwards only allowed requests, logs all.
- **Validation:** 14 scenarios. A test passes only if the decision, the log and the device's own receipt agree.
- **Analysis:** 15 rule-base checks, including conflicts, shadowed rules and indirect IT-to-PLC paths.
- **Dashboard:** 11 Streamlit pages with topology, policy editing, guided demo, logs and reports.
- **Reports:** Markdown and PDF, generated from the live database.

## Architecture

![Architecture](docs/diagrams/architecture.png)

Mermaid sources: [architecture.mmd](docs/diagrams/architecture.mmd),
[zones_conduits.mmd](docs/diagrams/zones_conduits.mmd). Rule evaluation is specified in
[POLICY_EVALUATION.md](docs/POLICY_EVALUATION.md).

**Stack:** Python 3.11, Streamlit, Plotly, NetworkX, Pandas, Pydantic, SQLite, ReportLab, Pytest.

## Install

Needs Windows 10/11 and Python 3.11 or 3.12 with the `py` launcher.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
powershell -ExecutionPolicy Bypass -File scripts\verify_environment.ps1
```

Setup creates `.venv` in the project folder and installs the pinned dependencies there. Nothing is installed globally
and no firewall setting is changed.

## Run

```powershell
.\start.bat
```

Open <http://localhost:8501>. Press Ctrl+C to stop the dashboard and the lab.

| Command | Purpose |
|---|---|
| `.venv\Scripts\python.exe run.py --check` | Check the environment |
| `.venv\Scripts\python.exe run.py --validate` | Run all scenarios without the dashboard |
| `.venv\Scripts\python.exe run.py --analyze` | Run the policy analysis |
| `.venv\Scripts\python.exe run.py --report` | Generate the Markdown and PDF report |
| `.venv\Scripts\python.exe run.py --reset` | Restore the baseline (takes a backup first) |
| `.venv\Scripts\python.exe run.py --stop` | Stop the dashboard and the lab |

If a port is taken, set `OTSHIELD_DASHBOARD_PORT`, `OTSHIELD_GATEWAY_PORT` and `OTSHIELD_DEVICE_PORT_BASE` first.

## Five-minute demo

1. **Network Topology:** look at the zones and the paths between them.
2. **Validation Lab:** run S01 (HMI to PLC 01). It is allowed, and the PLC records a receipt.
3. Run S03 (IT workstation to PLC 01). It is denied by P-030, and the PLC records nothing.
4. **Policy change & retest:** disable P-010, run S01 again and see it denied. Restore the baseline.
5. **Reports:** generate the PDF.

The longer walkthrough is in [LOCAL_DEMO_GUIDE.md](docs/portfolio/demo/LOCAL_DEMO_GUIDE.md).

## Validation scenarios

| ID | Connection | Expected |
|---|---|---|
| S01 | HMI to PLC 01, Modbus/502 | Allow |
| S02 | SCADA to PLC 02, Modbus/502 | Allow |
| S03 | IT workstation to PLC 01 | Deny |
| S04 | PLC 01 to IT workstation | Deny |
| S05 | Engineering directly to PLC 01 | Deny |
| S06 | Engineering to jump server, RDP | Allow |
| S07 | Unknown device to PLC 01 | Deny |
| S08 | HMI to PLC 01 on the wrong port | Deny |
| S09 | Enterprise client to SCADA, no matching rule | Deny |
| S10 | Policy change and retest | Allow, deny, allow |
| S11 to S14 | Jump server to PLC, SCADA to PLC 01, IT to portal, historian to DMZ | Allow |

## Tests

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_tests.ps1
powershell -ExecutionPolicy Bypass -File scripts\final_validation.ps1
```

The second command also runs the 26-item acceptance test against the real application. It **resets the demo database**
(a backup is taken first). Latest recorded results: [TEST_REPORT.md](reports/TEST_REPORT.md) and
[END_TO_END_TEST_REPORT.md](reports/END_TO_END_TEST_REPORT.md).

## Reports

- [Technical report (PDF)](reports/OTShield_Technical_Report.pdf)
- [Security review](docs/SECURITY_REVIEW.md)

## Known limitations

- Protocols are simulated at message level; there is no real Modbus or S7 framing.
- Only TCP services are modelled.
- Source identity relies on loopback addresses, which any local process could use.
- Results show that the configured policy logic works. They say nothing about the security of a real plant.

## Safety

The lab only uses loopback addresses. It does not scan networks, contact industrial devices or change Windows Firewall
settings. Do not use it to make security decisions for a live system.
