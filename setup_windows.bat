@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1 || (echo Python launcher not found. Install Python 3.11 from python.org. & exit /b 1)
set "PYVER="
for %%V in (3.11 3.12 3.10) do if not defined PYVER (
  py -%%V -c "import sys" >nul 2>&1 && set "PYVER=%%V"
)
if not defined PYVER (echo Install Python 3.10, 3.11 or 3.12. & exit /b 1)
if not exist ".venv\Scripts\python.exe" py -%PYVER% -m venv .venv || exit /b 1
".venv\Scripts\python.exe" -m pip install --upgrade pip || exit /b 1
".venv\Scripts\python.exe" -m pip install -r requirements.txt || exit /b 1
".venv\Scripts\python.exe" -m scripts.check_setup || exit /b 1
echo Setup complete. Start run_app.bat.
