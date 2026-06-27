$ErrorActionPreference = "Stop"

Set-Location -LiteralPath $PSScriptRoot

Write-Host "AIGO 远端服务器监控后台启动工具"
Write-Host ""

$pidFile = Join-Path $PSScriptRoot "remote_server_monitor.pid"
if (Test-Path -LiteralPath $pidFile) {
    $oldPid = (Get-Content -LiteralPath $pidFile -Raw).Trim()
    if ($oldPid -and (Get-Process -Id ([int]$oldPid) -ErrorAction SilentlyContinue)) {
        Write-Host "远端监控服务已经在运行，进程 ID：$oldPid"
        Write-Host "如需重启，请先双击 stop_remote_monitor.bat"
        exit 0
    }
    Remove-Item -LiteralPath $pidFile -Force
}

$configPath = Join-Path $PSScriptRoot "remote_monitor_config.json"
$config = $null
if (Test-Path -LiteralPath $configPath) {
    $config = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json
}

$configReady = $false
if ($config -and -not [string]::IsNullOrWhiteSpace($config.ssh_host) -and -not [string]::IsNullOrWhiteSpace($config.ssh_user)) {
    $configReady = $true
}

if ($configReady) {
    Write-Host "检测到 remote_monitor_config.json 已填写服务器地址和用户名，将直接使用配置文件后台启动。"
} else {
    Write-Host "配置文件未填写完整，将进入手动输入模式。"
    Write-Host ""

    $hostName = Read-Host "请输入服务器地址/IP"
    if ([string]::IsNullOrWhiteSpace($hostName)) {
        throw "服务器地址不能为空"
    }

    $port = Read-Host "请输入 SSH 端口，直接回车默认 22"
    if ([string]::IsNullOrWhiteSpace($port)) {
        $port = "22"
    }

    $user = Read-Host "请输入 SSH 用户名"
    if ([string]::IsNullOrWhiteSpace($user)) {
        throw "SSH 用户名不能为空"
    }

    $diskPath = Read-Host "请输入磁盘路径，直接回车默认 /"
    if ([string]::IsNullOrWhiteSpace($diskPath)) {
        $diskPath = "/"
    }

    $refresh = Read-Host "请输入刷新间隔秒数，直接回车默认 5"
    if ([string]::IsNullOrWhiteSpace($refresh)) {
        $refresh = "5"
    }

    $pageSwitch = Read-Host "请输入两组信息切换间隔秒数，直接回车默认 10"
    if ([string]::IsNullOrWhiteSpace($pageSwitch)) {
        $pageSwitch = "10"
    }

    $keyFile = Read-Host "请输入 SSH 私钥路径，可留空"

    $plainPassword = ""
    if ([string]::IsNullOrWhiteSpace($keyFile)) {
        $securePassword = Read-Host "请输入 SSH 密码，可留空使用 ssh-agent/免密登录" -AsSecureString
        if ($securePassword.Length -gt 0) {
            $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
            try {
                $plainPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
            } finally {
                [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
            }
        }
    }

    $env:AIGO_SSH_HOST = $hostName
    $env:AIGO_SSH_PORT = $port
    $env:AIGO_SSH_USER = $user
    $env:AIGO_SSH_PASSWORD = $plainPassword
    $env:AIGO_SSH_KEY_FILE = $keyFile
    $env:AIGO_DISK_PATH = $diskPath
    $env:AIGO_REFRESH_SECONDS = $refresh
    $env:AIGO_PAGE_SWITCH_SECONDS = $pageSwitch
}

New-Item -ItemType Directory -Force -Path ".\logs" | Out-Null

$python = "python"
$script = Join-Path $PSScriptRoot "remote_server_monitor.py"
$stdout = Join-Path $PSScriptRoot "logs\remote_server_monitor.log"
$stderr = Join-Path $PSScriptRoot "logs\remote_server_monitor.err.log"

$process = Start-Process -FilePath $python `
    -ArgumentList @("-u", $script) `
    -WorkingDirectory $PSScriptRoot `
    -WindowStyle Hidden `
    -RedirectStandardOutput $stdout `
    -RedirectStandardError $stderr `
    -PassThru

Set-Content -LiteralPath $pidFile -Value $process.Id -Encoding ASCII

$env:AIGO_SSH_PASSWORD = ""
$plainPassword = ""

Write-Host ""
Write-Host "已后台启动，进程 ID：$($process.Id)"
Write-Host "AIGO 读取地址：http://127.0.0.1:17391/value?key=AIGO"
Write-Host "日志文件：logs\remote_server_monitor.log"
Write-Host "错误日志：logs\remote_server_monitor.err.log"
Write-Host "停止服务：双击 stop_remote_monitor.bat"
