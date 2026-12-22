"""Background Blender: the visible mesh and the fitting grid, straight from the source (P258, Wave Four).

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1
        --python tools/P258_Clothes_WaveFour/garment/reduce.py          (P258_ITEM: items.py)

Reads cache/source.blend and segment.py's two flags. The source is scaled to metres and stood on its own (z up, front
towards -y, centred on the collar) and welded into one surface; the detail finer than a few millimetres (knit, zip teeth)
is smoothed off, since the normal map carries it and the triangles are better spent on folds; then quadric edge collapse
brings it down, which puts triangles where the cloth bends and keeps the silhouette and the edges. Writes
cache/reduce.blend:
  closed  the whole textured source surface: bake.py bakes from it
  lod0    the visible mesh: the item's `triangles`
  grid    the outside alone, light: fit.py works out the fit and the weights on it and carries them to the LODs
"""
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parent))
from items import CACHE, ITEM  # noqa: E402

GRID = 20000                # triangles of the fitting grid

bpy.ops.wm.open_mainfile(filepath=str(CACHE / 'source.blend'))
closed = bpy.data.objects['source']
closed.name = closed.data.name = 'closed'
me = closed.data
flags = {k: np.load(CACHE / f'{k}.npy') for k in ('keep', 'band')}
for k, f in flags.items():
    if len(f) != len(me.polygons):
        raise SystemExit(f'REDUCE {k}.npy does not match the source')
    me.attributes.new(k, 'INT', 'FACE').data.foreach_set('value', f.astype(np.int32))


def coords(me):
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    return co.reshape(-1, 3)


corner = np.empty(len(me.loops), np.int32)
me.loops.foreach_get('vertex_index', corner)
co = coords(me)[np.unique(corner.reshape(-1, 3)[flags['keep']])]
collar = co[co[:, 2] > co[:, 2].max() - 0.15]
centre = [(collar[:, 0].min() + collar[:, 0].max()) / 2, (collar[:, 1].min() + collar[:, 1].max()) / 2, 0.0]
me.transform(Matrix.Scale(ITEM['scale'], 4) @ Matrix.Translation([-c for c in centre]))
bm = bmesh.new()
bm.from_mesh(me)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)     # one surface, not split along UV seams
bm.to_mesh(me)
bm.free()


def taubin(me, passes):
    """Smoothing that keeps the volume; a vertex on an open edge listens to that edge only."""
    co = coords(me).astype(np.float64)
    ev = np.empty(len(me.edges) * 2, np.int64)
    me.edges.foreach_get('vertices', ev)
    ev = ev.reshape(-1, 2)
    fl = np.empty(len(me.loops), np.int64)
    me.loops.foreach_get('edge_index', fl)
    rim_edge = np.bincount(fl, minlength=len(ev)) == 1
    rim = np.zeros(len(co), bool)
    rim[ev[rim_edge].ravel()] = True
    src, dst, on = np.r_[ev[:, 0], ev[:, 1]], np.r_[ev[:, 1], ev[:, 0]], np.r_[rim_edge, rim_edge]
    ok = ~rim[src] | on
    src, dst = src[ok], dst[ok]
    count = np.maximum(np.bincount(src, minlength=len(co)), 1)
    for k in range(2 * passes):
        mean = np.stack([np.bincount(src, co[dst, d], len(co)) for d in range(3)], 1) / count[:, None]
        co += (0.5 if k % 2 == 0 else -0.53) * (mean - co)
    me.vertices.foreach_set('co', co.ravel())
    me.update()


def reduced(name, flag, target):
    obj = closed.copy()
    obj.data = closed.data.copy()
    obj.name = obj.data.name = name
    bpy.context.scene.collection.objects.link(obj)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    layer = bm.faces.layers.int[flag]
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not f[layer]], context='FACES')
    for uv in list(bm.loops.layers.uv):
        bm.loops.layers.uv.remove(uv)
    for _ in range(6):                                     # no vertex that joins two sheets by its tip only
        bow = {f for v in bm.verts if not v.is_manifold and
               not (v.is_boundary and sum(e.is_boundary for e in v.link_edges) == 2) for f in v.link_faces}
        if not bow:
            break
        bmesh.ops.delete(bm, geom=list(bow), context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.materials.clear()
    for a in ('keep', 'band', 'custom_normal', 'sharp_edge', 'sharp_face'):
        if a in obj.data.attributes:
            obj.data.attributes.remove(obj.data.attributes[a])
    start = len(obj.data.polygons)
    taubin(obj.data, 10)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for goal in (target * 6, target):                      # in two steps, evened out between them
        mod = obj.modifiers.new('reduce', 'DECIMATE')
        mod.use_collapse_triangulate = True
        mod.ratio = min(1.0, goal / len(obj.data.polygons))
        bpy.ops.object.modifier_apply(modifier=mod.name)
        if goal != target:
            taubin(obj.data, 3)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    seen, parts = set(), []
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        if f.index in seen:
            continue
        stack, part = [f], []
        seen.add(f.index)
        while stack:
            g = stack.pop()
            part.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        parts.append(part)
    parts.sort(key=len, reverse=True)
    bmesh.ops.delete(bm, geom=[f for p in parts[1:] for f in p], context='FACES')
    odd = sum(len(e.link_faces) > 2 for e in bm.edges)
    rim = sum(e.calc_length() for e in bm.edges if e.is_boundary)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.polygons.foreach_set('use_smooth', np.ones(len(obj.data.polygons), bool))
    print(f'REDUCE {name}: {start} -> {len(obj.data.polygons)} triangles, {len(obj.data.vertices)} vertices, open edges '
          f'{rim:.2f} m, {odd} non-manifold edges, {len(parts) - 1} loose pieces dropped')


reduced('lod0', 'band', ITEM['triangles'])
reduced('grid', 'keep', GRID)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(CACHE / 'reduce.blend'), compress=False)
