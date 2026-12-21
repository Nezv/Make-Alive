"""Blender headless helper for convert.py: read Poly Haven EXR maps (linear float) and write them as raw .npy
arrays (float32, RGBA, Blender's bottom-up rows).

    $b = & tools\\blender.ps1
    python tools\\night\\turn.py -- "$b" -b --factory-startup --python-exit-code 1 --python tools/P333_Ground_WaveTwo/exr_to_npy.py -- <in.exr> <out.npy> [<in.exr> <out.npy> ...]

Kept separate so convert.py (plain CPython + PIL + numpy) never imports bpy itself.
"""
import sys

import bpy
import numpy as np

argv = sys.argv[sys.argv.index("--") + 1:]
if len(argv) < 2 or len(argv) % 2:
    raise SystemExit("usage: exr_to_npy.py -- <in.exr> <out.npy> [...]")
for i in range(0, len(argv), 2):
    src, dst = argv[i], argv[i + 1]
    img = bpy.data.images.load(src)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    np.save(dst, px)
    bpy.data.images.remove(img)
    print(f"EXR2NPY {src} {w}x{h} min={px[..., :3].min():.4f} max={px[..., :3].max():.4f} mean={px[..., :3].mean():.4f}")
