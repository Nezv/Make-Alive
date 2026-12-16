# Build the six grey open-world tree models (S051) into assets\trees\, and optionally render sheets or place in Unreal.
#   tools\trees.ps1                  build all 6 species (LOD0-2) into assets\trees\
#   tools\trees.ps1 -Only spruce_tall,oak_broad
#   tools\trees.ps1 -Sheet           also render Blender 3x2 studio & LOD/wind sheets into work\gated\S051\
#   tools\trees.ps1 -Place           also import into Unreal /Game/CityKit/Trees and populate outskirts in /Game/Maps/Street (via live.py)
param([string]$Only = '', [switch]$Sheet, [switch]$Place)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$blender = & (Join-Path $PSScriptRoot 'blender.ps1')

$makeArgs = @('-b', '--factory-startup', '--python-exit-code', '1', '--python', (Join-Path $PSScriptRoot 'P141_Foliage_WaveOne\trees\make.py'), '--')
if ($Only) { $makeArgs += @('--only', $Only) }
& python (Join-Path $PSScriptRoot 'night\turn.py') -- $blender @makeArgs
if ($LASTEXITCODE) { throw "Tree build failed ($LASTEXITCODE)" }

if ($Sheet) {
    $picArgs = @('-b', '--factory-startup', '--python-exit-code', '1', '--python', (Join-Path $PSScriptRoot 'P141_Foliage_WaveOne\trees\pictures.py'), '--')
    & python (Join-Path $PSScriptRoot 'night\turn.py') -- $blender @picArgs
    if ($LASTEXITCODE) { throw "Tree picture render failed ($LASTEXITCODE)" }
    & python (Join-Path $PSScriptRoot 'P141_Foliage_WaveOne\trees\sheet.py')
    if ($LASTEXITCODE) { throw "Tree sheet compose failed ($LASTEXITCODE)" }
}

if ($Place) {
    & python (Join-Path $PSScriptRoot 'unreal\live.py') run (Join-Path $PSScriptRoot 'P141_Foliage_WaveOne\trees\place_outskirts.py')
    if ($LASTEXITCODE) { throw "Unreal outskirts placement failed ($LASTEXITCODE)" }
}
