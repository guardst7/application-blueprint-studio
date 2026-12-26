@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "project=%~dp0"
set "python=%project%.venv\Scripts\python.exe"
if exist "%python%" goto check_python

rem Search PATH only. The current folder may belong to another project.
for %%P in (python.exe) do set "python=%%~$PATH:P"
if not defined python goto python_missing
if /i "%python%"=="%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe" goto python_missing

:check_python
"%python%" -I -B -c "import sys; sys.version_info >= (3, 12) or sys.exit('Python 3.12 or later is required.'); import tkinter, sqlite3; tkinter.Tcl(); sqlite3.sqlite_version_info >= (3, 38) or sys.exit('SQLite 3.38 or later is required.')"
if errorlevel 1 goto prerequisites

"%python%" -E -s -B "%project%scripts\run.py" %*
set "result=%errorlevel%"
if "%result%"=="0" exit /b 0
>&2 echo Application startup failed with exit code %result%. See the message above and README.md.
pause
exit /b %result%

:python_missing
>&2 echo Python was not found. Install Python 3.12 or later with Tcl/Tk and add it to PATH, or create the project's .venv.
pause
exit /b 1

:prerequisites
>&2 echo Python executable: "%python%"
>&2 echo Use Python 3.12 or later with Tcl/Tk and SQLite 3.38 or later. See README.md for setup.
pause
exit /b 1
