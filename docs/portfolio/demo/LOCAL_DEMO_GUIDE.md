# Local demo guide

Time: about 10 minutes. No Internet needed once installed.

## Start

```powershell
.\start.bat
```

Open <http://localhost:8501>. The sidebar must show **LAB RUNNING**. To begin with empty results, stop the app, run
`.venv\Scripts\python.exe run.py --reset`, then start again.

## Walkthrough

| Step | Page | Do this | What to point out |
|---|---|---|---|
| 1 | Network Topology | Select PLC-01 | Zones, services, simulated address |
| 2 | Security Zones | Read C-SCADA-CTRL | Only TCP/502 may cross |
| 3 | Policy Manager | Open "How rules are evaluated" | Priority, deny wins, default deny |
| 4 | Validation Lab | Run S01 | Allowed by P-010; the PLC wrote a receipt |
| 5 | Validation Lab | Run S03 | Denied by P-030; no receipt |
| 6 | Validation Lab, Policy change & retest | Run, disable P-010, re-run, restore | The same connection changes from allow to deny |
| 7 | Settings | Load misconfiguration pack | Adds deliberately weak rules |
| 8 | Validation Lab | Run all scenarios | Some now fail, as they should |
| 9 | Security Analysis | Run policy analysis | Which findings traffic demonstrated |
| 10 | Settings | Restore baseline policies | Back to normal |
| 11 | Reports | Generate technical report | Built from the results you just made |

## If something goes wrong

| Problem | Fix |
|---|---|
| "port 8501 is already in use" | `.venv\Scripts\python.exe run.py --stop`, or set the `OTSHIELD_*_PORT` variables |
| Sidebar shows LAB STOPPED | Press **Start virtual lab**; if it fails, read `logs\lab_process.log` |
| Results look odd | Settings > Reset demo to baseline |

## Likely questions

- **Is this real traffic?** Yes, real TCP, but only on this machine. The protocol content is simulated.
- **Is it a firewall?** No. It is an application-level gateway for a lab.
- **How do you know a denied request did not arrive?** The device keeps its own record, and it has no entry.
