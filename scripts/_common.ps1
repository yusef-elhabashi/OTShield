# Shared helpers for OTShield PowerShell scripts. All paths stay inside the project root.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Py = Join-Path $Root ".venv\Scripts\python.exe"
function Assert-Venv {
    if (-not (Test-Path $Py)) {
        Write-Host "[OTShield] .venv not found. Run: powershell -ExecutionPolicy Bypass -File scripts\setup.ps1" -ForegroundColor Red
        exit 1
    }
}
Set-Location $Root
