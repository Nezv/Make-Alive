# NVIDIA DLSS for Make Alive (S116): unpacks NVIDIA's plugins for the project's Unreal into unreal\Plugins\NVIDIA (not in
# git: NVIDIA's own files). Run once on a PC, before tools\unreal.ps1 -Compile. Without them the game builds and runs as
# before, with no DLSS lines on the options page.
#   tools\dlss.ps1                 from the newest *UE<version>*DLSS*.zip in Downloads (developer.nvidia.com/rtx/dlss)
#   tools\dlss.ps1 -Zip <path>     from that zip
#   tools\dlss.ps1 -Remove         takes them out again
# Kept: DLSS (Super Resolution, DLAA), Reflex, Frame Generation (RTX 40 and later) and what they need. Left out: NIS,
# DeepDVC, the movie pipeline's, the sample, the PDFs, ARM, and NVIDIA's compiled Unreal modules (2.5 GB): -Compile and
# -Package build them from the source in the zip, for exactly the engine that is installed (8.9.1 for 5.9 is a beta made
# with 5.9 Preview 2, whose modules the released 5.9.0 refuses).
param([string]$Zip, [switch]$Remove)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$into = Join-Path $root 'unreal\Plugins\NVIDIA'
$engine = (Get-Content (Join-Path $root 'unreal\MakeAlive.uproject') -Raw | ConvertFrom-Json).EngineAssociation
$keep = 'DLSS', 'StreamlineNGXCommon', 'StreamlineCore', 'StreamlineReflex', 'StreamlineDLSSG'

if ($Remove) {
    if (Test-Path $into) { Remove-Item -Recurse -Force $into }
    'DLSS removed: run tools\unreal.ps1 -Compile'
    return
}
if (-not $Zip) {
    $found = Get-ChildItem (Join-Path $env:USERPROFILE 'Downloads') -Filter "*UE$engine*DLSS*.zip" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $found) { throw "No *UE$engine*DLSS*.zip in Downloads: pass -Zip <path>" }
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
        if ($version -notlike "$engine*") { throw "$name is for Unreal $version, not $engine" }
    }
    if (Test-Path $into) { Remove-Item -Recurse -Force $into }
    $count = 0
    foreach ($entry in $z.Entries) {
        $parts = $entry.FullName.Split('/')
        if ($parts.Count -lt 3 -or $parts[0] -ne 'Plugins' -or $keep -notcontains $parts[1] -or $entry.FullName.EndsWith('/')) { continue }
        if ($parts[2] -in 'Intermediate', 'Docs' -or ($parts[2] -eq 'Binaries' -and $parts[3] -ne 'ThirdParty') -or $parts -contains 'WinArm64') { continue }
        $to = Join-Path $into ($parts[1..($parts.Count - 1)] -join '\')
        New-Item -ItemType Directory -Force (Split-Path $to) | Out-Null
        [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $to, $true)
        $count++
    }
} finally { $z.Dispose() }
foreach ($name in $keep) {   # "Installed" says the modules are compiled already: Unreal would look for them and never build
    $file = Join-Path $into "$name\$name.uplugin"
    $text = [IO.File]::ReadAllText($file)
    [IO.File]::WriteAllText($file, ($text -replace '"Installed"\s*:\s*true', '"Installed": false'))
}
$mb = [math]::Round((Get-ChildItem -Recurse -File $into | Measure-Object Length -Sum).Sum / 1MB)
"DLSS $count files, $mb MB into unreal\Plugins\NVIDIA from $(Split-Path $Zip -Leaf): run tools\unreal.ps1 -Compile"
