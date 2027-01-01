@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "root=%~dp0"
set "setup=%root%scripts\setup_environment.py"
set "python=%root%.venv\Scripts\python.exe"
if defined ANALYTICS_PYTHON goto override

if not exist "%python%" goto create
"%python%" -I -B "%setup%" --check-venv >nul 2>&1
if not errorlevel 1 goto dependencies

:create
for %%P in (py.exe) do set "launcher=%%~$PATH:P"
if not defined launcher goto path_python
"%launcher%" -3.13 -I -B "%setup%" --check-python >nul 2>&1
if not errorlevel 1 (
    "%launcher%" -3.13 -I -B -m venv --without-pip "%root%.venv"
    goto created
)
"%launcher%" -3.12 -I -B "%setup%" --check-python >nul 2>&1
if not errorlevel 1 (
    "%launcher%" -3.12 -I -B -m venv --without-pip "%root%.venv"
    goto created
)

:path_python
for %%P in (python.exe) do set "base_python=%%~$PATH:P"
if not defined base_python goto python_missing
if /i "%base_python%"=="%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe" goto python_missing
"%base_python%" -I -B "%setup%" --check-python
if errorlevel 1 goto python_missing
"%base_python%" -I -B -m venv --without-pip "%root%.venv"

:created
if errorlevel 1 (
    >&2 echo Could not create the project .venv. Check its permissions and see README.md.
    exit /b 1
)

:dependencies
"%python%" -I -B "%setup%"
if errorlevel 1 exit /b %errorlevel%
goto launch

:override
set "python=%ANALYTICS_PYTHON%"
if not exist "%python%" (
    >&2 echo ANALYTICS_PYTHON does not point to an existing executable. See README.md.
    exit /b 1
)
"%python%" -I -B "%setup%" --check-python
if errorlevel 1 exit /b %errorlevel%

:launch
"%python%" -I -B "%root%scripts\run.py" %*
exit /b %errorlevel%

:python_missing
>&2 echo Install CPython 3.12 or 3.13 with Tcl/Tk and SQLite 3.38+ and make py.exe or python.exe available on PATH.
exit /b 1
