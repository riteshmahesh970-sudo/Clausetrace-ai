@echo off
setlocal
set "ORT_DISABLE_TELEMETRY=1"
title ClauseTrace AI
pushd "%~dp0"
if not exist "web\app.html" goto :extract
if not exist "samples\Internship-Original.pdf" goto :extract
if not exist "samples\Internship-Revised.pdf" goto :extract
if not exist "samples\Placement-FAQ.pdf" goto :extract
if not exist "requirements.txt" goto :extract
set "PYTHONUTF8=1"
echo.
echo   ClauseTrace AI   /   local workspace
echo.
if exist ".venv\Scripts\python.exe" goto :packages
echo Creating a private Python environment for this folder ...
py -3.12 -c "import sys" >nul 2>&1
if not errorlevel 1 (
  py -3.12 -m venv .venv
  goto :checkenv
)
py -3 -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 (
  py -3 -m venv .venv
  goto :checkenv
)
python -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if errorlevel 1 goto :python
python -m venv .venv
:checkenv
if not exist ".venv\Scripts\python.exe" goto :failed
:packages
".venv\Scripts\python.exe" -c "import fastapi, pydantic, uvicorn, sklearn, numpy, pypdf, cryptography, PIL, pypdfium2, rapidocr_onnxruntime" >nul 2>&1
if not errorlevel 1 goto :run
echo Installing libraries. The first run needs an internet connection.
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto :failed
:run
echo The app opens in your browser. Keep this window open while you use it.
".venv\Scripts\python.exe" ClauseTrace.py
if errorlevel 1 goto :failed
popd
exit /b 0
:extract
echo Please extract the entire ZIP and run this file inside the ClauseTrace folder.
goto :wait
:python
echo Install Python 3.12 for Windows from https://www.python.org/downloads/windows/
echo Include the Python launcher or select Add python.exe to PATH, then try again.
goto :wait
:failed
echo Setup or launch failed. Check the message above and see README.md for manual setup.
:wait
popd
pause
exit /b 1
