# The eight melee weapons (P097 / S080), in Blender without a window.
#   tools\melee.ps1                build them into assets\melee\ (.glb and melee.json)
#   tools\melee.ps1 -Only machete,katana   just those
#   tools\melee.ps1 -Sheet         and their pictures into renders\melee\, the 4x2 sheet into work\gated\S080\
# Start it through: python tools\night\turn.py -- powershell -ExecutionPolicy Bypass -File tools\melee.ps1 ...
param([string]$Only = "", [switch]$Sheet)
$root = Split-Path -Parent $PSScriptRoot
$blender = & (Join-Path $PSScriptRoot 'blender.ps1')
if (-not $blender) { exit 1 }
$rest = @()
if ($Only) { $rest += @('--only', $Only) }
if ($Sheet) { $rest += @('--render', (Join-Path $root 'renders\melee')) }
$extra = @()
if ($rest.Count -gt 0) { $extra = @('--') + $rest }
& $blender -b --gpu-backend opengl --factory-startup --python (Join-Path $root 'tools\P253_Weapons_WaveFour\melee\build_melee_weapons.py') @extra 2>&1 | Where-Object { $_ -match '^melee |^rendered |Error|Traceback|line \d+' }
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($Sheet) {
    python (Join-Path $root 'tools\P253_Weapons_WaveFour\melee\build_melee_weapons.py') --sheet (Join-Path $root 'renders\melee') (Join-Path $root 'work\gated\S080\melee_weapons_4x2.png')
}
exit $LASTEXITCODE
