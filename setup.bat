@echo off
cd /d "%~dp0"
py -3.12 -m venv .venv || goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
echo Setup completed.
pause
exit /b 0
:fail
echo Setup failed. Install 64-bit Python 3.12 from python.org with the Python launcher.
pause
exit /b 1
