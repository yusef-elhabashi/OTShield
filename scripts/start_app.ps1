# Starts the virtual lab and the dashboard (http://localhost:8501). Ctrl+C stops both.
. "$PSScriptRoot\_common.ps1"
Assert-Venv
& $Py run.py @args
