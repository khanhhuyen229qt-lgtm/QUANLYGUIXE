param([string]$ComputerIp)

$ErrorActionPreference = "Stop"

if (-not $ComputerIp) {
    $ipconfigText = ipconfig | Out-String
    $addresses = [regex]::Matches(
        $ipconfigText,
        'IPv4 Address[^:]*:\s*(\d{1,3}(?:\.\d{1,3}){3})'
    ) | ForEach-Object { $_.Groups[1].Value }
    $ComputerIp = $addresses | Where-Object {
        $_ -notlike "127.*" -and $_ -notlike "169.254.*"
    } | Select-Object -First 1
}

if (-not $ComputerIp) {
    throw "Không tìm thấy IPv4. Hãy kết nối Wi-Fi rồi chạy lại; có thể truyền IP thủ công: .\run_mobile.ps1 -ComputerIp 192.168.x.x"
}

$env:DJANGO_ALLOWED_HOSTS = "localhost,127.0.0.1,$ComputerIp"
Write-Host "Trên điện thoại cùng Wi-Fi, mở: http://${ComputerIp}:8000/login/" -ForegroundColor Cyan
Write-Host "Giữ cửa sổ này mở khi dùng web. Nhấn Ctrl+C để dừng máy chủ." -ForegroundColor DarkGray

$projectPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (Test-Path $projectPython) {
    & $projectPython (Join-Path $PSScriptRoot "manage.py") runserver 0.0.0.0:8000
} else {
    python (Join-Path $PSScriptRoot "manage.py") runserver 0.0.0.0:8000
}
