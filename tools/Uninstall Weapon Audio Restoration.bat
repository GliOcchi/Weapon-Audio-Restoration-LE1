@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Uninstall-WarLE1.ps1" %*
set "WAR_EXIT=%ERRORLEVEL%"
if not "%WAR_EXIT%"=="0" pause
exit /b %WAR_EXIT%
