"""Background Blender: the jacket without its dress form, at human size (P258, Wave Four).

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1
        --python tools/P258_Clothes_WaveFour/jacket/shell.py

Reads cache/source.blend and cache/keep.npy (segment.py). Scales to metres (SCALE) and stands the jacket on its own:
z up, front towards -y, centred on the collar. Writes cache/shell.blend with
  high    the textured jacket at full density without the form (4.3M triangles): the bake source;
  closed  the whole textured source surface, form included, welded into one closed piece with the face attribute
          `keep` (1 on the jacket): retopo.py lays its grid over this, cut.py takes the form off the grid, and bake.py
          bakes from it (a closed surface gives every ray an outside to land on, also at the cut edges).
"""
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / 'work/gated/P258_jacket/cache'
SCALE = 0.68        # source units to metres: neck top to cuff 0.65 m, hem 0.28 m wide, on a 165 cm woman

bpy.ops.wm.open_mainfile(filepath=str(CACHE / 'source.blend'))
src = bpy.data.objects['source']
keep = np.load(CACHE / 'keep.npy')
if len(keep) != len(src.data.polygons):
    raise SystemExit('SHELL keep.npy does not match the source')

closed = src.copy()
closed.data = src.data.copy()
closed.name = closed.data.name = 'closed'
bpy.context.scene.collection.objects.link(closed)
closed.data.attributes.new('keep', 'INT', 'FACE').data.foreach_set('value', keep.astype(np.int32))
bm = bmesh.new()
bm.from_mesh(closed.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)     # one surface, not split along UV seams
bm.to_mesh(closed.data)
bm.free()

bm = bmesh.new()
bm.from_mesh(src.data)
bm.faces.ensure_lookup_table()
bmesh.ops.delete(bm, geom=[f for f, k in zip(bm.faces, keep) if not k], context='FACES')
bm.to_mesh(src.data)
bm.free()
co = np.empty(len(src.data.vertices) * 3, np.float32)
src.data.vertices.foreach_get('co', co)
co = co.reshape(-1, 3)
collar = co[co[:, 2] > co[:, 2].max() - 0.15]
centre = np.array([(collar[:, 0].min() + collar[:, 0].max()) / 2, (collar[:, 1].min() + collar[:, 1].max()) / 2, 0.0])
place = Matrix.Scale(SCALE, 4) @ Matrix.Translation(-centre)
src.data.transform(place)
closed.data.transform(place)
src.name = src.data.name = 'high'

for obj in (src, closed):
    co = np.empty(len(obj.data.vertices) * 3, np.float32)
    obj.data.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    print(f'SHELL {obj.name}: {len(obj.data.polygons)} triangles, bounds (m) {co.min(0).round(3)} {co.max(0).round(3)}')
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(CACHE / 'shell.blend'), compress=False)
