# Creates D:\OTShield\.venv (Python 3.11/3.12) and installs pinned dependencies into it. No global installs.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$venvPy = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) {
    $ver = $null
    foreach ($v in "3.11", "3.12") { & py "-$v" -c "import sys" 2>$null; if ($LASTEXITCODE -eq 0) { $ver = $v; break } }
    if (-not $ver) { Write-Host "Python 3.11 or 3.12 not found via the 'py' launcher. Install it from https://www.python.org (user scope)." -ForegroundColor Red; exit 1 }
    Write-Host "[setup] creating .venv with Python $ver"
    & py "-$ver" -m venv .venv
}
& $venvPy -m pip install --upgrade pip --quiet
& $venvPy -m pip install -r requirements.txt --quiet
if ($LASTEXITCODE -ne 0) { Write-Host "[setup] dependency installation failed" -ForegroundColor Red; exit 1 }
& $venvPy run.py --init-db
Write-Host "[setup] done. Start with: start.bat" -ForegroundColor Green
