[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$Project)
$ErrorActionPreference = 'Stop'
$Project = (Resolve-Path -LiteralPath $Project).Path
$Root = Split-Path -Parent $PSScriptRoot
$Manifest = Join-Path $Project 'Packages/manifest.json'
$Destination = Join-Path $Project 'Assets/Minnow'
$Settings = Join-Path $Project 'ProjectSettings/ProjectSettings.asset'
$Version = Get-Content -LiteralPath (Join-Path $Project 'ProjectSettings/ProjectVersion.txt') -Raw
if ($Version -notmatch 'm_EditorVersion: 6000\.0\.') { throw 'Use Unity 6.0 LTS (6000.0) with the High Definition 3D template.' }
if (Test-Path -LiteralPath (Join-Path $Project 'Temp/UnityLockfile')) { throw 'Close the project in Unity before installing.' }
if (Test-Path -LiteralPath $Destination) { throw 'Assets/Minnow already exists. Back up or move this source folder before installing an update.' }
$Packages = Get-Content -LiteralPath $Manifest -Raw | ConvertFrom-Json
if ($Packages.dependencies.'com.unity.render-pipelines.high-definition' -notmatch '^17\.0\.') { throw 'Use a fresh HDRP 17.0 project.' }
$Pins = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'dependencies.json') -Raw | ConvertFrom-Json
foreach ($Item in $Pins.PSObject.Properties) {
    $Packages.dependencies | Add-Member -NotePropertyName $Item.Name -NotePropertyValue $Item.Value -Force
}
$Player = Get-Content -LiteralPath $Settings -Raw
if ($Player -notmatch 'activeInputHandler: [012]') { throw 'Unexpected input settings. See README for manual installation.' }
$Backup = Join-Path $Project ('MinnowBackup-' + (Get-Date -Format yyyyMMdd-HHmmss))
New-Item -Path $Backup -ItemType Directory | Out-Null
Copy-Item -LiteralPath $Manifest,$Settings -Destination $Backup
$Encoding = New-Object System.Text.UTF8Encoding($false)
[IO.File]::WriteAllText($Manifest,($Packages | ConvertTo-Json -Depth 32),$Encoding)
[IO.File]::WriteAllText($Settings,($Player -replace 'activeInputHandler: 0','activeInputHandler: 2'),$Encoding)
Copy-Item -LiteralPath (Join-Path $Root 'Assets/Minnow') -Destination $Destination -Recurse
Write-Output "Source installed. Backups in $Backup"
Write-Output 'Open the project and use Minnow > 1  Generate and open Sea Trial.'
