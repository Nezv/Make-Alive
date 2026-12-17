"""Background Blender: the Tripo zombie at human size, off its disc (P318, Wave Four).

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1
        --python tools/P035_ZombieLook_WaveFour/prep.py

Reads library/references/zombie.glb (only reads). Writes work/gated/zombie_w4/cache/prep.blend: `high` (5M triangles,
textured, the bake source) and `work` (300k, what legs.py builds on).
"""
from pathlib import Path

import bmesh
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / 'work/gated/zombie_w4/cache'
SCALE = 7.5             # model units to metres: a 23 cm head

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(ROOT / 'library/references/zombie.glb'))
high = next(o for o in bpy.data.objects if o.type == 'MESH')
world = high.matrix_world.copy()
high.parent = None
high.data.transform(world)
high.matrix_world.identity()

co = np.empty(len(high.data.vertices) * 3, np.float32)
high.data.vertices.foreach_get('co', co)
co = co.reshape(-1, 3)
rim = (np.hypot(co[:, 0], co[:, 1]) > 0.062) & (co[:, 2] < 0.015)      # only the disc reaches this far out this low
top = float(co[rim, 2].max())
print(f'PREP disc top {top * SCALE:.3f} m')

bm = bmesh.new()
bm.from_mesh(high.data)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < top + 0.0008], context='VERTS')
bm.to_mesh(high.data)
bm.free()
high.data.transform(__import__('mathutils').Matrix.Scale(SCALE, 4))
high.name = 'high'

work = high.copy()
work.data = high.data.copy()
work.name = 'work'
bpy.context.scene.collection.objects.link(work)
bm = bmesh.new()                                           # one surface, not split along UV seams
bm.from_mesh(work.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
bm.to_mesh(work.data)
bm.free()
mod = work.modifiers.new('decimate', 'DECIMATE')
mod.ratio = 300000 / len(work.data.polygons)
bpy.context.view_layer.objects.active = work
bpy.ops.object.modifier_apply(modifier=mod.name)

bm = bmesh.new()
bm.from_mesh(work.data)
edges = [e for e in bm.edges if e.is_boundary]
seen, loops = set(), []
for e in edges:
    if e in seen:
        continue
    stack, loop = [e], []
    seen.add(e)
    while stack:
        a = stack.pop()
        loop.append(a)
        for v in a.verts:
            for b in v.link_edges:
                if b.is_boundary and b not in seen:
                    seen.add(b)
                    stack.append(b)
    pts = np.array([v.co[:] for a in loop for v in a.verts])
    loops.append((len(loop), pts.mean(0).round(3).tolist(), np.ptp(pts, axis=0).round(3).tolist()))
bm.free()
print(f'PREP work {len(work.data.polygons)} triangles, {len(loops)} open loops: {sorted(loops, reverse=True)[:6]}')
co = np.array([v.co[:] for v in work.data.vertices])
print('PREP bounds', co.min(0).round(3), co.max(0).round(3))
print('PREP images', [(i.name, tuple(i.size)) for i in bpy.data.images if i.size[0]])
CACHE.mkdir(parents=True, exist_ok=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(CACHE / 'prep.blend'), compress=False)
