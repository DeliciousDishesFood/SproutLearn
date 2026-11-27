$ErrorActionPreference = 'Stop'
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..\..\..')).Path
$bundle = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$docker = (Get-Command docker -ErrorAction SilentlyContinue).Source
if (-not $docker) {
    $candidate = 'C:\Program Files\Docker\Docker\resources\bin\docker.exe'
    if (Test-Path -LiteralPath $candidate) { $docker = $candidate }
}
if (-not $docker) { throw '未找到 Docker，请先启动 Docker Desktop。' }

$mysql = 'sproutlearn-dev-mysql-1'
$sourceApi = 'sproutlearn-dev-api-1'
$demoApi = 'sproutlearn-demo-api'
& $docker exec $mysql sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" -e "CREATE DATABASE IF NOT EXISTS sproutlearn_demo CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci; GRANT ALL PRIVILEGES ON sproutlearn_demo.* TO ''${MYSQL_USER}''@''%''; FLUSH PRIVILEGES;"'
if ($LASTEXITCODE -ne 0) { throw '创建独立演示库失败。' }

$exists = & $docker ps -a --filter "name=^/$demoApi$" --format '{{.Names}}'
if ($exists -eq $demoApi) {
    & $docker start $demoApi | Out-Null
} else {
    $image = & $docker inspect $sourceApi --format '{{.Config.Image}}'
    $network = & $docker inspect $sourceApi --format '{{range $k, $v := .NetworkSettings.Networks}}{{$k}}{{end}}'
    & $docker run -d --name $demoApi --network $network `
        --env-file (Join-Path $project '.env') `
        -e MYSQL_HOST=mysql -e MYSQL_DATABASE=sproutlearn_demo -e REDIS_HOST=redis -e REDIS_DB=1 `
        -e QDRANT_HOST=qdrant -e CORS_ORIGINS=http://127.0.0.1:5177,http://localhost:5177 `
        -e UPLOAD_DIR=/data/uploads-demo -p 127.0.0.1:8002:8000 `
        -v "${project}\backend:/app" -v 'sproutlearn-demo-uploads:/data/uploads-demo' -w /app `
        $image uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1 | Out-Null
}
if ($LASTEXITCODE -ne 0) { throw '启动独立演示 API 失败。' }

& $docker exec $demoApi python -m alembic upgrade head
if ($LASTEXITCODE -ne 0) { throw '演示库迁移失败。' }
& $docker cp (Join-Path $bundle '03-数据库\seed_qq_demo_v1.2.mysql.sql') "${mysql}:/tmp/sproutlearn_demo_seed.sql"
& $docker exec $mysql sh -c 'mysql -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" sproutlearn_demo < /tmp/sproutlearn_demo_seed.sql'
& $docker exec $mysql sh -c 'mysql -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" sproutlearn_demo -e "UPDATE paper SET due_at=DATE_ADD(NOW(), INTERVAL 90 MINUTE) WHERE id=9201;"'
if ($LASTEXITCODE -ne 0) { throw '导入演示数据失败。' }

$healthy = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $response = Invoke-RestMethod -Uri 'http://127.0.0.1:8002/health' -TimeoutSec 3
        if ($response) { $healthy = $true; break }
    } catch { Start-Sleep -Seconds 2 }
}
if (-not $healthy) { throw '8002 健康检查未通过，请检查 sproutlearn-demo-api 日志。' }

$frontend = Join-Path $project 'frontend-v3'
$logDir = Join-Path $PSScriptRoot 'logs'
if (-not (Test-Path -LiteralPath $logDir)) { New-Item -ItemType Directory -Path $logDir | Out-Null }
$listening = Get-NetTCPConnection -LocalPort 5177 -State Listen -ErrorAction SilentlyContinue
if (-not $listening) {
    $env:VITE_API_TARGET = 'http://127.0.0.1:8002'
    $process = Start-Process -FilePath 'npm.cmd' -ArgumentList 'run','dev','--','--port','5177','--host','127.0.0.1' `
        -WorkingDirectory $frontend -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $logDir 'frontend-5177.log') `
        -RedirectStandardError (Join-Path $logDir 'frontend-5177-error.log')
    $process.Id | Set-Content -LiteralPath (Join-Path $logDir 'frontend-5177.pid') -Encoding ascii
    Remove-Item Env:\VITE_API_TARGET -ErrorAction SilentlyContinue
}

Write-Host '录制环境已就绪：http://127.0.0.1:5177'
Write-Host '教师：demo.teacher@school.edu.cn / Demo@123'
Write-Host '学生：20260101–20260110 / Demo@123'
Write-Host '当前 5174/8000 业务环境与 sproutlearn 数据库未被修改。'
