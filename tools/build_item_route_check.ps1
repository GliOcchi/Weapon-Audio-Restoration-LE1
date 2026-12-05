param([string]$GameRoot = 'E:\Programas\Steam\steamapps\common\Mass Effect Legendary Edition\Game\ME1')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$inspector = Join-Path $PSScriptRoot 'Inspector\bin\Debug\net8.0\Inspector.dll'
$gameCooked = Join-Path $GameRoot 'BioGame\CookedPCConsole'
function Inspect([string[]]$ToolArguments) {
    & dotnet $inspector @ToolArguments
    if ($LASTEXITCODE -ne 0) { throw "Inspection failed: $($ToolArguments[0])" }
}
Push-Location $projectRoot
try {
    $materialSource = 'work\inputs\merged-baseline-20261105\BIOC_Materials.pcc'
    if ((Get-FileHash -LiteralPath $materialSource -Algorithm SHA256).Hash -ne 'D71D230AF2E619EE3009E0F3DC6E663ADBD0AE19F669E1891BD35BCCF2548F31') { throw 'The captured stack-specific material baseline changed; inspect before rebuilding.' }
    & "$PSScriptRoot\build_partition_prototype.ps1" -MaterialSource $materialSource
    Inspect -ToolArguments @('selectorcheck',(Join-Path $gameCooked 'SFXGame.pcc'),'work\reports\item-route-selector-preflight.json')
    New-Item -ItemType Directory -Path 'work\partition-port','work\item-route-check\MergeMods','work\item-route-check\DLC_MOD_WAR_ItemRouteCheck\CookedPCConsole','work\item-route-fixture\BioGame\CookedPCConsole','work\item-route-fixture\BioGame\DLC' -Force | Out-Null
    Copy-Item -LiteralPath 'work\partition-prototype\WAR_PartitionFixture.pcc' -Destination 'work\partition-port\BIOC_Materials.pcc'
    Inspect -ToolArguments @('portpartition','work\partition-port\BIOC_Materials.pcc','work\partition-port\WAR_AudioRouting.pcc','work\reports\partition-port.json')
    Inspect -ToolArguments @('references','work\partition-port\WAR_AudioRouting.pcc','work\reports\partition-port-refs.json')
    Copy-Item -LiteralPath 'work\partition-port\WAR_AudioRouting.pcc' -Destination 'work\item-route-check\DLC_MOD_WAR_ItemRouteCheck\CookedPCConsole\WAR_AudioRouting.pcc'
    Copy-Item -LiteralPath 'work\partition-port\WAR_AudioRouting.pcc' -Destination 'work\item-route-check\MergeMods\WAR_CheckCode.pcc'
    $body = Get-Content -LiteralPath 'src\item-route-check\AWARCheck.uc' -Raw
    Set-Content -LiteralPath 'work\item-route-check\WAR_CheatManager.uc' -Value ("class WAR_CheatManager extends BioCheatManager within BioPlayerController;`n`n" + $body) -Encoding utf8
    Inspect -ToolArguments @('classprototype','work\item-route-check\MergeMods\WAR_CheckCode.pcc','work\item-route-check\WAR_CheatManager.uc','work\reports\isolated-route-class.json',$GameRoot)
    Copy-Item -LiteralPath 'src\item-route-check\ItemRouteCheck.json' -Destination 'work\item-route-check\MergeMods\ItemRouteCheck.json'
    Inspect -ToolArguments @('compilemerge','work\item-route-check\MergeMods\ItemRouteCheck.json')
    Copy-Item -LiteralPath 'src\item-route-check\moddesc.ini' -Destination 'work\item-route-check\moddesc.ini'
    Copy-Item -LiteralPath 'src\item-route-check\AutoLoad.ini' -Destination 'work\item-route-check\DLC_MOD_WAR_ItemRouteCheck\AutoLoad.ini'
    Copy-Item -LiteralPath 'src\item-route-check\README.md','src\item-route-check\VALIDATION.md' -Destination 'work\item-route-check'
    Inspect -ToolArguments @('modcheck','work\item-route-check\moddesc.ini','work\reports\item-route-modcheck.json')
    $files = & dotnet $inspector basefiles LE1
    if ($LASTEXITCODE -ne 0) { throw 'Cannot enumerate compiler base files' }
    $before = [ordered]@{}
    foreach ($name in ($files | Sort-Object -Unique)) {
        $source = Join-Path $gameCooked $name
        $before[$name] = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash
        Copy-Item -LiteralPath $source -Destination (Join-Path 'work\item-route-fixture\BioGame\CookedPCConsole' $name)
    }
    Inspect -ToolArguments @('applyprobe','work\item-route-check\moddesc.ini','work\item-route-fixture','work\item-route-check\MergeMods\ItemRouteCheck.m3m')
    Inspect -ToolArguments @('memberdiff',(Join-Path $gameCooked 'SFXGame.pcc'),'work\item-route-fixture\BioGame\CookedPCConsole\SFXGame.pcc','work\reports\item-route-member-diff.json')
    Inspect -ToolArguments @('references','work\item-route-fixture\BioGame\CookedPCConsole\SFXGame.pcc','work\reports\item-route-script-refs.json')
    $after = [ordered]@{}
    foreach ($name in $before.Keys) { $after[$name]=(Get-FileHash -LiteralPath (Join-Path $gameCooked $name) -Algorithm SHA256).Hash; if($after[$name] -ne $before[$name]) { throw "Source game file changed: $name" } }
    @{ before=$before; after=$after; sourceUnchanged=$true } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath 'work\reports\item-route-source-integrity.json' -Encoding utf8
    Inspect -ToolArguments @('packitemcheck','work\item-route-check','outputs\WeaponAudioRestoration-ItemRouteCheck-0.2.1.7z','work\reports\item-route-archive-content.json')
    Inspect -ToolArguments @('archivecheck','outputs\WeaponAudioRestoration-ItemRouteCheck-0.2.1.7z','work\reports\item-route-archive-import.json')
    Write-Output 'Item-route diagnostic built and validated locally. Nothing installed.'
} finally { Pop-Location }
