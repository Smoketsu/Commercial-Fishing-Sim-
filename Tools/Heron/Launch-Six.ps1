# Run on the Windows Unity build, with six seat-specific logs. Leaves the players open.
param([Parameter(Mandatory=$true)][string]$Player,
      [string]$LogRoot=(Join-Path $env:TEMP ("B31-" + (Get-Date -Format "yyyyMMdd-HHmmss"))))
$ErrorActionPreference = 'Stop'
$Player = (Resolve-Path -LiteralPath $Player).Path
if ([System.IO.Path]::GetFileName($Player) -ne 'BlueHeron.exe') {
    throw 'Supply the Unity Build/BlueHeron/BlueHeron.exe.'
}
if (-not (Test-Path -LiteralPath (Join-Path (Split-Path $Player) 'BlueHeron_Data'))) {
    throw 'Unity data directory missing. The offline practice executable cannot join.'
}
New-Item -ItemType Directory -Path $LogRoot | Out-Null
$LogRoot = (Resolve-Path -LiteralPath $LogRoot).Path
Write-Output "Unity logs in $LogRoot"
$roles = 'Skipper','Mate','Engineer','Winch','Processor','Packer'
$players = @()
for ($i = 0; $i -lt 6; $i++) {
    $flag = if ($i -eq 0) {'-b31Host'} else {'-b31Join'}
    $log = Join-Path $LogRoot ($roles[$i] + '.log')
    $options = "$flag -screen-fullscreen 0 -screen-width 800 -screen-height 450 -logFile ""$log"""
    $proc = Start-Process -FilePath $Player -ArgumentList $options -PassThru
    $players += $proc
    $end = (Get-Date).AddSeconds(120)
    do {
        Start-Sleep -Milliseconds 300
        if ($proc.HasExited -or (Get-Date) -gt $end) { throw "Check seat $i startup in $log" }
    } until ((Test-Path -LiteralPath $log) -and (Select-String -Path $log -SimpleMatch ("B31 ready " + $roles[$i]) -Quiet))
    Write-Output ("{0} connected, PID {1}" -f $roles[$i],$proc.Id)
}
$hostLog = Join-Path $LogRoot 'Skipper.log'
$end = (Get-Date).AddMinutes(4)
do {
    Start-Sleep -Seconds 1
    if ((Get-Date) -gt $end) { throw "No result. Inspect $hostLog" }
    foreach ($proc in $players) {
        if ($proc.HasExited) { throw "Player exited early. Inspect $LogRoot" }
    }
    $result = Select-String -Path $hostLog -Pattern 'B31 (PASS|INCOMPLETE) tick'
} until ($result)
Write-Output $result.Line
if ($result.Line -match 'INCOMPLETE') {throw 'Six-seat trip failed. Save all six logs.'}
