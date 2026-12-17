"""Background Blender: LOD0, the quad grid with the dress form cut off (P258, Wave Four).

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1
        --python tools/P258_Clothes_WaveFour/jacket/cut.py

Reads cache/retopo.blend. Every quad of the grid looks up, at its middle and near its four corners, whether the guide
surface under it is jacket (`keep`); quads that are mostly form go. What is left is cleaned to a plain surface, any hole
inside it is closed with rings of quads, and the rims (front, neck and hem in one, and the two cuffs) are straightened
along themselves and the two rows of quads behind them evened out, all kept on the guide surface. Writes
cache/cut.blend with `lod0`.
"""
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / 'work/gated/P258_jacket/cache'

bpy.ops.wm.open_mainfile(filepath=str(CACHE / 'retopo.blend'))
guide, quads = bpy.data.objects['guide'], bpy.data.objects['quads']

bg = bmesh.new()
bg.from_mesh(guide.data)
bg.faces.ensure_lookup_table()
keep_layer = bg.faces.layers.int['keep']
tree = BVHTree.FromBMesh(bg)
form = [f for f in bg.faces if not f[keep_layer]]
cloth = bmesh.new()                            # the guide's jacket part alone: the rims are kept on it
cloth.from_mesh(guide.data)
bmesh.ops.delete(cloth, geom=[f for f in cloth.faces if not f[cloth.faces.layers.int['keep']]], context='FACES')
on_cloth = BVHTree.FromBMesh(cloth)
cap = np.array([f.calc_center_median()[:] for f in form if f.calc_center_median().z < 0.1])
cuffs = [cap[cap[:, 0] * side > 0].mean(0) for side in (1, -1)]
print('CUT cuff discs at', [c.round(3).tolist() for c in cuffs])


def jacket_at(p):
    return bg.faces[tree.find_nearest(p)[2]][keep_layer]


bm = bmesh.new()
bm.from_mesh(quads.data)
off = []
for f in bm.faces:
    c = f.calc_center_median()
    votes = jacket_at(c) * 2 + sum(jacket_at(c.lerp(v.co, 0.7)) for v in f.verts)
    if votes < 3:
        off.append(f)
bmesh.ops.delete(bm, geom=off, context='FACES')
print(f'CUT {len(off)} quads on the form, {len(bm.faces)} left')


def rims(bm):
    """The open rims of a bmesh: (edges, centre, mean radius, length) each, longest first."""
    seen, out = set(), []
    for e in bm.edges:
        if not e.is_boundary or e.index in seen:
            continue
        stack, loop = [e], []
        seen.add(e.index)
        while stack:
            a = stack.pop()
            loop.append(a)
            for v in a.verts:
                for b in v.link_edges:
                    if b.is_boundary and b.index not in seen:
                        seen.add(b.index)
                        stack.append(b)
        p = np.array([v.co[:] for a in loop for v in a.verts])
        c = p.mean(0)
        out.append((loop, c, float(np.linalg.norm(p - c, axis=1).mean()), sum(a.calc_length() for a in loop)))
    bm.edges.index_update()
    return sorted(out, key=lambda r: -r[3])


def plain(bm):
    """No bow-tie vertices, no face hanging on by one edge or bridging by two, no specks."""
    for _ in range(12):
        bm.edges.index_update()
        bow = {f for v in bm.verts if not v.is_manifold
               and not (v.is_boundary and sum(e.is_boundary for e in v.link_edges) == 2) for f in v.link_faces}
        ears = set()
        for f in bm.faces:
            open_edges = [e for e in f.edges if e.is_boundary]
            if len(open_edges) >= 3 or (len(open_edges) == 2 and not set(open_edges[0].verts) & set(open_edges[1].verts)):
                ears.add(f)
        if not bow | ears:
            break
        bmesh.ops.delete(bm, geom=list(bow | ears), context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    seen, parts = set(), []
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
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    return sum(len(p) for p in parts[1:])


def relax(verts, passes, rim_only=False):
    """Taubin steps (in, then a little back out, so loops do not shrink): each vertex towards the middle of its
    neighbours, a rim vertex along its rim only; then back onto the guide (a rim vertex onto its jacket part)."""
    verts = list(verts)
    for k in range(2 * passes):
        moves = {}
        for v in verts:
            if v.is_boundary:
                nb = [e.other_vert(v).co for e in v.link_edges if e.is_boundary]
                if len(nb) != 2:
                    continue
            elif rim_only:
                continue
            else:
                nb = [e.other_vert(v).co for e in v.link_edges]
            moves[v] = v.co + (sum(nb, v.co * 0) / len(nb) - v.co) * (0.5 if k % 2 == 0 else -0.53)
        for v, p in moves.items():
            v.co = (on_cloth if v.is_boundary else tree).find_nearest(p)[0]


specks = plain(bm)
kept, filled, grown = [], 0, set()
found = rims(bm)
for loop, c, r, length in found:
    if loop is found[0][0] or any(np.linalg.norm(c - cc) < 0.05 for cc in cuffs):
        kept.append(length)
        continue
    face = bmesh.ops.holes_fill(bm, edges=loop, sides=0)['faces']
    rings = int(np.clip(r / (length / len(loop)) - 1, 0, 3)) if len(loop) > 6 else 0
    for _ in range(rings):                     # one ring of quads per quad-width of radius, at most three
        ring = bmesh.ops.inset_region(bm, faces=face, thickness=r / (rings + 1), depth=0.0)['faces']
        grown |= {v for f in ring for v in f.verts}
    grown |= {v for f in face for v in f.verts}
    grown |= set(bmesh.ops.poke(bm, faces=face)['verts'])
    filled += 1
relax([v for v in grown if v.is_valid], 6)
print(f'CUT {specks} speck faces dropped, {filled} holes closed, rims kept open (m): {[round(x, 3) for x in kept]}')
plain(bm)

rim = {v for v in bm.verts if v.is_boundary}
near = {e.other_vert(v) for v in rim for e in v.link_edges} - rim
near |= {e.other_vert(v) for v in near for e in v.link_edges} - rim
relax(rim, 12, rim_only=True)
relax(near, 6)
bm.normal_update()
flips = sum(f.normal.dot(bg.faces[tree.find_nearest(f.calc_center_median())[2]].normal) < 0 for f in bm.faces)
sides = np.bincount([min(len(f.verts), 5) for f in bm.faces], minlength=6)
tris = sum(len(f.verts) - 2 for f in bm.faces)
print(f'CUT lod0: {len(bm.faces)} faces ({sides[4]} quads, {sides[3]} triangles, {sides[5]} n-gons), {tris} triangles '
      f'when triangulated, {flips} faces against the guide, rims (m) {[round(x[3], 3) for x in rims(bm)]}, '
      f'euler {len(bm.verts) - len(bm.edges) + len(bm.faces)}')
low = bpy.data.objects.new('lod0', bpy.data.meshes.new('lod0'))
bm.to_mesh(low.data)
bm.free()
bg.free()
cloth.free()
for p in low.data.polygons:
    p.use_smooth = True
bpy.context.scene.collection.objects.link(low)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(CACHE / 'cut.blend'), compress=False)
