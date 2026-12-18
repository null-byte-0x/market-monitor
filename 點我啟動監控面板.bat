@echo off
chcp 65001 >nul
cd /d "%~dp0app_files"
start "" pythonw monitor.py
if errorlevel 1 (
    python monitor.py
    pause
)
