$ErrorActionPreference = "Stop"

$startupDir = [Environment]::GetFolderPath("Startup")
$shortcutPath = Join-Path $startupDir "AIGO远端监控.lnk"

if (Test-Path -LiteralPath $shortcutPath) {
    Remove-Item -LiteralPath $shortcutPath -Force
    Write-Host "已移除开机自启动："
    Write-Host $shortcutPath
} else {
    Write-Host "没有找到开机自启动快捷方式。"
}
