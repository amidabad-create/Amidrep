@echo off
rem NOTE: all messages are plain ASCII English (no chcp 65001).
cd /d "%~dp0"
title Dabirkhane (Windows 7)
if exist ".venv\Scripts\python.exe" goto run
echo Python is not ready yet. Run install_windows7.bat first.
pause
exit /b 1
:run
".venv\Scripts\python.exe" main.py
if errorlevel 1 pause
