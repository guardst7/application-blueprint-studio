@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "python=%~dp0.venv\Scripts\python.exe"
if not exist "%python%" (
    >&2 echo Project Python environment missing. From the project directory, run:
    >&2 echo   py -3.13 -m venv .venv
    >&2 echo   .venv\Scripts\python.exe -m pip install -r requirements.txt
    exit /b 1
)
"%python%" -I -B "%~dp0scripts\run.py" %*
exit /b %errorlevel%
