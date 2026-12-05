param([string]$GameRoot = 'E:\Programas\Steam\steamapps\common\Mass Effect Legendary Edition\Game\ME1')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$inspector = Join-Path $PSScriptRoot 'Inspector\bin\Debug\net8.0\Inspector.dll'
if (-not (Test-Path -LiteralPath $inspector)) { & "$PSScriptRoot\build-inspector.ps1" }
& dotnet $inspector checkbaseline (Join-Path $GameRoot 'BioGame\CookedPCConsole\SFXGame.pcc') "$projectRoot\work\probe-package\BASELINE.json" "$projectRoot\work\reports\probe-preflight.json"
if ($LASTEXITCODE -ne 0) { throw 'Rebuild the probe against the final modded target before installing it.' }
