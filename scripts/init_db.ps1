# Creates the SQLite schema and seeds the baseline demo configuration if the database is empty.
. "$PSScriptRoot\_common.ps1"
Assert-Venv
& $Py run.py --init-db
