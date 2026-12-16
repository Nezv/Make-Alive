"""Stage 1 (Blender -b): MetaHuman -> polo jersey region (offset by ease, cut at hem, cuffs and neckline), remeshed to quads.
Env: SEX=F|M, OUT=<dir>. Writes <OUT>/region_<SEX>.blend with the 'jersey' mesh and 'meta' custom props."""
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
from pkit import Body, smoothstep

sex = os.environ.get("SEX", "F")
TARGET = int(os.environ.get("QUADS", "3200"))
body = Body(sex)
j = body.j
fco = body.fco
n = body.n

# ---- measurements -------------------------------------------------------------------------------------------------
pelvis_z = j["pelvis"][2]
HEM_Z = pelvis_z - 0.085                      # hem bottom, upper hip
BAND_H = 0.045
up_l = j["upperarm_l"]
lo_l = j["lowerarm_l"]
arm_axis = (lo_l - up_l) / np.linalg.norm(lo_l - up_l)
arm_len = float(np.linalg.norm(lo_l - up_l))
CUFF_H = 0.022
SLEEVE_T = 0.53 * arm_len                    # where the jersey sleeve ends along the arm axis (from the upperarm joint)
neck_c = j["neck_01"].copy()
neck_dir = (j["neck_02"] - j["neck_01"])
neck_dir /= np.linalg.norm(neck_dir)
meta = dict(sex=sex, hem_z=HEM_Z, band_h=BAND_H, cuff_h=CUFF_H, sleeve_t=SLEEVE_T, arm_axis=arm_axis.tolist(),
            upperarm=up_l.tolist(), neck_c=neck_c.tolist())


def arm_t(P, side):
    """distance along the arm axis from the joint (mirrored for the right arm)."""
    P = np.asarray(P, float)
    if side < 0:
        P = P * np.array([-1, 1, 1])
    return (P - up_l) @ arm_axis


# neckline: remove what is nearer the neck than R(phi) (phi=0 front, pi back) above the shoulders
def neck_R(phi):
    return 0.0 + (0.080 if sex == "F" else 0.088) + 0.0 * phi


NECK_Z0 = float(neck_c[2]) - 0.085          # nothing below this is touched by the neckline cut
V_DEPTH = 0.052
V_HALF = 0.013


def in_neck(P):
    d = P[:, :2] - neck_c[:2]
    rho = np.hypot(d[:, 0], d[:, 1])
    R = neck_R(0)
    inside = (rho < R) & (P[:, 2] > NECK_Z0)
    # the V of the placket: front centre, from the neckline down V_DEPTH
    front = d[:, 1] < 0
    apex_z = pre_front_z - V_DEPTH
    hw = V_HALF * np.clip((P[:, 2] - apex_z) / (V_DEPTH), 0, 1)
    vee = front & (abs(P[:, 0]) < hw) & (P[:, 2] > apex_z) & (rho < 0.13)
    return inside | vee


# front neckline z (where the cut meets the chest, at x=0): measure from the body ray
bv = body.bvh()
loc, nrm, idx, dist = bv.ray_cast(Vector((0, -1, 1.5)), Vector((0, 0, -1)))
# the highest point of the chest centre line at rho = R: sample the surface by a ray along -Y at the neckline height
pre_front_z = None
for z in np.arange(neck_c[2] + 0.02, neck_c[2] - 0.15, -0.002):
    loc, nrm, idx, dist = bv.ray_cast(Vector((0, -1, z)), Vector((0, 1, 0)))
    if loc is not None and abs(loc.y - neck_c[1]) >= neck_R(0) - 0.002:
        pre_front_z = float(z)
        break
if pre_front_z is None:
    pre_front_z = float(neck_c[2]) - 0.04
meta["front_z"] = pre_front_z
print("front neckline z", pre_front_z, "HEM", HEM_Z)

# ---- build the body bmesh, cut and trim -----------------------------------------------------------------------------
bm = bmesh.new()
verts = [bm.verts.new(p) for p in fco]
for f in body.ffaces:
    try:
        bm.faces.new([verts[i] for i in f])
    except ValueError:
        pass
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
bm.verts.ensure_lookup_table()
label = np.zeros(len(fco), np.int8)             # 1 left arm, -1 right arm, 0 torso
label[:n][body.arm_l] = 1
label[:n][body.arm_r] = -1
kd = KDTree(len(fco))
for i, p in enumerate(fco):
    kd.insert(p, i)
kd.balance()


def cut_plane(co, no):
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=no)


# the cuffs' planes, then the hem
for side in (1, -1):
    ax = arm_axis * np.array([side, 1, 1])
    pj = up_l * np.array([side, 1, 1])
    cut_plane(Vector(pj + ax * SLEEVE_T), Vector(ax))
cut_plane(Vector((0, 0, HEM_Z)), Vector((0, 0, 1)))
bm.verts.ensure_lookup_table()


def lab_of(P):
    return label[kd.find(P)[1]]


dele = []
for f in bm.faces:
    c = np.array(f.calc_center_median()[:])
    lb = lab_of(c)
    if c[2] < HEM_Z - 1e-5:
        dele.append(f)
        continue
    if lb != 0 and arm_t(c, lb) > SLEEVE_T + 1e-5:
        dele.append(f)
        continue
    if lb == 0 and c[2] < HEM_Z + 0.0:
        dele.append(f)
bmesh.ops.delete(bm, geom=dele, context="FACES")
# neckline cut
P = np.array([f.calc_center_median()[:] for f in bm.faces])
bm.faces.ensure_lookup_table()
dele = [bm.faces[i] for i in np.nonzero(in_neck(P))[0]]
bmesh.ops.delete(bm, geom=dele, context="FACES")
# keep the biggest island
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
loose = [v for v in bm.verts if not v.link_faces]
bmesh.ops.delete(bm, geom=loose, context="VERTS")
me = bpy.data.meshes.new("jersey_raw")
bm.to_mesh(me)
bm.free()
ob = bpy.data.objects.new("jersey_raw", me)
bpy.context.collection.objects.link(ob)
print("raw region", len(me.vertices), len(me.polygons))
# per-vertex: arm label from the nearest body point, for the ease
V = np.array([v.co[:] for v in me.vertices])
bpy.context.view_layer.objects.active = ob

# ---- ease: offset along the normals --------------------------------------------------------------------------------------
me.calc_loop_triangles()
N = np.array([v.normal[:] for v in me.vertices])
lab = np.array([lab_of(p) for p in V])
bust_z = j["spine_04"][2] + 0.02
waist_z = j["spine_02"][2]
ease = np.full(len(V), 0.008)
ease += 0.007 * np.exp(-((V[:, 2] - waist_z) / 0.07) ** 2)          # hangs off the bust: more air at the waist
ease += 0.004 * smoothstep(waist_z - 0.02, HEM_Z, V[:, 2] * -1 * -1) * 0  # (kept for tuning)
armE = (lab != 0)
ease = np.where(armE, 0.013 + 0.004 * np.clip(arm_t(V * np.where(lab[:, None] < 0, [-1, 1, 1], [1, 1, 1]), 1) / SLEEVE_T, 0, 1), ease)
sh = smoothstep(j["spine_05"][2] + 0.04, j["spine_05"][2] + 0.11, V[:, 2])  # shoulders carry the shirt: tight
ease = np.where(armE, ease, ease * (1 - 0.35 * sh))
Vo = V + N * ease[:, None]
for i, v in enumerate(me.vertices):
    v.co = Vo[i]
me.update()
ob["meta"] = json.dumps(meta)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.environ["OUT"], f"region_{sex}.blend"))
print("SAVED region", len(me.vertices))
