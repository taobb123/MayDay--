# 在新机器上复原本机运行环境：Python 虚拟环境、锁定依赖、本机配置、数据库迁移、桌面快捷方式
$ErrorActionPreference = 'Stop'

$projectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectDir

function Write-Step($message) {
    Write-Host ""
    Write-Host "==> $message"
}

function Find-Python312 {
    $candidates = @()

    $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        try {
            $resolved = & py -3.12 -c "import sys; print(sys.executable)" 2>$null
            if ($LASTEXITCODE -eq 0 -and $resolved) {
                $candidates += $resolved.Trim()
            }
        } catch {}
    }

    foreach ($name in @('python', 'python3')) {
        $cmd = Get-Command $name -ErrorAction SilentlyContinue
        if ($cmd -and $cmd.Source) {
            $candidates += $cmd.Source
        }
    }

    $localPython = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
    if (Test-Path $localPython) {
        $candidates += $localPython
    }

    foreach ($exe in ($candidates | Select-Object -Unique)) {
        if (-not (Test-Path $exe)) { continue }
        try {
            $version = & $exe -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
            if ($version -eq '3.12') {
                return $exe
            }
        } catch {}
    }

    return $null
}

Write-Host "郑秀文 Show - 环境复原"
Write-Host "项目目录: $projectDir"

Write-Step "检查 Python 3.12"
$pythonExe = Find-Python312
if (-not $pythonExe) {
    throw "未找到 Python 3.12。请先安装 Python 3.12.x（本机锁定版本为 3.12.10），并确保可在命令行调用。"
}
$pythonVersion = & $pythonExe -c "import sys; print(sys.version.split()[0])"
Write-Host "使用解释器: $pythonExe ($pythonVersion)"

$venvPython = Join-Path $projectDir 'venv\Scripts\python.exe'
Write-Step "准备虚拟环境"
if (-not (Test-Path $venvPython)) {
    & $pythonExe -m venv (Join-Path $projectDir 'venv')
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $venvPython)) {
        throw "创建虚拟环境失败。"
    }
    Write-Host "已创建 venv"
} else {
    Write-Host "已存在 venv，继续使用"
}

Write-Step "安装锁定依赖"
& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "升级 pip 失败。" }

$lockFile = Join-Path $projectDir 'requirements.lock'
$reqFile = Join-Path $projectDir 'requirements.txt'
if (Test-Path $lockFile) {
    & $venvPython -m pip install -r $lockFile
} else {
    & $venvPython -m pip install -r $reqFile
}
if ($LASTEXITCODE -ne 0) { throw "安装依赖失败。" }

Write-Step "准备本机配置"
$envFile = Join-Path $projectDir '.env'
$envExample = Join-Path $projectDir '.env.example'
if (-not (Test-Path $envFile)) {
    if (-not (Test-Path $envExample)) {
        throw "缺少 .env.example，无法生成本机配置。"
    }
    Copy-Item $envExample $envFile
    Write-Host "已从 .env.example 生成 .env，请按新机器路径修改 MUSIC_DIRECTORY。"
} else {
    Write-Host ".env 已存在，保持不变"
}

Write-Step "检查数据库与媒体文件"
$dbFile = Join-Path $projectDir 'db.sqlite3'
$mediaDir = Join-Path $projectDir 'media'
if (Test-Path $dbFile) {
    Write-Host "已找到 db.sqlite3"
} else {
    Write-Host "未找到 db.sqlite3。该文件不入库，需要从原机器另行拷贝，否则曲库、收藏会是空的。"
}
if (Test-Path $mediaDir) {
    Write-Host "已找到 media/"
} else {
    Write-Host "未找到 media/。封面图不入库，需要从原机器另行拷贝。"
}

Write-Step "执行数据库迁移"
& $venvPython manage.py migrate
if ($LASTEXITCODE -ne 0) { throw "数据库迁移失败。" }

Write-Step "生成桌面快捷方式"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $projectDir 'create_shortcut.ps1')
if ($LASTEXITCODE -ne 0) { throw "生成桌面快捷方式失败。" }

Write-Host ""
Write-Host "环境复原完成。"
Write-Host "下一步："
Write-Host "1. 确认 .env 中的 MUSIC_DIRECTORY 指向本机音乐目录"
Write-Host "2. 如需保留原曲库，请确认已拷贝 db.sqlite3 和 media/"
Write-Host "3. 双击桌面快捷方式「郑秀文 Show」启动"
