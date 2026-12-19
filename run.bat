@echo off
rem Runs Project Gray with the project's own Godot copy in tools\godot.
setlocal
cd /d "%~dp0"
set /p GODOT_VERSION=<tools\GODOT_VERSION
set "GODOT=tools\godot\Godot_v%GODOT_VERSION%_win64.exe"

if not exist "%GODOT%" (
    echo Godot %GODOT_VERSION% not found, installing it into tools\godot...
    powershell -NoProfile -ExecutionPolicy Bypass -File tools\setup_godot.ps1 || goto :fail
)

start "" "%GODOT%" --path .
exit /b 0

:fail
echo Could not install Godot.
pause
exit /b 1
