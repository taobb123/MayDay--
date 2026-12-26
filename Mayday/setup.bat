@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 郑秀文 Show 环境复原
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1"
if errorlevel 1 (
  echo.
  echo 环境复原失败。
  pause
  exit /b 1
)
echo.
pause
