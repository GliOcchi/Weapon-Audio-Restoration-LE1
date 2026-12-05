param([switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
# Read only the loaded executable's code/data sections. No process writes or hooks.
if (-not ('AWAR.ModuleReader' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
namespace AWAR {
 public static class ModuleReader {
  [DllImport("kernel32.dll", SetLastError=true)] static extern IntPtr OpenProcess(uint access, bool inherit, int pid);
  [DllImport("kernel32.dll", SetLastError=true)] static extern bool ReadProcessMemory(IntPtr handle, IntPtr address, byte[] buffer, UIntPtr size, out UIntPtr read);
  [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr handle);
  public static byte[] Read(int pid, long address, int size) {
   IntPtr handle=OpenProcess(0x410,false,pid);
   if(handle==IntPtr.Zero) throw new Win32Exception(Marshal.GetLastWin32Error());
   try {
    byte[] bytes=new byte[size]; UIntPtr read;
    if(!ReadProcessMemory(handle,new IntPtr(address),bytes,(UIntPtr)size,out read) || read.ToUInt64()!=(ulong)size)
     throw new Win32Exception(Marshal.GetLastWin32Error());
    return bytes;
   } finally { CloseHandle(handle); }
  }
 }
}
'@
}
if ($CheckOnly) { Write-Output 'MODULE_READER_COMPILED; no process accessed'; return }
$games = @(Get-Process -Name 'MassEffect1' -ErrorAction SilentlyContinue)
if ($games.Count -ne 1) { throw 'Keep exactly one LE1 process open at its main menu, then retry.' }
$gameProcess = $games[0]
$module = $gameProcess.MainModule
$expected = 'E:\Programas\Steam\steamapps\common\Mass Effect Legendary Edition\Game\ME1\Binaries\Win64\MassEffect1.exe'
if ($module.FileName -ne $expected) { throw 'Unexpected game executable; no capture made.' }
$imageBase = $module.BaseAddress.ToInt64()
$header = [AWAR.ModuleReader]::Read($gameProcess.Id,$imageBase,4096)
$nt = [BitConverter]::ToInt32($header,0x3c)
if ([BitConverter]::ToUInt32($header,$nt) -ne 0x4550) { throw 'Invalid PE header' }
$optional = $nt + 24
$size = [BitConverter]::ToInt32($header,$optional+56)
if ($size -lt 4096 -or $size -gt 128MB) { throw 'Unexpected module size' }
$image = [byte[]]::new($size)
[Array]::Copy($header,0,$image,0,$header.Length)
$sectionCount = [BitConverter]::ToUInt16($header,$nt+6)
$sectionTable = $optional + [BitConverter]::ToUInt16($header,$nt+20)
$sections = @()
for ($index=0; $index -lt $sectionCount; $index++) {
    $offset = $sectionTable + $index*40
    $name = [Text.Encoding]::ASCII.GetString($header,$offset,8).TrimEnd([char]0)
    if ($name -notin @('.text','.rdata','.data','.pdata','_RDATA')) { continue }
    $virtualSize = [BitConverter]::ToInt32($header,$offset+8)
    $rva = [BitConverter]::ToInt32($header,$offset+12)
    if ($rva -lt 0 -or $virtualSize -lt 0 -or ($rva+$virtualSize) -gt $size) { throw 'Invalid section bounds' }
    $bytes = [AWAR.ModuleReader]::Read($gameProcess.Id,($imageBase+$rva),$virtualSize)
    [Array]::Copy($bytes,0,$image,$rva,$virtualSize)
    $sections += @{ name=$name; rva=$rva; bytes=$virtualSize }
}
$folder = Join-Path $projectRoot ('work\native\' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory -Path $folder -Force | Out-Null
$output = Join-Path $folder 'MassEffect1.mapped.bin'
[IO.File]::WriteAllBytes($output,$image)
@{ imageBase=('0x{0:x}' -f $imageBase); processId=$gameProcess.Id; executable=$module.FileName; sourceSha256=(Get-FileHash -LiteralPath $expected -Algorithm SHA256).Hash; sections=$sections; purpose='Local read-only weapon audio analysis; no process writes or hooks; not distributable' } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $folder 'MassEffect1.mapped.json') -Encoding utf8
Write-Output $output
