@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Dabirkhane Server - Autostart Setup
set "PS1=%~dp0server_result_fa.ps1"
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"

echo ==================================================
echo  Dabirkhane Server - Autostart Setup
echo ==================================================
echo.

net session >nul 2>&1
if errorlevel 1 goto noadmin

rem --- [1/5] Find a WORKING Python: bundled venv first, then system Python.
rem     The venv is validated with --version because a folder copied from
rem     another PC contains a venv that cannot run on this machine.
set "PYEXE="
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" --version >nul 2>&1
    if not errorlevel 1 (
        set "PYEXE=%~dp0.venv\Scripts\python.exe"
        goto pyfound
    )
    echo [i] The bundled .venv Python cannot run on this PC. Trying system Python...
)
for /f "delims=" %%i in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do if not defined PYEXE set "PYEXE=%%i"
if defined PYEXE goto pyfound
for /f "delims=" %%i in ('where python 2^>nul') do if not defined PYEXE set "PYEXE=%%i"
if not defined PYEXE goto nopython
:pyfound
echo [1/5] Python found: %PYEXE%

rem --- [2/5] Check required libraries.
rem     The app builds Word files itself; only openpyxl (Excel import) is
rem     an external library the server really needs.
echo [2/5] Checking libraries...
"%PYEXE%" -c "import openpyxl" >nul 2>&1
if not errorlevel 1 goto libsok
echo [i] Library openpyxl is missing. Trying to install it (needs Internet)...
"%PYEXE%" -m pip install --disable-pip-version-check openpyxl
"%PYEXE%" -c "import openpyxl" >nul 2>&1
if errorlevel 1 goto nolibs
:libsok
echo [2/5] Libraries OK.

rem --- [3/5] Save the Python path for run_server_windows.bat.
rem     If the app folder is not writable (read-only/full/damaged drive),
rem     fall back to C:\ProgramData which is always writable.
echo [3/5] Saving Python path...
set "PYPATH_FILE=%~dp0python_path.txt"
> "%PYPATH_FILE%" echo %PYEXE%
set "PYSAVED="
set /p PYSAVED= 2>nul <"%PYPATH_FILE%"
if /i "%PYSAVED%"=="%PYEXE%" goto pypath_ok
set "PYPATH_FILE=%ProgramData%\Dabirkhane\python_path.txt"
if not exist "%ProgramData%\Dabirkhane" mkdir "%ProgramData%\Dabirkhane"
> "%PYPATH_FILE%" echo %PYEXE%
set "PYSAVED="
set /p PYSAVED= 2>nul <"%PYPATH_FILE%"
if /i "%PYSAVED%"=="%PYEXE%" goto pypath_ok
goto writefail
:pypath_ok
echo [3/5] Saved to: %PYPATH_FILE%

rem --- [4/5] Create the scheduled task (runs at every boot, SYSTEM account).
echo [4/5] Creating scheduled task "DabirkhaneServer"...
schtasks /Delete /F /TN "DabirkhaneServer" >nul 2>&1
schtasks /Create /F /TN "DabirkhaneServer" /SC ONSTART /RU SYSTEM /RL HIGHEST /TR "\"%~dp0run_server_windows.bat\""
if errorlevel 1 goto taskfail

rem --- [5/5] Firewall rule for LAN access + first run.
netsh advfirewall firewall delete rule name="Dabirkhane 8080" >nul 2>&1
netsh advfirewall firewall add rule name="Dabirkhane 8080" dir=in action=allow protocol=TCP localport=8080 >nul
if errorlevel 1 echo [i] Warning: the firewall rule was not added. Other PCs may not reach the server.
echo [5/5] Starting the server task...
schtasks /Run /TN "DabirkhaneServer"
if errorlevel 1 goto runfail

echo.
echo ==================================================
echo  DONE. The server is running now and will start
echo  automatically every time this PC boots.
echo.
echo  Test on this PC : http://localhost:8080
echo  Other PCs in LAN: http://THIS-PC-IP:8080
echo ==================================================
echo.
call :popup success "%PYEXE%"
pause
exit /b 0

:noadmin
echo.
echo [X] Administrator rights are required.
echo     Right-click this file and choose "Run as administrator".
call :popup noadmin
pause
exit /b 1
:nopython
echo.
echo [X] No working Python was found on this PC.
echo     A .venv folder copied from another PC does not run there.
echo     Run install_windows.bat first to install Python and libraries.
call :popup nopython
pause
exit /b 1
:nolibs
echo.
echo [X] Library openpyxl could not be installed (no Internet?).
echo     Run install_windows.bat on this PC, or install it manually:
echo         "%PYEXE%" -m pip install openpyxl
call :popup nolibs
pause
exit /b 1
:writefail
echo.
echo [X] Cannot write python_path.txt on this drive.
echo     The drive may be read-only, full or damaged.
echo     Copy the app folder to a local drive (e.g. C:\Dabirkhane) and try again.
call :popup writefail
pause
exit /b 1
:taskfail
echo.
echo [X] Creating the scheduled task failed. See the error above.
call :popup taskfail
pause
exit /b 1
:runfail
echo.
echo [i] The task was created but its first run failed.
echo     Restart the PC once, or run run_server_windows.bat manually.
call :popup runfail
pause
exit /b 1

:popup
rem --- %1 = result code, %2 = python path (optional). Persian message box.
if not exist "%PS%" goto :eof
if not exist "%PS1%" goto :eof
if "%~2"=="" (
    start "" "%PS%" -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%PS1%" -Result %~1
) else (
    start "" "%PS%" -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%PS1%" -Result %~1 -Py "%~2"
)
goto :eof
