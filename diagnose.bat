@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run setup_windows.bat first.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" -m scripts.diagnose %* > diagnosis.txt 2>&1
type diagnosis.txt
pause
