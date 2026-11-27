$ErrorActionPreference = 'Stop'
$docker = (Get-Command docker -ErrorAction SilentlyContinue).Source
if (-not $docker) { $docker = 'C:\Program Files\Docker\Docker\resources\bin\docker.exe' }
if (Test-Path -LiteralPath $docker) {
    & $docker stop sproutlearn-demo-api | Out-Null
}
$listeners = Get-NetTCPConnection -LocalPort 5177 -State Listen -ErrorAction SilentlyContinue
foreach ($listener in $listeners) {
    $command = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
    if ($command.CommandLine -and $command.CommandLine.Contains('frontend-v3') -and $command.CommandLine.Contains('5177')) {
        Stop-Process -Id $listener.OwningProcess -Confirm:$false
    }
}
Write-Host '已停止演示 API 与 5177 前端；演示库和上传文件保留，当前业务环境未停止。'
