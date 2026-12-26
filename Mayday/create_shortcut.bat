@echo off
chcp 65001 >nul
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0create_shortcut.ps1"
if errorlevel 1 (
  echo 生成桌面快捷方式失败。
  pause
  exit /b 1
)
echo.
echo 桌面快捷方式已就绪：郑秀文 Show
pause
