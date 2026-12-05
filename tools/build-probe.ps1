param(
    [string]$GameRoot = 'E:\Programas\Steam\steamapps\common\Mass Effect Legendary Edition\Game\ME1'
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$gameCooked = Join-Path $GameRoot 'BioGame\CookedPCConsole'
$inspector = Join-Path $PSScriptRoot 'Inspector\bin\Debug\net8.0\Inspector.dll'
function Invoke-Inspector([string[]]$ToolArguments) {
    & dotnet $inspector @ToolArguments
    if ($LASTEXITCODE -ne 0) { throw "Inspector failed: $($ToolArguments[0])" }
}
Push-Location $projectRoot
try {
    & "$PSScriptRoot\build-inspector.ps1"
    New-Item -ItemType Directory -Path 'work\reports','work\probe-package\MergeMods','work\native-merge-fixture\BioGame\CookedPCConsole','work\native-merge-fixture\BioGame\DLC' -Force | Out-Null
    $sourceFiles = & dotnet $inspector basefiles LE1
    if ($LASTEXITCODE -ne 0) { throw 'Cannot identify compiler base files' }
    $sourceFiles = @($sourceFiles | Sort-Object -Unique)
    $before = [ordered]@{}
    foreach ($name in $sourceFiles) { $before[$name] = (Get-FileHash -LiteralPath (Join-Path $gameCooked $name) -Algorithm SHA256).Hash }
    Invoke-Inspector -ToolArguments @('decompile',(Join-Path $gameCooked 'SFXGame.pcc'),'work\reports\scripts','BioWeapon')
    & python "$PSScriptRoot\prepare_probe.py"
    if ($LASTEXITCODE -ne 0) { throw 'Probe preparation failed' }
    Invoke-Inspector -ToolArguments @('scriptcheck',(Join-Path $gameCooked 'SFXGame.pcc'),'work\probe-source\checks.json','work\reports\probe-script-validation.json','work\probe-fixture\BioGame\CookedPCConsole\SFXGame.pcc')
    Invoke-Inspector -ToolArguments @('compilemerge','work\probe-source\AudioRoutingProbe.json')
    Copy-Item -LiteralPath 'src\probe\moddesc.ini' -Destination 'work\probe-package\moddesc.ini'
    Copy-Item -LiteralPath 'work\probe-source\AudioRoutingProbe.m3m' -Destination 'work\probe-package\MergeMods\AudioRoutingProbe.m3m'
    Copy-Item -LiteralPath 'docs\ROUTING_PROBE.md' -Destination 'work\probe-package\README.md'
    Copy-Item -LiteralPath 'docs\PROBE_VALIDATION.md' -Destination 'work\probe-package\VALIDATION.md'
    Invoke-Inspector -ToolArguments @('modcheck','work\probe-package\moddesc.ini','work\reports\probe-mod-validation.json')
    foreach ($name in $sourceFiles) { Copy-Item -LiteralPath (Join-Path $gameCooked $name) -Destination (Join-Path 'work\native-merge-fixture\BioGame\CookedPCConsole' $name) }
    Invoke-Inspector -ToolArguments @('applyprobe','work\probe-package\moddesc.ini','work\native-merge-fixture','work\probe-package\MergeMods\AudioRoutingProbe.m3m')
    Invoke-Inspector -ToolArguments @('compare',(Join-Path $gameCooked 'SFXGame.pcc'),'work\native-merge-fixture\BioGame\CookedPCConsole\SFXGame.pcc','work\reports\probe-native-merge-diff.json','BioWeapon.ProxyPlaySound,BioWeaponRanged.FireOn')
    Invoke-Inspector -ToolArguments @('references','work\native-merge-fixture\BioGame\CookedPCConsole\SFXGame.pcc','work\reports\probe-reference-validation.json')
    $after = [ordered]@{}
    foreach ($name in $sourceFiles) { $after[$name] = (Get-FileHash -LiteralPath (Join-Path $gameCooked $name) -Algorithm SHA256).Hash; if ($after[$name] -ne $before[$name]) { throw "Source game package changed: $name" } }
    @{ before = $before; after = $after; sourceUnchanged = $true } | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath 'work\reports\probe-source-integrity.json' -Encoding utf8
    & python "$PSScriptRoot\package_probe.py"
    if ($LASTEXITCODE -ne 0) { throw 'Packaging failed' }
    Invoke-Inspector -ToolArguments @('packprobe','work\probe-package','outputs\WeaponAudioRestoration-RoutingProbe-0.1.0.7z','work\reports\probe-archive-content.json')
    Invoke-Inspector -ToolArguments @('archivecheck','outputs\WeaponAudioRestoration-RoutingProbe-0.1.0.7z','work\reports\probe-archive-import.json')
    Write-Output 'Probe built and validated locally. Nothing was installed in the game.'
}
finally { Pop-Location }
