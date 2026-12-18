@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    python -B -X utf8 server.py
) else (
    py -3 -B -X utf8 server.py
)
if errorlevel 1 pause
