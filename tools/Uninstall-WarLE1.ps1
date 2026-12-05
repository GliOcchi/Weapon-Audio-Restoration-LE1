param(
    [string]$ModManager,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$descriptor = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot 'Uninstall/moddesc.ini'))
if (!(Test-Path -LiteralPath $descriptor -PathType Leaf)) {
    throw 'Extract the complete Uninstall archive before running this launcher.'
}

if (!$ModManager) {
    Add-Type -AssemblyName System.Windows.Forms
    $picker = New-Object System.Windows.Forms.OpenFileDialog
    try {
        $picker.Title = 'Select your ME3Tweaks Mod Manager'
        $picker.Filter = 'ME3Tweaks Mod Manager (ME3TweaksModManager.exe)|ME3TweaksModManager.exe'
        $picker.CheckFileExists = $true
        if ($picker.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { return }
        $ModManager = $picker.FileName
    } finally { $picker.Dispose() }
}

$managerPath = (Resolve-Path -LiteralPath $ModManager).Path
if ([IO.Path]::GetFileName($managerPath) -ine 'ME3TweaksModManager.exe' -or !(Test-Path -LiteralPath $managerPath -PathType Leaf)) {
    throw 'Select ME3TweaksModManager.exe.'
}

$arguments = @('--game', 'LE1', '--installmod', $descriptor)
if ($DryRun) {
    [pscustomobject]@{ executable = $managerPath; arguments = $arguments } | ConvertTo-Json -Compress
    return
}

if (Get-Process -Name 'ME3TweaksModManager' -ErrorAction SilentlyContinue) {
    throw 'Close ME3Tweaks Mod Manager, then run this launcher again.'
}
if (Get-Process -Name 'MassEffect1' -ErrorAction SilentlyContinue) {
    throw 'Close Mass Effect 1 Legendary Edition before uninstalling.'
}

Write-Host 'This applies the WAR Uninstall entry to the default LE1 target in ME3Tweaks.'
Write-Host 'The uninstaller preserves other exports and DLCs. It restores four shared functions.'
Write-Host 'If another mod edits those same functions, use its documented compatibility procedure.'
Write-Host 'Setups with Mako Upgrades or Weapon & Armor Consistency are blocked.'
if ((Read-Host 'Type UNINSTALL to continue') -ine 'UNINSTALL') { return }

$launchArguments = @($arguments[0], $arguments[1], $arguments[2], ('"{0}"' -f $arguments[3]))
Start-Process -FilePath $managerPath -WorkingDirectory (Split-Path $managerPath -Parent) -ArgumentList $launchArguments
