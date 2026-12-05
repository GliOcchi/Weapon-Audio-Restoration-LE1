param([string]$GameRoot = 'E:\Programas\Steam\steamapps\common\Mass Effect Legendary Edition\Game\ME1')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
& "$PSScriptRoot\check_item_route_baseline.ps1" -GameRoot $GameRoot -ExpectedCheatClass WAR_CheatManager
$metadata = Join-Path $GameRoot 'BioGame\DLC\DLC_MOD_WAR_ItemRouteCheck\CookedPCConsole\WAR_AudioRouting.pcc'
if ((Get-FileHash -LiteralPath $metadata).Hash -ne (Get-FileHash -LiteralPath (Join-Path $projectRoot 'work\item-route-check\DLC_MOD_WAR_ItemRouteCheck\CookedPCConsole\WAR_AudioRouting.pcc')).Hash) { throw 'Installed metadata differs from the built 0.2.1 baseline.' }
& dotnet "$PSScriptRoot\Inspector\bin\Debug\net8.0\Inspector.dll" checkbaseline (Join-Path $GameRoot 'BioGame\CookedPCConsole\SFXGame.pcc') (Join-Path $projectRoot 'src\live-route\BASELINE.json') (Join-Path $projectRoot 'work\reports\live-route-preflight.json')
if ($LASTEXITCODE -ne 0) { throw 'Lifecycle function baseline changed. Rebuild before installing.' }
