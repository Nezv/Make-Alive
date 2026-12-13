"""Stage 2 (Blender -b): shell -> trimmed jersey with exact hem, cuff and neckline boundaries (+ the henley's placket slit).
Env: GARMENT, SEX. Reads <WORK>/shell_<G>_<SEX>.blend, writes <WORK>/jersey_<G>_<SEX>.blend."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import hkit
from hkit import CFG, WORK, G, boundary_loops, taubin, vert_adj

sex = os.environ.get("SEX", "F")
bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, f"shell_{G}_{sex}.blend"))
ob = bpy.data.objects["shell"]
meta = json.loads(ob["meta"])
HEM_EDGE = meta["hem_z"]
HEM_Z = HEM_EDGE + CFG["hem_h"]          # the hem band hangs from this seam down to the hem edge
long_sleeve = meta["long"]
ua, fa = np.array(meta["ua"]), np.array(meta["fa"])
upl, lol = np.array(meta["upperarm"]), np.array(meta["lowerarm"])
neck_c = np.array(meta["neck_c"])
SLEEVE_T, CUFF_T = meta["sleeve_t"] - CFG["end_h"], meta["cuff_t"] - CFG["end_h"]   # the seam; the band runs on to the old end
meta.update(hem_edge=HEM_EDGE, hem_z=HEM_Z, seam_sleeve=SLEEVE_T, seam_cuff=CUFF_T)

bm = bmesh.new()
bm.from_mesh(ob.data)
bvh0 = BVHTree.FromBMesh(bm)


def cut_plane_for(side):
    if long_sleeve:
        a = fa * np.array([side, 1, 1])
        return lol * np.array([side, 1, 1]) + a * CUFF_T, a, lol * np.array([side, 1, 1]), a
    a = ua * np.array([side, 1, 1])
    return upl * np.array([side, 1, 1]) + a * SLEEVE_T, a, upl * np.array([side, 1, 1]), a


def beyond(c, side):
    co, a, p0, _ = cut_plane_for(side)
    d = c - co
    t = d @ a
    # distance from the cut axis, so only the arm itself is considered
    rel = c - p0
    perp = np.linalg.norm(rel - (rel @ a) * a)
    return t > 0 and perp < 0.12 and c[0] * side > 0


for side in (1, -1):
    co, a, _, _ = cut_plane_for(side)
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector(co), plane_no=Vector(a))
geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector((0, 0, HEM_Z)), plane_no=Vector((0, 0, 1)))
bm.faces.ensure_lookup_table()
dele = []
for f in bm.faces:
    c = np.array(f.calc_center_median()[:])
    if c[2] < HEM_Z:
        dele.append(f)
        continue
    for side in (1, -1):
        if beyond(c, side):
            dele.append(f)
            break
bmesh.ops.delete(bm, geom=dele, context="FACES")

# neckline: an ellipse around the neck's cross-section; deeper in front than behind
nz = float(neck_c[2])
ring = np.array([v.co[:] for v in bm.verts if nz + 0.025 < v.co.z < nz + 0.045 and abs(v.co.x) < 0.075])   # the neck wall above the shoulders
RIB = CFG["rib_w"]
A_open = float(abs(ring[:, 0]).max()) + CFG["neck_gap_side"]
Bh = float((ring[:, 1].max() - ring[:, 1].min()) / 2)
CY = float((ring[:, 1].max() + ring[:, 1].min()) / 2)
BF_open = Bh + CFG["neck_gap_front"]          # front half-depth (y < CY)
BB_open = Bh + CFG["neck_gap_back"]
A, BF, BB = A_open + RIB, BF_open + RIB, BB_open + RIB       # the seam, where the rib band joins the body
meta["ellipse_open"] = [A_open, BF_open, BB_open, CY]
print("neck ellipse", A, BF, BB, CY)
meta["ellipse"] = [A, BF, BB, CY]


def Bof(y):
    return BF if y < CY else BB


hit = bvh0.ray_cast(Vector((0, CY - BF, nz + 0.3)), Vector((0, 0, -1)))
ZF = hit[0].z
meta["zf"] = ZF
G0, G1 = 0.034, 0.054            # half-gap of the open zip at the neck and at the waistband seam
SL = (G1 - G0) / (ZF - HEM_Z)
meta["slit"] = [G0, SL, ZF]
for sgn in (1, -1):
    nrm = Vector((sgn, 0, SL))
    co = Vector((sgn * G0, 0, ZF))
    sel_f = [f for f in bm.faces if f.calc_center_median().y < CY - 0.02 and abs(f.calc_center_median().x) < 0.09
             and HEM_Z - 0.03 < f.calc_center_median().z < ZF + 0.04]
    sel_e = list({e for f in sel_f for e in f.edges})
    sel_v = list({v for f in sel_f for v in f.verts})
    bmesh.ops.bisect_plane(bm, geom=sel_v + sel_e + sel_f, plane_co=co, plane_no=nrm)
bm.faces.ensure_lookup_table()
dele = []
for f in bm.faces:
    c = f.calc_center_median()
    d = np.array([c.x / A, (c.y - CY) / Bof(c.y)])
    inside = d @ d < 1.0 and c.z > nz - 0.13
    wedge = c.y < CY - 0.01 and c.z < ZF + 0.03 and abs(c.x) < G0 + SL * (ZF - c.z) + 1e-6
    if inside or wedge:
        dele.append(f)
bmesh.ops.delete(bm, geom=dele, context="FACES")
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
bm.faces.ensure_lookup_table()
seen = set()
islands = []
for f in bm.faces:
    if f.index in seen:
        continue
    stack = [f]
    seen.add(f.index)
    isl = []
    while stack:
        a_ = stack.pop()
        isl.append(a_)
        for e in a_.edges:
            for b_ in e.link_faces:
                if b_.index not in seen:
                    seen.add(b_.index)
                    stack.append(b_)
    islands.append(isl)
islands.sort(key=len, reverse=True)
for isl in islands[1:]:
    bmesh.ops.delete(bm, geom=isl, context="FACES")
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()

loops = boundary_loops(bm)
print("loops", [len(l) for l in loops])


def on_slit(co):
    if co.y > CY - 0.005 or co.z > ZF + 0.004:
        return False
    for sgn in (1, -1):
        if abs(sgn * co.x + SL * co.z - (G0 + SL * ZF)) / np.sqrt(1 + SL * SL) < 2e-4:
            return True
    return False


lab = {}
for i in sum(loops, []):
    co_ = bm.verts[i].co
    if abs(co_.z - HEM_Z) < 2e-4:
        lab[i] = "hem"
    elif on_slit(co_):
        lab[i] = "slit"
    elif co_.z > nz - 0.15 and abs(co_.x) < 0.2 and (co_.x / A) ** 2 + ((co_.y - CY) / Bof(co_.y)) ** 2 < 1.6:
        lab[i] = "neck"
    else:
        lab[i] = "cuff_l" if co_.x > 0 else "cuff_r"
big = [l for l in loops if len(l) > 60 and any(lab[i] != "cuff_l" and lab[i] != "cuff_r" for i in l)]
cuffs = {}
for l in loops:
    if all(lab[i].startswith("cuff") for i in l):
        cuffs[lab[l[0]]] = l
print("loops", [len(l) for l in loops], "labels", {k: sum(1 for v in lab.values() if v == k) for k in set(lab.values())})
for i, l_ in lab.items():
    pass
mainloop = max(loops, key=len)
neck = [i for i in mainloop if lab[i] == "neck"]
for i in neck:
    v = bm.verts[i]
    d = np.array([v.co.x, v.co.y - CY])
    s_ = 1.0 / np.sqrt((d[0] / A) ** 2 + (d[1] / Bof(v.co.y)) ** 2)
    x, y = d * s_
    hit = bvh0.ray_cast(Vector((x, y + CY, nz + 0.3)), Vector((0, 0, -1)))
    if hit[0] is not None:
        v.co = Vector((x, y + CY, hit[0].z))
adj = vert_adj(bm)
co = np.array([v.co[:] for v in bm.verts])
fixed = np.zeros(len(co), bool)
for l in loops:
    fixed[l] = True
co2 = taubin(co, adj, fixed, iters=5)
for i, v in enumerate(bm.verts):
    v.co = Vector(co2[i])
me = bpy.data.meshes.new("jersey")
bm.to_mesh(me)
meta["main"] = [int(i) for i in mainloop]
meta["lab"] = {str(k): v for k, v in lab.items()}
meta["loops"] = {kk: [int(i) for i in v] for kk, v in cuffs.items()}
bm.free()
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
jo = bpy.data.objects.new("jersey", me)
bpy.context.collection.objects.link(jo)
jo["meta"] = json.dumps(meta)
for p in me.polygons:
    p.use_smooth = True
print("jersey", len(me.vertices), len(me.polygons), {kk: sum(1 for p in me.polygons if len(p.vertices) == kk) for kk in (3, 4, 5, 6)})
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f"jersey_{G}_{sex}.blend"))
