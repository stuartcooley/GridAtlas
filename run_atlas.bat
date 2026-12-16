@echo off
cd /d "%~dp0"
echo Grid Atlas: installing Python packages (first run only takes a few minutes)...
py -m pip install --quiet --upgrade requests pandas geopandas shapely pyarrow openpyxl
echo.
echo Downloading national data and building state packs. Leave this window open.
py atlas_national.py all
echo.
echo Finished. You can close this window.
pause
