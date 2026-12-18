"""Background Blender: the quad grid LOD0 is cut from (P258, Wave Four).

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1
        --python tools/P258_Clothes_WaveFour/garment/retopo.py -- [quads=16000]

Reads cache/shell.blend. The grid is laid over the closed surface, form included: on the open jacket alone QuadriFlow
folds over wherever the cut edge is thinner than a quad (the zipper's turned edges) and closes the cuffs. The 4.9M
triangles are reduced to GUIDE (quadric edge collapse, which keeps the shape and the `keep` attribute), then smoothed
(Taubin, which keeps the volume) until only folds a 1 cm grid can carry are left; zipper teeth, stitches and knit go to
the normal map instead. QuadriFlow then lays an even quad grid over it. Writes cache/retopo.blend with `guide` and
`quads` added; cut.py takes the form off it.
"""
import sys
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from items import CACHE, ITEM  # noqa: E402
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
QUADS = int(args[0]) if args else ITEM['quads']   # over the whole closed surface; what goes is cut off in cut.py
GUIDE = ITEM['guide']
SMOOTH = 24                                   # Taubin passes on the guide (about 3 mm edges)

bpy.ops.wm.open_mainfile(filepath=str(CACHE / 'shell.blend'))
scene = bpy.context.scene
closed = bpy.data.objects['closed']


def select(active):
    bpy.ops.object.select_all(action='DESELECT')
    active.select_set(True)
    bpy.context.view_layer.objects.active = active


def report(obj, tag):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    sides = np.bincount([min(len(f.verts), 5) for f in bm.faces], minlength=6)
    print(f'RETOPO {tag}: {len(bm.faces)} faces (tris {sides[3]}, quads {sides[4]}, more {sides[5]}), '
          f'{sum(e.is_boundary for e in bm.edges)} open edges, {sum(len(e.link_faces) > 2 for e in bm.edges)} '
          f'non-manifold edges, euler {len(bm.verts) - len(bm.edges) + len(bm.faces)}')
    bm.free()


