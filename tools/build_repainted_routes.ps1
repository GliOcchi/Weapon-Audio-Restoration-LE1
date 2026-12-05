param(
    [Parameter(Mandatory)][string]$Source,
    [Parameter(Mandatory)][string]$Output,
    [Parameter(Mandatory)][string]$Repainted
)

$ErrorActionPreference = 'Stop'
$project = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$work = Join-Path $project 'work'
$Output = [IO.Path]::GetFullPath($Output)
if (!$Output.StartsWith((Join-Path $work 'repainted-2.1') + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Routing output must be inside work/repainted-2.1'
}
Add-Type -Path (Join-Path $env:ME3_LIBRARIES 'LegendaryExplorerCore.dll')
$game = [LegendaryExplorerCore.Packages.MEGame]::LE1
[LegendaryExplorerCore.LegendaryExplorerCoreLib]::InitLib([Threading.Tasks.TaskScheduler]::Default,$null,$null,[LegendaryExplorerCore.Packages.MEGame[]]@($game),$false)
[LegendaryExplorerCore.Compression.OodleHelper]::LoadOodleDll('E:/Programas/Steam/steamapps/common/Mass Effect Legendary Edition/Game/ME1/Binaries/Win64/oo2core_8_win64.dll')
$open = [LegendaryExplorerCore.Packages.MEPackageHandler].GetMethods() |
    Where-Object { $_.Name -eq 'OpenMEPackage' -and $_.GetParameters()[0].ParameterType -eq [string] } |
    Select-Object -First 1
$package = $open.Invoke($null,@((Resolve-Path -LiteralPath $Source).Path,$null,$false,$false,$null))
$changedAppearances = 0
$changedCues = 0
try {
    $entries = @{}
    foreach ($entry in ($package.Imports + $package.Exports)) { $entries[$entry.InstancedFullPath] = $entry.UIndex }
    foreach ($pair in @(@('ASL','aslp','asll'), @('PST','pstd','pstl'), @('BLS','blsf','blsi'), @('SNP','snpg','snph'))) {
        $category, $slot, $n7 = $pair
        $asset = Get-Content -Raw -LiteralPath (Join-Path $Repainted "Default_WPN_${category}_Appr.m_variants.uc")
        $variant = [regex]::Matches($asset, '\{[^{}]*\}')
        if ($variant.Count -ne 15 -or $variant[14].Value -notmatch 'm_Label\s*=\s*14\b') { throw "Unexpected Repainted variant array $category" }
        $values = @{}
        foreach ($field in 'm_oWeaponAnimSet','m_oPhysicsAsset') {
            $match = [regex]::Match($variant[14].Value, "$field\s*=\s*\w+'([^']+)'")
            if (!$match.Success -or !$entries.ContainsKey($match.Groups[1].Value)) { throw "Missing Repainted reference for $category $field" }
            $values[$field] = $entries[$match.Groups[1].Value]
        }
        $templates = @($package.Exports | Where-Object { $_.ClassName -eq 'BioAppearanceItemWeapon' -and $_.ObjectName.Name -like "WARP_warp_$category*" })
        if (!$templates.Count) { throw "Missing routing templates for $category" }
        foreach ($entry in $templates) {
            $props = $entry.GetProperties()
            $array = $null
            foreach ($prop in $props) { if ($prop.Name.Name -eq 'm_variants') { $array = $prop; break } }
            $fields = @{}
            foreach ($prop in $array[14].Properties) { $fields[$prop.Name.Name] = $prop }
            if ($array.Count -notin 15,16 -or $fields['m_Label'].Value -ne 14) { throw "Unexpected routing template $($entry.InstancedFullPath)" }
            foreach ($field in $values.Keys) { $fields[$field].Value = $values[$field] }
            $entry.WriteProperties($props)
            $changedAppearances++
        }
        $cue = "WAR_PlayerAudio.c_warp_${n7}_fire"
        if (!$entries.ContainsKey($cue)) { throw "Missing bank cue $cue" }
        $muzzles = @($package.Exports | Where-Object { $_.ObjectName.Name -like "WARP_warp_${slot}_Muzzle_*" })
        if (!$muzzles.Count) { throw "Missing muzzle templates for $slot" }
        foreach ($entry in $muzzles) {
            $props = $entry.GetProperties()
            $sound = $props | Where-Object { $_.Name.Name -eq 'oSoundCue' }
            if ($package.GetEntry($sound.Value).InstancedFullPath -ne "WAR_PlayerAudio.c_warp_${slot}_fire") { throw 'Unexpected original cue' }
            $sound.Value = $entries[$cue]
            $entry.WriteProperties($props)
            $changedCues++
        }
    }
    if ($changedAppearances -ne 37) { throw "Expected 37 appearances, got $changedAppearances" }
    $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Output))
    [LegendaryExplorerCore.Packages.PackageSaver]::Save($package,$Output)
    "REPAINTED_ROUTES appearances=$changedAppearances cues=$changedCues"
} finally {
    $package.Dispose()
}
