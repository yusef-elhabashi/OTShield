# OTShield

A lab for OT segmentation policy. Model a network as zones, assets and allow or deny rules, then watch a gateway enforce those rules against real TCP connections, and check for every rule whether the decision, the log and the device's own receipt agree.

Everything runs on loopback with simulated assets. Nothing touches a real network.

**Demo video:** a three-minute walkthrough of the tool, from the topology through a validation run and a policy change to the report.

https://github.com/user-attachments/assets/9cc6adab-a66d-4f73-821f-c27aa8ea14e9

## Try it in five minutes

1. **Network Topology.** See the five zones and the paths between them.
2. **Validation Lab.** Run S01, HMI to PLC 01. It is allowed, and the PLC records a receipt.
3. Run S03, IT workstation to PLC 01. P-030 denies it, and the PLC records nothing.
4. **Change a policy and retest.** Disable P-010, run S01 again and watch it get denied. Restore the baseline afterwards.
5. **Reports.** Generate the PDF.

## How enforcement works

The gateway sits between the simulated assets on loopback. It identifies the source from its TCP address, matches the request against the policy set, forwards only what is permitted and logs every attempt, allowed or denied.

Policy evaluation is explicit: policies have a priority order, deny wins at equal priority, and the default is deny. Every decision carries a trace of which rule matched, so a result can be explained rather than only observed.

A validation run counts as a pass only when three things agree: the gateway's decision, the gateway's log, and the receiving device's own record of the connection.

## The lab network

Nine simulated assets in five zones (enterprise IT, OT DMZ, SCADA, industrial control, engineering), all bound to loopback addresses through source aliases, with 18 seeded policies and the expected baseline flows between the assets.

Protocols are simulated at message level: there is no real Modbus or S7 framing, and only TCP services are modelled.

## The fourteen scenarios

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

## Policy analysis

Fifteen checks run over the rule base: conflicts, shadowed rules, broad permissions, unnecessary exposure, segmentation weaknesses and indirect IT to PLC paths. Findings are configuration observations, not claims of exploitable vulnerabilities. When a validation run actually exercised the affected policy, the finding says so.

## Install and run

Needs Windows 10 or 11 and Python 3.11 or 3.12 with the `py` launcher.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
powershell -ExecutionPolicy Bypass -File scripts\verify_environment.ps1
.\start.bat
```

Setup creates `.venv` in the project folder and installs the pinned dependencies there. Nothing is installed globally and no firewall setting is changed.

Open <http://localhost:8501>. Press Ctrl+C to stop the dashboard and the lab.

| Command | Purpose |
|---|---|
| `.venv\Scripts\python.exe run.py --check` | Check the environment |
| `.venv\Scripts\python.exe run.py --validate` | Run all scenarios without the dashboard |
| `.venv\Scripts\python.exe run.py --analyze` | Run the policy analysis |
| `.venv\Scripts\python.exe run.py --report` | Generate the Markdown and PDF report |
| `.venv\Scripts\python.exe run.py --reset` | Restore the baseline, after taking a backup |
| `.venv\Scripts\python.exe run.py --stop` | Stop the dashboard and the lab |

If a port is taken, set `OTSHIELD_DASHBOARD_PORT`, `OTSHIELD_GATEWAY_PORT` and `OTSHIELD_DEVICE_PORT_BASE` first.

## What this is not

- Not a production firewall, VLAN or switch configuration. The gateway is an application-level enforcement point on loopback.
- ISA/IEC 62443 zones and conduits are a design reference. No compliance or certification is claimed.
- Source identity relies on loopback addresses, which any local process could use.
- Passing the scenarios shows that the configured policy logic works. It says nothing about the security of a real plant.

## Reports and documentation

- [Technical report (PDF)](reports/OTShield_Technical_Report.pdf)
- [Test report](reports/TEST_REPORT.md) and [end-to-end report](reports/END_TO_END_TEST_REPORT.md)
- [Policy evaluation](docs/POLICY_EVALUATION.md): matching order and a worked example
- [Local demo guide](docs/portfolio/demo/LOCAL_DEMO_GUIDE.md): the longer walkthrough
- [Security review](docs/SECURITY_REVIEW.md)
- [Contributing](CONTRIBUTING.md)

## License

[MIT](LICENSE)
