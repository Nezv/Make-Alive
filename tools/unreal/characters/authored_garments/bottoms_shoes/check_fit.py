"""P163 gate: does each bottom meet the boots and the sneakers at the ankle without poke-through? (inside Blender, rest pose, LOD0, both feet)

  blender -b --python check_fit.py -- <F|M> -> library/gated/S127/work/fit_<sex>.json (and printed)

For each garment x footwear pair, two numbers (metres):
  cloth_in_shoe  : the deepest a garment vertex lies inside the shoe's surface (the cloth sunk into the upper), among garment vertices
                   below the shoe's collar (for leggings, which are tucked in, the reverse: how far they stand OUT of the upper)
  shoe_out_cloth : the farthest a shoe vertex above the garment's hem stands outside the cloth (the collar poking through the trouser leg)
A trouser leg must show cloth_in_shoe <= 1 mm and shoe_out_cloth <= 0 (nothing outside); leggings must show no cloth outside the upper (<= 1 mm).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "lower"))
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import kit

SEX = kit.args()[0]
ROOT = kit.ROOT
GARM = {"cargo": ("cargo_trousers", f"cargo_{SEX}_master.blend", f"SKM_cargo_{SEX}_LOD0")}
if SEX == "F":
    GARM["leggings"] = ("leggings_skirt", "leggings_F_master.blend", "SKM_leggings_F_LOD0")
    GARM["skirt"] = ("leggings_skirt", "skirt_F_master.blend", "SKM_skirt_F_LOD0")
SHOES = {"boots": ("boots", f"boots_{SEX}_master.blend", f"SKM_boots_{SEX}_LOD0"), "sneakers": ("sneakers", f"sneakers_{SEX}_master.blend", f"SKM_sneakers_{SEX}_LOD0")}


def load(kind):
    folder, blend, obj = kind
    p = os.path.join(kit.OUT_ASSETS, folder, blend)
    with bpy.data.libraries.load(p) as (src, dst):
        dst.meshes = [n for n in src.meshes if n == obj]
    me = dst.meshes[0]
    V = np.array([v.co[:] for v in me.vertices])
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces[:])   # n-gons give BVHTree inconsistent normals
    F = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return V, F, me


def axis_of(V, side):
    m = (V[:, 2] < 0.40) & (V[:, 2] > 0.02) & (V[:, 0] * side > 0.0)
    return V[m, :2].mean(0)


out = {}
shoe_data = {k: load(v) for k, v in SHOES.items()}
for gk, gv in GARM.items():
    GV, GF, _ = load(gv)
    gtree = BVHTree.FromPolygons([tuple(v) for v in GV], GF)
    from collections import Counter
    from scipy.spatial import cKDTree
    ec = Counter()
    for f in GF:
        for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
            ec[(min(a, b), max(a, b))] += 1
    bnd = sorted({v for (a, b), c in ec.items() if c == 1 for v in (a, b)})        # open edges: hems, waist, belt loops' ends
    btree = cKDTree(GV[bnd]) if bnd else None
    for sk_, (SV, SF, SM) in shoe_data.items():
        stree = BVHTree.FromPolygons([tuple(v) for v in SV], SF)
        # shoe's vertex normals (outward) from face normals
        res = {}
        for side, name in ((1, "L"), (-1, "R")):
            # footwear of this side; the garment's leg of this side
            gm = GV[:, 0] * side > 0
            sm = SV[:, 0] * side > 0
            collar = float(SV[sm][:, 2].max())
            ring = SV[sm & (SV[:, 2] > collar - 0.03)]
            ax = ring[:, :2].mean(0)                      # the ankle axis: centre of the collar ring
            low = gm & (GV[:, 2] < 0.40)
            if not low.any():                              # the skirt ends above the shoes
                res[name] = {"n/a": "garment ends above the ankle"}
                continue
            hem = float(GV[low][:, 2].min())
            # (a) garment vertices low enough to meet the shoe
            zlim = collar - 0.015 if gk == 'leggings' else collar + 0.002      # leggings leave the opening at the rim itself
            idx = np.nonzero(gm & (GV[:, 2] < zlim) & (GV[:, 2] > 0.02))[0]
            worst_in, worst_out, wpos, inpos = 0.0, 0.0, None, None
            for i in idx:
                loc, nor, fi, dist = stree.find_nearest(Vector(GV[i].tolist()))
                if loc is None:
                    continue
                sgn = (Vector(GV[i].tolist()) - loc).dot(nor)      # >0: outside the shoe's surface
                if sgn < 0 and gk != "leggings":
                    if -sgn > worst_in:
                        worst_in, inpos = -sgn, [round(float(c), 3) for c in GV[i]]
                if gk == "leggings" and sgn > 0:
                    if sgn > worst_out:
                        worst_out, wpos = sgn, [round(float(c), 3) for c in GV[i]]
            # (b) shoe vertices that should be hidden under the garment (above its hem), outside the cloth?
            poke = 0.0
            ppos = None
            npoke = 0
            if gk != "leggings":
                for j in np.nonzero(sm & (SV[:, 2] > max(hem + 0.003, collar - 0.07)))[0]:   # the shaft, not the toe
                    loc, nor, fi, dist = gtree.find_nearest(Vector(SV[j].tolist()))
                    if loc is None:
                        continue
                    r = np.array([loc[0] - ax[0], loc[1] - ax[1], 0.0])
                    sgn = float(np.dot(np.array((Vector(SV[j].tolist()) - loc)[:]), r / max(np.linalg.norm(r), 1e-9)))
                    near_edge = btree is not None and btree.query([loc[0], loc[1], loc[2]])[0] < 0.015
                    if sgn > 0 and dist < 0.015 and not near_edge:      # only where the cloth actually lies on the shoe (not the uncovered instep)
                        if sgn > poke:
                            poke, ppos = sgn, [round(float(c), 3) for c in SV[j]]
                        npoke += 1
            res[name] = {"hem_z": round(hem, 4), "collar_z": round(collar, 4), "cloth_in_shoe_mm": round(worst_in * 1000, 2),
                         "leggings_out_of_upper_mm": round(worst_out * 1000, 2), "shoe_outside_cloth_mm": round(poke * 1000, 2), "shoe_verts_outside": npoke, "worst_legging_vertex": wpos, "worst_poke_at": ppos, "worst_in_at": inpos}
        out[f"{gk}+{sk_}"] = res
        print(f"{gk:9s}+{sk_:9s}", json.dumps(res))
op = os.path.join(ROOT, "library", "gated", "S127", "work", f"fit_{SEX}.json")
json.dump(out, open(op, "w"), indent=1)
