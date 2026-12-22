# 수집기를 윈도우 작업 스케줄러에 등록한다. docs/design.md 4장 "켜 두기".
# 로그인할 때 창 없이 띄우고, 죽으면 1분 뒤에 다시 띄운다.
#
# 등록:  powershell -ExecutionPolicy Bypass -File scripts\register_task.ps1
# 해제:  powershell -ExecutionPolicy Bypass -File scripts\register_task.ps1 -Remove
# data 폴더를 다른 곳에 둘 때:  ... -File scripts\register_task.ps1 -DataDir D:\aram-data
#
# 관리자 권한으로 연 PowerShell에서 돌린다. 등록 전에 uv sync 를 한 번 돌려 둔다.
param(
    [switch]$Remove,
    [string]$DataDir
)

$ErrorActionPreference = "Stop"
$name = "aram-mayhem-collector"
$repo = Split-Path -Parent $PSScriptRoot

if ($Remove) {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
    Write-Host "removed: $name"
    return
}

# pythonw.exe 는 창을 띄우지 않는 파이썬이다.
$python = Join-Path $repo ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $python)) {
    throw "not found: $python (run 'uv sync' first)"
}
$arguments = "-m collector"
if ($DataDir) {
    $arguments += " --data-dir `"$DataDir`""
}

$user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$action = New-ScheduledTaskAction -Execute $python -Argument $arguments -WorkingDirectory $repo
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -RestartCount 999 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -MultipleInstances IgnoreNew `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable

Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger `
    -Principal $principal -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName $name
Write-Host "registered and started: $name"
