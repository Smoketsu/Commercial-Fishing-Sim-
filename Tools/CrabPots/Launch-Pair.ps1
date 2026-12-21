param(
    [Parameter(Mandatory=$true)][string]$Player,
    [switch]$Capture,
    [string]$LogRoot=(Join-Path $env:TEMP ("NB20-" + (Get-Date -Format "yyyyMMdd-HHmmss")))
)
$ErrorActionPreference='Stop'
$Player=(Resolve-Path -LiteralPath $Player).Path
if ((Split-Path $Player -Leaf) -ne "NorthboundPair.exe" -or
    -not (Test-Path -LiteralPath (Join-Path (Split-Path $Player) 'NorthboundPair_Data'))) {
    throw 'Expected Build\NorthboundPair\NorthboundPair.exe and its Unity data folder.'
}
New-Item -ItemType Directory -Path $LogRoot -Force | Out-Null
$LogRoot=(Resolve-Path -LiteralPath $LogRoot).Path
Write-Output "Northbound logs in $LogRoot"
$players=@()
$deadline=(Get-Date).AddSeconds(300)
$passed=$true
try {
    foreach ($role in @('host','client')) {
        $flags=if ($role -eq 'host') { '-nbHost' } else { '-nbJoin 127.0.0.1' }
        if ($Capture) { $flags+=' -nbCapture' }
        $log=Join-Path $LogRoot "$role.log"
        $options="$flags -nbAuto -screen-fullscreen 0 -screen-width 1280 -screen-height 720 -logFile `"$log`""
        $p=Start-Process -FilePath $Player -ArgumentList $options -PassThru
        $players+=$p
        $start=(Get-Date).AddSeconds(45)
        do {
            Start-Sleep -Milliseconds 300
            if($p.HasExited -or (Get-Date) -gt $start) { throw "Could not start $role. Inspect $log" }
        } until ((Test-Path -LiteralPath $log) -and (Select-String -Path $log -SimpleMatch "NB20 ready $role" -Quiet))
    }
    foreach($p in $players) {
        while(-not $p.HasExited) {
            if((Get-Date) -gt $deadline) { throw "Pair timed out, inspect $LogRoot" }
            Start-Sleep -Milliseconds 300
        }
        if ($p.ExitCode -ne 0) { $passed=$false }
    }
    foreach($role in @('host','client')) {
        $log=Join-Path $LogRoot "$role.log"
        Select-String -Path $log -Pattern 'NB20 capture|^PASS NB20|^FAIL NB20' | ForEach-Object { $_.Line }
        if (-not (Select-String -Path $log -SimpleMatch "PASS NB20 $role tick=1000 runs=4" -Quiet)) { $passed=$false }
    }
    if (-not $passed) { throw "Pair test failed. Inspect $LogRoot" }
} finally {
    foreach ($p in $players) { if (-not $p.HasExited) { Stop-Process -Id $p.Id } }
}
