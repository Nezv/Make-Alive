# Wave Four · Boots

Run from the repository root with Blender 5.3 and a Python environment with NumPy, SciPy and Pillow. The input is library/references/zombie.glb. The shared WaveFour prep script creates the working sculpt and removes the base. The remaining stages here are independent of the barefoot variant. The intermediate files and diagnostic renders stay in work/w4test.

```powershell
$ErrorActionPreference = 'Stop'
$blender = & tools/blender.ps1
$dir = 'tools/P035_ZombieLook_WaveFour'
if (!(Test-Path work/gated/zombie_w4/cache/prep.blend)) {
    python tools/night/turn.py -- $blender -b --factory-startup --python-exit-code 1 --python "$dir/prep.py"
}
python tools/night/turn.py -- $blender -b --factory-startup --python-exit-code 1 --python "$dir/boots/reduce.py"
python "$dir/boots/project.py"
python "$dir/boots/tailor.py"
python "$dir/boots/skin.py"
python tools/night/turn.py -- $blender -b --factory-startup -t 6 --python-exit-code 1 --python "$dir/boots/assemble.py" -- Play Near
python "$dir/boots/verify.py"
python tools/night/turn.py -- $blender -b --factory-startup --python-exit-code 1 --python "$dir/boots/roundtrip.py"
python "$dir/boots/preview.py"
python "$dir/boots/wire.py"
python "$dir/boots/review.py"
python "$dir/boots/deliver.py"
```

The landmark coordinates and garment dimensions belong to this sculpt. The leg builder expects two open thigh loops. If changing the budgets, update the counts in the review labels and release notes after verification. The GLB checker decodes the skinning transforms at each animation sample, while roundtrip checks the FBX bind pose and scale separately.
