# Local review copies only. gltfpack 0.25.0 uses WebAssembly, no native install scripts.
param([string]$Sources = (Join-Path $PSScriptRoot '..\..\library\sources\models'))
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$out = Join-Path (Split-Path $root -Parent) 'work/gated/verify/P332'
$mesh = Join-Path $out 'mesh'
$cli = Join-Path $mesh 'node_modules/gltfpack/cli.js'
$inputs = @('1e407d81-69a9-4b43-8400-4bf36332940d.glb','backpack.glb','d5202a68-a68f-48df-9fd0-c8651c6db639.glb')
foreach ($name in $inputs) {
    if (!(Test-Path -LiteralPath (Join-Path $Sources $name))) { throw "Missing $name" }
}
New-Item -ItemType Directory -Force -Path $out | Out-Null
if (!(Test-Path -LiteralPath $cli)) {
    npm install --prefix $mesh --no-audit --no-fund --ignore-scripts gltfpack@0.25.0
    if ($LASTEXITCODE) { throw 'Could not install gltfpack' }
}
for ($i = 0; $i -lt $inputs.Count; ++$i) {
    $path = Join-Path $Sources $inputs[$i]
    node $cli -i $path -o (Join-Path $out "gear$($i+1).glb") -noq -si 0.003 -se 0.06 -sp -v
    if ($LASTEXITCODE) { throw "Simplification failed for $path" }
}
$blender = & (Join-Path $root 'blender.ps1')
python (Join-Path $root 'night/turn.py') -- $blender -b --factory-startup -t 2 --python-exit-code 1 --python (Join-Path $PSScriptRoot 'gear.py') -- $out
if ($LASTEXITCODE) { throw 'Gear export failed' }
python (Join-Path $root 'glb_info.py') (Join-Path $out 'Vest*.glb') (Join-Path $out 'fit2.glb') (Join-Path $out 'fit3.glb')
