# 构建单文件 exe。中英文分别构建，互不覆盖：
#   dist\zh\超级地狱传.exe
#   dist\en\Super-Hell-Save-Bridge.exe
#
# 用法：
#   powershell -ExecutionPolicy Bypass -File .\build.ps1
#   powershell -ExecutionPolicy Bypass -File .\build.ps1 -Language all
#   powershell -ExecutionPolicy Bypass -File .\build.ps1 -Language en -Python "C:\Python312\python.exe"

param(
    [string]$Python = "python",
    [ValidateSet("zh", "en", "all")]
    [string]$Language = "all"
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

$targets = if ($Language -eq "all") { @("zh", "en") } else { @($Language) }
$distRoot = Join-Path $PSScriptRoot "dist"

function Build-One {
    param([string]$Lang)

    $stage = Join-Path $env:TEMP "super-hell-build-$Lang-src"
    $work = Join-Path $env:TEMP "super-hell-build-$Lang-work"
    $out = Join-Path $distRoot $Lang
    $exeName = if ($Lang -eq "en") { "Super-Hell-Save-Bridge" } else { "超级地狱传" }

    if (Test-Path -LiteralPath $stage) {
        Remove-Item -LiteralPath $stage -Recurse -Force
    }
    if (Test-Path -LiteralPath $work) {
        Remove-Item -LiteralPath $work -Recurse -Force
    }
    if (Test-Path -LiteralPath $out) {
        Remove-Item -LiteralPath $out -Recurse -Force
    }
    New-Item -ItemType Directory -Path $stage | Out-Null
    New-Item -ItemType Directory -Path $out | Out-Null

    # 只带运行所需内容，不带 tests / docs / .git / 配置。
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot "src") -Destination $stage -Recurse
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot "assets") -Destination $stage -Recurse
    Get-ChildItem -LiteralPath $stage -Recurse -Directory -Filter "__pycache__" |
        Remove-Item -Recurse -Force
    Get-ChildItem -LiteralPath $stage -Recurse -File -Include "*.pyc" |
        Remove-Item -Force

    # 构建期语言：只改 staging 副本，不改工作区源码。
    $i18nPath = Join-Path $stage "src\超级地狱传\i18n.py"
    if (-not (Test-Path -LiteralPath $i18nPath)) {
        throw "缺少 i18n.py：$i18nPath"
    }
    $i18n = Get-Content -LiteralPath $i18nPath -Raw -Encoding utf8
    if (-not $i18n.Contains('BUILD_LANG = "zh"')) {
        throw "i18n.py 里找不到 BUILD_LANG = `"zh`""
    }
    $i18n = $i18n.Replace('BUILD_LANG = "zh"', "BUILD_LANG = `"$Lang`"")
    Set-Content -LiteralPath $i18nPath -Value $i18n -Encoding utf8

    # 避免 venv 的 editable .pth 指回工作区源码，把测试/文档路径带进 exe。
    $env:PYTHONPATH = Join-Path $stage "src"

    & $Python -m PyInstaller `
        --noconfirm `
        --clean `
        --onefile `
        --windowed `
        --icon $icon `
        --add-data "$icon64;assets/icons" `
        --paths (Join-Path $stage "src") `
        --name $exeName `
        --distpath $out `
        --workpath $work `
        --specpath $work `
        (Join-Path $stage "src\main.py")

    if ($LASTEXITCODE -ne 0) {
        throw "[$Lang] PyInstaller 构建失败"
    }

    $exe = Join-Path $out "$exeName.exe"
    if (-not (Test-Path -LiteralPath $exe)) {
        throw "[$Lang] 没有找到构建产物：$exe"
    }
    $hash = (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash
    $sums = Join-Path $out "SHA256SUMS.txt"
    Set-Content -LiteralPath $sums -Value "$hash  $exeName.exe" -Encoding utf8

    Write-Host ""
    Write-Host "[$Lang] 构建完成：$exe"
    Write-Host "[$Lang] 大小：$([math]::Round((Get-Item -LiteralPath $exe).Length / 1MB, 2)) MB"
    Write-Host "[$Lang] SHA256：$hash"
}

foreach ($target in $targets) {
    Build-One -Lang $target
}
