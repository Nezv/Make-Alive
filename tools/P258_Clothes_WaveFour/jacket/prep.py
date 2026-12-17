"""Background Blender: the Tripo bomber jacket read once, for segment.py and shell.py (P258, Wave Four).

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1
        --python tools/P258_Clothes_WaveFour/jacket/prep.py

Reads library/references/ref_3D_woman_jacket.glb (only reads). Writes work/gated/P258_jacket/cache/:
source.blend (the 4.9M-triangle mesh `source`, its material and textures), mesh.npz (positions, triangles) and the
three source textures as PNG.
"""
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / 'library/references/ref_3D_woman_jacket.glb'
CACHE = ROOT / 'work/gated/P258_jacket/cache'
CACHE.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(SRC))
src = next(o for o in bpy.data.objects if o.type == 'MESH')
world = src.matrix_world.copy()
src.parent = None
src.data.transform(world)
src.matrix_world.identity()
src.name = src.data.name = 'source'
for o in list(bpy.data.objects):
    if o is not src:
        bpy.data.objects.remove(o)

me = src.data
co = np.empty(len(me.vertices) * 3, np.float32)
me.vertices.foreach_get('co', co)
tri = np.empty(len(me.loops), np.int32)
me.loops.foreach_get('vertex_index', tri)
if len(tri) != 3 * len(me.polygons):
    raise SystemExit('PREP the source is not all triangles')
np.savez(CACHE / 'mesh.npz', co=co.reshape(-1, 3), tri=tri.reshape(-1, 3))
for img in bpy.data.images:
    if img.size[0]:
        img.pack() if not img.packed_file else None
        print('PREP image', img.name, tuple(img.size), img.colorspace_settings.name)
print(f'PREP {len(me.vertices)} vertices, {len(me.polygons)} triangles, bounds',
      co.reshape(-1, 3).min(0).round(3), co.reshape(-1, 3).max(0).round(3))
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(CACHE / 'source.blend'), compress=False)
