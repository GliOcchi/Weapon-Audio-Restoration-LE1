param([string]$MaterialSource = 'work\reports\merges\AdvancedWeapons\Original_Materials.pcc')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$inspector = Join-Path $PSScriptRoot 'Inspector\bin\Debug\net8.0\Inspector.dll'
Push-Location $projectRoot
try {
    & "$PSScriptRoot\build-inspector.ps1"
    function Inspect([string[]]$ToolArguments) {
        & dotnet $inspector @ToolArguments
        if ($LASTEXITCODE -ne 0) { throw "Inspection failed: $($ToolArguments[0])" }
    }
    Inspect -ToolArguments @('partitionprototype',$MaterialSource,'work\partition-prototype\WAR_PartitionFixture.pcc','work\reports\partition-prototype.json')
    Inspect -ToolArguments @('tables','work\partition-prototype\WAR_PartitionFixture.pcc','work\reports\partition-tables.json')
    Inspect -ToolArguments @('references','work\partition-prototype\WAR_PartitionFixture.pcc','work\reports\partition-reference-check.json')
    Write-Output 'Local-only partition fixture validated. Not installed, not an audio replacement.'
} finally { Pop-Location }
