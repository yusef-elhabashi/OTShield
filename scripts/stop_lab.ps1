# Stops the virtual lab (and the dashboard, if it was started by run.py) cleanly.
. "$PSScriptRoot\_common.ps1"
Assert-Venv
& $Py run.py --stop
