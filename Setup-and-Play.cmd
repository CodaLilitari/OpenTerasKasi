@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 -B tools\gui.py %*
) else (
    python -B tools\gui.py %*
)
endlocal
