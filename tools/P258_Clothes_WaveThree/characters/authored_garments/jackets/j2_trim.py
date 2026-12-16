"""Jacket stage 2 (Blender -b): shell -> trimmed jacket body: hem, sleeve ends, open front, neck opening; kept clear of the inner layers.
Env: JACKET, SEX. Reads <WORK>/<ANAME>_shell_<SEX>.blend, writes <WORK>/<ANAME>_body_<SEX>.blend (object 'body', props 'meta' with loops)."""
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

import jkit
from jkit import ArmGeo, Body, boundary_loops, smoothstep, taubin, vert_adj, CFG, WORK, ANAME, inner_union, push_clear

sex = os.environ.get("SEX", "F")
CUFF_END, CUFF_H = 0.004, (0.046 if os.environ.get("JACKET") == "work" else 0.040)
body = Body(sex)
ag = ArmGeo(body.j)
inner, _parts = inner_union(sex)
bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, f"{ANAME}_shell_{sex}.blend"))
ob = bpy.data.objects["shell"]
meta = json.loads(ob["meta"])
HEM0 = meta["hem0"]
neck_c = np.array(meta["neck_c"])
SLEEVE_END = CUFF_END + CUFF_H
meta.update(cuff_h=CUFF_H, cuff_end=CUFF_END, sleeve_end=SLEEVE_END)

bm = bmesh.new()
bm.from_mesh(ob.data)
bvh0 = BVHTree.FromBMesh(bm)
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

# yoke seam planes (a stitched shoulder panel across the back and a shoulder seam)
nz = float(neck_c[2])
fc = body.fco
dxy = np.hypot(fc[:, 0], fc[:, 1] - neck_c[1])
ring = fc[(abs(fc[:, 2] - (nz + 0.040)) < 0.008) & (dxy < 0.085)]
GAP = CFG["collar_gap"]
A = float(abs(ring[:, 0]).max()) + GAP
B = float((ring[:, 1].max() - ring[:, 1].min()) / 2) + GAP
CY = float((ring[:, 1].max() + ring[:, 1].min()) / 2)
ZY = nz - 0.105
YS = CY + 0.012
meta.update(zy=ZY, ys=YS)
Z_TOP_OPEN = nz - 0.10
G_TOP, G_BOT = A, CFG["open_half_bot"]
SL = (G_BOT - G_TOP) / (HEM0 - Z_TOP_OPEN)           # d|x|/dz along the front edge


def g_of(z):
    return G_TOP + SL * (z - Z_TOP_OPEN)


for co_, no_ in ((Vector((0, 0, ZY)), Vector((0, 0, 1))), (Vector((0, YS, 0)), Vector((0, 1, 0)))):
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co_, plane_no=no_)
# the open front: two tilted planes, so the front edges are straight lines on the chest
for s in (1, -1):
    d_ = np.array([G_BOT - G_TOP, HEM0 - Z_TOP_OPEN])
    nrm = np.array([d_[1], -d_[0]]) / np.linalg.norm(d_)
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector((s * G_TOP, 0, Z_TOP_OPEN)), plane_no=Vector((s * nrm[0], 0, nrm[1])))
bm.faces.ensure_lookup_table()
dele = []
for f in bm.faces:
    c = f.calc_center_median()
    if c.z > nz + 0.02:
        dele.append(f)
    elif c.y < CY and abs(c.x) < g_of(c.z):
        dele.append(f)
bmesh.ops.delete(bm, geom=dele, context="FACES")
bm.faces.ensure_lookup_table()
hit = bvh0.ray_cast(Vector((0, CY - B, nz + 0.3)), Vector((0, 0, -1)))
ZF = hit[0].z
meta.update(ellipse=[A, B, CY], zf=ZF, g_top=G_TOP, g_bot=G_BOT, z_top_open=Z_TOP_OPEN)
dele = []
for f in bm.faces:
    c = f.calc_center_median()
    d = np.array([c.x / A, (c.y - CY) / B])
    if d @ d < 1.0 and c.z > nz - 0.11:
        dele.append(f)
