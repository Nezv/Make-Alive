"""Stage 1 (Blender -b): MetaHuman -> smooth closed eased shell of torso + sleeves, remeshed to quads.
Env: GARMENT, SEX=F|M. Writes <WORK>/shell_<G>_<SEX>.blend (object 'shell', props 'meta')."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.kdtree import KDTree

import hkit
from hkit import CFG, WORK, G, Body, smoothstep

sex = os.environ.get("SEX", "F")
body = Body(sex)
j = body.j
fco = body.fco
n = body.n
pelvis_z = j["pelvis"][2]
HEM_Z = pelvis_z + CFG["hem_dz"]
up_l, lo_l, ha_l = j["upperarm_l"], j["lowerarm_l"], j["hand_l"]
ua = (lo_l - up_l)
ua_len = float(np.linalg.norm(ua))
ua /= ua_len                                   # upper-arm axis
fa = (ha_l - lo_l)
fa_len = float(np.linalg.norm(fa))
fa /= fa_len                                   # forearm axis (the arm is bent at the elbow)
long_sleeve = CFG["sleeve"] == "long"
SLEEVE_T = CFG["sleeve_frac"] * ua_len          # short: along the upper arm from the shoulder joint
CUFF_T = fa_len - 0.012                         # long: along the forearm from the elbow, a little short of the wrist joint
neck_c = j["neck_01"].copy()
MARG = 0.05


def sgn_mirror(P, side):
    P = np.asarray(P, float)
    return P * np.array([-1, 1, 1]) if side < 0 else P


def arm_param(P, side):
    """Returns (segment 0 upper / 1 fore, distance along it)."""
    P = sgn_mirror(P, side)
    t_up = (P - up_l) @ ua
    t_fo = (P - lo_l) @ fa
    return t_up, t_fo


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
    if long_sleeve:
        a = fa * np.array([side, 1, 1])
        pj = lo_l * np.array([side, 1, 1])
        co = pj + a * (CUFF_T + MARG)
    else:
        a = ua * np.array([side, 1, 1])
        pj = up_l * np.array([side, 1, 1])
        co = pj + a * (SLEEVE_T + MARG)
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector(co), plane_no=Vector(a))
for z in (HEM_Z - MARG, ZTOP):
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector((0, 0, z)), plane_no=Vector((0, 0, 1)))
bm.verts.ensure_lookup_table()
dele = []
for f in bm.faces:
    c = np.array(f.calc_center_median()[:])
    lb = lab_of(c)
    if c[2] < HEM_Z - MARG or c[2] > ZTOP:
        dele.append(f)
    elif lb != 0:
        t_up, t_fo = arm_param(c, lb)
        if long_sleeve:
            # hand and forearm beyond the cuff; also drop the hand's far side if it sits beyond the plane
            if t_fo > CUFF_T + MARG:
                dele.append(f)
        elif t_up > SLEEVE_T + MARG:
            dele.append(f)
bmesh.ops.delete(bm, geom=dele, context="FACES")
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

sub = ob.modifiers.new("sub", "SUBSURF")
sub.levels = 2
sub.render_levels = 2
bpy.ops.object.modifier_apply(modifier="sub")

V = np.array([v.co[:] for v in me.vertices])
N = np.array([v.normal[:] for v in me.vertices])
lab = np.array([lab_of(p) for p in V])
bust_z = j["spine_04"][2]
waist_z = j["spine_02"][2]
ease = np.full(len(V), CFG["ease_chest"])
ease += (CFG["ease_waist"] - CFG["ease_chest"]) * np.exp(-((V[:, 2] - waist_z) / 0.09) ** 2)
SEAM_Z = HEM_Z + CFG["hem_h"]
# the jersey blouses a little over a rib waistband that hugs the hip: ease falls to the band's from 11 cm above its seam
mband = smoothstep(SEAM_Z + 0.11, SEAM_Z - 0.01, V[:, 2])
ease = ease * (1 - mband) + CFG["ease_hem"] * mband
armE = lab != 0
Vm = V * np.where(lab[:, None] < 0, [-1, 1, 1], [1, 1, 1])
if long_sleeve:
    # a fitted sleeve: more ease at the biceps and elbow, tapering to the wrist
    tf = np.clip((Vm - lo_l) @ fa / CUFF_T, 0, 1)
    tu = np.clip((Vm - up_l) @ ua / ua_len, 0, 1)
    arm_e = CFG["ease_arm"] + 0.004 * np.sin(np.pi * np.clip(tu, 0, 1) * 0.9) * (1 - tf) - 0.010 * tf ** 2.2
else:
    tu = np.clip((Vm - up_l) @ ua / SLEEVE_T, 0, 1)
    arm_e = CFG["ease_arm"] + 0.004 * tu
ease = np.where(armE, arm_e, ease)
sh = smoothstep(j["spine_05"][2] + 0.04, j["spine_05"][2] + 0.11, V[:, 2])
ease = np.where(armE, ease, ease * (1 - 0.35 * sh))
for i, v in enumerate(me.vertices):
    v.co = V[i] + N[i] * ease[i]
me.update()

bm = bmesh.new()
bm.from_mesh(me)
bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
bm.to_mesh(me)
bm.free()
me.update()
bpy.ops.object.mode_set(mode="OBJECT")
ob.data.remesh_voxel_size = 0.0055
ob.data.remesh_voxel_adaptivity = 0.0
bpy.ops.object.voxel_remesh()
print("voxel", len(ob.data.polygons))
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
bpy.ops.object.quadriflow_remesh(mode="FACES", target_faces=int(os.environ.get("QUADS", CFG["quads"])), use_mesh_symmetry=False, use_preserve_sharp=False,
                                 use_preserve_boundary=False, seed=1)
print("quadriflow", len(ob.data.vertices), len(ob.data.polygons))
ob["meta"] = json.dumps(dict(sex=sex, garment=G, hem_z=HEM_Z, sleeve_t=SLEEVE_T, cuff_t=CUFF_T, long=long_sleeve,
                             ua=ua.tolist(), fa=fa.tolist(), upperarm=up_l.tolist(), lowerarm=lo_l.tolist(), arm_axis=ua.tolist(),
                             neck_c=neck_c.tolist(), pelvis_z=float(pelvis_z)))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f"shell_{G}_{sex}.blend"))
print("SAVED shell")
