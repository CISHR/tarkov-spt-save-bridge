# 构建单文件 exe：dist\超级地狱传.exe
# 用法：powershell -ExecutionPolicy Bypass -File .\build.ps1
# 可选：-Python "C:\Python312\python.exe"

param(
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$icon = Join-Path $PSScriptRoot "assets\icons\超级地狱传.ico"
$icon64 = Join-Path $PSScriptRoot "assets\icons\超级地狱传-64.png"
if (-not (Test-Path -LiteralPath $icon)) {
    throw "缺少图标：$icon"
}
if (-not (Test-Path -LiteralPath $icon64)) {
    throw "缺少图标：$icon64"
}

& $Python -m PyInstaller --version | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "当前 Python 没有安装 PyInstaller。先执行：$Python -m pip install pyinstaller"
}

$work = Join-Path $env:TEMP "super-hell-bridge-build"
$dist = Join-Path $PSScriptRoot "dist"

& $Python -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --icon $icon `
    --add-data "$icon64;assets/icons" `
    --paths (Join-Path $PSScriptRoot "src") `
    --name "超级地狱传" `
    --distpath $dist `
    --workpath $work `
    --specpath $work `
    (Join-Path $PSScriptRoot "src\main.py")

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller 构建失败"
}

$exe = Join-Path $dist "超级地狱传.exe"
if (-not (Test-Path -LiteralPath $exe)) {
    throw "没有找到构建产物：$exe"
}

$hash = (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash
Write-Host ""
Write-Host "构建完成：$exe"
Write-Host "大小：$([math]::Round((Get-Item -LiteralPath $exe).Length / 1MB, 2)) MB"
Write-Host "SHA256：$hash"
