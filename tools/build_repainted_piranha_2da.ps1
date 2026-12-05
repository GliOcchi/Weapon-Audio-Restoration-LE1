param(
    [Parameter(Mandatory)][string]$Source,
    [Parameter(Mandatory)][string]$Output,
    [ValidateSet(16,17)][int]$AppearanceSlot = 16
)
$ErrorActionPreference = 'Stop'
$work = (Resolve-Path "$PSScriptRoot/../work").Path
$Output = [IO.Path]::GetFullPath($Output)
if (!$Output.StartsWith($work + '\', [StringComparison]::OrdinalIgnoreCase) -or (Test-Path -LiteralPath $Output)) {
    throw 'Fresh output inside the project work directory required'
}
Add-Type -Path (Join-Path $env:ME3_LIBRARIES 'LegendaryExplorerCore.dll')
$game = [LegendaryExplorerCore.Packages.MEGame]::LE1
[LegendaryExplorerCore.LegendaryExplorerCoreLib]::InitLib([Threading.Tasks.TaskScheduler]::Default,$null,$null,[LegendaryExplorerCore.Packages.MEGame[]]@($game),$false)
[LegendaryExplorerCore.Compression.OodleHelper]::LoadOodleDll((Join-Path $env:ME3_LIBRARIES 'oo2core_8_win64.dll'))
$open = [LegendaryExplorerCore.Packages.MEPackageHandler].GetMethods() |
    Where-Object { $_.Name -eq 'OpenMEPackage' -and $_.GetParameters()[0].ParameterType -eq [string] } |
    Select-Object -First 1
$sourcePkg = $open.Invoke($null,@((Resolve-Path -LiteralPath $Source).Path,$null,$false,$false,$null))
$tablePath = 'BIOG_2DA_Equipment_X.Items_ItemEffectLevels_part_1'
try {
    $export = $sourcePkg.FindExport($tablePath)
    $original = [LegendaryExplorerCore.Unreal.Classes.Bio2DA]::new($export)
    $rowId = '83010'
    if ($original[$rowId,'Item'].IntValue -ne 651 -or $original[$rowId,'GameEffect'].IntValue -ne 27) {
        throw 'Unexpected Piranha appearance row'
    }
    $partial = [LegendaryExplorerCore.Unreal.Classes.Bio2DA]::new()
    $partial.AddColumns([string[]]$original.ColumnNames)
    $r = $partial.AddRow($rowId)
    foreach ($name in $original.ColumnNames) { $partial[$r,$name] = $original[$rowId,$name] }
    foreach ($tier in 1..10) {
        if ($partial[$r,"Level$tier"].IntValue -ne 15) { throw "Unexpected Piranha appearance at tier $tier" }
        $partial[$r,"Level$tier"] = [LegendaryExplorerCore.Unreal.Classes.Bio2DACell]::new([int]$AppearanceSlot,0)
    }
    $partial.Write2DAToExport($export)

    $dest = [LegendaryExplorerCore.Packages.MEPackageHandler]::CreateAndOpenPackage($Output,$game,$false)
    $cache = [LegendaryExplorerCore.Packages.PackageCache]::new()
    try {
        $options = [LegendaryExplorerCore.Packages.CloningImportingAndRelinking.RelinkerOptionsPackage]::new($cache)
        $options.ImportExportDependencies = $true
        $options.GenerateImportsForGlobalFiles = $true
        $options.PortExportsAsImportsWhenPossible = $false
        $mode = [LegendaryExplorerCore.Packages.CloningImportingAndRelinking.EntryImporter+PortingOption]::AddSingularAsChild
        $group = $null
        $parent = $sourcePkg.GetEntry($export.idxLink)
        $issues = [LegendaryExplorerCore.Packages.CloningImportingAndRelinking.EntryImporter]::ImportAndRelinkEntries($mode,$parent,$dest,$null,$true,$options,[ref]$group)
        if ($issues.Count) { throw 'Could not copy Piranha table group' }
        $table = $null
        $issues = [LegendaryExplorerCore.Packages.CloningImportingAndRelinking.EntryImporter]::ImportAndRelinkEntries($mode,$export,$dest,$group,$true,$options,[ref]$table)
        if ($issues.Count -or $dest.ExportCount -ne 2 -or $table.InstancedFullPath -ne $tablePath) { throw 'Could not port the single Piranha appearance row' }
        $table.SetForcedExportFlag($false)
        $group.SetForcedExportFlag($false)
        [LegendaryExplorerCore.Packages.PackageSaver]::Save($dest,$Output)
    } finally { $cache.Dispose(); $dest.Dispose() }
    $check = $open.Invoke($null,@([string]$Output,$null,$false,$false,$null))
    try {
        $readback = [LegendaryExplorerCore.Unreal.Classes.Bio2DA]::new($check.FindExport($tablePath))
        if ($readback.RowCount -ne 1 -or $readback.RowNames[0] -ne $rowId) { throw 'Unexpected Piranha 2DA row count' }
        foreach ($col in $original.ColumnNames) {
            $expected = if ($col -match '^Level(?:[1-9]|10)$') { [string]$AppearanceSlot } else { [string]$original[$rowId,$col].DisplayableValue }
            if ([string]$readback[$rowId,$col].DisplayableValue -ne $expected) { throw "Unexpected Piranha 2DA value $col" }
        }
    } finally { $check.Dispose() }
    'PIRANHA_SLOT_OK row 83010, tiers I-X'
} finally { $sourcePkg.Dispose() }
