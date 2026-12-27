@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "python=%~dp0.venv\Scripts\python.exe"
set "exit_code=1"

if not exist "%python%" (
    >&2 echo Project Python environment missing at "%python%".
    goto failed
)

"%python%" -I -c "import sys; sys.version_info >= (3, 12) or sys.exit('Python 3.12 or later is required.'); import jinja2, jsonschema, tkinter"
set "exit_code=%errorlevel%"
if not "%exit_code%"=="0" (
    >&2 echo Check that .venv has Python 3.12 or later, Tcl/Tk, and the packages in requirements-runtime.txt.
    goto failed
)

set "PYTHONPATH=%~dp0src"
"%python%" -P -m application_blueprint_studio --data-dir "%~dp0db" gui
set "exit_code=%errorlevel%"
if "%exit_code%"=="0" exit /b 0

:failed
>&2 echo ABS startup failed with exit code %exit_code%. See README.md in the project folder.
pause
exit /b %exit_code%
