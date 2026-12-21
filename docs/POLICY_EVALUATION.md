# Policy evaluation

Implemented in `src/otshield/policies/engine.py`, tested in `tests/unit/test_policy_engine.py`.

1. Disabled policies are skipped (shown as `SKIPPED_DISABLED` in the trace).
2. Enabled policies are grouped by priority. **A lower number is evaluated first.**
3. The first group with at least one matching policy decides:
   - any matching DENY in that group gives DENY (deny overrides);
   - otherwise the result is ALLOW.
   The reported policy is the first match by policy ID, so results are reproducible.
4. If nothing matches, the default action applies. It is DENY unless changed in Settings, which the analyzer reports as
   a Critical finding.

## Matching

| Field | Matches when |
|---|---|
| Source / destination zone | Equal to the zone found in the inventory, or ANY |
| Source / destination asset | Equal to the asset ID, or ANY |
| Protocol, destination port | Equal, or ANY |
| Source asset `UNKNOWN` | Only for sources that are not in the inventory |

A request from an unknown source never matches a rule that names a specific source zone or asset.

## Example: S03, IT workstation to PLC 01 on TCP/502

| Priority | Policy | Outcome |
|---|---|---|
| 10 | P-001 Deny unknown assets | No match: the source is registered |
| 50 | P-030 Deny Enterprise to Control | **Match: DENY** |
| 100 | P-010 and other allow rules | Not reached |
