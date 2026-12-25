@echo off
setlocal EnableExtensions
title Dabirkhane Server (port 8080)
cd /d "%~dp0"
set DABIR_NOBROWSER=1
rem --- LAN mode: the autostart setup opens port 8080 in the firewall and
rem     announces the LAN address, so the server must listen on 0.0.0.0.
set DABIR_LAN=1
set "PY=python"
if exist "%~dp0python_path.txt" (
    set "PY="
    set /p PY= 2>nul <"%~dp0python_path.txt"
) else if exist "%ProgramData%\Dabirkhane\python_path.txt" (
    set "PY="
    set /p PY= 2>nul <"%ProgramData%\Dabirkhane\python_path.txt"
)
if not defined PY set "PY=python"
if exist "%PY%" goto havepy
if /i "%PY%"=="python" goto havepy
echo [i] Saved Python "%PY%" does not exist. Falling back to PATH python.
set "PY=python"
:havepy
echo Dabirkhane Server is running. Close this window to stop the server.
echo Python: %PY%
:loop
"%PY%" main.py server 8080
echo.
echo Server stopped. Restarting in 5 seconds...
timeout /t 5 >nul
goto loop
