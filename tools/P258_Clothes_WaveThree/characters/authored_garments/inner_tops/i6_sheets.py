"""Stage 6 (Blender -b): review renders + pose tests for one sex.
Env: SEX (F|M), OUT (work dir). Reads <OUT>/polo_<SEX>_prep.blend. Writes <OUT>/S<sex>_*.png and <OUT>/pose_<sex>.json."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import ikit
from ikit import VIEWS, material, shoot, studio, WORK, G

sex = os.environ.get("SEX", "F")
OUT = WORK
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, f"{G}_{sex}_prep.blend"))
sc = bpy.context.scene
rig = bpy.data.objects["root"]
skin = [o for o in bpy.data.objects if o.name.endswith("_skin")][0]
lod = [bpy.data.objects[f"{G}_{sex}_LOD{i}"] for i in range(4)]
studio((800, 900))
cloth = material("cloth", (0.80, 0.80, 0.82), 0.8)
skinm = material("skinm", (0.55, 0.40, 0.33), 0.6)
black = material("wirem", (0.02, 0.02, 0.02), 1.0)
for o in lod:
    o.data.materials.clear()
    o.data.materials.append(cloth)
    o.data.materials.append(cloth)
    o.hide_render = o.name != lod[0].name
    o.hide_viewport = o.hide_render
skin.data.materials.clear()
skin.data.materials.append(skinm)

PREF = os.path.join(OUT, f"S{G}_{sex}")
if os.environ.get("STILLS", "1") == "1":
    skin.hide_render = True
    for v in ("front", "side", "back", "q34", "collar", "collar_q"):
        eye, tgt, lens = VIEWS[v]
        shoot(f"{PREF}_{v}.png", eye, tgt, lens=lens)
    # wireframe of LOD0
    lod[0].data.materials.append(black)
    m = lod[0].modifiers.new("wf", "WIREFRAME")
    m.thickness = 0.0006
    m.use_replace = False
    m.material_offset = 2
    eye, tgt, lens = VIEWS["front"]
    shoot(f"{PREF}_wire.png", eye, tgt, lens=lens)
    eye, tgt, lens = VIEWS["collar"]
    shoot(f"{PREF}_wire_collar.png", eye, tgt, lens=lens)
    lod[0].modifiers.remove(m)
    lod[0].data.materials.pop(index=2)

# ---- pose tests -----------------------------------------------------------------------------------------------------------------------------------
skin.hide_render = False
dg = bpy.context.evaluated_depsgraph_get()


def evaluated(ob):
    dg_ = bpy.context.evaluated_depsgraph_get()
    e = ob.evaluated_get(dg_)
    me = e.to_mesh()
    V = np.array([v.co[:] for v in me.vertices])
    mw = np.array(e.matrix_world)
    V = V @ mw[:3, :3].T + mw[:3, 3]
    N = np.array([v.normal[:] for v in me.vertices])
    F = [tuple(p.vertices) for p in me.polygons]
    e.to_mesh_clear()
    return V, N, F


def measure(tag):
    bpy.context.view_layer.update()
    sV, sN, sF = evaluated(skin)
    pV, pN, pF = evaluated(lod[0])
    bvh = BVHTree.FromPolygons([Vector(v) for v in sV], sF)
    d = np.empty(len(pV))
    for i, p in enumerate(pV):
        loc, nrm, idx, dist = bvh.find_nearest(Vector(p))
        d[i] = dist
        # inside the skin? an outward ray from the garment vertex that leaves through skin means it is buried
        hit = bvh.ray_cast(Vector(p), Vector(pN[i]), 0.05)
        if hit[0] is not None:
            d[i] = -hit[3]
    return pV, d


def rot_about(pb, axis, deg, pivot):
    """Rotate a pose bone about a world axis through `pivot` (the bone head, in armature space)."""
    R = Matrix.Rotation(math.radians(deg), 4, axis)
    T = Matrix.Translation(pivot)
    pb.matrix = T @ R @ T.inverted() @ pb.matrix


def reset():
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


bpy.context.view_layer.objects.active = rig
reset()
rest_V, rest_d = measure("rest")
bm_ = bmesh.new()
bm_.from_mesh(lod[0].data)
bm_.faces.ensure_lookup_table()
pl_ = bm_.faces.layers.int["part"]
EDG = np.array([[e.verts[0].index, e.verts[1].index] for e in bm_.edges])
VPART = np.zeros(len(rest_V), int)
for f in bm_.faces:
    if f[pl_] != 0:
        for v in f.verts:
            VPART[v.index] = f[pl_]
collar_v = [i for i in range(len(VPART)) if VPART[i] == 4]
bm_.free()
elen0 = np.linalg.norm(rest_V[EDG[:, 0]] - rest_V[EDG[:, 1]], axis=1)
cset = set(collar_v)
cmask = np.array([a in cset and b in cset for a, b in EDG])
report = {"rest_min_clear_mm": float(rest_d.min() * 1000), "rest_p01_mm": float(np.percentile(rest_d, 1) * 1000)}
cam_front = ((0, -2.6, 1.15), (0, 0, 1.15), 70)


def pose(name, fn):
    reset()
    fn()
    V, d = measure(name)
    elen = np.linalg.norm(V[EDG[:, 0]] - V[EDG[:, 1]], axis=1)
    ratio = elen / np.maximum(elen0, 1e-6)
    # per-part breakdown (jersey = 0, hem 1, cuffs 2/3, collar 4, placket 5, pocket 6)
    br = {}
    for pid in (0, 1, 2, 3, 4, 5, 6):
        mk = VPART == pid
        if mk.any():
            br[str(pid)] = {"n": int(mk.sum()), "min_clear_mm": float(d[mk].min() * 1000), "p5_clear_mm": float(np.percentile(d[mk], 5) * 1000), "inside": int((d[mk] < 0).sum())}
    em = np.array([VPART[a_] == 0 and VPART[b_] == 0 for a_, b_ in EDG])
    q = ratio[em]
    report[name + "_jersey_edges"] = {"p1_pct": float((np.percentile(q, 1) - 1) * 100), "p99_pct": float((np.percentile(q, 99) - 1) * 100), "max_pct": float((q.max() - 1) * 100), "over_25pct": int((np.abs(q - 1) > 0.25).sum()), "of": int(len(q))}
    report[name + "_by_part"] = br
    worst = np.argsort(-np.where(em, np.abs(ratio - 1), 0))[:6]
    report[name + "_worst_edges"] = [{"ratio": round(float(ratio[k]), 2), "rest_xyz_m": [round(float(x), 3) for x in (rest_V[EDG[k, 0]] + rest_V[EDG[k, 1]]) / 2]} for k in worst]
    report[name] = {
        "min_clear_mm": float(d.min() * 1000),
        "verts_inside_skin": int((d < 0).sum()),
        "verts_under_1mm": int((d < 0.001).sum()),
        "max_edge_stretch_pct": float((ratio.max() - 1) * 100),
        "min_edge_ratio_pct": float((ratio.min() - 1) * 100),
        "collar_max_edge_change_pct": float(np.abs(ratio[cmask] - 1).max() * 100),
    }
    eye, tgt, lens = cam_front
    shoot(f"{PREF}_pose_{name}.png", eye, tgt, lens=lens)
    eye2, tgt2, lens2 = VIEWS["collar"]
    shoot(f"{PREF}_pose_{name}_collar.png", eye2, tgt2, lens=lens2)


def get_pb(n):
    return rig.pose.bones[n]


def do_down():
    pass


def do_raise():
    for nm_, sgn in (("upperarm_l", -1), ("upperarm_r", 1)):
        pb = get_pb(nm_)
        head = rig.matrix_world.inverted() @ (rig.matrix_world @ pb.head)
        rot_about(pb, "Y", 45 * sgn, pb.head.copy())


def do_stride():
    for nm_, deg in (("thigh_l", 24), ("thigh_r", -24)):
        pb = get_pb(nm_)
        rot_about(pb, "X", deg, pb.head.copy())
    for nm_, deg in (("upperarm_l", -22), ("upperarm_r", 22)):
        pb = get_pb(nm_)
        rot_about(pb, "X", deg, pb.head.copy())
    pb = get_pb("spine_02")
    rot_about(pb, "Z", 9, pb.head.copy())
    pb = get_pb("spine_04")
    rot_about(pb, "Z", -4, pb.head.copy())


pose("arms_down", do_down)
pose("arms_raised_45", do_raise)
pose("stride", do_stride)
reset()
json.dump(report, open(os.path.join(OUT, f"pose_{G}_{sex}.json"), "w"), indent=1)
print("REPORT", json.dumps(report))
print("DONE", sex)
