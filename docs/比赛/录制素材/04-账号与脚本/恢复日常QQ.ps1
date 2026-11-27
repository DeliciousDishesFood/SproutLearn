$ErrorActionPreference = 'Stop'
$docker = (Get-Command docker -ErrorAction SilentlyContinue).Source
if (-not $docker) { $docker = 'C:\Program Files\Docker\Docker\resources\bin\docker.exe' }
$demoWorker = & $docker ps -a --filter 'name=^/sproutlearn-demo-bot-worker$' --format '{{.Names}}'
if ($demoWorker -eq 'sproutlearn-demo-bot-worker') { & $docker stop $demoWorker | Out-Null }
& $docker start sproutlearn-dev-bot-worker-1 | Out-Null
if ($LASTEXITCODE -ne 0) { throw '恢复日常 QQ worker 失败，请检查 Docker。' }
Write-Host '已停止演示 QQ worker，并恢复 sproutlearn-dev-bot-worker-1。'
