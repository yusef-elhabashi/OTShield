@echo off
REM OTShield launcher - uses the isolated project virtual environment only.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo [OTShield] Virtual environment not found. Run: powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
  pause
  exit /b 1
)
".venv\Scripts\python.exe" run.py %*
