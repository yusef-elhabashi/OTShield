# Final validation: environment check, automated tests, and the 26-item acceptance test on the real app.
. "$PSScriptRoot\_common.ps1"
Assert-Venv
& $Py run.py --check; if ($LASTEXITCODE -ne 0) { exit 1 }
& $Py scripts\run_tests.py; $t = $LASTEXITCODE
& $Py scripts\acceptance_test.py; $a = $LASTEXITCODE
Write-Host "[final] tests exit=$t acceptance exit=$a  (reports\TEST_REPORT.md, reports\END_TO_END_TEST_REPORT.md)"
if ($t -ne 0 -or $a -ne 0) { exit 1 }
