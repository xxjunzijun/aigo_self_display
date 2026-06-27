$ErrorActionPreference = "Stop"

Set-Location -LiteralPath $PSScriptRoot

Write-Host "AIGO app.asar 补丁生成工具"
Write-Host ""

$source = Read-Host "请输入 AIGO 数据源名称，直接回车默认 Pump Speed"
if ([string]::IsNullOrWhiteSpace($source)) {
    $source = "Pump Speed"
}

$asar = Read-Host "请输入 app.asar 路径，直接回车默认 C:\Program Files\AIGO\resources\app.asar"
if ([string]::IsNullOrWhiteSpace($asar)) {
    $asar = "C:\Program Files\AIGO\resources\app.asar"
}

Write-Host ""
python ".\patch_app_asar.py" --input "$asar" --output "patch\app.asar" --source "$source"

Write-Host ""
Write-Host "如果上面显示“已生成”，请手动把 patch\app.asar 复制到 AIGO 的 resources 目录。"
Write-Host "替换前请先备份原来的 app.asar。"