bmesh.ops.delete(bm, geom=dele, context="FACES")
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
bm.faces.ensure_lookup_table()
seen, islands = set(), []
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
named = {}
for l in loops:
    P_ = np.array([bm.verts[i].co[:] for i in l])
    c = P_.mean(0)
    if len(l) > 150 or (c[2] > 1.0 and abs(c[0]) < 0.05):
        named["main"] = l
    else:
        named["cuff_l" if c[0] > 0 else "cuff_r"] = l
print("classified", {k: len(v) for k, v in named.items()})
# per-vertex edge kind: 1 hem, 2 front edge, 3 neck opening, 4 cuff
kind = np.zeros(len(bm.verts), np.int8)
for i in named["main"]:
    v = bm.verts[i]
    if abs(v.co.z - HEM0) < 2e-4:
        kind[i] = 1
    elif v.co.y < CY and v.co.z < nz and abs(abs(v.co.x) - g_of(v.co.z)) < 1.5e-3:
        kind[i] = 2
    else:
        kind[i] = 3
for k in ("cuff_l", "cuff_r"):
    for i in named[k]:
        kind[i] = 4
for i in np.nonzero(kind == 3)[0]:
    v = bm.verts[i]
    d = np.array([v.co.x, v.co.y - CY])
    s = 1.0 / np.sqrt((d[0] / A) ** 2 + (d[1] / B) ** 2)
    x, y = d * s
    h = bvh0.ray_cast(Vector((x, y + CY, nz + 0.3)), Vector((0, 0, -1)))
    if h[0] is not None:
        v.co = Vector((x, y + CY, h[0].z))
print("edge kinds", {k: int((kind == k).sum()) for k in (1, 2, 3, 4)})

# face attributes: 'side' (0 torso, 1 left sleeve, 2 right sleeve), 'yoke'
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
fixed = kind > 0
LEATHER = os.environ.get('JACKET') == 'leather'
co2 = taubin(co, adj, fixed, iters=(40 if LEATHER else 5))
for i, v in enumerate(bm.verts):
    v.co = Vector(co2[i])
bm.normal_update()
# keep every vertex 14.5 mm clear of the tee, henley, flannel and jeans
Pn = np.array([v.co[:] for v in bm.verts])
Nn = np.array([v.normal[:] for v in bm.verts])
P2, dmin, nmoved = push_clear(Pn, Nn, inner, adj=adj, iters=6)
for i, v in enumerate(bm.verts):
    v.co = Vector(P2[i])
co3 = taubin(np.array([v.co[:] for v in bm.verts]), adj, fixed, iters=(12 if LEATHER else 2))
P3, dmin2, nmoved2 = push_clear(co3, Nn, inner, adj=adj, iters=4)
for i, v in enumerate(bm.verts):
    v.co = Vector(P3[i])
_pm = np.linalg.norm(P3 - Pn, axis=1)
for i in np.argsort(-_pm)[:6]:
    print("  big push", int(i), (_pm[i] * 1000).round(1), "mm at", Pn[i].round(3), "kind", int(kind[i]))
print("clearance push: min gap before %.1f mm, moved %d + %d verts, max push %.1f mm" % (dmin * 1000, nmoved, nmoved2, float(np.linalg.norm(P3 - Pn, axis=1).max() * 1000)))
me = bpy.data.meshes.new("body")
kl = bm.verts.layers.int.new("edgekind")
for i, v in enumerate(bm.verts):
    v[kl] = int(kind[i])
bm.to_mesh(me)
loops_out = {k: [int(i) for i in v] for k, v in named.items()}
bm.free()
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
jo = bpy.data.objects.new("body", me)
bpy.context.collection.objects.link(jo)
meta["loops"] = loops_out
jo["meta"] = json.dumps(meta)
for p in me.polygons:
    p.use_smooth = True
print("body", len(me.vertices), len(me.polygons))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f"{ANAME}_body_{sex}.blend"))
