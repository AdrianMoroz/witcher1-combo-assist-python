@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Setup is required. Run setup.bat first.
  pause
  exit /b 1
)
echo LIVE MODE - automatic clicks are possible only when Assist is ON.
echo Press any key to start the program in this window, or Ctrl+C to cancel.
pause >nul
echo Now switch to The Witcher and press the toggle key (F8 by default) to enable assistance.
.venv\Scripts\python.exe combo.py assist --click %*
pause
