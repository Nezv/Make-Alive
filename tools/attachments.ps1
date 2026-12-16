# The suppressors, ammo boxes and medical pickups (P098 / S081), in Blender without a window.
#   tools\attachments.ps1                build them into assets\attachments\ (.glb and attachments.json)
#   tools\attachments.ps1 -Only AmmoBox_9mm,PillBottle   just those
#   tools\attachments.ps1 -Sheet         and their pictures into renders\attachments\, the 4x3 sheet into work\gated\S081\
# Start it through: python tools\night\turn.py -- powershell -ExecutionPolicy Bypass -File tools\attachments.ps1 ...
param([string]$Only = "", [switch]$Sheet)
$root = Split-Path -Parent $PSScriptRoot
$blender = & (Join-Path $PSScriptRoot 'blender.ps1')
if (-not $blender) { exit 1 }
$rest = @()
if ($Only) { $rest += @('--only', $Only) }
if ($Sheet) { $rest += @('--render', (Join-Path $root 'renders\attachments')) }
$extra = @()
if ($rest.Count -gt 0) { $extra = @('--') + $rest }
& $blender -b --gpu-backend opengl --factory-startup --python (Join-Path $root 'tools\P253_Weapons_WaveFour\attachments\build_silencers_ammo.py') @extra 2>&1 | Where-Object { $_ -match '^attach |^rendered |Error|Traceback|line \d+' }
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($Sheet) {
    python (Join-Path $root 'tools\P253_Weapons_WaveFour\attachments\build_silencers_ammo.py') --sheet (Join-Path $root 'renders\attachments') (Join-Path $root 'work\gated\S081\silencers_ammo_4x3.png')
}
exit $LASTEXITCODE
