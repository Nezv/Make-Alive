"""S127 M1: the laced combat boots for one sex, end to end (inside Blender).

  blender -b --python tools/P258_Clothes_WaveThree/characters/authored_garments/lower/boots_make.py -- <F|M> [px] [--nobake]

Out (assets/garments/wave3/boots/): boots_<sex>_master.blend, SKM_boots_<sex>_LOD0..3.fbx, T_boots_<sex>_{N,AO,Wear}.png, boots_<sex>_report.json
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import numpy as np

import bootbuild as BB
import bootgeo as G
import kit
import lastfit
import pipeline as PL

A = kit.args()
SEX = A[0]
PX = int(A[1]) if len(A) > 1 and A[1].isdigit() else 2048
BAKE = "--nobake" not in A
OUT = os.path.join(kit.OUT_ASSETS, "boots")
os.makedirs(OUT, exist_ok=True)
LOD_TRIS = [None, 3200, 1500, 600]


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def main():
    bpy.ops.wm.open_mainfile(filepath=kit.RIGS[SEX])
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    sk = next(o for o in bpy.data.objects if o.type == 'MESH')
    m = lastfit.measure(sk, 'l')
    fr = m['frame']
    L = lastfit.Last(m)
    # --- LOD0 pair (left, right = mirrored) and the high mesh for the bakes
    left = BB.arrays(L, False, False)
    right = BB.arrays(L, True, False)
    V, F, M, UV, ST = BB.concat([left, right])
    nL = len(left[0])
    name = f"SKM_boots_{SEX}_LOD0"
    lod0 = BB.to_object(name, V, F, M, UV)
    BB.shade(lod0, 60)
    kit.log("LOD0 tris", kit.tri_count(lod0), "stitch edges", len(ST))
    # --- vertex data: weights, wear, tear zones
    P = np.array([v.co[:] for v in lod0.data.vertices])
    rubber = np.zeros(len(P), bool)
    for p in lod0.data.polygons:
        if p.material_index == 1:
            for vi in p.vertices:
                rubber[vi] = True
    isleft = P[:, 0] >= 0
    Pm = P.copy()
    Pm[~isleft, 0] *= -1
    Q = fr.to_foot(Pm)
    ball = rig.data.bones["ball_l"].head_local
    s_ball = float(fr.to_foot(np.array(ball))[0])
    w_ball = np.where(rubber, smoothstep(s_ball - 0.006, s_ball + 0.006, Q[:, 0]), smoothstep(s_ball - 0.016, s_ball + 0.016, Q[:, 0]))
    w_calf = np.where(rubber, 0.0, smoothstep(0.072, 0.150, Q[:, 2]))
    groups = {}
    for side, mask in (("l", isleft), ("r", ~isleft)):
        groups["foot_" + side] = np.where(mask, (1 - w_calf) * (1 - w_ball), 0.0)
        groups["ball_" + side] = np.where(mask, (1 - w_calf) * w_ball, 0.0)
        groups["calf_" + side] = np.where(mask, w_calf, 0.0)
    kit.set_weights(lod0, groups)
    # wear (G: mud line, B: toe scuff) and the tear-zone colour (R left leg, G right leg, B pelvis, A wear)
    mud = np.clip(1.0 - Q[:, 2] / 0.075, 0, 1) ** 1.3
    toe = np.exp(-((Q[:, 0] - (m["length"] + 0.010)) / 0.045) ** 2) * (Q[:, 2] < 0.075)
    heel = np.exp(-((Q[:, 0] + 0.010) / 0.03) ** 2) * (Q[:, 2] < 0.05) * 0.6
    scuff = np.clip(toe + heel, 0, 1)
    wear = np.clip(np.maximum(mud, scuff), 0, 1)
    ca = lod0.data.color_attributes.new("wear", 'FLOAT_COLOR', 'POINT')
    ca.data.foreach_set("color", np.column_stack([np.zeros(len(P)), mud, scuff, np.ones(len(P))]).ravel())
    tz = lod0.data.color_attributes.new("TearZone", 'FLOAT_COLOR', 'POINT')
    tz.data.foreach_set("color", np.column_stack([isleft.astype(float), (~isleft).astype(float), np.zeros(len(P)), wear]).ravel())
    # --- UV1 atlas for the pair
    PL.uv1_smart(lod0, margin=0.003)
    # --- the high-poly twin (Catmull-Clark once)
    hl = BB.arrays(L, False, True)
    hr = BB.arrays(L, True, True)
    Vh, Fh, Mh, UVh, _ = BB.concat([hl, hr])
    high = BB.to_object(f"boots_{SEX}_high", Vh, Fh, Mh, UVh)
    kit.only([high])
    mod = high.modifiers.new("sub", 'SUBSURF')
    mod.levels = 1
    mod.render_levels = 1
    mod.quality = 3
    bpy.ops.object.modifier_apply(modifier=mod.name)
    BB.shade(high, 80)
    kit.log("high faces", len(high.data.polygons))
    files = {}
    if BAKE:
        prefix = os.path.join(OUT, f"T_boots_{SEX}")
        files = PL.bake_maps(high, lod0, PX, prefix, stitch_edges=ST, extrusion=0.004, ray=0.02)
        kit.log("baked", files)
        PL.hook_textures(lod0, files)
    # --- LODs
    lods = [lod0]
    for i, tgt in enumerate(LOD_TRIS):
        if tgt is None:
            continue
        lo = PL.make_lod(lod0, f"SKM_boots_{SEX}_LOD{i}", tgt)
        lods.append(lo)
    for o in lods + [high]:
        o.parent = rig
        o.matrix_parent_inverse = o.matrix_parent_inverse.__class__.Identity(4)
        if not any(md.type == 'ARMATURE' for md in o.modifiers):
            o.modifiers.new("rig", "ARMATURE").object = rig
    high.hide_viewport = True
    # --- report
    rep = {"sex": SEX, "lods": {}, "px": PX}
    for i, o in enumerate(lods):
        r = kit.mesh_report(o)
        r["groups"] = sorted(g.name for g in o.vertex_groups)
        r["materials"] = [mm.name for mm in o.data.materials]
        r["uv"] = [u.name for u in o.data.uv_layers]
        rep["lods"][f"LOD{i}"] = r
        kit.log(f"LOD{i}", r["tris"], "tris", r["verts"], "verts")
    # sole z (flat on the floor) and extents per boot
    ext = {}
    for side, mask in (("L", isleft), ("R", ~isleft)):
        ext[side] = {"zmin": float(P[mask, 2].min()), "zmax": float(P[mask, 2].max()), "xmin": float(P[mask, 0].min()), "xmax": float(P[mask, 0].max()),
                     "ymin": float(P[mask, 1].min()), "ymax": float(P[mask, 1].max())}
    rep["extent_m"] = ext
    rep["stitch_edges"] = len(ST)
    # --- master blend (metres), then centimetres + FBX
    for o in bpy.data.objects:
        if o is not rig and o not in lods and o is not high and o is not sk:
            if o.type == 'MESH':
                bpy.data.objects.remove(o)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"boots_{SEX}_master.blend"), compress=True)
    objs = lods
    PL.to_centimetres(rig, objs)
    for i, o in enumerate(lods):
        PL.export_fbx(rig, [o], os.path.join(OUT, f"SKM_boots_{SEX}_LOD{i}.fbx"))
    json.dump(rep, open(os.path.join(OUT, f"boots_{SEX}_report.json"), "w"), indent=1)
    kit.log("DONE boots", SEX)


main()
