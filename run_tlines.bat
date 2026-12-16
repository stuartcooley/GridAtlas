@echo off
cd /d "%~dp0"
echo Grid Atlas: downloading transmission lines (115 kV and up). Leave this window open.
py -m pip install --quiet requests geopandas pyarrow shapely
py tlines.py
echo.
echo Finished. You can close this window.
pause
