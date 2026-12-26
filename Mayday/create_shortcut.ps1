# 在当前用户桌面生成「郑秀文 Show」启动快捷方式
$ErrorActionPreference = 'Stop'

$projectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$target = Join-Path $projectDir 'start_show.bat'
$icon = Join-Path $projectDir 'show.ico'
$desktop = [Environment]::GetFolderPath('Desktop')
$lnkPath = Join-Path $desktop '郑秀文 Show.lnk'

if (-not (Test-Path $target)) {
    throw "找不到启动脚本: $target"
}

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($lnkPath)
$shortcut.TargetPath = $target
$shortcut.WorkingDirectory = $projectDir
$shortcut.WindowStyle = 1
$shortcut.Description = '启动郑秀文 Show'
if (Test-Path $icon) {
    $shortcut.IconLocation = "$icon,0"
}
$shortcut.Save()

Write-Host "已生成桌面快捷方式: $lnkPath"
