"""Stage 2 (Blender -b): shell -> trimmed jersey with exact hem, cuff, neckline and V-slit boundaries.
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

import pkit
from pkit import boundary_loops, taubin, vert_adj

sex = os.environ.get("SEX", "F")
OUT = os.environ["OUT"]
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, f"shell_{sex}.blend"))
ob = bpy.data.objects["shell"]
meta = json.loads(ob["meta"])
HEM_Z = meta["hem_z"] + 0.09   # high-hip hem: the band then hangs to about the pelvis joint
meta["hem_z"] = HEM_Z
SLEEVE_T = meta["sleeve_t"]
ax = np.array(meta["arm_axis"])
upl = np.array(meta["upperarm"])
neck_c = np.array(meta["neck_c"])

bm = bmesh.new()
bm.from_mesh(ob.data)
bvh0 = BVHTree.FromBMesh(bm)


def arm_geom(P, side):
    P = np.asarray(P, float)
    if side < 0:
        P = P * np.array([-1, 1, 1])
    d = P - upl
    t = d @ ax
    perp = np.linalg.norm(d - np.outer(t, ax) if d.ndim > 1 else d - t * ax, axis=-1)
    return t, perp


# 1. planar cuts: cuffs and hem
for side in (1, -1):
    a = ax * np.array([side, 1, 1])
    pj = upl * np.array([side, 1, 1])
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector(pj + a * SLEEVE_T), plane_no=Vector(a))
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
        t, perp = arm_geom(c, side)
        if t > SLEEVE_T and perp < 0.085 and c[0] * side > 0:
            dele.append(f)
            break
bmesh.ops.delete(bm, geom=dele, context="FACES")

# 2. the neck: ellipse + V slit
nz = float(neck_c[2])
# the neck's cross-section on the shell, just above the shoulders: the neckline is that plus an air gap
ring = np.array([v.co[:] for v in bm.verts if nz + 0.014 < v.co.z < nz + 0.02 and abs(v.co.x) < 0.075])
ring = ring[abs(ring[:, 1] - ring[:, 1].mean()) < 0.1]
GAP = 0.0085
A = float(abs(ring[:, 0]).max()) + GAP
B = float((ring[:, 1].max() - ring[:, 1].min()) / 2) + GAP
CY = float((ring[:, 1].max() + ring[:, 1].min()) / 2)
print("neck ellipse", A, B, CY)
dele = [f for f in bm.faces if f.calc_center_median().z > nz + 0.02]
bmesh.ops.delete(bm, geom=dele, context="FACES")
bm.faces.ensure_lookup_table()
meta["ellipse"] = [A, B, CY]
# the z of the front point of the ellipse on the shell
hit = bvh0.ray_cast(Vector((0, CY - B, nz + 0.3)), Vector((0, 0, -1)))
ZF = hit[0].z
V_DEPTH = 0.056
V_HALF = 0.0125
apex = ZF - V_DEPTH
k = V_HALF / (V_DEPTH + 0.004)
meta["zf"] = ZF
meta["apex"] = apex
meta["vk"] = k
# the V planes, cut only in the front patch
for sgn in (1, -1):
    nrm = Vector((sgn, 0, -k)).normalized()
    co = Vector((0, 0, apex))
    sel_f = [f for f in bm.faces if f.calc_center_median().y < CY - 0.03 and abs(f.calc_center_median().x) < 0.06 and f.calc_center_median().z > apex - 0.03
             and f.calc_center_median().z < ZF + 0.03]
    sel_e = list({e for f in sel_f for e in f.edges})
    sel_v = list({v for f in sel_f for v in f.verts})
    bmesh.ops.bisect_plane(bm, geom=sel_v + sel_e + sel_f, plane_co=co, plane_no=nrm)
bm.faces.ensure_lookup_table()
dele = []
for f in bm.faces:
    c = f.calc_center_median()
    d = np.array([(c.x) / A, (c.y - CY) / B])
    inside = d @ d < 1.0 and c.z > nz - 0.11
    wedge = c.y < CY - 0.01 and c.z > apex and abs(c.x) < k * (c.z - apex) + 1e-6 and c.z < ZF + 0.02
    if inside or wedge:
        dele.append(f)
bmesh.ops.delete(bm, geom=dele, context="FACES")
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
# biggest island only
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

# 3. snap the neckline's ellipse part to the ellipse (the V stays on its planes)
loops = boundary_loops(bm)
print("loops", [len(l) for l in loops])


def classify(loop):
    P = np.array([bm.verts[i].co[:] for i in loop])
    c = P.mean(0)
    if abs(c[2] - HEM_Z) < 0.01 and len(loop) > 30 and np.allclose(P[:, 2], HEM_Z, atol=1e-4):
        return "hem"
    if c[2] > nz - 0.15 and abs(c[0]) < 0.05:
        return "neck"
    return "cuff_l" if c[0] > 0 else "cuff_r"


names = {}
for l in loops:
    names[classify(l)] = l
print("classified", {k: len(v) for k, v in names.items()})
neck = names["neck"]
for i in neck:
    v = bm.verts[i]
    on_v = min(abs(v.co.x - k * (v.co.z - apex)), abs(-v.co.x - k * (v.co.z - apex))) / np.sqrt(1 + k * k) < 1e-4 and v.co.z < ZF - 0.002
    if on_v:
        continue
    d = np.array([v.co.x, v.co.y - CY])
    s = 1.0 / np.sqrt((d[0] / A) ** 2 + (d[1] / B) ** 2)
    x, y = d * s
    # z back onto the shell
    hit = bvh0.ray_cast(Vector((x, y + CY, nz + 0.3)), Vector((0, 0, -1)))
    if hit[0] is not None:
        v.co = Vector((x, y + CY, hit[0].z))
# order the neck loop so that it starts at the V's left top
adj = vert_adj(bm)
co = np.array([v.co[:] for v in bm.verts])
fixed = np.zeros(len(co), bool)
for l in loops:
    fixed[l] = True
# a few Taubin passes for the fabric's smoothness (boundaries fixed) and keep volume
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
jo["meta"] = json.dumps(meta)
for p in me.polygons:
    p.use_smooth = True
print("jersey", len(me.vertices), len(me.polygons), {kk: sum(1 for p in me.polygons if len(p.vertices) == kk) for kk in (3, 4, 5, 6)})
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"jersey_{sex}.blend"))
