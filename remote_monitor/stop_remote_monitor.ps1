$ErrorActionPreference = "Stop"

Set-Location -LiteralPath $PSScriptRoot

$pidFile = ".\remote_server_monitor.pid"
if (!(Test-Path -LiteralPath $pidFile)) {
    Write-Host "没有找到 remote_server_monitor.pid，可能没有通过本脚本启动。"
    exit 0
}

$processId = (Get-Content -LiteralPath $pidFile -Raw).Trim()
if ([string]::IsNullOrWhiteSpace($processId)) {
    Remove-Item -LiteralPath $pidFile -Force
    Write-Host "PID 文件为空，已清理。"
    exit 0
}

$process = Get-Process -Id ([int]$processId) -ErrorAction SilentlyContinue
if ($null -eq $process) {
    Remove-Item -LiteralPath $pidFile -Force
    Write-Host "进程已经不存在，已清理 PID 文件。"
    exit 0
}

Stop-Process -Id ([int]$processId) -Force
Remove-Item -LiteralPath $pidFile -Force
Write-Host "已停止远端服务器监控服务。"