def clean(obj):
    """QuadriFlow refuses edges under 0.1 mm, loose edges and any non-manifold or miswound spot: weld the slivers, then
    cut out the few faces round any vertex that is still not a plain disc or a plain rim."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=3e-4)
    for _ in range(8):
        bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context='EDGES')
        bad = [v for v in bm.verts if not v.is_manifold                 # bmesh calls every rim vertex non-manifold
               and not (v.is_boundary and sum(e.is_boundary for e in v.link_edges) == 2)]
        bad += [v for e in bm.edges if len(e.link_faces) > 2 for v in e.verts]
        bad += [v for e in bm.edges if len(e.link_loops) == 2 and e.link_loops[0].vert is e.link_loops[1].vert
                for v in e.verts]                              # two faces wound against each other (a weld across a fold)
        if not bad:
            break
        bmesh.ops.delete(bm, geom=list({f for v in bad for f in v.link_faces}), context='FACES')
        bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context='EDGES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    short = sum(e.calc_length() < 1.5e-4 for e in bm.edges)
    print(f'RETOPO clean: {len(bad)} bad vertices left, {short} edges under 0.15 mm')
    bm.to_mesh(obj.data)
    bm.free()


guide = closed.copy()
guide.data = closed.data.copy()
guide.name = guide.data.name = 'guide'
scene.collection.objects.link(guide)
if ITEM.get('voxel'):                          # close channels narrower than a voxel (a zip); the face attribute
    remesh = guide.modifiers.new('remesh', 'REMESH')   # `keep` is lost and comes back from the nearest face that
    remesh.mode, remesh.voxel_size = 'VOXEL', ITEM['voxel']  # faces the same way
    select(guide)
    t = time.time()
    bpy.ops.object.modifier_apply(modifier=remesh.name)
    report(guide, f'guide remeshed in {ITEM["voxel"] * 1000:.0f} mm voxels ({time.time() - t:.0f} s)')
mod = guide.modifiers.new('decimate', 'DECIMATE')
mod.ratio = GUIDE / len(guide.data.polygons)
select(guide)
t = time.time()
bpy.ops.object.modifier_apply(modifier=mod.name)
report(guide, f'guide decimated ({time.time() - t:.0f} s)')
clean(guide)

# Taubin smoothing: inner vertices towards their ring, rim vertices (where clean cut a hole) along their rim only
me = guide.data
n = len(me.vertices)
co = np.empty(n * 3)
me.vertices.foreach_get('co', co)
co = co.reshape(-1, 3)
ev = np.empty(len(me.edges) * 2, np.int64)
me.edges.foreach_get('vertices', ev)
ev = ev.reshape(-1, 2)
fl = np.empty(len(me.loops), np.int64)
me.loops.foreach_get('edge_index', fl)
rim_edge = np.bincount(fl, minlength=len(ev)) == 1
rim_vert = np.zeros(n, bool)
rim_vert[ev[rim_edge].ravel()] = True
src = np.concatenate([ev[:, 0], ev[:, 1]])
dst = np.concatenate([ev[:, 1], ev[:, 0]])
ok = np.where(rim_vert[src], np.concatenate([rim_edge, rim_edge]), True)   # a rim vertex listens to the rim only
src, dst = src[ok], dst[ok]
count = np.bincount(src, minlength=n).astype(float)


def laplace(p):
    acc = np.zeros_like(p)
    for k in range(3):
        acc[:, k] = np.bincount(src, weights=p[dst, k], minlength=n)
    return acc / np.maximum(count, 1)[:, None] - p


start = co.copy()
for _ in range(SMOOTH):
    co += 0.5 * laplace(co)
    co -= 0.53 * laplace(co)
me.vertices.foreach_set('co', co.ravel())
me.update()
print(f'RETOPO guide smoothed: mean shift {np.linalg.norm(co - start, axis=1).mean() * 1000:.2f} mm, '
      f'max {np.linalg.norm(co - start, axis=1).max() * 1000:.1f} mm')
clean(guide)
if ITEM.get('voxel'):
    source = bmesh.new()
    source.from_mesh(closed.data)
    source.faces.ensure_lookup_table()
    side = source.faces.layers.int['keep']
    found = BVHTree.FromBMesh(source)
    keep = np.zeros(len(me.polygons), np.int32)
    for poly in me.polygons:
        near = [h for h in found.find_nearest_range(poly.center, ITEM['voxel'] * 2) if h[1].dot(poly.normal) > 0.3]
        hit = min(near, key=lambda h: h[3]) if near else found.find_nearest(poly.center)
        keep[poly.index] = source.faces[hit[2]][side]
    source.free()
    if 'keep' not in me.attributes:
        me.attributes.new('keep', 'INT', 'FACE')
    me.attributes['keep'].data.foreach_set('value', keep)
    print(f'RETOPO keep carried onto the remeshed guide: {keep.mean() * 100:.0f} % of its faces')
report(guide, 'guide')

low = guide.copy()
low.data = guide.data.copy()
low.name = low.data.name = 'quads'
scene.collection.objects.link(low)
select(low)
t = time.time()
result = bpy.ops.object.quadriflow_remesh(target_faces=QUADS, use_preserve_boundary=False, use_preserve_sharp=False,
                                          use_mesh_symmetry=False, smooth_normals=False, seed=0, mode='FACES')
print('RETOPO quadriflow', result, f'{time.time() - t:.0f} s')
if 'FINISHED' not in result:
    bpy.ops.wm.save_as_mainfile(filepath=str(CACHE / 'retopo_failed.blend'), compress=False)
    raise SystemExit('RETOPO QuadriFlow refused the guide')
report(low, 'quads')
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(CACHE / 'retopo.blend'), compress=False)
