@echo off
setlocal
cd /d "%~dp0"
echo Setting up BrandLens dependencies...
where py >nul 2>&1
if errorlevel 1 (
  python launch.py --setup-only
) else (
  py -3 launch.py --setup-only
)
if errorlevel 1 (
  echo Setup failed. See START_HERE.md.
  pause
  exit /b 1
)
set "BRANDLENS_FIELD_OUTPUT=var\field-%RANDOM%-%RANDOM%"
echo Evaluating the public URLs in evaluation\public-sites.json.
echo Results will be saved to %BRANDLENS_FIELD_OUTPUT%
echo This can take about 28 minutes at the configured budget.
echo Rendering is requested. Install Enable rendering.cmd beforehand for browser checks.
.venv\Scripts\python.exe scripts\field_evaluate.py run --sites evaluation\public-sites.json --output "%BRANDLENS_FIELD_OUTPUT%" --max-pages 10 --max-seconds 120 --render
if errorlevel 1 (
  echo Evaluation stopped. Inspect any saved reports and logs.
) else (
  echo Run finished. Review actual captured pages before labeling any findings.
  echo Edit verdict, reviewer and notes in %BRANDLENS_FIELD_OUTPUT%\review.csv
  echo Then run:
  echo .venv\Scripts\python.exe scripts\field_evaluate.py summarize %BRANDLENS_FIELD_OUTPUT%
)
pause
