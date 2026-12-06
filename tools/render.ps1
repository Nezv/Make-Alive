# Renders the street to pictures without opening any window: Godot (headless) writes the street as
# .glb files (day, and night with the lamps lit), Blender (background) renders them.
# Pictures land in renders\street\: spawn_panel, street_day, shops_day, street_night, shops_night.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$godot = & (Join-Path $PSScriptRoot 'godot.ps1')
$blender = & (Join-Path $PSScriptRoot 'blender.ps1')
$out = Join-Path $root 'renders\street'
New-Item -ItemType Directory -Force $out | Out-Null
& $godot --headless --path $root --script res://tools/export_street.gd -- $out
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$ErrorActionPreference = 'Continue'
& $blender -b --python (Join-Path $root 'tools\render_street.py') -- $out
