"""Flannel stage 4 (Blender -b): flannel geometry -> rigged, UV'd, tear-zoned LOD0 + LOD1-3 in the MetaHuman rig's scene.
Env: SEX, OUT. Reads <OUT>/polo_<SEX>_geo.blend, writes <OUT>/polo_<SEX>_prep.blend."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import mathutils
import numpy as np
from mathutils import Vector

import jkit
from jkit import RIGS, only, ArmGeo, Body, smoothstep, WORK, ANAME, JACKET, inner_union, push_clear, TARGET_CLEAR

sex = os.environ.get("SEX", "F")
OUT = WORK
TILE = 0.10
N_TORSO, N_ARM = 12, 4
LOD_TRIS = (None, 5200, 2300, 900)
bpy.ops.wm.open_mainfile(filepath=RIGS[sex])
skin = [o for o in bpy.data.objects if o.name.endswith("_skin")][0]
rig = bpy.data.objects["root"]
with bpy.data.libraries.load(os.path.join(OUT, f"{ANAME}_{sex}_geo.blend")) as (src, dst):
    dst.objects = ["jacket"]
    dst.materials = list(src.materials)
po = dst.objects[0]
bpy.context.scene.collection.objects.link(po)
po.name = po.data.name = f"{ANAME}_{sex}_LOD0"
me = po.data
meta = json.loads(po["meta"])

# ---- clearance: no cloth vertex closer than CLEAR to the skin (the cuffs flared into the hand's base); buttons follow the cloth under them ---------
CLEAR = 0.0022
from mathutils.bvhtree import BVHTree
_se = skin.evaluated_get(bpy.context.evaluated_depsgraph_get())
_sm = _se.to_mesh()
sk_bvh = BVHTree.FromPolygons([_se.matrix_world @ v.co for v in _sm.vertices], [tuple(p.vertices) for p in _sm.polygons])
bmc = bmesh.new()
bmc.from_mesh(me)
pl_ = bmc.faces.layers.int["part"]
vparts = {}
for f in bmc.faces:
    for v in f.verts:
        vparts.setdefault(v.index, set()).add(f[pl_])
cloth = [v for v in bmc.verts if (vparts[v.index] - {7, 4}) and v.co.z < 1.40]
btn = [v for v in bmc.verts if vparts[v.index] == {7}]
start = {v.index: v.co.copy() for v in bmc.verts}
for it in range(3):
    disp = {}
    for v in cloth:
        loc, nrm, _, dist = sk_bvh.find_nearest(v.co)
        sd = dist if (v.co - loc).dot(nrm) >= 0 else -dist
        if -0.03 < sd < CLEAR:                           # deeper than 3 cm = the skin is open there (neck cap), not a fit problem
            disp[v.index] = Vector(nrm) * (CLEAR - sd)
    for _ in range(2):                                  # spread the push to the neighbours so no spikes form
        spread = dict(disp)
        for v in cloth:
            if v.index in disp:
                continue
            nb = [disp[e.other_vert(v).index] for e in v.link_edges if e.other_vert(v).index in disp]
            if nb:
                spread[v.index] = sum(nb, Vector()) / len(nb) * 0.5
        disp = spread
    for v in cloth:
        if v.index in disp:
            v.co += disp[v.index]
kd = mathutils.kdtree.KDTree(len(cloth))
for k, v in enumerate(cloth):
    kd.insert(start[v.index], k)
kd.balance()
nmoved = sum(1 for v in cloth if (v.co - start[v.index]).length > 1e-6)
maxd = max([(v.co - start[v.index]).length for v in cloth] + [0.0])
for v in btn:
    _, k, _ = kd.find(v.co)
    v.co += cloth[k].co - start[cloth[k].index]
print("clearance: moved", nmoved, "cloth verts, max push mm", round(maxd * 1000, 1))
bmc.to_mesh(me)
bmc.free()
_se.to_mesh_clear()


# ---- the gate: every cloth vertex (collar and front edges too) stays >= 14.5 mm clear of the tee, henley, flannel and jeans -----------------------------
inner, _lay = inner_union(sex)
bmc = bmesh.new()
bmc.from_mesh(me)
bmc.normal_update()
pl_ = bmc.faces.layers.int["part"]
vparts = {}
for f in bmc.faces:
    for v in f.verts:
        vparts.setdefault(v.index, set()).add(f[pl_])
cloth = [v for v in bmc.verts if (vparts[v.index] - {7})]
btn = [v for v in bmc.verts if vparts[v.index] == {7}]
adj_ = {v.index: [e.other_vert(v).index for e in v.link_edges] for v in cloth}
idx_ = {v.index: k for k, v in enumerate(cloth)}
adjl = [[idx_[a] for a in adj_[v.index] if a in idx_] for v in cloth]
Pc = np.array([v.co[:] for v in cloth])
Nc = np.array([v.normal[:] for v in cloth])
start = {v.index: v.co.copy() for v in bmc.verts}
Pc2, dmin_before, nmv = push_clear(Pc, Nc, inner, adj=adjl, iters=4)
for v, p in zip(cloth, Pc2):
    v.co = Vector(p)
kd = mathutils.kdtree.KDTree(len(cloth))
for k, v in enumerate(cloth):
    kd.insert(start[v.index], k)
kd.balance()
for v in btn:
    _, k, _ = kd.find(v.co)
    v.co += cloth[k].co - start[cloth[k].index]
if btn:                                   # hardware too: nothing may sit closer than the gate to the inner layers (wrist zips over the cuffs)
    Pb = np.array([v.co[:] for v in btn])
    Pb2, _db, nb = push_clear(Pb, np.zeros_like(Pb), inner, iters=3)
    for v, p_ in zip(btn, Pb2):
        v.co = Vector(p_)
    print("hardware clearance: moved", nb, "verts, max push %.1f mm" % float(np.linalg.norm(Pb2 - Pb, axis=1).max() * 1000))
# hardware that ended up beneath the cloth (the cloth moved after the teeth/zips were laid): lift it to 0.5 mm above the nearest cloth face
_bmc_cl = [f for f in bmc.faces if f[pl_] != 7]
_bvc = mathutils.bvhtree.BVHTree.FromPolygons([tuple(v.co) for v in bmc.verts], [tuple(v.index for v in f.verts) for f in _bmc_cl])
_lift = 0
for v in btn:
    loc, nrm_, _fi, dist_ = _bvc.find_nearest(v.co, 0.03)
    if loc is not None:
        sg = (v.co - loc).dot(nrm_)
        if sg < 0.0005:
            v.co += nrm_ * (0.0005 - sg)
            _lift += 1
print("hardware lifted onto the cloth:", _lift)
print("inner clearance: min gap before %.1f mm, moved %d verts, max push %.1f mm" % (dmin_before * 1000, nmv, float(np.linalg.norm(Pc2 - Pc, axis=1).max() * 1000)))
bmc.to_mesh(me)
bmc.free()

# ---- triangulate n-gons only, tidy ------------------------------------------------------------------------------------------
bm = bmesh.new()
bm.from_mesh(me)
big = [f for f in bm.faces if len(f.verts) > 4]
bmesh.ops.triangulate(bm, faces=big, quad_method="BEAUTY", ngon_method="BEAUTY")
deg = [f for f in bm.faces if f.calc_area() < 1e-9]
bmesh.ops.delete(bm, geom=deg, context="FACES")
loose = [v for v in bm.verts if not v.link_faces]
print("loose verts removed", len(loose))
bmesh.ops.delete(bm, geom=loose, context="VERTS")
bm.to_mesh(me)
bm.free()
me.validate()
print("LOD0 tris", sum(len(p.vertices) - 2 for p in me.polygons), "verts", len(me.vertices))

# ---- UV0: grain-aligned, in tile units (1 = 5 cm of cloth). Warp runs down the body, along the sleeves, along the collar ----------------
import mathutils
_j = {bn.name: np.array(bn.head_local[:]) for bn in rig.data.bones}
ag = ArmGeo(_j)
V = np.array([v.co[:] for v in me.vertices])
part_a = np.array([d.value for d in me.attributes["part"].data])
side_a = np.array([d.value for d in me.attributes["side"].data]) if "side" in me.attributes else np.zeros(len(me.polygons), int)
yoke_a = np.array([d.value for d in me.attributes["yoke"].data]) if "yoke" in me.attributes else np.zeros(len(me.polygons), int)
cu_a = np.array([d.value for d in me.attributes["cu"].data])
cv_a = np.array([d.value for d in me.attributes["cv"].data])
# the torso's cross-section: an ellipse fitted at the chest, arc length -> a fraction of the way round
tz = _j["spine_03"][2]
torso_v = [V[i] for p in me.polygons if side_a[p.index] == 0 and part_a[p.index] == 0 for i in p.vertices if abs(V[i][2] - tz) < 0.05]
torso_v = np.array(torso_v)
EA = float(abs(torso_v[:, 0]).max())
EB = float((torso_v[:, 1].max() - torso_v[:, 1].min()) / 2)
EY0 = float((torso_v[:, 1].max() + torso_v[:, 1].min()) / 2)
PH = np.linspace(0, 2 * math.pi, 721)
SEG = np.sqrt((EA * np.cos(PH)) ** 2 + (EB * np.sin(PH)) ** 2)
SARC = np.concatenate([[0], np.cumsum((SEG[1:] + SEG[:-1]) / 2 * np.diff(PH))])
STOT = float(SARC[-1])
print("torso ellipse", EA, EB, EY0, "perimeter", STOT)


def torso_phi(P):
    return np.arctan2(P[:, 0] / EA, -(P[:, 1] - EY0) / EB)


def arc_of(phi):
    k = np.floor(phi / (2 * math.pi))
    return k * STOT + np.interp(phi - k * 2 * math.pi, PH, SARC)


def unwrap(angles):
    m = math.atan2(np.sin(angles).sum(), np.cos(angles).sum())
    return m + (angles - m + math.pi) % (2 * math.pi) - math.pi


uv0 = me.uv_layers.new(name="UV0")
sleeve_sign = {1: 1, 2: -1}
for p in me.polygons:
    li = list(p.loop_indices)
    vi = np.array([me.loops[l].vertex_index for l in li])
    Pp = V[vi]
    pt = part_a[p.index]
    sd = side_a[p.index]
    if pt == 4:                                              # collar: along its length, across its width
        uv = np.stack([cu_a[vi] / TILE, cv_a[vi] / TILE], 1)
    elif pt == 7:                                            # button: planar, tiny
        uv = Pp[:, [0, 2]] / 0.01
    elif pt in (2, 3) or sd in (1, 2):                      # cuffs and sleeves
        sgn = 1 if (pt == 2 or sd == 1) else -1
        t_, rho_, th_ = ag.param(Pp, sgn)
        th_ = unwrap(th_)
        a_ = N_ARM * th_ / (2 * math.pi)
        b_ = t_ / TILE
        uv = np.stack([b_, a_], 1) if pt in (2, 3) else np.stack([a_, b_], 1)     # the cuff's grain runs round the wrist
    else:                                                    # body, hem, placket, pocket: one continuous map
        phi = unwrap(torso_phi(Pp))
        a_ = N_TORSO * arc_of(phi) / STOT
        b_ = Pp[:, 2] / TILE
        uv = np.stack([b_, a_], 1) if yoke_a[p.index] else np.stack([a_, b_], 1)   # the yoke's grain runs across the shoulders
    for l, q in zip(li, uv):
        uv0.data[l].uv = (float(q[0]), float(q[1]))

# ---- UV1: non-overlapping atlas ------------------------------------------------------------------------------------------------
uv1 = me.uv_layers.new(name="UV1")
me.uv_layers.active = uv1
only([po])
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
bpy.ops.uv.average_islands_scale()
bpy.ops.uv.pack_islands(margin=0.003, rotate=False)
bpy.ops.object.mode_set(mode="OBJECT")
me.uv_layers.active = uv0
uv0.active_render = True

# ---- weights from the MetaHuman skin ------------------------------------------------------------------------------------------------
for g in skin.vertex_groups:
    po.vertex_groups.new(name=g.name)
mod = po.modifiers.new("wt", "DATA_TRANSFER")
mod.object = skin
mod.use_vert_data = True
mod.data_types_verts = {"VGROUP_WEIGHTS"}
mod.vert_mapping = "POLYINTERP_NEAREST"
only([po])
bpy.ops.object.datalayout_transfer(modifier=mod.name)
bpy.ops.object.modifier_apply(modifier=mod.name)
# a few smoothing passes to take the noise out, then 4 influences
_cnt = {}
for v in me.vertices:
    for g in v.groups:
        _cnt[po.vertex_groups[g.group].name] = _cnt.get(po.vertex_groups[g.group].name, 0) + 1
_nz = {}
for v in me.vertices:
    for g in v.groups:
        if g.weight > 0.01:
            _nz[po.vertex_groups[g.group].name] = _nz.get(po.vertex_groups[g.group].name, 0) + 1
print("after transfer nonzero", sorted(_nz.items()))
_n = len(me.vertices)
_G = len(po.vertex_groups)
_W = np.zeros((_n, _G))
for v in me.vertices:
    for g in v.groups:
        _W[v.index, g.group] = g.weight
_ed = np.array([e.vertices[:] for e in me.edges])
_deg = np.bincount(_ed.ravel(), minlength=_n).astype(float)
for _ in range(int(os.environ.get("WSMOOTH", "3"))):
    _acc = np.zeros_like(_W)
    np.add.at(_acc, _ed[:, 0], _W[_ed[:, 1]])
    np.add.at(_acc, _ed[:, 1], _W[_ed[:, 0]])
    _W = 0.5 * _W + 0.5 * _acc / np.maximum(_deg, 1)[:, None]
_W[_W < 0.01] = 0.0
# top 4 influences per vertex, normalised
_top = np.argsort(-_W, axis=1)[:, 4:]
np.put_along_axis(_W, _top, 0.0, axis=1)
_s = _W.sum(1, keepdims=True)
_W = _W / np.maximum(_s, 1e-9)
for vg in po.vertex_groups:
    vg.remove(range(_n))
for vi in range(_n):
    for gi in np.nonzero(_W[vi] > 0)[0]:
        po.vertex_groups[int(gi)].add([vi], float(_W[vi, gi]), "REPLACE")
print("unweighted verts", int((_s[:, 0] <= 0).sum()))
used = set()
for v in me.vertices:
    for g in v.groups:
        used.add(po.vertex_groups[g.group].name)
for g in list(po.vertex_groups):
    if g.name not in used:
        po.vertex_groups.remove(g)
print("bones used", len(po.vertex_groups), sorted(g.name for g in po.vertex_groups))
amod = po.modifiers.new("rig", "ARMATURE")
amod.object = rig
po.parent = rig

# ---- TearZone: R left arm/sleeve, G right arm/sleeve, B torso, A hem/cuff edge wear -------------------------------------------------------
names = {g.index: g.name for g in po.vertex_groups}
n = len(me.vertices)
armL = np.zeros(n)
armR = np.zeros(n)
for v in me.vertices:
    for g in v.groups:
        nm_ = names[g.group]
        if any(k in nm_ for k in ("upperarm", "lowerarm", "hand")):
            if nm_.endswith("_l"):
                armL[v.index] += g.weight
            elif nm_.endswith("_r"):
                armR[v.index] += g.weight
part_a = me.attributes["part"].data
vpart = np.full(n, 0)
for p in me.polygons:
    pv = part_a[p.index].value
    for vi in p.vertices:
        if vpart[vi] == 0 or pv in (1, 2, 3):
            vpart[vi] = pv
R = np.clip(armL * 1.15, 0, 1)
G = np.clip(armR * 1.15, 0, 1)
Bc = np.clip(1.0 - np.maximum(R, G), 0, 1)
band = np.isin(vpart, (1, 2, 3)).astype(float)
dz = np.minimum(np.abs(V[:, 2] - meta["hem0"]), 9)
ramp = np.clip(1.0 - np.abs(V[:, 2] - meta["hem0"]) / 0.05, 0, 1) * (V[:, 2] > meta["hem0"] - 0.06) * (V[:, 2] < meta["hem0"] + 0.12)
Aw = np.maximum(band, ramp * (vpart == 0))
ca = me.color_attributes.new("TearZone", "BYTE_COLOR", "POINT")
col = np.stack([R, G, Bc, Aw], 1).astype(np.float32)
ca.data.foreach_set("color", col.ravel())
me.color_attributes.active_color = ca
for k, a in enumerate(("R=left sleeve", "G=right sleeve", "B=torso", "A=hem/cuff edge wear")):
    pass
po["TearZone"] = "R=left arm/sleeve, G=right arm/sleeve, B=torso, A=hem/cuff edge wear"

# ---- smooth shading with sharp edges only where the pieces meet -------------------------------------------------------------------------
for p in me.polygons:
    p.use_smooth = True

# ---- LODs by decimation -----------------------------------------------------------------------------------------------------------------
only([po])
base_tris = sum(len(p.vertices) - 2 for p in me.polygons)
lods = [po]
for li, target in enumerate(LOD_TRIS):
    if target is None:
        continue
    o = po.copy()
    o.data = po.data.copy()
    o.name = o.data.name = f"{ANAME}_{sex}_LOD{li}"
    bpy.context.scene.collection.objects.link(o)
    only([o])
    d = o.modifiers.new("dec", "DECIMATE")
    d.decimate_type = "COLLAPSE"
    d.use_collapse_triangulate = True
    d.ratio = min(1.0, target / base_tris)
    d.delimit = {"UV"} if li == 1 else set()
    bpy.ops.object.modifier_apply(modifier="dec")
    o.parent = rig
    # armature modifier kept (copied); fix it
    for m_ in o.modifiers:
        if m_.type == "ARMATURE":
            m_.object = rig
    lods.append(o)
    print(f"LOD{li}", sum(len(p.vertices) - 2 for p in o.data.polygons), "tris")
for o in lods:
    o["meta"] = po["meta"]
# the body for the renders stays; a master copy of the settings
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, f"{ANAME}_{sex}_prep.blend"))
print("SAVED prep")
