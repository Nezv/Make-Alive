"""Flannel stage 1 (Blender -b): MetaHuman -> a smooth, closed, eased 'shell' of torso + whole arms to the wrist, remeshed to quads.
Env: SEX=F|M, OUT=<dir>, QUADS. Writes <OUT>/shell_<SEX>.blend (object 'shell', props 'meta')."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

import pkit
from pkit import Body, ArmGeo, smoothstep

sex = os.environ.get("SEX", "F")
QUADS = int(os.environ.get("QUADS", "4400"))
body = Body(sex)
j = body.j
fco = body.fco
n = body.n

pelvis_z = j["pelvis"][2]
HEM0 = pelvis_z - 0.14                    # lowest point of the shirt tail (front and back)
ag = ArmGeo(j)
CUFF_END = 0.008                          # the cuff's lower edge sits this far short of the wrist joint
WR_CUT = 0.022                            # the shell runs this far past the wrist joint
neck_c = j["neck_01"].copy()
MARG = 0.05


def beyond_wrist(P, side):
    Q = ag.mir(P, side)
    return (Q - ag.hand) @ ag.fa > WR_CUT


bm = bmesh.new()
verts = [bm.verts.new(p) for p in fco]
for f in body.ffaces:
    try:
        bm.faces.new([verts[i] for i in f])
    except ValueError:
        pass
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
bm.verts.ensure_lookup_table()
label = np.zeros(len(fco), np.int8)
label[:n][body.arm_l] = 1
label[:n][body.arm_r] = -1
kd = KDTree(len(fco))
for i, p in enumerate(fco):
    kd.insert(p, i)
kd.balance()
lab_of = lambda P: label[kd.find(P)[1]]

ZTOP = float(neck_c[2]) + 0.045
for side in (1, -1):
    fa = ag.fa * np.array([side, 1, 1])
    wr = ag.hand * np.array([side, 1, 1])
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector(wr + fa * WR_CUT), plane_no=Vector(fa))
for z in (HEM0 - MARG, ZTOP):
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector((0, 0, z)), plane_no=Vector((0, 0, 1)))
bm.verts.ensure_lookup_table()
dele = []
for f in bm.faces:
    c = np.array(f.calc_center_median()[:])
    lb = lab_of(c)
    if c[2] < HEM0 - MARG or c[2] > ZTOP:
        dele.append(f)
    elif lb != 0 and beyond_wrist(c, lb):
        dele.append(f)
bmesh.ops.delete(bm, geom=dele, context="FACES")
bm.faces.ensure_lookup_table()
# biggest island
seen = set()
islands = []
for f in bm.faces:
    if f.index in seen:
        continue
    stack = [f]
    seen.add(f.index)
    isl = []
    while stack:
        a = stack.pop()
        isl.append(a)
        for e in a.edges:
            for b in e.link_faces:
                if b.index not in seen:
                    seen.add(b.index)
                    stack.append(b)
    islands.append(isl)
islands.sort(key=len, reverse=True)
for isl in islands[1:]:
    bmesh.ops.delete(bm, geom=isl, context="FACES")
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
me = bpy.data.meshes.new("shell")
bm.to_mesh(me)
bm.free()
ob = bpy.data.objects.new("shell", me)
bpy.context.collection.objects.link(ob)
for o in list(bpy.data.objects):
    if o is not ob:
        bpy.data.objects.remove(o)
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
print("region", len(me.vertices), len(me.polygons))

# the smooth surface: Catmull-Clark on the coarse triangles
sub = ob.modifiers.new("sub", "SUBSURF")
sub.levels = 2
sub.render_levels = 2
bpy.ops.object.modifier_apply(modifier="sub")
print("subdivided", len(me.vertices))

# ease along the normals (labels from the nearest original body point): a loose-fitting shirt that hangs from the shoulders
V = np.array([v.co[:] for v in me.vertices])
me.calc_normals() if hasattr(me, "calc_normals") else None
N = np.array([v.normal[:] for v in me.vertices])
lab = np.array([lab_of(p) for p in V])
waist_z = j["spine_01"][2]
ease = 0.013 + 0.024 * np.exp(-((V[:, 2] - waist_z) / 0.13) ** 2)
armE = lab != 0
t_arm = np.zeros(len(V))
for sd in (1, -1):
    m_ = lab == sd
    if m_.any():
        t_arm[m_] = ag.param(V[m_], sd)[0]
E_ARM = np.interp(t_arm, [0.0, 0.12, ag.L1, ag.L1 + 0.5 * ag.L2, ag.L - 0.075, ag.L + 0.03], [0.010, 0.020, 0.021, 0.018, 0.010, 0.009])
ease = np.where(armE, E_ARM, ease)
sh = smoothstep(j["spine_05"][2] + 0.04, j["spine_05"][2] + 0.11, V[:, 2])
ease = np.where(armE, ease, ease * (1 - 0.45 * sh))
V2 = V + N * ease[:, None]

# ---- HANG: a button shirt does not follow the hips, it falls straight from its widest point. Below the ribs, every direction
# round the body gets the radius of the widest body point beneath it (a straight side seam from the ribs to the hips, then a
# vertical fall to the hem; F: a slight flare). The cloth is never closer to the axis than the eased body, so it cannot cut in.
HANG = os.environ.get("HANG", "1") == "1"
if HANG:
    FILL = float(os.environ.get("FILL", "1.0" if sex == "F" else "1.0"))     # how much of the waist's hollow the side seam closes
    FLARE = float(os.environ.get("FLARE", "0.035" if sex == "F" else "0.012"))
    z_c = float(j["spine_04"][2]) + float(os.environ.get("ZC_OFF", "0.04"))   # the straight fall starts here (the bust / chest)
    z_h0 = pelvis_z - 0.075                       # ...and is vertical from the widest hip down
    Z_LO = HEM0 - MARG - 0.02
    cy = float(j["pelvis"][1])
    NT = 180
    dz = 0.005
    zg = np.arange(Z_LO - 0.01, z_c + 0.04, dz)
    tor = (lab == 0) & (np.abs(V2[:, 0]) < 0.32) & (V2[:, 2] > zg[0]) & (V2[:, 2] < zg[-1])
    rx, ry, rz = V2[:, 0], V2[:, 1] - cy, V2[:, 2]
    rr = np.hypot(rx, ry)
    tt = np.arctan2(rx, -ry)                       # 0 = front (-Y), +pi/2 = the left side
    kb = ((tt + np.pi) / (2 * np.pi) * NT).astype(int) % NT
    zb = np.clip(((rz - zg[0]) / dz).astype(int), 0, len(zg) - 1)
    R = np.zeros((NT, len(zg)))
    np.maximum.at(R, (kb[tor], zb[tor]), rr[tor])
    # fill gaps (empty cells) along z, then widen by one bin in angle and smooth
    for k in range(NT):
        col = R[k]
        ok = col > 0
        if ok.any() and not ok.all():
            col[~ok] = np.interp(np.nonzero(~ok)[0], np.nonzero(ok)[0], col[ok])
    R = np.maximum(R, np.maximum(np.roll(R, 1, 0), np.roll(R, -1, 0)))
    for _ in range(3):
        R = (np.roll(R, 1, 0) + 2 * R + np.roll(R, -1, 0)) / 4
    i_c = int(round((z_c - zg[0]) / dz))
    i_lo = int(round((Z_LO - zg[0]) / dz))
    r_top = R[:, i_c]
    hold = R[:, i_lo:i_c + 1].max(1)
    TGT = R.copy()
    for i, z in enumerate(zg):
        if z >= z_c:
            continue
        if z > z_h0:
            s_ = (z_c - z) / (z_c - z_h0)
            line = r_top + (hold - r_top) * s_
            TGT[:, i] = R[:, i] + FILL * np.maximum(line - R[:, i], 0)
        else:
            fl = 1 + FLARE * float(smoothstep(z_h0, HEM0 - 0.03, z))
            TGT[:, i] = hold * fl
    # bilinear sample for every torso vertex
    fk = (tt + np.pi) / (2 * np.pi) * NT - 0.5
    k0 = np.floor(fk).astype(int)
    fa_ = fk - k0
    fz = np.clip((rz - zg[0]) / dz, 0, len(zg) - 1.001)
    z0 = np.floor(fz).astype(int)
    fb_ = fz - z0
    k0 %= NT
    k1 = (k0 + 1) % NT
    tg = (TGT[k0, z0] * (1 - fa_) * (1 - fb_) + TGT[k1, z0] * fa_ * (1 - fb_) + TGT[k0, z0 + 1] * (1 - fa_) * fb_ + TGT[k1, z0 + 1] * fa_ * fb_)
    w = (1 - smoothstep(z_c, z_c + 0.03, rz)) * tor
    new_r = rr + w * np.maximum(tg - rr, 0)
    sc_ = np.where(rr > 1e-6, new_r / np.maximum(rr, 1e-6), 1.0)
    V2[:, 0] = rx * sc_
    V2[:, 1] = cy + ry * sc_
    print("hang: z_c %.3f z_h0 %.3f hold(max) %.3f mean push %.4f" % (z_c, z_h0, hold.max(), float((new_r - rr)[tor].mean())))
for i, v in enumerate(me.vertices):
    v.co = V2[i]
me.update()

# cap the three holes + voxel remesh -> quadriflow
bm = bmesh.new()
bm.from_mesh(me)
bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
bm.to_mesh(me)
bm.free()
me.update()
bpy.ops.object.mode_set(mode="OBJECT")
ob.data.remesh_voxel_size = 0.006
ob.data.remesh_voxel_adaptivity = 0.0
bpy.ops.object.voxel_remesh()
print("voxel", len(ob.data.polygons))
bm = bmesh.new()
bm.from_mesh(ob.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
nm = [e for e in bm.edges if not e.is_manifold]
print("nonmanifold edges", len(nm), "verts", len(bm.verts))
bmesh.ops.triangulate(bm, faces=bm.faces)
bm.to_mesh(ob.data)
bm.free()
dm = ob.modifiers.new("d", "DECIMATE")
dm.ratio = 0.25
bpy.ops.object.modifier_apply(modifier="d")
bpy.ops.object.quadriflow_remesh(mode="FACES", target_faces=QUADS, use_mesh_symmetry=False, use_preserve_sharp=False,
                                 use_preserve_boundary=False, seed=1)
print("quadriflow", len(ob.data.vertices), len(ob.data.polygons), {k: sum(1 for p in ob.data.polygons if len(p.vertices) == k) for k in (3, 4, 5)})
ob["meta"] = json.dumps(dict(sex=sex, hem0=HEM0, cuff_end=CUFF_END, neck_c=neck_c.tolist(), pelvis_z=pelvis_z))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.environ["OUT"], f"shell_{sex}.blend"))
