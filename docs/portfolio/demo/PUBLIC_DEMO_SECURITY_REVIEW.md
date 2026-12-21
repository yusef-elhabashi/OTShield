# Public demo security review

Applies to `OTSHIELD_PUBLIC_DEMO=1`. Nothing is deployed.

**Conclusion: not ready for anonymous Internet access.** It is suitable for a controlled demo behind a login once the open
items marked "required" are closed.

## In place

| Risk | Control |
|---|---|
| Visitor targets a real address or port | No such input exists. Sources, targets and ports come from the inventory |
| Visitor runs commands | No feature passes user input to a shell |
| Visitor changes the rules | Zones, assets and policies are read-only; only S10 changes a rule, and it restores it |
| Visitor reads logs, restores databases or resets the lab | The Settings page is removed |
| Visitor learns local file paths | Report paths are hidden |
| Lab reachable from the network | Gateway and devices only bind to loopback |

Automated check: `tests/integration/test_public_mode.py`.

## Open items

| Item | Level | Action |
|---|---|---|
| No login or rate limit | Required | Add both at the reverse proxy |
| All visitors share one database | Required for anonymous use | One instance per visitor, or accept shared results |
| S10 briefly disables P-010 for everyone | Known effect | Another visitor's S01 can fail during that moment |
| Report generation uses CPU and disk | Required | Rate-limit it, clean up files |
| Error pages can show code details | Required | `STREAMLIT_CLIENT_SHOW_ERROR_DETAILS=none` |
| Database grows with each test | Recommended | Scheduled reset |
| Dependencies not scanned for known vulnerabilities | Recommended | Run `pip-audit` before deploying |
| Not tested on a hosting provider | Required | Run the full test suite on the target |
