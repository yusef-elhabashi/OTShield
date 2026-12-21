# Deployment guide (optional public demo)

Status: **prepared, not deployed.** Public mode is tested locally on Windows. It has not been tested on any hosting
provider.

## Public mode

```powershell
$env:OTSHIELD_PUBLIC_DEMO = "1"; .\start.bat
```

| Area | Public mode |
|---|---|
| Overview, topology, guided demo, logs, analysis | Available |
| Validation | Fixed scenarios and inventory-only tests. S10 shows a policy change and restores it |
| Zones, assets, policies | Read-only |
| Settings (backup, restore, reset, log files, default action) | Removed |
| Reports | Can be generated and downloaded; local file paths are hidden |

## Where it can run

| Option | Assessment |
|---|---|
| **A small Windows virtual machine** behind an HTTPS reverse proxy with a login | Best fit: same platform as tested. Costs money and needs patching |
| A container or Linux host | The code has no Windows-only import in the lab, but this is untested. Run the full test suite there first |
| Managed Streamlit hosting | Uncertain. The app starts a second process and opens about 13 local ports, which a provider may block. Storage may be wiped on restart |
| Static hosting (GitHub Pages and similar) | Not possible. Use the video and screenshots instead |

## Minimum steps

1. Read `PUBLIC_DEMO_SECURITY_REVIEW.md` and close its open items.
2. Use a machine that holds nothing else. Never use your own PC.
3. Install with `scripts\setup.ps1`, then run `scripts\final_validation.ps1` on that machine.
4. Set `OTSHIELD_PUBLIC_DEMO=1`. Set `STREAMLIT_CLIENT_SHOW_ERROR_DETAILS=none`.
5. Keep the app on 127.0.0.1. Expose only the reverse proxy, with HTTPS and a login.
6. Schedule `run.py --reset` daily while the app is stopped, and delete old files in `data\backups`.

Deploying makes the demo reachable by others, so it needs your explicit decision.
