$ErrorActionPreference = 'Stop'
$project = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..\..\..')).Path
$docker = (Get-Command docker -ErrorAction SilentlyContinue).Source
if (-not $docker) { $docker = 'C:\Program Files\Docker\Docker\resources\bin\docker.exe' }
$currentWorker = 'sproutlearn-dev-bot-worker-1'
$demoWorker = 'sproutlearn-demo-bot-worker'
$sourceApi = 'sproutlearn-dev-api-1'
& $docker stop $currentWorker | Out-Null
$exists = & $docker ps -a --filter "name=^/$demoWorker$" --format '{{.Names}}'
if ($exists -eq $demoWorker) {
    & $docker start $demoWorker | Out-Null
} else {
    $image = & $docker inspect $sourceApi --format '{{.Config.Image}}'
    $network = & $docker inspect $sourceApi --format '{{range $k, $v := .NetworkSettings.Networks}}{{$k}}{{end}}'
    & $docker run -d --name $demoWorker --network $network `
        --env-file (Join-Path $project '.env') `
        -e MYSQL_HOST=mysql -e MYSQL_DATABASE=sproutlearn_demo -e REDIS_HOST=redis -e REDIS_DB=1 `
        -e QDRANT_HOST=qdrant -e UPLOAD_DIR=/data/uploads-demo `
        -v "${project}\backend:/app" -v 'sproutlearn-demo-uploads:/data/uploads-demo' -w /app `
        $image python -m app.qq_bot_worker | Out-Null
}
if ($LASTEXITCODE -ne 0) { throw 'QQ 录制 worker 切换失败。' }
Write-Host 'QQ 已切换到 sproutlearn_demo。请先核对教师、学生和班级群绑定，再开始彩排。'
Write-Host '录制结束后运行“恢复日常QQ.ps1”。'
