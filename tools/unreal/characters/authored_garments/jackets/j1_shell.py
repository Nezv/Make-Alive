"""Jacket stage 1 (Blender -b): MetaHuman -> a smooth closed eased 'shell' of torso + whole arms to the wrist, remeshed to quads.
Env: JACKET, SEX, QUADS. Writes <WORK>/<ANAME>_shell_<SEX>.blend (object 'shell', props 'meta')."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

import jkit
from jkit import Body, ArmGeo, smoothstep, CFG, WORK, ANAME

sex = os.environ.get("SEX", "F")
QUADS = int(os.environ.get("QUADS", str(CFG["quads"][sex])))
body = Body(sex)
j = body.j
fco = body.fco
n = body.n
pelvis_z = j["pelvis"][2]
HEM0 = pelvis_z + CFG["hem_dz"]
ag = ArmGeo(j)
WR_CUT = 0.022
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
seen, islands = set(), []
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
sub = ob.modifiers.new("sub", "SUBSURF")
sub.levels = 2
sub.render_levels = 2
bpy.ops.object.modifier_apply(modifier="sub")

V = np.array([v.co[:] for v in me.vertices])
N = np.array([v.normal[:] for v in me.vertices])
lab = np.array([lab_of(p) for p in V])
waist_z = j["spine_01"][2]
ease = CFG["c0"] + CFG["w0"] * np.exp(-((V[:, 2] - waist_z) / 0.13) ** 2)
armE = lab != 0
t_arm = np.zeros(len(V))
for sd in (1, -1):
    m_ = lab == sd
    if m_.any():
        t_arm[m_] = ag.param(V[m_], sd)[0]
E_ARM = np.interp(t_arm, [0.0, 0.12, ag.L1, ag.L1 + 0.5 * ag.L2, ag.L - 0.075, ag.L + 0.03], list(CFG["arm"]))
ease = np.where(armE, E_ARM, ease)
sh = smoothstep(j["spine_05"][2] + 0.04, j["spine_05"][2] + 0.11, V[:, 2])
ease = np.where(armE, ease, ease * (1 - 0.30 * sh))
V2 = V + N * ease[:, None]
# REWORK: near-cylinder sleeves, and a torso that hangs straight from the shoulders over every inner layer (no hip bulge, no pinched waist)
_, inner_parts = jkit.inner_union(sex)
inner_all = np.concatenate([inner_parts[k_] for k_ in ("flannel", "henley", "tee")])
inner_lab = np.array([lab_of(p) for p in inner_all])
V2 = jkit.cylinder_sleeves(V2, lab, ag, inner_pts=inner_all, inner_lab=inner_lab)
if os.environ.get("JACKET") == "leather":
    # P161L: a moto sleeve tapers from the shoulder to the cuff (j2's clearance push keeps it off the inner layers)
    for sd in (1, -1):
        m_ = np.nonzero(lab == sd)[0]
        Q = ag.mir(V2[m_], sd)
        t_, rho_, _ = ag.param(V2[m_], sd)
        c_ = jkit.arm_center(ag, Q)
        f_ = np.interp(t_, [0.0, 0.06, 0.16, ag.L1, ag.L - 0.10, ag.L + 0.03], [1.0, 0.94, 0.86, 0.80, 0.76, 0.76])
        V2[m_] = ag.mir(c_ + (Q - c_) * f_[:, None], sd)
inner_pts = np.concatenate([inner_parts[k_] for k_ in inner_parts])
inner_pts = inner_pts[np.array([lab_of(p) for p in inner_pts]) == 0]
z_c = float(j["spine_05"][2]) - 0.02
z_h0 = min(pelvis_z - 0.075, HEM0 + 0.01)
V2 = jkit.hang_shape(V2, lab, j, HEM0, inner_pts=inner_pts, z_c=z_c, fill=1.0, flare=0.0, hold_lo=HEM0 - 0.03, z_h0=z_h0, margin=MARG + 0.02)
for i, v in enumerate(me.vertices):
    v.co = V2[i]
me.update()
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
bm = bmesh.new()
bm.from_mesh(ob.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
print("nonmanifold edges", len([e for e in bm.edges if not e.is_manifold]))
bmesh.ops.triangulate(bm, faces=bm.faces)
bm.to_mesh(ob.data)
bm.free()
dm = ob.modifiers.new("d", "DECIMATE")
dm.ratio = 0.25
bpy.ops.object.modifier_apply(modifier="d")
bpy.ops.object.quadriflow_remesh(mode="FACES", target_faces=QUADS, use_mesh_symmetry=False, use_preserve_sharp=False,
                                 use_preserve_boundary=False, seed=1)
print("quadriflow", len(ob.data.vertices), len(ob.data.polygons))
ob["meta"] = json.dumps(dict(sex=sex, jacket=os.environ.get("JACKET"), hem0=HEM0, neck_c=neck_c.tolist(), pelvis_z=pelvis_z))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f"{ANAME}_shell_{sex}.blend"))
