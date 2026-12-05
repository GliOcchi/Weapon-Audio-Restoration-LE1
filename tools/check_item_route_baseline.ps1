param([string]$GameRoot = 'E:\Programas\Steam\steamapps\common\Mass Effect Legendary Edition\Game\ME1', [string]$ExpectedCheatClass = 'BioCheatManager')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$inspector = Join-Path $PSScriptRoot 'Inspector\bin\Debug\net8.0\Inspector.dll'
$installedFull = Join-Path $GameRoot 'BioGame\DLC\DLC_MOD_AdvancedWeaponModels\CookedPCConsole\BIOG_2DA_Weapon_Equipment_X.pcc'
$referenceFull = Join-Path $projectRoot 'work\inputs\AWM\Full_Mode\CookedPCConsole\BIOG_2DA_Weapon_Equipment_X.pcc'
if (-not (Test-Path -LiteralPath $installedFull)) { throw 'Install the supplied AWM 2.4 Full first. Lite is not supported.' }
if ((Get-FileHash -LiteralPath $installedFull -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $referenceFull -Algorithm SHA256).Hash) { throw 'The installed Full table differs from the supplied 2.4 reference. Stop for inspection before installing this diagnostic.' }
if (-not (Test-Path -LiteralPath $inspector)) { & "$PSScriptRoot\build-inspector.ps1" }
$reportRoot = Join-Path $projectRoot 'work\reports'
$installedAppearance = Join-Path $reportRoot 'item-route-preflight-installed.json'
$referenceAppearance = Join-Path $reportRoot 'item-route-preflight-reference.json'
$appearancePath = 'BIOG_WPN_ALL_MASTER_L.Appearance.Assault_Rifle.Default_WPN_ASL_Appr'
& dotnet $inspector dump (Join-Path $GameRoot 'BioGame\CookedPCConsole\BIOC_Materials.pcc') $installedAppearance $appearancePath
if ($LASTEXITCODE -ne 0) { throw 'Cannot inspect the installed appearance.' }
Copy-Item -LiteralPath (Join-Path $projectRoot 'src\item-route-check\APPEARANCE_BASELINE.json') -Destination $referenceAppearance
# Export indexes differ after merging. Compare every serialized field using resolved object paths.
function ConvertTo-AppearanceValue($Property) {
    $result = [ordered]@{ name=$Property.name; type=$Property.type }
    if ($null -ne $Property.items) {
        $result.items = @($Property.items | ForEach-Object { ConvertTo-AppearanceValue $_ })
    } else {
        $result.value = if ($Property.type -eq 'ObjectProperty' -and $Property.value -ne '0') { ([string]$Property.resolved).ToLowerInvariant() } else { $Property.value }
    }
    return $result
}
$actual = @(Get-Content -LiteralPath $installedAppearance -Raw | ConvertFrom-Json) | Where-Object path -eq $appearancePath
$expected = @(Get-Content -LiteralPath $referenceAppearance -Raw | ConvertFrom-Json) | Where-Object path -eq $appearancePath
if ($null -eq $actual -or $null -eq $expected) { throw 'Missing assault-rifle appearance; do not install.' }
$differences = @(
    foreach ($name in (@($actual.properties.name) + @($expected.properties.name) | Sort-Object -Unique)) {
        $a = $actual.properties | Where-Object name -eq $name
        $e = $expected.properties | Where-Object name -eq $name
        if ($null -eq $a -or $null -eq $e -or
            ((ConvertTo-AppearanceValue $a | ConvertTo-Json -Depth 80 -Compress) -cne (ConvertTo-AppearanceValue $e | ConvertTo-Json -Depth 80 -Compress))) { $name }
    }
)
$result = [ordered]@{
    matches=($differences.Count -eq 0)
    installed=(Join-Path $GameRoot 'BioGame\CookedPCConsole\BIOC_Materials.pcc')
    appearance=$appearancePath
    expectedVariants=@(($expected.properties | Where-Object name -eq m_variants).items).Count
    actualVariants=@(($actual.properties | Where-Object name -eq m_variants).items).Count
    differingProperties=$differences
    installedDump=$installedAppearance
    referenceDump=$referenceAppearance
}
$result | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $reportRoot 'item-route-appearance-preflight.json') -Encoding utf8
if (-not $result.matches) { throw 'The merged appearance differs from this diagnostic baseline. Inspect item-route-appearance-preflight.json and its dumps before installing; no game launch is needed.' }
Write-Output 'FULL_APPEARANCE_CONFIRMED'
& dotnet $inspector selectorcheck (Join-Path $GameRoot 'BioGame\CookedPCConsole\SFXGame.pcc') "$projectRoot\work\reports\item-route-selector-preflight.json" $ExpectedCheatClass
if ($LASTEXITCODE -ne 0) { throw 'Custom cheat manager detected. Do not install this diagnostic over it.' }
