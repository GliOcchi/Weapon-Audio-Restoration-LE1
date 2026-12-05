$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
dotnet build "$PSScriptRoot/Inspector/Inspector.csproj" --nologo -v:q
if ($LASTEXITCODE -ne 0) { throw 'Inspector build failed' }
# The SDK is 8.x; locally available ME3Tweaks libraries require the installed 10.x runtime.
Set-Content -LiteralPath "$PSScriptRoot/Inspector/bin/Debug/net8.0/Inspector.runtimeconfig.json" -Encoding utf8 -Value '{"runtimeOptions":{"tfm":"net10.0","frameworks":[{"name":"Microsoft.NETCore.App","version":"10.0.0"},{"name":"Microsoft.WindowsDesktop.App","version":"10.0.0"}]}}'
