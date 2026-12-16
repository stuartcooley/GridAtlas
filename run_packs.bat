@echo off
cd /d "%~dp0"
echo Building state packs (about 5-15 minutes). Leave this window open.
py atlas_national.py packs
echo.
echo Finished. You can close this window.
pause
