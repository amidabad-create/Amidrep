@echo off
setlocal EnableExtensions
title Dabirkhane Server - Remove Autostart
net session >nul 2>&1
if errorlevel 1 goto noadmin
schtasks /End /TN "DabirkhaneServer" >nul 2>&1
schtasks /Delete /F /TN "DabirkhaneServer" >nul 2>&1
netsh advfirewall firewall delete rule name="Dabirkhane 8080" >nul 2>&1
echo.
echo Autostart task "DabirkhaneServer" and its firewall rule were removed.
echo (The python_path.txt file was kept for future installs.)
pause
exit /b 0
:noadmin
echo.
echo [X] Administrator rights are required.
echo     Right-click this file and choose "Run as administrator".
pause
exit /b 1
