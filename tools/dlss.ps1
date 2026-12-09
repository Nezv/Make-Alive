# NVIDIA DLSS for Make Alive (S116): unpacks NVIDIA's plugins for UE 5.8 into unreal\Plugins\NVIDIA (not in git: about
# 3.3 GB of NVIDIA's own builds). Run once on a PC, before tools\unreal.ps1 -Compile. Without them the game builds and
# runs as before, with no DLSS lines on the options page.
#   tools\dlss.ps1                 from the newest *UE5.8*DLSS*.zip in Downloads
#   tools\dlss.ps1 -Zip <path>     from that zip
#   tools\dlss.ps1 -Remove         takes them out again
# Kept: DLSS (Super Resolution, DLAA), Reflex, Frame Generation (RTX 40 and later) and what they need. Left out: NIS,
# DeepDVC, the movie pipeline's, the sample and the PDFs.
param([string]$Zip, [switch]$Remove)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$into = Join-Path $root 'unreal\Plugins\NVIDIA'
$keep = 'DLSS', 'StreamlineNGXCommon', 'StreamlineCore', 'StreamlineReflex', 'StreamlineDLSSG'

if ($Remove) {
    if (Test-Path $into) { Remove-Item -Recurse -Force $into }
    'DLSS removed: run tools\unreal.ps1 -Compile'
    return
}
if (-not $Zip) {
    $found = Get-ChildItem (Join-Path $env:USERPROFILE 'Downloads') -Filter '*UE5.8*DLSS*.zip' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $found) { throw 'No *UE5.8*DLSS*.zip in Downloads: pass -Zip <path>' }
    $Zip = $found.FullName
}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$z = [IO.Compression.ZipFile]::OpenRead($Zip)
try {
    foreach ($name in $keep) {
        $plugin = $z.GetEntry("Plugins/$name/$name.uplugin")
        if (-not $plugin) { throw "$name is not in $Zip" }
        $reader = New-Object IO.StreamReader($plugin.Open())
        $version = ($reader.ReadToEnd() | ConvertFrom-Json).EngineVersion
        $reader.Close()
        if ($version -notlike '5.8*') { throw "$name is for Unreal $version, not 5.8" }
    }
    if (Test-Path $into) { Remove-Item -Recurse -Force $into }
    $count = 0
    foreach ($entry in $z.Entries) {
        $parts = $entry.FullName.Split('/')
        if ($parts.Count -lt 3 -or $parts[0] -ne 'Plugins' -or $keep -notcontains $parts[1] -or $entry.FullName.EndsWith('/')) { continue }
        $to = Join-Path $into ($parts[1..($parts.Count - 1)] -join '\')
        New-Item -ItemType Directory -Force (Split-Path $to) | Out-Null
        [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $to, $true)
        $count++
    }
} finally { $z.Dispose() }
$mb = [math]::Round((Get-ChildItem -Recurse -File $into | Measure-Object Length -Sum).Sum / 1MB)
"DLSS $count files, $mb MB into unreal\Plugins\NVIDIA from $(Split-Path $Zip -Leaf): run tools\unreal.ps1 -Compile"
