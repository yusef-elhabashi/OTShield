# Runs unit + integration + end-to-end tests and writes reports\TEST_REPORT.md and reports\TEST_RESULTS.json.
. "$PSScriptRoot\_common.ps1"
Assert-Venv
& $Py scripts\run_tests.py
exit $LASTEXITCODE
