# The gun models (S026), in Blender without a window.
#   tools\guns.ps1                 build the nine guns into assets\guns\ (.glb and guns.json)
#   tools\guns.ps1 -Only p19,ak47  just those
#   tools\guns.ps1 -Sheet          and their pictures into renders\guns\, the sheet into work\gated\S026\
param([string]$Only = "", [switch]$Sheet)
$root = Split-Path -Parent $PSScriptRoot
$blender = & (Join-Path $PSScriptRoot 'blender.ps1')
if (-not $blender) { exit 1 }
$rest = @()
if ($Only) { $rest = @('--', '--only', $Only) }
& $blender -b --factory-startup --python (Join-Path $root 'tools\P253_Weapons_WaveTwo\guns\build.py') @rest 2>&1 | Where-Object { $_ -match '^gun |Error|Traceback' }
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($Sheet) {
    & $blender -b --factory-startup --python (Join-Path $root 'tools\P253_Weapons_WaveTwo\guns\render.py') @rest 2>&1 | Where-Object { $_ -match '^rendered |Error|Traceback' }
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    python (Join-Path $root 'tools\P253_Weapons_WaveTwo\guns\sheet.py') (Join-Path $root 'renders\guns') (Join-Path $root 'work\gated\S026\guns_sheet.png')
}
exit $LASTEXITCODE
