@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Setup is required. Run setup.bat first.
  pause
  exit /b 1
)
.venv\Scripts\python.exe combo.py assist %*
pause
