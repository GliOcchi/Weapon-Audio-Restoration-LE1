param(
    [Parameter(Mandatory)][string]$Source,
    [Parameter(Mandatory)][string]$Output
)

$ErrorActionPreference = 'Stop'
$workspace = (Resolve-Path "$PSScriptRoot/../work").Path
$Output = [IO.Path]::GetFullPath($Output)
if (!$Output.StartsWith($workspace + '\', [StringComparison]::OrdinalIgnoreCase) -or (Test-Path -LiteralPath $Output)) {
    throw 'A fresh output under work is required'
}

Add-Type -Path (Join-Path $env:ME3_LIBRARIES 'LegendaryExplorerCore.dll')
$game = [LegendaryExplorerCore.Packages.MEGame]::LE1
[LegendaryExplorerCore.LegendaryExplorerCoreLib]::InitLib([Threading.Tasks.TaskScheduler]::Default,$null,$null,[LegendaryExplorerCore.Packages.MEGame[]]@($game),$false)
[LegendaryExplorerCore.Compression.OodleHelper]::LoadOodleDll((Join-Path $env:ME3_LIBRARIES 'oo2core_8_win64.dll'))
$open = [LegendaryExplorerCore.Packages.MEPackageHandler].GetMethods() |
    Where-Object { $_.Name -eq 'OpenMEPackage' -and $_.GetParameters()[0].ParameterType -eq [string] } |
    Select-Object -First 1
$original = $open.Invoke($null,@((Resolve-Path -LiteralPath $Source).Path,$null,$false,$false,$null))
$dest = [LegendaryExplorerCore.Packages.MEPackageHandler]::CreateAndOpenPackage($Output,$game,$false)
$cache = [LegendaryExplorerCore.Packages.PackageCache]::new()
try {
    $options = [LegendaryExplorerCore.Packages.CloningImportingAndRelinking.RelinkerOptionsPackage]::new($cache)
    $options.ImportExportDependencies = $true
    $options.GenerateImportsForGlobalFiles = $true
    $options.PortExportsAsImportsWhenPossible = $true
    $options.PortImportsMemorySafe = $true
    $mode = [LegendaryExplorerCore.Packages.CloningImportingAndRelinking.EntryImporter+PortingOption]::AddSingularAsChild
    $exports = @($original.Exports | Where-Object { $_.ObjectName.Name -like 'WARP_warp_aslp_*' } |
        Sort-Object @{ Expression = { switch ($_.ClassName) { BioVFXTemplate { 0 } BioWeaponVFXAppearance { 1 } default { 2 } } } })
    if ($exports.Count -ne 13) { throw 'Unexpected Typhoon route export count' }
    foreach ($entry in $exports) {
        $cloned = $null
        $issues = [LegendaryExplorerCore.Packages.CloningImportingAndRelinking.EntryImporter]::ImportAndRelinkEntries($mode,$entry,$dest,$null,$true,$options,[ref]$cloned)
        if ($issues.Count -or $null -eq $cloned) { throw "Cannot relink $($entry.ObjectName)" }
        $cloned.SetForcedExportFlag($false)
    }
    if ($dest.ExportCount -ne $exports.Count) { throw 'Unexpected Typhoon route dependencies' }
    foreach ($entry in $dest.Exports | Where-Object { $_.ClassName -eq 'BioVFXTemplate' }) {
        $cue = $entry.GetProperties() | Where-Object { $_.Name.Name -eq 'oSoundCue' }
        if ($dest.GetEntry($cue.Value).InstancedFullPath -ne 'WAR_PlayerAudio.c_warp_aslp_fire') {
            throw "Wrong Typhoon sound on $($entry.ObjectName)"
        }
    }
    [LegendaryExplorerCore.Packages.PackageSaver]::Save($dest,$Output)
    'WAC_TYPHOON_ROUTE_OK'
} finally { $cache.Dispose(); $dest.Dispose(); $original.Dispose() }
