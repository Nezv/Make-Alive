"""Stage 4 (Blender -b): polo geometry -> rigged, UV'd, tear-zoned LOD0 + LOD1-3 in the MetaHuman rig's scene.
Env: SEX, OUT. Reads <OUT>/polo_<SEX>_geo.blend, writes <OUT>/polo_<SEX>_prep.blend."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np
from mathutils import Vector

import hkit
from hkit import RIGS, only, WORK, G, CFG

sex = os.environ.get("SEX", "F")
TILE = CFG["tile"]
LOD_TRIS = CFG["lods"]
bpy.ops.wm.open_mainfile(filepath=RIGS[sex])
skin = [o for o in bpy.data.objects if o.name.endswith("_skin")][0]
rig = bpy.data.objects["root"]
with bpy.data.libraries.load(os.path.join(WORK, f"{G}_{sex}_geo.blend")) as (src, dst):
    dst.objects = ["garment"]
    dst.materials = list(src.materials)
po = dst.objects[0]
bpy.context.scene.collection.objects.link(po)
po.name = po.data.name = f"{G}_{sex}_LOD0"
me = po.data
meta = json.loads(po["meta"])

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

# ---- UV0: tileable box projection, 6 cm per tile -----------------------------------------------------------------------------------
uv0 = me.uv_layers.new(name="UV0")
V = np.array([v.co[:] for v in me.vertices])
for p in me.polygons:
    nrm = np.abs(np.array(p.normal[:]))
    ax_ = int(nrm.argmax())
    for li in p.loop_indices:
        c = V[me.loops[li].vertex_index]
        if ax_ == 1:
            uv = (c[0], c[2])
        elif ax_ == 0:
            uv = (c[1], c[2])
        else:
            uv = (c[0], c[1])
        uv0.data[li].uv = (uv[0] / TILE, uv[1] / TILE)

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

if G == "beanie":
    hg = po.vertex_groups.new(name="head")
    hg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
    print("beanie: all weight on head")
else:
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
        if vpart[vi] == 0 or pv in (1, 2, 3, 4):
            vpart[vi] = pv
R = np.clip(armL * 1.15, 0, 1)
Gc = np.clip(armR * 1.15, 0, 1)
Bc = np.clip(1.0 - np.maximum(R, Gc), 0, 1)
band = np.isin(vpart, (1, 2, 3, 4)).astype(float)
dz = np.minimum(np.abs(V[:, 2] - meta["hem_z"]), 9)
ramp = np.clip(1.0 - np.abs(V[:, 2] - meta["hem_z"]) / 0.05, 0, 1) * (V[:, 2] > meta["hem_z"] - 0.06) * (V[:, 2] < meta["hem_z"] + 0.05)
Aw = np.maximum(band, ramp * (vpart == 0))
ca = me.color_attributes.new("TearZone", "BYTE_COLOR", "POINT")
col = np.stack([R, Gc, Bc, Aw], 1).astype(np.float32)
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
    o.name = o.data.name = f"{G}_{sex}_LOD{li}"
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
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, f"{G}_{sex}_prep.blend"))
print("SAVED prep")
