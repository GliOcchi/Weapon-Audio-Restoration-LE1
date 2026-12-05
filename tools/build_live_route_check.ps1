param([string]$GameRoot = 'E:\Programas\Steam\steamapps\common\Mass Effect Legendary Edition\Game\ME1')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$inspector = Join-Path $PSScriptRoot 'Inspector\bin\Debug\net8.0\Inspector.dll'
function Inspect([string[]]$ToolArguments) {
    & dotnet $inspector @ToolArguments
    if ($LASTEXITCODE -ne 0) { throw "Inspection failed: $($ToolArguments[0])" }
}
Push-Location $projectRoot
try {
    & "$PSScriptRoot\build-inspector.ps1"
    & "$PSScriptRoot\check_item_route_baseline.ps1" -GameRoot $GameRoot -ExpectedCheatClass WAR_CheatManager
    $gameCooked = Join-Path $GameRoot 'BioGame\CookedPCConsole'
    $metadata = Join-Path $GameRoot 'BioGame\DLC\DLC_MOD_WAR_ItemRouteCheck\CookedPCConsole\WAR_AudioRouting.pcc'
    if ((Get-FileHash -LiteralPath $metadata).Hash -ne (Get-FileHash -LiteralPath 'work\item-route-check\DLC_MOD_WAR_ItemRouteCheck\CookedPCConsole\WAR_AudioRouting.pcc').Hash) { throw 'Installed scratch metadata differs from the built 0.2.1 baseline.' }
    $buildRoot = Join-Path 'work' ('live-route-build-' + [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmss'))
    $code = Join-Path $buildRoot 'WAR_LiveCode.pcc'
    New-Item -ItemType Directory -Path $buildRoot,'work\live-route-package\MergeMods','work\live-route-fixture\BioGame\CookedPCConsole','work\live-route-fixture\BioGame\DLC' -Force | Out-Null
    Inspect -ToolArguments @('newpackage',$code)
    $skeleton = Join-Path $buildRoot 'state-skeleton.uc'
    ((Get-Content -LiteralPath 'src\live-route\WAR_LiveRouteState.uc' -Raw) -split 'public static function bool IsEnabled',2)[0] | Set-Content -LiteralPath $skeleton -Encoding utf8
    Inspect -ToolArguments @('classprototype',$code,$skeleton,'work\reports\live-route-state-skeleton-compile.json',$GameRoot,'WAR_LiveRouteState')
    Inspect -ToolArguments @('classreplace',$code,'src\live-route\WAR_LiveRouteState.uc','work\reports\live-route-state-compile.json',$GameRoot,'WAR_LiveRouteState')
    Inspect -ToolArguments @('classprototype',$code,'src\live-route\WAR_LiveCheatManager.uc','work\reports\live-route-cheat-compile.json',$GameRoot,'WAR_LiveCheatManager')
    Copy-Item -LiteralPath $code -Destination 'work\live-route-package\MergeMods\WAR_LiveCode.pcc'
    Inspect -ToolArguments @('decompile',(Join-Path $gameCooked 'SFXGame.pcc'),'work\reports\lifecycle-scripts','BioItemEquippable')
    Inspect -ToolArguments @('decompile',(Join-Path $gameCooked 'SFXGame.pcc'),'work\reports\lifecycle-scripts','BioWeapon')
    & python "$PSScriptRoot\prepare_live_route.py"
    if ($LASTEXITCODE -ne 0) { throw 'Hook preparation failed' }
    Inspect -ToolArguments @('compilemerge','work\live-route-package\MergeMods\LiveRouteCheck.json')
    Copy-Item -LiteralPath 'src\live-route\moddesc.ini','src\live-route\README.md','src\live-route\VALIDATION.md' -Destination 'work\live-route-package'
    Inspect -ToolArguments @('modcheck','work\live-route-package\moddesc.ini','work\reports\live-route-modcheck.json')
    $files = & dotnet $inspector basefiles LE1
    if ($LASTEXITCODE -ne 0) { throw 'Cannot enumerate compiler base files' }
    $before = [ordered]@{}
    foreach ($file in ($files | Sort-Object -Unique)) {
        $source = Join-Path $gameCooked $file
        $before[$file] = (Get-FileHash -LiteralPath $source).Hash
        Copy-Item -LiteralPath $source -Destination (Join-Path 'work\live-route-fixture\BioGame\CookedPCConsole' $file)
    }
    Inspect -ToolArguments @('applyprobe','work\live-route-package\moddesc.ini','work\live-route-fixture','work\live-route-package\MergeMods\LiveRouteCheck.m3m')
    Inspect -ToolArguments @('livecheck',(Join-Path $gameCooked 'SFXGame.pcc'),'work\live-route-fixture\BioGame\CookedPCConsole\SFXGame.pcc','work\reports\live-route-member-diff.json')
    Inspect -ToolArguments @('references','work\live-route-fixture\BioGame\CookedPCConsole\SFXGame.pcc','work\reports\live-route-script-refs.json')
    Inspect -ToolArguments @('decompile','work\live-route-fixture\BioGame\CookedPCConsole\SFXGame.pcc','work\reports\live-route-decompiled','WAR_Live')
    $diff = Get-Content -LiteralPath 'work\reports\live-route-member-diff.json' -Raw | ConvertFrom-Json
    $diff.originalFunctionHashes | ConvertTo-Json -Depth 3 | Set-Content -LiteralPath 'src\live-route\BASELINE.json' -Encoding utf8
    Copy-Item -LiteralPath 'src\live-route\BASELINE.json' -Destination 'work\live-route-package\BASELINE.json'
    $after = [ordered]@{}
    foreach ($file in $before.Keys) {
        $after[$file] = (Get-FileHash -LiteralPath (Join-Path $gameCooked $file)).Hash
        if ($after[$file] -ne $before[$file]) { throw "Source game package changed: $file" }
    }
    @{ before=$before; after=$after; sourceUnchanged=$true } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath 'work\reports\live-route-source-integrity.json' -Encoding utf8
    Inspect -ToolArguments @('packlive','work\live-route-package','outputs\WeaponAudioRestoration-LiveRouteCheck-0.3.0.7z','work\reports\live-route-archive-content.json')
    Inspect -ToolArguments @('archivecheck','outputs\WeaponAudioRestoration-LiveRouteCheck-0.3.0.7z','work\reports\live-route-archive-import.json')
    Write-Output 'Live route diagnostic built locally. Nothing installed; runtime proof remains pending.'
} finally { Pop-Location }
