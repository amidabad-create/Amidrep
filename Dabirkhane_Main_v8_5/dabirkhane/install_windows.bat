@echo off
rem NOTE: no chcp 65001 here. UTF-8 text in cmd.exe can fail with
rem "The system cannot write to the specified device" on some Windows
rem builds, so every message in this file is plain ASCII English.
cd /d "%~dp0"
rem --- detect Windows 7 via "ver" output (Persian guide: README_WIN7_FA.md)
echo | set /p="_tmp=" >nul & ver | findstr /C:"Version 6.1" >nul
if not errorlevel 1 set "WIN7=1"
set "PYCMD="
py -3 --version >nul 2>&1
if not errorlevel 1 set "PYCMD=py -3"
if defined PYCMD goto havepy
python --version >nul 2>&1
if not errorlevel 1 set "PYCMD=python"
if not defined PYCMD goto error
:havepy
echo Using: %PYCMD%
%PYCMD% -m venv .venv
if errorlevel 1 goto error
call .venv\Scripts\activate.bat
python -m pip install --upgrade "pip<24"
if defined WIN7 goto win7
pip install -r requirements.txt
if errorlevel 1 goto error
echo.
echo Install finished. To run the app, open run_windows.bat
pause
exit /b 0
:win7
rem --- Windows 7: PyQt5 and Python 3.8 are required (PySide6/PyQt6 do not run on Win7)
pip install "PyQt5>=5.15,<6" "pyproj<3.7" "openpyxl>=3.0" "ezdxf>=1.1,<1.2"
if errorlevel 1 goto error
echo.
echo Install for Windows 7 finished (PyQt5). To run the app, open run_windows.bat
echo NOTE: on Windows 7 you must have Python 3.8.10 installed.
pause
exit /b 0
:error
echo Install failed. Make sure Python is installed and Internet is connected.
echo On Windows 7 only Python 3.8.10 can be used.
pause
exit /b 1
