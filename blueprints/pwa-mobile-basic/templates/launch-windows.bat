@echo off
setlocal
where node.exe >nul 2>&1
if errorlevel 1 (
  echo Install Node.js 22 or newer and make sure node.exe is on PATH.
  pause
  exit /b 1
)
node.exe "%~dp0build\serve.mjs" %*
exit /b %ERRORLEVEL%
