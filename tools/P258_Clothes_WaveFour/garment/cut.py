"""Background Blender: LOD0, the quad grid with what segment.py drops cut off (P258, Wave Four).

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1
        --python tools/P258_Clothes_WaveFour/garment/cut.py

Reads cache/retopo.blend. Every quad of the grid looks up, at its middle and near its four corners, whether the guide
surface under it stays (`keep`); quads that are mostly over what goes, go. What is left is cleaned to a plain surface,
the rims the item calls its openings stay open (the jacket: its three longest, front, neck and hem in one, and the two
cuffs; the sweatshirt: the rims nearest the points it gives, the hem, the hood and the cuffs), any other hole (the
sweatshirt's pocket mouths, specks) is closed: with rings of quads, a slit with one strip of triangles, and the open rims are straightened
along themselves and the two rows of quads behind them evened out, all kept on the guide surface. Writes
cache/cut.blend with `lod0`.
"""
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from items import CACHE, ITEM  # noqa: E402

REACH = 0.008        # m: how far kept_at looks for a guide face facing the quad's way
SLIT = 0.25          # a hole rounder than this (4π area / length², 1 for a circle) gets rings of quads, a slit one strip

bpy.ops.wm.open_mainfile(filepath=str(CACHE / 'retopo.blend'))
guide, quads = bpy.data.objects['guide'], bpy.data.objects['quads']

bg = bmesh.new()
bg.from_mesh(guide.data)
bg.faces.ensure_lookup_table()
keep_layer = bg.faces.layers.int['keep']
tree = BVHTree.FromBMesh(bg)
cloth = bmesh.new()                            # the guide's kept part alone: the rims are kept on it
cloth.from_mesh(guide.data)
bmesh.ops.delete(cloth, geom=[f for f in cloth.faces if not f[cloth.faces.layers.int['keep']]], context='FACES')
on_cloth = BVHTree.FromBMesh(cloth)


def kept_at(p, facing):
    """Whether the guide under p stays: the nearest guide face that faces the same way as the quad (within REACH), so
    a quad over a zip's narrow channel reads the cloth beside it, not the channel's walls."""
    near = [h for h in tree.find_nearest_range(p, REACH) if h[1].dot(facing) > 0.3]
    hit = min(near, key=lambda h: h[3]) if near else tree.find_nearest(p)
    return bg.faces[hit[2]][keep_layer]


bm = bmesh.new()
bm.from_mesh(quads.data)
off = []
for f in bm.faces:
    c = f.calc_center_median()
    votes = kept_at(c, f.normal) * 2 + sum(kept_at(c.lerp(v.co, 0.7), f.normal) for v in f.verts)
    if votes < 3:
        off.append(f)
bmesh.ops.delete(bm, geom=off, context='FACES')
print(f'CUT {len(off)} quads over what goes, {len(bm.faces)} left')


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


def relax(verts, passes, rim_only=False, project=True):
    """Taubin steps (in, then a little back out, so loops do not shrink): each vertex towards the middle of its
    neighbours, a rim vertex along its rim only; then back onto the guide (a rim vertex onto its kept part), unless
    `project` is off (a closed hole: the guide under it is what was dropped, a pocket's insides, so it stays a membrane)."""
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
            v.co = (on_cloth if v.is_boundary else tree).find_nearest(p)[0] if project else p


specks = plain(bm)
kept, filled, slits, grown, edge = [], 0, 0, set(), set()
found = rims(bm)
print('CUT rims (m) at', [(round(length, 3), [round(x, 2) for x in c]) for _, c, _, length in found[:10]])
if 'openings' in ITEM:                         # the rim passing nearest each point
    near_point = [int(np.argmin([min((v.co - Vector(p)).length for e in loop for v in e.verts)
                                 for loop, _, _, _ in found])) for p in ITEM['openings']]
    if len(set(near_point)) != len(near_point):
        raise SystemExit(f'CUT two openings found the same rim: {near_point}')
    stay = set(near_point)
else:
    stay = set(range(ITEM['open_rims']))
for k, (loop, c, r, length) in enumerate(found):
    if k in stay:
        kept.append(length)
        continue
    edge |= {v for e in loop for v in e.verts}     # the hole's own rim stays where it is
    face = bmesh.ops.holes_fill(bm, edges=loop, sides=0)['faces']
    filled += 1
    if 4 * np.pi * sum(f.calc_area() for f in face) / length ** 2 < SLIT:   # a slit (a pocket's mouth): one strip
        bmesh.ops.triangulate(bm, faces=face, quad_method='BEAUTY', ngon_method='BEAUTY')
        slits += 1
        continue
    rings = int(np.clip(r / (length / len(loop)) - 1, 0, 3)) if len(loop) > 6 else 0
    for _ in range(rings):                     # one ring of quads per quad-width of radius, at most three
        ring = bmesh.ops.inset_region(bm, faces=face, thickness=r / (rings + 1), depth=0.0)['faces']
        grown |= {v for f in ring for v in f.verts}
    grown |= {v for f in face for v in f.verts}
    grown |= set(bmesh.ops.poke(bm, faces=face)['verts'])
relax([v for v in grown - edge if v.is_valid], 12, project=False)
print(f'CUT {specks} speck faces dropped, {filled} holes closed ({slits} slits), rims kept open (m): {[round(x, 3) for x in kept]}')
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
