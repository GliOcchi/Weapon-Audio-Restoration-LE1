param([string]$GameRoot = 'E:\Programas\Steam\steamapps\common\Mass Effect Legendary Edition\Game\ME1')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
& "$PSScriptRoot/check_item_route_baseline.ps1" -GameRoot $GameRoot -ExpectedCheatClass BioCheatManager
& dotnet "$PSScriptRoot/Inspector/bin/Debug/net8.0/Inspector.dll" checkbaseline (Join-Path $GameRoot 'BioGame/CookedPCConsole/SFXGame.pcc') (Join-Path $projectRoot 'src/live-route/BASELINE.json') (Join-Path $projectRoot 'work/reports/audio-script-baseline.json')
if ($LASTEXITCODE -ne 0) { throw 'Script baseline changed; inspect before installing the private audio proof.' }
Write-Output 'AUDIO_PROOF_PREINSTALL_BASELINE_OK'
