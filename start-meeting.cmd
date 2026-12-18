@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    python -B -X utf8 launcher.py --room %*
) else (
    py -3 -B -X utf8 launcher.py --room %*
)
if errorlevel 1 (
    echo Requires Python 3.10+. For the portable Windows build, see GitHub Releases.
    pause
)
