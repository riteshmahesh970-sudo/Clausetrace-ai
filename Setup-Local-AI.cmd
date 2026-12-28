@echo off
setlocal
set "ORT_DISABLE_TELEMETRY=1"
pushd "%~dp0"
if not exist ".venv\Scripts\python.exe" py -3.12 -m venv .venv
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" setup_local_ai.py
if errorlevel 1 goto :failed
echo Ready. Run Start-ClauseTrace.cmd and choose Research.
popd
pause
exit /b 0
:failed
echo Check Python 3.12 and the internet connection for initial setup.
popd
pause
exit /b 1
