@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (
  python launch.py --render --setup-only
) else (
  py -3 launch.py --render --setup-only
)
pause
