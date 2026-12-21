# Starts only the loopback virtual lab (gateway + simulated device services).
. "$PSScriptRoot\_common.ps1"
Assert-Venv
& $Py run.py --start-lab
