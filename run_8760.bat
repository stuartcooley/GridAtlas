@echo off
cd /d "%~dp0"
echo Grid Atlas: computing 2025 hour-by-hour statistics from EIA-930 files in data\raw.
py -m pip install --quiet pandas numpy
py build8760.py data\raw data
echo.
echo Finished. Then run run_packs.bat to put the results into the state files.
pause
