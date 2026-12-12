"""Stage 2: the overcoat for one sex, finished: weld, UV1, weights, ClothPin/TearZone, bakes, LODs, pose tests, renders, masters, FBX.

`blender -b -P finish.py -- F|M [nobake]`  (run through tools\\night\\turn.py). Writes into assets\\garments\\wave3\\overcoat and
library\\gated\\characters\\M1_overcoat\\work (renders + stats_<sex>.json). Metres until the very end, then centimetres for the FBX.
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, kdtree

import build
import geo
import okit
from okit import log, smoothstep

RES0 = 1.12
LOD_TARGETS = (None, 6000, 3000, 1200)
PX = 2048
MATS = (("M_overcoat_wool", (0.74, 0.74, 0.72), 0.92), ("M_overcoat_lining", (0.68, 0.67, 0.65), 0.92),
        ("M_overcoat_button", (0.36, 0.33, 0.30), 0.45), ("M_overcoat_pocket", (0.10, 0.10, 0.10), 0.95))
PARTS = ("torso", "sleeve_L", "sleeve_R", "lapel_L", "lapel_R", "collar", "pocket", "button")


def tri_count(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


# ----------------------------------------------------------------------------------------------------------- mesh
def build_lod0(body):
    fit, M, T, sl = build.build_shell(body, RES0)
    build.orient(M, fit, sl)
    M = geo.solidify(M)
    ob = build.to_object(M, "overcoat_LOD0")
    me = ob.data
    for nm, c, r in MATS:
        me.materials.append(okit.make_mat(nm, c, r))
    pid = me.attributes.new("part_id", 'INT', 'FACE')
    pid.data.foreach_set("value", [PARTS.index(f[4]) for f in M.F])
    return fit, ob


def weld(ob, dist=1e-5):
    """Counts the vertices that sit on top of each other, then merges them."""
    me = ob.data
    kd = kdtree.KDTree(len(me.vertices))
    for v in me.vertices:
        kd.insert(v.co, v.index)
    kd.balance()
    pairs = 0
    for v in me.vertices:
        pairs += sum(1 for (_, i, _) in kd.find_range(v.co, dist) if i > v.index)
    bm = bmesh.new()
    bm.from_mesh(me)
    pid = bm.faces.layers.int.get("part_id")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-7, edges=bm.edges)
    bm.to_mesh(me)
    bm.free()
    me.update()
    return pairs


def vertex_parts(ob):
    me = ob.data
    pid = np.zeros(len(me.polygons), int)
    me.attributes["part_id"].data.foreach_get("value", pid)
    vp = np.full(len(me.vertices), -1)
    for p in me.polygons:
        for v in p.vertices:
            vp[v] = pid[p.index] if vp[v] < 0 else min(vp[v], pid[p.index])
    return vp


def uv1(ob, margin=0.004, angle=66):
    me = ob.data
    if "UV1" not in me.uv_layers:
        me.uv_layers.new(name="UV1")
    me.uv_layers.active = me.uv_layers["UV1"]
    okit.only([ob])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0.0, correct_aspect=True,
                             scale_to_bounds=False)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=margin, rotate=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    me.uv_layers.active = me.uv_layers["UV1"]


# ----------------------------------------------------------------------------------------------------------- weights
def transfer_weights(src, dst):
    dst.vertex_groups.clear()
    for g in src.vertex_groups:
        dst.vertex_groups.new(name=g.name)
    mod = dst.modifiers.new("wt", "DATA_TRANSFER")
    mod.object = src
    mod.use_vert_data = True
    mod.data_types_verts = {"VGROUP_WEIGHTS"}
    mod.vert_mapping = "POLYINTERP_NEAREST"
    okit.only([dst])
    bpy.ops.object.datalayout_transfer(modifier=mod.name)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def get_weights(ob):
    n = len(ob.data.vertices)
    names = {g.index: g.name for g in ob.vertex_groups}
    W = {}
    for v in ob.data.vertices:
        for g in v.groups:
            W.setdefault(names[g.group], np.zeros(n))[v.index] = g.weight
    return W


def set_weights(ob, W):
    ob.vertex_groups.clear()
    for name, w in W.items():
        g = ob.vertex_groups.new(name=name)
        for i in np.nonzero(w > 0.004)[0]:
            g.add([int(i)], float(w[i]), 'REPLACE')


def limit_normalize(ob, k=4):
    okit.only([ob])
    bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=k)
    bpy.ops.object.vertex_group_clean(group_select_mode='ALL', limit=0.01)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL', lock_active=False)


def skin_coat(body, ob, vp, fit):
    transfer_weights(body.skin, ob)
    W = get_weights(ob)
    V = np.array([v.co[:] for v in ob.data.vertices])
    zt = body.j["thigh_l"][2]
    k = 0.5 * smoothstep(zt, zt - 0.30, V[:, 2])
    k[(vp == PARTS.index("sleeve_L")) | (vp == PARTS.index("sleeve_R"))] = 0.0
    # the body of the coat never follows an arm below the armpit: arm weights fade out under the shoulder dome
    keep = smoothstep(fit.z_arm - 0.02, fit.z_arm + 0.08, V[:, 2])
    trunk = ~((vp == PARTS.index("sleeve_L")) | (vp == PARTS.index("sleeve_R")))
    for nm in W:
        if any(key in nm for key in okit.ARM_KEYS):
            W[nm] = np.where(trunk, W[nm] * keep, W[nm])
    # a sleeve follows the arm: away from the shoulder its trunk weights (the nearest body surface is the ribs) fade out
    for side in "LR":
        m = vp == PARTS.index("sleeve_" + side)
        t, _ = sleeve_t(body, V, side)
        fade = 1 - smoothstep(0.10, 0.28, t)
        for nm in W:
            if not any(key in nm for key in okit.ARM_KEYS):
                W[nm] = np.where(m, W[nm] * fade, W[nm])
    pel = "pelvis" if "pelvis" in W or "pelvis" in body.j else None
    if pel:
        for nm in W:
            W[nm] = W[nm] * (1 - k)
        W.setdefault(pel, np.zeros(len(V)))
        W[pel] = W[pel] + k
    set_weights(ob, W)
    limit_normalize(ob, 4)


# ----------------------------------------------------------------------------------------------------------- attributes
def set_color(me, name, rgba_per_vertex):
    if name in me.color_attributes:
        me.color_attributes.remove(me.color_attributes[name])
    ca = me.color_attributes.new(name, 'BYTE_COLOR', 'CORNER')
    vi = np.zeros(len(me.loops), int)
    me.loops.foreach_get("vertex_index", vi)
    ca.data.foreach_set("color", np.asarray(rgba_per_vertex)[vi].ravel().astype(np.float32))


def sleeve_t(body, V, side):
    sh = body.j["upperarm_" + side.lower()]
    hd = body.j["hand_" + side.lower()]
    L = np.linalg.norm(hd - sh)
    return np.clip(np.linalg.norm(V - sh, axis=1) / L, 0, 1.3), L


def attributes(body, ob, vp, fit):
    me = ob.data
    V = np.array([v.co[:] for v in me.vertices])
    n = len(V)
    pin = np.zeros(n)
    tear = np.zeros((n, 4))
    zw = body.j.get("spine_01", body.j["pelvis"] if "pelvis" in body.j else body.j["thigh_l"])[2]
    pin_z = smoothstep(zw - 0.10, zw + 0.10, V[:, 2])
    hem = 1 - smoothstep(fit.z_hem, fit.z_hem + 0.10, V[:, 2])
    for side, ch in (("L", 0), ("R", 1)):
        m = vp == PARTS.index("sleeve_" + side)
        t, L = sleeve_t(body, V, side)
        pin[m] = 1 - smoothstep(0.30, 0.95, t[m])
        tear[m, ch] = 1.0
        tmax = t[m].max()
        tear[m, 3] = 1 - smoothstep(0.0, 0.07, (tmax - t[m]) * L)
    other = ~((vp == PARTS.index("sleeve_L")) | (vp == PARTS.index("sleeve_R")))
    pin[other] = pin_z[other]
    for nm in ("lapel_L", "lapel_R", "collar"):
        pin[vp == PARTS.index(nm)] = 1.0
    for nm in ("torso", "pocket", "button", "lapel_L", "lapel_R"):
        tear[vp == PARTS.index(nm), 2] = 1.0
    skirt = other & (vp != PARTS.index("collar"))
    tear[skirt, 3] = np.maximum(tear[skirt, 3], hem[skirt])
    set_color(me, "ClothPin", np.stack([pin, pin, pin, np.ones(n)], 1))
    set_color(me, "TearZone", tear)
    # wear: sharp edges (hem walls, cuffs, lapel and pocket edges), convex ridges and the hem/cuff zone
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    sharp = np.zeros(n)
    convex = np.zeros(n)
    for v in bm.verts:
        ang = 0.0
        for e in v.link_edges:
            if len(e.link_faces) == 2:
                ang = max(ang, e.calc_face_angle(0.0))
            elif len(e.link_faces) == 1:
                ang = max(ang, 1.5)
        sharp[v.index] = ang
        if v.link_edges:
            c = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges)
            convex[v.index] = (v.co - c).dot(v.normal)
    bm.free()
    cv = convex / max(np.percentile(np.abs(convex), 98), 1e-9)
    wear = np.clip(0.85 * tear[:, 3] + 0.95 * smoothstep(0.45, 1.3, sharp) + 0.35 * np.clip(cv, 0, 1), 0, 1)
    if "wear" in me.attributes:
        me.attributes.remove(me.attributes["wear"])
    a = me.attributes.new("wear", 'FLOAT', 'POINT')
    a.data.foreach_set("value", wear.astype(np.float32))
    return pin, tear, wear


def copy_point_data(src, dst):
    """LODs take ClothPin / TearZone / wear from the nearest LOD0 vertex."""
    kd = kdtree.KDTree(len(src.data.vertices))
    for v in src.data.vertices:
        kd.insert(v.co, v.index)
    kd.balance()
    idx = np.array([kd.find(v.co)[1] for v in dst.data.vertices])
    for nm in ("ClothPin", "TearZone"):
        ca = src.data.color_attributes[nm]
        vi = np.zeros(len(src.data.loops), int)
        src.data.loops.foreach_get("vertex_index", vi)
        col = np.zeros(len(ca.data) * 4)
        ca.data.foreach_get("color", col)
        col = col.reshape(-1, 4)
        per_v = np.zeros((len(src.data.vertices), 4))
        per_v[vi] = col
        set_color(dst.data, nm, per_v[idx])


# ----------------------------------------------------------------------------------------------------------- LODs
def make_lod(src, name, target):
    ob = src.copy()
    ob.data = src.data.copy()
    ob.name = ob.data.name = name
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = None
    okit.only([ob])
    for _ in range(3):
        n = tri_count(ob)
        if abs(n - target) / target < 0.04:
            break
        m = ob.modifiers.new("dec", 'DECIMATE')
        m.decimate_type = 'COLLAPSE'
        m.use_collapse_triangulate = True
        m.ratio = min(0.98, target / n)
        bpy.ops.object.modifier_apply(modifier=m.name)
    return ob


# ----------------------------------------------------------------------------------------------------------- bakes
def new_image(name, px, color):
    im = bpy.data.images.new(name, px, px, alpha=False, float_buffer=False)
    im.generated_color = color
    im.colorspace_settings.name = 'Non-Color'
    return im


def bake_pass(high, low, kind, img, margin=8, extrusion=0.004, ray=0.02, samples=16):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples if kind in ('AO',) else 1
    nodes = []
    for m in low.data.materials:
        m.use_nodes = True
        nt = m.node_tree
        nd = nt.nodes.new('ShaderNodeTexImage')
        nd.image = img
        nt.nodes.active = nd
        nodes.append((nt, nd))
    for o in bpy.data.objects:
        o.select_set(False)
    if high is not None:
        high.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    bs = sc.render.bake
    bs.use_selected_to_active = high is not None
    bs.cage_extrusion = extrusion
    bs.max_ray_distance = ray
    bs.margin = margin
    bs.use_clear = False
    bpy.ops.object.bake(type=kind)
    for nt, nd in nodes:
        nt.nodes.remove(nd)


def save_png(img, path):
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()


def make_high(low):
    hi = low.copy()
    hi.data = low.data.copy()
    hi.name = hi.data.name = "overcoat_high"
    bpy.context.scene.collection.objects.link(hi)
    okit.only([hi])
    s = hi.modifiers.new("sub", 'SUBSURF')
    s.subdivision_type = 'SIMPLE'
    s.levels = s.render_levels = 3
    bpy.ops.object.modifier_apply(modifier=s.name)
    tx = bpy.data.textures.new("wool_twill", 'CLOUDS')
    tx.noise_scale = 0.045
    tx.noise_depth = 2
    d = hi.modifiers.new("wool", 'DISPLACE')
    d.texture = tx
    d.texture_coords = 'UV'
    d.uv_layer = "UV0"
    d.direction = 'NORMAL'
    d.strength = 0.0011
    d.mid_level = 0.5
    bpy.ops.object.modifier_apply(modifier=d.name)
    return hi


def wear_material():
    m = bpy.data.materials.new("m_wear_bake")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    a = nt.nodes.new('ShaderNodeAttribute')
    a.attribute_name = "wear"
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 90.0
    nz.inputs['Detail'].default_value = 6.0
    co = nt.nodes.new('ShaderNodeTexCoord')
    nt.links.new(co.outputs['Object'], nz.inputs['Vector'])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['To Min'].default_value = 0.55
    mr.inputs['To Max'].default_value = 1.15
    nt.links.new(nz.outputs['Fac'], mr.inputs['Value'])
    mul = nt.nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    mul.use_clamp = True
    nt.links.new(a.outputs['Fac'], mul.inputs[0])
    nt.links.new(mr.outputs['Result'], mul.inputs[1])
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(mul.outputs[0], em.inputs['Color'])
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    return m


def run_bakes(low, sex, nobake=False):
    paths = {k: os.path.join(okit.OUT_ASSETS, f"T_overcoat_{sex}_{k}.png") for k in ("N", "AO", "Wear")}
    if nobake and all(os.path.exists(p) for p in paths.values()):
        return paths
    low.data.uv_layers.active = low.data.uv_layers["UV1"]
    hi = make_high(low)
    log("high tris", tri_count(hi))
    img = new_image("bake_n", PX, (0.5, 0.5, 1, 1))
    bake_pass(hi, low, 'NORMAL', img)
    save_png(img, paths["N"])
    bpy.data.objects.remove(hi)
    img = new_image("bake_ao", PX, (1, 1, 1, 1))
    bpy.context.scene.cycles.samples = 16
    bake_pass(None, low, 'AO', img, margin=8)
    save_png(img, paths["AO"])
    orig = list(low.data.materials)
    wm = wear_material()
    for i in range(len(orig)):
        low.data.materials[i] = wm
    img = new_image("bake_wear", PX, (0, 0, 0, 1))
    bake_pass(None, low, 'EMIT', img)
    save_png(img, paths["Wear"])
    for i, m in enumerate(orig):
        low.data.materials[i] = m
    return paths


def hook_textures(ob, paths):
    for m in ob.data.materials:
        if m.name not in ("M_overcoat_wool", "M_overcoat_lining"):
            continue
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        uvn = nt.nodes.new('ShaderNodeUVMap')
        uvn.uv_map = "UV1"
        tn = nt.nodes.new('ShaderNodeTexImage')
        tn.image = bpy.data.images.load(paths["N"], check_existing=True)
        tn.image.colorspace_settings.name = 'Non-Color'
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.uv_map = "UV1"
        nt.links.new(uvn.outputs['UV'], tn.inputs['Vector'])
        nt.links.new(tn.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
        ta = nt.nodes.new('ShaderNodeTexImage')
        ta.image = bpy.data.images.load(paths["AO"], check_existing=True)
        ta.image.colorspace_settings.name = 'Non-Color'
        nt.links.new(uvn.outputs['UV'], ta.inputs['Vector'])
        mix = nt.nodes.new('ShaderNodeMix')
        mix.data_type = 'RGBA'
        mix.blend_type = 'MULTIPLY'
        mix.inputs['Factor'].default_value = 0.8 if m.name == 'M_overcoat_wool' else 0.25
        mix.inputs['A'].default_value = tuple(b.inputs['Base Color'].default_value)
        nt.links.new(ta.outputs['Color'], mix.inputs['B'])
        nt.links.new(mix.outputs['Result'], b.inputs['Base Color'])


# ----------------------------------------------------------------------------------------------------------- reports
def mesh_report(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.edges.ensure_lookup_table()
    nonman = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    boundary = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    zero = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
    loose = sum(1 for v in bm.verts if not v.link_edges)
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    bm.free()
    kd = kdtree.KDTree(len(ob.data.vertices))
    for v in ob.data.vertices:
        kd.insert(v.co, v.index)
    kd.balance()
    coinc = sum(1 for v in ob.data.vertices for (_, i, _) in kd.find_range(v.co, 1e-5) if i > v.index)
    used = {g.group for v in ob.data.vertices for g in v.groups}
    uv1b = np.zeros(len(ob.data.loops) * 2)
    ob.data.uv_layers["UV1"].data.foreach_get("uv", uv1b)
    uv1b = uv1b.reshape(-1, 2)
    return {"tris": tris, "verts": len(ob.data.vertices), "nonmanifold_edges": nonman, "boundary_edges": boundary,
            "zero_area_faces": zero, "loose_verts": loose, "coincident_pairs": coinc, "bones_used": len(used),
            "uv1_min": [float(uv1b[:, 0].min()), float(uv1b[:, 1].min())], "uv1_max": [float(uv1b[:, 0].max()), float(uv1b[:, 1].max())],
            "color_layers": [c.name for c in ob.data.color_attributes], "uv_layers": [u.name for u in ob.data.uv_layers],
            "materials": [m.name for m in ob.data.materials]}


# ----------------------------------------------------------------------------------------------------------- poses
def rot_bone(rig, name, axis, deg):
    pb = rig.pose.bones[name]
    h = Vector(pb.head)
    R = Matrix.Rotation(math.radians(deg), 4, axis)
    pb.matrix = Matrix.Translation(h) @ R @ Matrix.Translation(-h) @ pb.matrix
    bpy.context.view_layer.update()


def reset_pose(rig):
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def pose(rig, kind):
    reset_pose(rig)
    if kind == "arms_down":
        rot_bone(rig, "upperarm_l", 'Y', 35)
        rot_bone(rig, "upperarm_r", 'Y', -35)
    elif kind == "arms_up":
        rot_bone(rig, "upperarm_l", 'Y', -45)
        rot_bone(rig, "upperarm_r", 'Y', 45)
    elif kind == "stride":
        rot_bone(rig, "thigh_l", 'X', -30)
        rot_bone(rig, "calf_l", 'X', 18)
        rot_bone(rig, "thigh_r", 'X', 20)
        rot_bone(rig, "calf_r", 'X', 6)
        rot_bone(rig, "upperarm_l", 'X', 18)
        rot_bone(rig, "upperarm_r", 'X', -18)
    bpy.context.view_layer.update()


def attach(rig, ob):
    ob.parent = rig
    ob.matrix_parent_inverse = Matrix.Identity(4)
    if not any(m.type == 'ARMATURE' for m in ob.modifiers):
        ob.modifiers.new("rig", "ARMATURE").object = rig


def to_centimetres(rig, objs):
    grow = Matrix.Scale(100, 4)
    bpy.context.scene.unit_settings.scale_length = 0.01
    rig.data.transform(grow)
    for o in objs:
        o.data.transform(grow)
        o.matrix_parent_inverse = Matrix.Identity(4)


def export_fbx(rig, mesh, path):
    okit.only([rig, mesh])
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
                             use_mesh_modifiers=False, mesh_smooth_type="FACE", bake_anim=False, apply_scale_options="FBX_SCALE_NONE",
                             colors_type='LINEAR')


# ----------------------------------------------------------------------------------------------------------- main
def show_only(objs):
    for o in bpy.data.objects:
        if o.type == 'MESH' and (o.name.startswith("SKM_") or o.name.startswith("wire")):
            o.hide_render = o not in objs
            o.hide_viewport = o.hide_render


def main():
    a = okit.args()
    sex = a[0]
    nobake = "nobake" in a
    os.makedirs(okit.OUT_ASSETS, exist_ok=True)
    os.makedirs(okit.WORK, exist_ok=True)
    body = okit.Body(sex)
    log("bones", sorted(body.j)[:12], "...", len(body.j))
    fit, lod0 = build_lod0(body)
    stats = {"sex": sex, "res": RES0}
    stats["precoincident_pairs"] = weld(lod0)
    vp = vertex_parts(lod0)
    log("lod0 tris after weld", tri_count(lod0), "coincident pairs merged", stats["precoincident_pairs"])
    uv1(lod0)
    skin_coat(body, lod0, vp, fit)
    attributes(body, lod0, vp, fit)
    paths = run_bakes(lod0, sex, nobake)
    lods = [lod0]
    for i, t in enumerate(LOD_TARGETS[1:], 1):
        lo = make_lod(lod0, f"overcoat_LOD{i}", t)
        transfer_weights(lod0, lo)
        limit_normalize(lo, 4)
        copy_point_data(lod0, lo)
        lods.append(lo)
    for i, o in enumerate(lods):
        o.name = o.data.name = f"SKM_overcoat_{sex}_LOD{i}"
        stats[f"LOD{i}"] = mesh_report(o)
        log(f"LOD{i}", stats[f"LOD{i}"])
    for o in lods:
        hook_textures(o, paths)
        attach(body.rig, o)
    rig = body.rig
    # ---- pictures
    sc = bpy.context.scene
    zc = 1.0 if sex == "F" else 1.05
    zn = fit.z_neck
    body.skin.data.materials.clear()
    body.skin.data.materials.append(okit.make_mat("skin", (0.55, 0.42, 0.36), 0.6))
    with bpy.data.libraries.load(okit.PLAIN[sex]) as (src, dst):
        dst.meshes = [m for m in src.meshes]
    pm = max(dst.meshes, key=lambda m: len(m.vertices))
    plain = bpy.data.objects.new("plainbody", pm)
    sc.collection.objects.link(plain)
    pm.materials.clear()
    pm.materials.append(okit.make_mat("skin2", (0.55, 0.42, 0.36), 0.6))
    plain.hide_render = True
    W, H = 600, 800
    okit.setup_render((W, H))
    body.skin.hide_render = True
    plain.hide_render = False
    for nm, az, el in (("front", 0, 5), ("q", 35, 8), ("side", 90, 5), ("back", 180, 5)):
        show_only([lods[0]])
        okit.shoot(os.path.join(okit.WORK, f"f_{sex}_{nm}.png"), (0, 0, zc), az, el, 2.9, 60, size=(W, H))
    okit.shoot(os.path.join(okit.WORK, f"f_{sex}_close.png"), (0.05, 0, zn - 0.18), 18, 14, 0.95, 70, size=(W, H))
    okit.shoot(os.path.join(okit.WORK, f"f_{sex}_pocket.png"), (0.12, 0, fit.z_s), 25, 6, 1.0, 70, size=(W, H))
    okit.shoot(os.path.join(okit.WORK, f"f_{sex}_neck.png"), (0, 0, zn - 0.05), 20, 30, 0.85, 60, size=(W, H))
    # wireframe LOD0
    wire = lods[0].copy()
    wire.data = lods[0].data.copy()
    wire.name = "wire"
    sc.collection.objects.link(wire)
    wire.parent = None
    wire.modifiers.clear()
    wm = wire.modifiers.new("w", 'WIREFRAME')
    wm.thickness = 0.0007
    wm.use_replace = True
    wire.data.materials.clear()
    wire.data.materials.append(okit.make_mat("m_wire", (0.03, 0.03, 0.03), 1.0))
    wire.location = (0, 0, 0)
    show_only([wire, lods[0]])
    okit.shoot(os.path.join(okit.WORK, f"f_{sex}_wire.png"), (0, 0, zc), 20, 6, 2.9, 60, size=(W, H))
    bpy.data.objects.remove(wire)
    # LOD0 | LOD2 side by side: LOD2 shifted along X for one frame
    show_only([lods[0], lods[2]])
    for o in lods:
        o.hide_viewport = False
    rig_loc = rig.location.copy()
    # render LOD2 alone, then LOD0 alone, merged by the sheet script
    show_only([lods[2]])
    okit.shoot(os.path.join(okit.WORK, f"f_{sex}_lod2.png"), (0, 0, zc), 25, 6, 2.9, 60, size=(W, H))
    show_only([lods[0]])
    okit.shoot(os.path.join(okit.WORK, f"f_{sex}_lod0.png"), (0, 0, zc), 25, 6, 2.9, 60, size=(W, H))
    # pose tests (LOD0) on the rigged body
    plain.hide_render = True
    body.skin.hide_render = False
    hand0 = Vector(rig.pose.bones["hand_l"].head)
    for kind, az in (("arms_down", 0), ("arms_up", 0), ("stride", 90)):
        pose(rig, kind)
        stats[f"pose_{kind}_hand_l_z"] = float(rig.pose.bones["hand_l"].head.z)
        okit.shoot(os.path.join(okit.WORK, f"f_{sex}_{kind}.png"), (0, 0, zc), az, 5, 3.2, 60, size=(W, H))
    reset_pose(rig)
    stats["rest_hand_l_z"] = float(hand0.z)
    stats["z_hem"] = float(fit.z_hem)
    with open(os.path.join(okit.WORK, f"stats_{sex}.json"), "w") as f:
        json.dump(stats, f, indent=1)
    # ---- master (metres, rest pose)
    for o in bpy.data.objects:
        if o.type == 'MESH':
            o.hide_viewport = False
            o.hide_render = False
    bpy.ops.file.make_paths_relative()
    master = os.path.join(okit.OUT_ASSETS, f"overcoat_{sex}_master.blend")
    bpy.ops.wm.save_as_mainfile(filepath=master, compress=True)
    # ---- FBX (centimetres)
    to_centimetres(rig, lods)
    for i, o in enumerate(lods):
        export_fbx(rig, o, os.path.join(okit.OUT_ASSETS, f"SKM_overcoat_{sex}_LOD{i}.fbx"))
    log("done", sex)


main()
