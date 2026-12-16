"""P163 / S127-M2: the high-top canvas sneakers for one sex, end to end (inside Blender).

  blender -b --python tools/P258_Clothes_WaveThree/characters/authored_garments/bottoms_shoes/sneakers_make.py -- <F|M> [px] [--nobake]

Out (assets/garments/wave3/sneakers/): sneakers_<sex>_master.blend, SKM_sneakers_<sex>_LOD0..3.fbx, T_sneakers_<sex>_{N,AO,Wear}.png, sneakers_<sex>_report.json
Same rig, weights, TearZone and bake conventions as the boots (lower/boots_make.py), whose helpers it imports (read only).
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LOWER = os.path.join(HERE, "..", "lower")
sys.path.insert(0, HERE)
sys.path.insert(0, LOWER)
import bpy
import numpy as np

import bootbuild as BB
import bootgeo as G
import kit
import lastfit
import pipeline as PL
import sneakergeo as SG

A = kit.args()
SEX = A[0]
PX = int(A[1]) if len(A) > 1 and A[1].isdigit() else 2048
BAKE = "--nobake" not in A
OUT = os.path.join(kit.OUT_ASSETS, "sneakers")
os.makedirs(OUT, exist_ok=True)
LOD_TRIS = [None, 3400, 1600, 650]


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def arrays(L, parts, mirror=False):
    """As bootbuild.arrays, with a material per face when a part has `facemat`."""
    fr = L.m["frame"]
    Vs, Fs, Ms, UVs, stitch = [], [], [], [], []
    off = 0
    for p in parts:
        BB.orient(p, L)
        uv = BB.corner_uvs(p)
        fm = list(getattr(p, "facemat", [p.mat] * len(p.F)))
        if hasattr(p, "drop"):
            keep, rows, kf, ci = [], [], [], 0
            for f, dr, m_ in zip(p.F, p.drop, fm):
                if not dr:
                    keep.append(f)
                    rows.append(uv[ci:ci + len(f)])
                    kf.append(m_)
                ci += len(f)
            p.F, uv, fm = keep, np.vstack(rows), kf
        W = fr.to_world(p.V)
        if mirror:
            W = W * np.array([-1, 1, 1])
        F = [f[::-1] for f in p.F] if mirror else p.F
        Vs.append(W)
        Fs.extend([[i + off for i in f] for f in F])
        Ms.extend(fm)
        if mirror:
            ci, rev = 0, []
            for f in p.F:
                rev.append(uv[ci:ci + len(f)][::-1])
                ci += len(f)
            uv = np.vstack(rev)
        UVs.append(uv)
        stitch.extend([(a + off, b + off) for a, b in p.stitch])
        off += len(p.V)
    return np.vstack(Vs), Fs, Ms, np.vstack(UVs), stitch


def to_object(name, V, F, M, UV):
    ob = kit.mesh_from(name, V, F, uv=UV, smooth=False)
    me = ob.data
    for i, c in enumerate(SG.COLORS):
        me.materials.append(kit.make_mat(SG.MATS[i], c, SG.ROUGH[i], SG.METAL[i]))
    for i, pl in enumerate(me.polygons):
        pl.material_index = M[i]
    return ob


def build_pair(L, hi):
    pl, lace = SG.build_parts(L, hi)
    left = arrays(L, pl, False)
    pr, _ = SG.build_parts(L, hi)
    right = arrays(L, pr, True)
    return BB.concat([left, right])


def main():
    bpy.ops.wm.open_mainfile(filepath=kit.RIGS[SEX])
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    sk = next(o for o in bpy.data.objects if o.type == 'MESH')
    m = lastfit.measure(sk, 'l')
    fr = m['frame']
    L = SG.SneakerLast(m)
    V, F, M, UV, ST = build_pair(L, False)
    lod0 = to_object(f"SKM_sneakers_{SEX}_LOD0", V, F, M, UV)
    BB.shade(lod0, 60)
    kit.log("LOD0 tris", kit.tri_count(lod0), "stitch edges", len(ST))
    P = np.array([v.co[:] for v in lod0.data.vertices])
    rubber = np.zeros(len(P), bool)
    for p in lod0.data.polygons:
        if p.material_index == SG.MAT_RUBBER:
            for vi in p.vertices:
                rubber[vi] = True
    isleft = P[:, 0] >= 0
    Pm = P.copy()
    Pm[~isleft, 0] *= -1
    Q = fr.to_foot(Pm)
    ball = rig.data.bones["ball_l"].head_local
    s_ball = float(fr.to_foot(np.array(ball))[0])
    w_ball = np.where(rubber, smoothstep(s_ball - 0.006, s_ball + 0.006, Q[:, 0]), smoothstep(s_ball - 0.016, s_ball + 0.016, Q[:, 0]))
    w_calf = np.where(rubber, 0.0, smoothstep(0.072, 0.135, Q[:, 2]))
    groups = {}
    for side, mask in (("l", isleft), ("r", ~isleft)):
        groups["foot_" + side] = np.where(mask, (1 - w_calf) * (1 - w_ball), 0.0)
        groups["ball_" + side] = np.where(mask, (1 - w_calf) * w_ball, 0.0)
        groups["calf_" + side] = np.where(mask, w_calf, 0.0)
    kit.set_weights(lod0, groups)
    mud = np.clip(1.0 - Q[:, 2] / 0.075, 0, 1) ** 1.3
    toe = np.exp(-((Q[:, 0] - (m["length"] + 0.010)) / 0.045) ** 2) * (Q[:, 2] < 0.075)
    heel = np.exp(-((Q[:, 0] + 0.010) / 0.03) ** 2) * (Q[:, 2] < 0.05) * 0.6
    scuff = np.clip(toe + heel, 0, 1)
    wear = np.clip(np.maximum(mud, scuff), 0, 1)
    ca = lod0.data.color_attributes.new("wear", 'FLOAT_COLOR', 'POINT')
    ca.data.foreach_set("color", np.column_stack([np.zeros(len(P)), mud, scuff, np.ones(len(P))]).ravel())
    tz = lod0.data.color_attributes.new("TearZone", 'FLOAT_COLOR', 'POINT')
    tz.data.foreach_set("color", np.column_stack([isleft.astype(float), (~isleft).astype(float), np.zeros(len(P)), wear]).ravel())
    PL.uv1_smart(lod0, margin=0.003)
    Vh, Fh, Mh, UVh, _ = build_pair(L, True)
    high = to_object(f"sneakers_{SEX}_high", Vh, Fh, Mh, UVh)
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
        prefix = os.path.join(OUT, f"T_sneakers_{SEX}")
        files = PL.bake_maps(high, lod0, PX, prefix, stitch_edges=ST, extrusion=0.004, ray=0.02)
        kit.log("baked", files)
        PL.hook_textures(lod0, files)
    lods = [lod0]
    for i, tgt in enumerate(LOD_TRIS):
        if tgt is not None:
            lods.append(PL.make_lod(lod0, f"SKM_sneakers_{SEX}_LOD{i}", tgt))
    for o in lods + [high]:
        o.parent = rig
        o.matrix_parent_inverse = o.matrix_parent_inverse.__class__.Identity(4)
        if not any(md.type == 'ARMATURE' for md in o.modifiers):
            o.modifiers.new("rig", "ARMATURE").object = rig
    high.hide_viewport = True
    rep = {"sex": SEX, "lods": {}, "px": PX}
    for i, o in enumerate(lods):
        r = kit.mesh_report(o)
        r["groups"] = sorted(g.name for g in o.vertex_groups)
        r["materials"] = [mm.name for mm in o.data.materials]
        r["uv"] = [u.name for u in o.data.uv_layers]
        r["attributes"] = [a.name for a in o.data.color_attributes]
        rep["lods"][f"LOD{i}"] = r
        kit.log(f"LOD{i}", r["tris"], "tris", r["verts"], "verts")
    ext = {}
    for side, mask in (("L", isleft), ("R", ~isleft)):
        ext[side] = {"zmin": float(P[mask, 2].min()), "zmax": float(P[mask, 2].max()), "xmin": float(P[mask, 0].min()), "xmax": float(P[mask, 0].max()),
                     "ymin": float(P[mask, 1].min()), "ymax": float(P[mask, 1].max())}
    rep["extent_m"] = ext
    rep["collar_top_m"] = SG.SHAFT_TOP
    for o in list(bpy.data.objects):
        if o.type == 'MESH' and o is not high and o not in lods and o is not sk:
            bpy.data.objects.remove(o)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"sneakers_{SEX}_master.blend"), compress=True)
    PL.to_centimetres(rig, lods)
    for i, o in enumerate(lods):
        PL.export_fbx(rig, [o], os.path.join(OUT, f"SKM_sneakers_{SEX}_LOD{i}.fbx"))
    json.dump(rep, open(os.path.join(OUT, f"sneakers_{SEX}_report.json"), "w"), indent=1)
    kit.log("DONE sneakers", SEX)


main()
