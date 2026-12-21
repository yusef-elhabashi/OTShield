# Restores the baseline demo lab (a database backup is taken first). Source code and reports are kept.
. "$PSScriptRoot\_common.ps1"
Assert-Venv
& $Py run.py --reset
