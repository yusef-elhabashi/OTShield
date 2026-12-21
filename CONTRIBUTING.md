# Contributing

1. Run `scripts\setup.ps1`, then `scripts\run_tests.ps1`. All tests should pass before you start.
2. Keep the safety rules: bind to loopback only, no scanning, no real devices, no firewall changes.
3. Add a test for every behaviour change. Tests use temporary databases and free ports, so they can run beside the app.
4. Never type results into documents by hand. Reports are generated from recorded runs.
5. Do not commit `.venv`, `logs`, `data/backups` or the local database. `.gitignore` covers them.

Code is under `src/otshield`: `policies` decides, `gateway` enforces, `validation` checks, `analysis` reviews the rules,
`dashboard` displays.
