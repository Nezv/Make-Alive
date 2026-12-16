"""Flannel stage 6 (Blender -b): review renders (plaid on, grey MetaHuman skin) + an arms-raised pose check for one sex.
Env: SEX (F|M), OUT (work dir), PLAID (A|B|C, default A for F, B for M). Reads <OUT>/flannel_<SEX>_prep.blend (+ the baked maps in the assets folder).
Writes <OUT>/R<sex>_<view>.png and <OUT>/pose_<sex>.json."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import jkit
from jkit import OUTA, WORK, ANAME, JACKET, ROOT, VIEWS, material, shoot, studio

sex = os.environ.get("SEX", "F")
OUT = WORK
INNER = [x for x in os.environ.get("INNER", "").split(",") if x]
TAG = os.environ.get("TAG", "")
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, f"{ANAME}_{sex}_prep.blend"))
sc = bpy.context.scene
rig = bpy.data.objects["root"]
skin = [o for o in bpy.data.objects if o.name.endswith("_skin")][0]
lod = [bpy.data.objects[f"{ANAME}_{sex}_LOD{i}"] for i in range(4)]
studio((800, 900))
sc.render.engine = "BLENDER_EEVEE"

nimg_path = os.path.join(OUTA, f"T_{ANAME}_{sex}_N.png")
nimg = bpy.data.images.load(nimg_path) if os.path.exists(nimg_path) else None
if nimg:
    nimg.colorspace_settings.name = "Non-Color"


def flannel_mat():
    m = bpy.data.materials.new("jacket_view")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    if JACKET == "work":
        b.inputs["Base Color"].default_value = (0.30, 0.25, 0.18, 1)         # worn tan duck canvas
        b.inputs["Roughness"].default_value = 0.95
    else:
        b.inputs["Base Color"].default_value = (0.040, 0.038, 0.036, 1)      # matte black, worn leather
        b.inputs["Roughness"].default_value = 0.46
        b.inputs["Specular IOR Level"].default_value = 0.55
    if nimg:
        u1 = nt.nodes.new("ShaderNodeUVMap")
        u1.uv_map = "UV1"
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = nimg
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.uv_map = "UV1"
        nt.links.new(u1.outputs["UV"], tn.inputs["Vector"])
        nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    return m


cloth = flannel_mat()
button = material("button_view", (0.62, 0.60, 0.56), 0.30)
skinm = material("skinm", (0.40, 0.31, 0.26), 0.6)
black = material("wirem", (0.02, 0.02, 0.02), 1.0)
for o in lod:
    o.data.materials.clear()
    o.data.materials.append(cloth)
    o.data.materials.append(button)
    o.hide_render = o.name != lod[0].name
    o.hide_viewport = o.hide_render
skin.data.materials.clear()
skin.data.materials.append(skinm)
for nm_ in INNER:
    p_ = os.path.join(ROOT, "assets", "garments", "wave3", nm_, f"{nm_}_{sex}_master.blend")
    with bpy.data.libraries.load(p_) as (src_, dst_):
        dst_.objects = [o for o in src_.objects if o.endswith("LOD0")]
    io = dst_.objects[0]
    io.parent = None
    io.modifiers.clear()
    bpy.context.collection.objects.link(io)
skin.hide_render = os.environ.get("HIDESKIN", "0") == "1"

meta = json.loads(lod[0]["meta"])
zf = meta["zf"]
hand = np.array(rig.data.bones["hand_l"].head_local[:])
neckz = np.array(rig.data.bones["neck_01"].head_local[:])[2]
VIEWS2 = {
    "front": VIEWS["front"], "q34": VIEWS["q34"], "q34b": VIEWS["q34b"], "back": VIEWS["back"], "side": VIEWS["side"],
    "collar": ((0.0, -0.58, neckz + 0.10), (0, -0.04, neckz + 0.005), 70),
    "collar_q": ((0.26, -0.50, neckz + 0.07), (0, -0.04, neckz + 0.008), 70),
    "collar_b": ((0.18, 0.55, neckz + 0.12), (0, 0.0, neckz + 0.02), 70),
    "pocket": ((0.40, -0.70, zf - 0.20), (0.14, -0.10, zf - 0.22), 60),
    "hip": ((0.45, -0.75, zf - 0.55), (0.16, -0.10, zf - 0.58), 60),
    "cuff": ((hand[0] + 0.40, hand[1] - 0.50, hand[2] + 0.12), (hand[0], hand[1], hand[2] + 0.05), 55),
}
PREF = os.path.join(OUT, f"R_{ANAME}_{sex}{TAG}")
views = os.environ.get("VIEWS", "front,q34,q34b,back,side,collar,collar_q,collar_b,pocket,hip,cuff").split(",")
views = [v for v in views if v]
for v in views:
    eye, tgt, lens = VIEWS2[v]
    skin.hide_render = v.startswith("collar")        # the review skin ends at the throat (open cap): leave it out of the collar close-ups
    shoot(f"{PREF}_{v}.png", eye, tgt, lens=lens)
skin.hide_render = False
if os.environ.get("WIRE", "1") == "1":
    skin.hide_render = True
    lod[0].data.materials.append(black)
    m = lod[0].modifiers.new("wf", "WIREFRAME")
    m.thickness = 0.0006
    m.use_replace = False
    m.material_offset = 2
    shoot(f"{PREF}_wire.png", *VIEWS2["front"][:2], lens=VIEWS2["front"][2])
    eye, tgt, lens = VIEWS2["collar_q"]
    shoot(f"{PREF}_wire_collar.png", eye, tgt, lens=lens)
    lod[0].modifiers.remove(m)
    skin.hide_render = False

if os.environ.get("POSE", "1") == "1":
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

    def measure():
        bpy.context.view_layer.update()
        sV, sN, sF = evaluated(skin)
        pV, pN, pF = evaluated(lod[0])
        bvh = BVHTree.FromPolygons([Vector(v) for v in sV], sF)
        pa = lod[0].data.attributes["part"].data
        keep = np.zeros(len(pV), bool)
        for pl in lod[0].data.polygons:                    # the cloth (not the collar, which has no body under it here, nor buttons)
            if pa[pl.index].value in (0, 1, 2, 3, 5, 6):
                keep[list(pl.vertices)] = True
        d = np.full(len(pV), 1.0)
        for i, p in enumerate(pV):
            if not keep[i] or p[2] > 1.40:
                continue
            loc, nrm, _, dist = bvh.find_nearest(Vector(p))
            d[i] = dist if (Vector(p) - loc).dot(nrm) >= 0 else -dist
            if d[i] < -0.03:                                 # deeper than 3 cm: the review skin is open there (neck cap), not cloth clipping
                d[i] = 1.0
        return pV, d

    def rot_about(pb, axis, deg, pivot):
        R = Matrix.Rotation(math.radians(deg), 4, axis)
        T = Matrix.Translation(pivot)
        pb.matrix = T @ R @ T.inverted() @ pb.matrix

    def reset():
        for pb in rig.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()

    bpy.context.view_layer.objects.active = rig
    report = {}
    reset()
    V0, d0 = measure()
    report["rest"] = {"min_clear_mm": float(d0.min() * 1000), "inside": int((d0 < 0).sum())}
    shoot(f"{PREF}_pose_down.png", *VIEWS2["front"][:2], lens=VIEWS2["front"][2])
    for nm_, sgn in (("upperarm_l", -1), ("upperarm_r", 1)):
        pb = rig.pose.bones[nm_]
        rot_about(pb, "Y", 45 * sgn, pb.head.copy())
    V1, d1 = measure()
    report["arms_raised_45"] = {"min_clear_mm": float(d1.min() * 1000), "inside": int((d1 < 0).sum())}
    shoot(f"{PREF}_pose_raised.png", *VIEWS2["front"][:2], lens=VIEWS2["front"][2])
    reset()
    for nm_, deg in (("thigh_l", 24), ("thigh_r", -24)):
        pb = rig.pose.bones[nm_]
        rot_about(pb, "X", deg, pb.head.copy())
    for nm_, deg in (("upperarm_l", -22), ("upperarm_r", 22)):
        pb = rig.pose.bones[nm_]
        rot_about(pb, "X", deg, pb.head.copy())
    V2, d2 = measure()
    report["stride"] = {"min_clear_mm": float(d2.min() * 1000), "inside": int((d2 < 0).sum())}
    shoot(f"{PREF}_pose_stride.png", *VIEWS2["q34"][:2], lens=VIEWS2["q34"][2])
    reset()
    json.dump(report, open(os.path.join(OUT, f"pose_{ANAME}_{sex}.json"), "w"), indent=1)
    print("REPORT", json.dumps(report))
print("DONE", sex)
