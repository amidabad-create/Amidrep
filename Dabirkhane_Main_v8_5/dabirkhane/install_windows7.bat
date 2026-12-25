@echo off
rem NOTE: all messages are plain ASCII English (no chcp 65001).
cd /d "%~dp0"
title Desktop install for Windows 7
rem --- Desktop install on Windows 7: Python 3.8.10 + PyQt5
rem --- Install Python 3.8.10 from python.org (enable "Add Python to PATH").
rem --- The latest PyQt5 is installed by this file and the app runs on Windows 7.
set "PYCMD="
python --version >nul 2>&1
if not errorlevel 1 set "PYCMD=python"
if defined PYCMD goto havepy
py -3.8 --version >nul 2>&1
if not errorlevel 1 set "PYCMD=py -3.8"
if defined PYCMD goto havepy
py -3 --version >nul 2>&1
if not errorlevel 1 set "PYCMD=py -3"
if defined PYCMD goto havepy
goto error
:havepy
echo Using: %PYCMD%
%PYCMD% -c "import sys; sys.exit(0 if sys.version_info[:2] <= (3, 9) else 1)" >nul 2>&1
if errorlevel 1 (
  echo NOTE: your Python is 3.10 or newer. PyQt5 is not installable on it.
  echo For Windows 7 please install Python 3.8.10.
  pause
  exit /b 1
)
%PYCMD% -m venv .venv
if errorlevel 1 goto error
call .venv\Scripts\activate.bat
python -m pip install --upgrade "pip<24.1"
pip install -r requirements_windows7.txt
if errorlevel 1 goto error
echo.
echo Install finished. To run the app, open run_windows7.bat
pause
exit /b 0
:error
echo Install failed. Install Python 3.8.10 from python.org and connect to Internet.
pause
exit /b 1
