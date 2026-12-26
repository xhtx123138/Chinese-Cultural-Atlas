@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0src"
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
python app.py
if errorlevel 1 (
  echo.
  echo Failed to start. Install Python 3.10+ and add it to PATH.
  pause
)

