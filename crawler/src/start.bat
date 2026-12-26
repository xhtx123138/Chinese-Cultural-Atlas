@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo ============================================
echo   文脉采集台 v2
echo   启动后打开 http://127.0.0.1:5100
echo ============================================
python app.py
if errorlevel 1 (
  echo.
  echo 启动失败：请确认已安装 Python 3.10+，并在 PATH 里。
  pause
)
