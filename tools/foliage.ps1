# Build the six grey bush / shrub species (P141, S051) into assets\foliage\bushes\, optionally render the sheets.
#   tools\foliage.ps1                 build all 6 species (LOD0-2 .glb + bushes.json)
#   tools\foliage.ps1 -Only forest_bramble,berry_thicket
#   tools\foliage.ps1 -Sheet          also render + cover test + compose work\gated\S051_bushes\ (6species, cover, LOD/channels, atlas sheets)
#   leaf-cluster atlases (assets\foliage\bushes\textures) are drawn first by system Python (PIL)
param([string]$Only = '', [switch]$Sheet)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$blender = & (Join-Path $PSScriptRoot 'blender.ps1')
$script = Join-Path $PSScriptRoot 'P141_Foliage_WaveOne\foliage\build_bushes.py'

& python $script atlas
if ($LASTEXITCODE) { throw "Bush atlas failed ($LASTEXITCODE)" }

$buildArgs = @('-b', '--factory-startup', '--python-exit-code', '1', '--python', $script, '--', 'build')
if ($Only) { $buildArgs += @('--only', $Only) }
& python (Join-Path $PSScriptRoot 'night\turn.py') -- $blender @buildArgs
if ($LASTEXITCODE) { throw "Bush build failed ($LASTEXITCODE)" }

if ($Sheet) {
    $renderArgs = @('-b', '--factory-startup', '--python-exit-code', '1', '--python', $script, '--', 'render')
    & python (Join-Path $PSScriptRoot 'night\turn.py') -- $blender @renderArgs
    if ($LASTEXITCODE) { throw "Bush render failed ($LASTEXITCODE)" }
    $coverArgs = @('-b', '--factory-startup', '--python-exit-code', '1', '--python', $script, '--', 'cover')
    & python (Join-Path $PSScriptRoot 'night\turn.py') -- $blender @coverArgs
    if ($LASTEXITCODE) { throw "Bush cover test failed ($LASTEXITCODE)" }
    & python $script compose
    if ($LASTEXITCODE) { throw "Bush sheet compose failed ($LASTEXITCODE)" }
}
