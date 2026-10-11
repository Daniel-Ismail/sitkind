@echo off
setlocal
cd /d "%~dp0"
echo SitKind Windows portable EXE builder
echo Requires Python 3.11 x64 on this BUILD computer only.
py -3.11 -c "import struct; assert struct.calcsize('P') == 8" >nul 2>nul
if errorlevel 1 (
  echo Python 3.11 x64 was not found. Install it for your user account, then run this file again.
  echo Or use the included GitHub Actions workflow to build without local Python.
  pause
  exit /b 1
)
if not exist .venv\Scripts\python.exe py -3.11 -m venv .venv
if errorlevel 1 goto failure
call .venv\Scripts\activate.bat
python -m pip install -r requirements-build.txt
if errorlevel 1 goto failure
python tools\prepare_models.py --all
if errorlevel 1 goto failure
python -m pytest -q
if errorlevel 1 goto failure
powershell.exe -NoProfile -File packaging\build.ps1 -Mode Portable
if errorlevel 1 goto failure
start /wait "" dist\portable\SitKind.exe --self-test --report portable-smoke.json
if errorlevel 1 goto failure
python -c "import json; assert json.load(open('portable-smoke.json'))['passed']"
if errorlevel 1 goto failure
echo Success: dist\portable\SitKind.exe
explorer.exe dist\portable
pause
exit /b 0
:failure
echo Build failed. Keep this window open and share the error message.
pause
exit /b 1
