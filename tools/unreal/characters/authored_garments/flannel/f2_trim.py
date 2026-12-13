"""Flannel stage 2 (Blender -b): shell -> trimmed shirt body with exact hem, cuff and neckline boundaries.
Env: SEX, OUT. Reads <OUT>/shell_<SEX>.blend, writes <OUT>/jersey_<SEX>.blend (object 'jersey', props 'meta' with loops)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import pkit
from pkit import ArmGeo, Body, boundary_loops, smoothstep, taubin, vert_adj

sex = os.environ.get("SEX", "F")
OUT = os.path.abspath(os.environ["OUT"])
CUFF_H = 0.062
body = Body(sex)
ag = ArmGeo(body.j)
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, f"shell_{sex}.blend"))
ob = bpy.data.objects["shell"]
meta = json.loads(ob["meta"])
HEM0 = meta["hem0"]
CUFF_END = meta["cuff_end"]
neck_c = np.array(meta["neck_c"])
SLEEVE_END = CUFF_END + CUFF_H          # the jersey ends this far short of the wrist joint, along the forearm
meta.update(cuff_h=CUFF_H, sleeve_end=SLEEVE_END)

bm = bmesh.new()
bm.from_mesh(ob.data)
bvh0 = BVHTree.FromBMesh(bm)

# 1. planar cuts: the sleeves' ends, then the hem
for side in (1, -1):
    fa = ag.fa * np.array([side, 1, 1])
    wr = ag.hand * np.array([side, 1, 1])
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector(wr - fa * SLEEVE_END), plane_no=Vector(fa))
geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector((0, 0, HEM0)), plane_no=Vector((0, 0, 1)))
bm.faces.ensure_lookup_table()
dele = []
for f in bm.faces:
    c = np.array(f.calc_center_median()[:])
    if c[2] < HEM0 - 1e-6:
        dele.append(f)
        continue
    for side in (1, -1):
        if c[0] * side <= 0:
            continue
        Q = ag.mir(c, side)
        d = Q - ag.hand
        along = d @ ag.fa
        perp = np.linalg.norm(d - along * ag.fa)
        if along > -SLEEVE_END + 1e-6 and perp < 0.10:
            dele.append(f)
            break
bmesh.ops.delete(bm, geom=dele, context="FACES")


# the yoke: a straight seam across the back (z = ZY) and a shoulder seam (y = YS) so the plaid can change direction on a real edge
nz = float(neck_c[2])
fc = body.fco
dxy = np.hypot(fc[:, 0], fc[:, 1] - neck_c[1])
ring = fc[(abs(fc[:, 2] - (nz + 0.040)) < 0.008) & (dxy < 0.085)]      # the neck's own skin, not the shell
print("neck ring pts", len(ring))
GAP = 0.010
A = float(abs(ring[:, 0]).max()) + GAP
B = float((ring[:, 1].max() - ring[:, 1].min()) / 2) + GAP
CY = float((ring[:, 1].max() + ring[:, 1].min()) / 2)
print("neck ellipse", A, B, CY)
ZY = nz - 0.105
YS = CY + 0.012
meta.update(zy=ZY, ys=YS)
for co_, no_ in ((Vector((0, 0, ZY)), Vector((0, 0, 1))), (Vector((0, YS, 0)), Vector((0, 1, 0)))):
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co_, plane_no=no_)
bm.faces.ensure_lookup_table()
# 2. the neck: the ellipse round the neck's cross-section
nz = float(neck_c[2])
dele = [f for f in bm.faces if f.calc_center_median().z > nz + 0.02]
bmesh.ops.delete(bm, geom=dele, context="FACES")
bm.faces.ensure_lookup_table()
hit = bvh0.ray_cast(Vector((0, CY - B, nz + 0.3)), Vector((0, 0, -1)))
ZF = hit[0].z
meta.update(ellipse=[A, B, CY], zf=ZF)
dele = []
for f in bm.faces:
    c = f.calc_center_median()
    d = np.array([c.x / A, (c.y - CY) / B])
    if d @ d < 1.0 and c.z > nz - 0.11:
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

# 3. snap the neckline to the ellipse
loops = boundary_loops(bm)
print("loops", [len(l) for l in loops])


def classify(loop):
    P = np.array([bm.verts[i].co[:] for i in loop])
    c = P.mean(0)
    if len(loop) > 30 and np.allclose(P[:, 2], HEM0, atol=1e-4):
        return "hem"
    if c[2] > nz - 0.15 and abs(c[0]) < 0.05:
        return "neck"
    return "cuff_l" if c[0] > 0 else "cuff_r"


names = {}
for l in loops:
    names[classify(l)] = l
print("classified", {k: len(v) for k, v in names.items()})
for i in names["neck"]:
    v = bm.verts[i]
    d = np.array([v.co.x, v.co.y - CY])
    s = 1.0 / np.sqrt((d[0] / A) ** 2 + (d[1] / B) ** 2)
    x, y = d * s
    hit = bvh0.ray_cast(Vector((x, y + CY, nz + 0.3)), Vector((0, 0, -1)))
    if hit[0] is not None:
        v.co = Vector((x, y + CY, hit[0].z))

# 4. the shirt tail: the hem rises at the sides
hem_ids = names["hem"]
xmax = max(abs(bm.verts[i].co.x) for i in hem_ids)
RAISE, REACH = 0.062, 0.12
for v in bm.verts:
    z = v.co.z
    if z < HEM0 + REACH and abs(v.co.x) < xmax * 1.2 and v.co.z > HEM0 - 1e-6 and abs(v.co.x) < 0.3 and v.co.y > -0.3:
        # only the torso: the sleeves are far out in x at this height
        if abs(v.co.x) > xmax * 1.05:
            continue
        r = abs(v.co.x) / xmax
        w = 1.0 - smoothstep(HEM0, HEM0 + REACH, z)
        v.co.z = z + RAISE * smoothstep(0.30, 0.95, r) * w
bm.normal_update()


# face attributes: 'side' (0 torso, 1 left sleeve, 2 right sleeve, from the nearest skin point) and 'yoke'
kd_b = KDTree(len(body.fco))
for i_, p_ in enumerate(body.fco):
    kd_b.insert(p_, i_)
kd_b.balance()
arm_lab = np.zeros(len(body.fco), np.int8)
arm_lab[:body.n][body.arm_l] = 1
arm_lab[:body.n][body.arm_r] = 2
side_l = bm.faces.layers.int.new("side")
yoke_l = bm.faces.layers.int.new("yoke")
for f in bm.faces:
    c = f.calc_center_median()
    sd_ = int(arm_lab[kd_b.find(c)[1]])
    f[side_l] = sd_
    f[yoke_l] = 1 if (sd_ == 0 and c.z > ZY and c.y > YS) else 0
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
loops_out = {k: [int(i) for i in v] for k, v in names.items()}
bm.free()
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
jo = bpy.data.objects.new("jersey", me)
bpy.context.collection.objects.link(jo)
meta["loops"] = loops_out
meta["raise"] = RAISE
jo["meta"] = json.dumps(meta)
for p in me.polygons:
    p.use_smooth = True
print("jersey", len(me.vertices), len(me.polygons), {kk: sum(1 for p in me.polygons if len(p.vertices) == kk) for kk in (3, 4, 5, 6)})
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"jersey_{sex}.blend"))
