@echo off
rem Double-click to start the project hub and open it in your browser.
cd /d "%~dp0"
python hub.py serve %*
if errorlevel 1 pause
