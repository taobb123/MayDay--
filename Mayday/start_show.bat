@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 郑秀文 Show

set "PY=%~dp0venv\Scripts\python.exe"
if not exist "%PY%" (
  echo 未找到虚拟环境。请先运行 setup.bat 复原运行环境。
  pause
  exit /b 1
)

powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/' -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -ge 200) { exit 0 } else { exit 1 } } catch { exit 1 }"
if %errorlevel%==0 (
  start "" "http://127.0.0.1:8000/"
  exit /b 0
)

start "郑秀文 Show" cmd /k ""%PY%" manage.py runserver 127.0.0.1:8000"

set /a tries=0
:wait_ready
set /a tries+=1
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/' -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -ge 200) { exit 0 } else { exit 1 } } catch { exit 1 }"
if %errorlevel%==0 goto open_browser
if %tries% geq 20 goto open_browser
timeout /t 1 /nobreak >nul
goto wait_ready

:open_browser
start "" "http://127.0.0.1:8000/"
exit /b 0
