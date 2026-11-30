# 青芽 SproutLearn · 作品提交打包脚本
#
# 用途：把源码/配置/文档打成符合大赛要求的压缩包（≤200MB，命名 = 组长学号+姓名+作品名称）。
# 用法：
#   powershell -ExecutionPolicy Bypass -File scripts\package_submission.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\package_submission.ps1 -VideoPath "C:\path\to\操作演示.mp4"
#   powershell -ExecutionPolicy Bypass -File scripts\package_submission.ps1 -IncludeEvidence
#
# 说明：
#   - 默认排除依赖、构建产物、上传文件、本地 .env、token 文件与证据截图（证据可用 -IncludeEvidence 保留）。
#   - 传入 -VideoPath 时把录屏放到包内「录屏/操作演示.mp4」；不传则保留占位说明文件。
#   - 录屏建议压到 720p / 1.1Mbps 以内，否则容易顶到 200MB 上限。

param(
    [string]$StudentId = "202504413",
    [string]$StudentName = "黄俊焯",
    [string]$WorkName = "青芽SproutLearn",
    [string]$VideoPath = "",
    [switch]$IncludeEvidence
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$packageName = "$StudentId$StudentName$WorkName"
$staging = Join-Path $env:TEMP "sproutlearn-submit-$([guid]::NewGuid().ToString('N').Substring(0,8))"
$zipPath = Join-Path $root "$packageName.zip"

# 目录级排除（匹配任意层级）
$excludeDirs = @(
    "node_modules", ".git", ".venv", "venv", "dist", "__pycache__",
    ".pytest_cache", ".ruff_cache", ".mypy_cache", ".claude", ".impeccable",
    "uploads", "shots", ".vite", "coverage"
)
if (-not $IncludeEvidence) { $excludeDirs += "证据" }

# 文件级排除
$excludeFiles = @(
    ".env", ".dev-token", ".dev-teacher-token", "*.pyc", "*.log",
    "*.sqlite", "*.db", "*.zip"
)

function Copy-Tree {
    param([string]$Source, [string]$Target)

    $items = Get-ChildItem -LiteralPath $Source -Force -ErrorAction SilentlyContinue
    foreach ($item in $items) {
        if ($item.PSIsContainer) {
            if ($excludeDirs -contains $item.Name) { continue }
            $dest = Join-Path $Target $item.Name
            New-Item -ItemType Directory -Path $dest -Force | Out-Null
            Copy-Tree -Source $item.FullName -Target $dest
        }
        else {
            $skip = $false
            foreach ($pattern in $excludeFiles) {
                if ($item.Name -like $pattern) { $skip = $true; break }
            }
            if ($skip) { continue }
            Copy-Item -LiteralPath $item.FullName -Destination (Join-Path $Target $item.Name) -Force
        }
    }
}

Write-Host "== 青芽 SproutLearn 提交打包 ==" -ForegroundColor Cyan
Write-Host "源目录: $root"
Write-Host "包名称: $packageName.zip"

if (Test-Path $zipPath) { Remove-Item -LiteralPath $zipPath -Force }
New-Item -ItemType Directory -Path $staging -Force | Out-Null
$stageRoot = Join-Path $staging $packageName
New-Item -ItemType Directory -Path $stageRoot -Force | Out-Null

# 只复制需要提交的顶层项；.env/uploads/.git 等一概不复制
$topLevel = @("backend", "frontend-next", "frontend-v3", "frontend", "deploy", "docs", "scripts",
              "README.md", "PRODUCT.md", ".env.example", ".gitignore", ".gitattributes")

foreach ($name in $topLevel) {
    $src = Join-Path $root $name
    if (-not (Test-Path $src)) { continue }
    if ((Get-Item $src).PSIsContainer) {
        $dest = Join-Path $stageRoot $name
        New-Item -ItemType Directory -Path $dest -Force | Out-Null
        Copy-Tree -Source $src -Target $dest
    }
    else {
        Copy-Item -LiteralPath $src -Destination (Join-Path $stageRoot $name) -Force
    }
}

# 录屏：给了 -VideoPath 就放进去，没给则保留占位说明
$videoDir = Join-Path $stageRoot "录屏"
New-Item -ItemType Directory -Path $videoDir -Force | Out-Null
$videoCopied = $false
if ($VideoPath -and (Test-Path -LiteralPath $VideoPath)) {
    Copy-Item -LiteralPath $VideoPath -Destination (Join-Path $videoDir "操作演示.mp4") -Force
    $videoCopied = $true
    $videoMB = [math]::Round((Get-Item -LiteralPath $VideoPath).Length / 1MB, 1)
    Write-Host "已放入录屏: 操作演示.mp4（$videoMB MB）" -ForegroundColor Green
}
if (-not $videoCopied) {
@"
请将操作录屏文件放入本目录后再压缩提交。

建议命名：
  01_学生端作业闭环.mp4
  02_教师端组卷批改.mp4
  03_QQ机器人闭环.mp4
  04_外部AI工具权限管理.mp4

说明：
  - 录屏不含真实 API Key、AppSecret、数据库密码与真实 openid；
  - 总大小与其余内容合计不得超过 200MB。
"@ | Set-Content -LiteralPath (Join-Path $videoDir "录屏说明.txt") -Encoding UTF8
}

$videoLine = if ($videoCopied) { "录屏：录屏/操作演示.mp4" } else { "录屏：见「录屏」目录（由项目组放入）" }

# 提交说明
@"
青芽 SproutLearn · 提交包说明

组长学号：$StudentId
组长姓名：$StudentName
作品名称：$WorkName
打包时间：$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')

内容：
  1. 源码：backend / frontend-next / frontend-v3 / frontend
  2. 配置模板：.env.example（真实 .env 未包含）
  3. 文档：README.md、docs/
  4. $videoLine

运行方式见 README.md「五、快速开始」。
"@ | Set-Content -LiteralPath (Join-Path $stageRoot "提交说明.txt") -Encoding UTF8

Write-Host "== 压缩中（可能需要 1-2 分钟）..." -ForegroundColor Yellow
Compress-Archive -Path (Join-Path $stageRoot "*") -DestinationPath $zipPath -CompressionLevel Optimal

$sizeMB = [math]::Round((Get-Item $zipPath).Length / 1MB, 2)
Remove-Item -LiteralPath $staging -Recurse -Force

Write-Host ""
Write-Host "== 完成 ==" -ForegroundColor Green
Write-Host "压缩包: $zipPath"
Write-Host "大小:   $sizeMB MB"

if ($sizeMB -gt 200) {
    Write-Host "[失败] 超过 200MB 限制，请检查是否遗漏排除项（如证据截图、依赖目录）。" -ForegroundColor Red
    exit 1
}
if ($sizeMB -gt 150) {
    Write-Host "[提示] 已接近 200MB，放录像前请留出余量。" -ForegroundColor Yellow
}
Write-Host "[通过] 体积符合要求（≤200MB）。放入录屏后重新打包即可提交。" -ForegroundColor Green
