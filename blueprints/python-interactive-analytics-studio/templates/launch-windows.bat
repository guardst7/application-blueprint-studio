@echo off
setlocal
set "ANALYTICS_PY=%~dp0.venv\Scripts\python.exe"
if defined ANALYTICS_PYTHON set "ANALYTICS_PY=%ANALYTICS_PYTHON%"
if not exist "%ANALYTICS_PY%" (
  echo Python environment missing. See README.md for setup.
  exit /b 1
)
"%ANALYTICS_PY%" "%~dp0scripts\run.py" %*
exit /b %errorlevel%
