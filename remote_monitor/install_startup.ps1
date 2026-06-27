$ErrorActionPreference = "Stop"

Set-Location -LiteralPath $PSScriptRoot

$startupDir = [Environment]::GetFolderPath("Startup")
$shortcutPath = Join-Path $startupDir "AIGO远端监控.lnk"
$scriptPath = Join-Path $PSScriptRoot "start_remote_monitor.ps1"
$targetPath = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $targetPath
$shortcut.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$scriptPath`""
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.WindowStyle = 7
$shortcut.Description = "AIGO 远端服务器监控"
$shortcut.Save()

Write-Host "已安装当前用户开机自启动："
Write-Host $shortcutPath
Write-Host ""
Write-Host "开机后会自动运行："
Write-Host $scriptPath
Write-Host ""
Write-Host "请确认 remote_monitor_config.json 已填写服务器地址、用户名和密码/密钥。"
