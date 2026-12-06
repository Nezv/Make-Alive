# Pictures of the Graphics section, without opening any window: the street as the Low and the Ultra preset
# would draw it (renders\graphics\compare_*.png, Low on the left, Ultra on the right).
#   1. Godot (headless) writes where the puddles, marks and mist are, the preset values and the textures.
#   2. Blender (background) renders three views twice, from renders\street\street_*.glb (run tools\render.ps1 first
#      if those are missing): ray-traced shade and bounce light, soft sun, volumetric fog, wet road, decals.
#   3. Python adds the screen effects: bloom, colour look, vignette, grain, aberration, sharpening.
# These are approximations: Blender's reading of the settings, not Godot's own picture.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$godot = & (Join-Path $PSScriptRoot 'godot.ps1')
$blender = & (Join-Path $PSScriptRoot 'blender.ps1')
$street = Join-Path $root 'renders\street'
$out = Join-Path $root 'renders\graphics'
if (-not (Test-Path (Join-Path $street 'street_day.glb'))) { Write-Host "No street_day.glb in ${street}: run tools\render.ps1 first."; exit 3 }
New-Item -ItemType Directory -Force $out | Out-Null
& $godot --headless --path $root --import | Out-Null
& $godot --headless --path $root --script res://tools/export_graphics.gd -- $out
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$ErrorActionPreference = 'Continue'
& $blender -b --python (Join-Path $root 'tools\render_graphics.py') -- $street $out
python (Join-Path $root 'tools\graphics_post.py') $out
