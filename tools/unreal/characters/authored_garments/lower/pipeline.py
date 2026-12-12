"""S127 M1 lower garments: the finishing steps both garments share (inside Blender): UV1 atlas, LODs, bakes, stitches, FBX, material preview."""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFilter

import kit


# ------------------------------------------------------------------------------------------------------------- UV1
def uv1_smart(ob, margin=0.004, angle=66, keep0="UV0"):
    me = ob.data
    if "UV1" not in me.uv_layers:
        me.uv_layers.new(name="UV1")
    me.uv_layers.active = me.uv_layers["UV1"]
    kit.only([ob])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0.0, correct_aspect=True,
                             scale_to_bounds=False)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=margin, rotate=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    me.uv_layers.active = me.uv_layers["UV1"]
    me.uv_layers["UV1"].active_render = True


# ------------------------------------------------------------------------------------------------------------- LODs
def make_lod(src, name, target_tris):
    ob = src.copy()
    ob.data = src.data.copy()
    ob.name = ob.data.name = name
    bpy.context.scene.collection.objects.link(ob)
    # triangle count now
    n = kit.tri_count(ob)
    if target_tris < n:
        kit.only([ob])
        m = ob.modifiers.new("dec", 'DECIMATE')
        m.decimate_type = 'COLLAPSE'
        m.use_collapse_triangulate = True
        m.ratio = min(1.0, target_tris / n)
        m.delimit = {'UV'} if target_tris > 0.3 * n else set()
        bpy.ops.object.modifier_apply(modifier=m.name)
        for _ in range(3):  # refine the ratio to land near the target
            n2 = kit.tri_count(ob)
            if abs(n2 - target_tris) / target_tris < 0.06:
                break
            break
    return ob


# ------------------------------------------------------------------------------------------------------------- images
def img_to_np(img):
    a = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(a)
    px = img.size[0]
    return a.reshape(img.size[1], img.size[0], 4)


def np_to_img(name, arr):
    h, w = arr.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=False)
    out = np.ones((h, w, 4), np.float32)
    out[..., :arr.shape[2]] = arr[..., :4] if arr.shape[2] >= 4 else arr
    img.pixels.foreach_set(out.ravel())
    return img


def save_np(arr, path):
    a = np.clip(arr[..., :3], 0, 1)
    Image.fromarray((a[::-1] * 255 + 0.5).astype(np.uint8)).save(path)


# ------------------------------------------------------------------------------------------------------------- stitches
def stitch_normal(ob, edges, px, uv_name="UV1", dash=0.0034, gap=0.0024, width=0.0012, strength=2.2, ss=2):
    """A tangent-space normal offset (px,px,3) holding stitch dashes along the given mesh edges (vertex index pairs)."""
    me = ob.data
    want = {frozenset(e) for e in edges}
    uv = me.uv_layers[uv_name].data
    co = np.array([v.co[:] for v in me.vertices])
    found = {}
    for p in me.polygons:
        n = p.loop_total
        for i in range(n):
            l0, l1 = p.loop_start + i, p.loop_start + (i + 1) % n
            a, b = me.loops[l0].vertex_index, me.loops[l1].vertex_index
            key = frozenset((a, b))
            if key in want and key not in found:
                found[key] = (np.array(uv[l0].uv), np.array(uv[l1].uv), a, b)
    S = px * ss
    im = Image.new("L", (S, S), 0)
    dr = ImageDraw.Draw(im)
    for key, (ua, ub, a, b) in found.items():
        L = float(np.linalg.norm(co[a] - co[b]))
        if L < 1e-6:
            continue
        uvl = float(np.linalg.norm(ua - ub))
        k = uvl / L                         # uv per metre here
        n = max(1, int(round(L / (dash + gap))))
        for i in range(n):
            t0 = (i + 0.5) / n - 0.5 * dash / L * (1.0)
            t1 = (i + 0.5) / n + 0.5 * dash / L * (1.0)
            t0, t1 = max(t0, 0), min(t1, 1)
            p0, p1 = ua + (ub - ua) * t0, ua + (ub - ua) * t1
            dr.line([(p0[0] * S, (1 - p0[1]) * S), (p1[0] * S, (1 - p1[1]) * S)], fill=255, width=max(1, int(round(width * k * S))))
    im = im.resize((px, px), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.8))
    H = np.asarray(im, np.float32)[::-1] / 255.0   # row 0 = v 0
    gy, gx = np.gradient(H)
    n = np.stack([-gx * strength * 2, -gy * strength * 2, np.ones_like(H)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n, H


def combine_normal(base_img_arr, extra_n, mask=None):
    """Add a normal offset (n_extra) to a baked tangent normal map (rgb 0..1)."""
    b = base_img_arr[..., :3] * 2 - 1
    e = extra_n
    r = np.stack([b[..., 0] + e[..., 0], b[..., 1] + e[..., 1], b[..., 2] * np.maximum(e[..., 2], 0.2)], axis=-1)
    r /= np.linalg.norm(r, axis=-1, keepdims=True)
    return r * 0.5 + 0.5


# ------------------------------------------------------------------------------------------------------------- bakes
def pointiness_material(name="m_point", lo=0.46, hi=0.62):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    g = nt.nodes.new('ShaderNodeNewGeometry')
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = lo
    mr.inputs['From Max'].default_value = hi
    em = nt.nodes.new('ShaderNodeEmission')
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(g.outputs['Pointiness'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], em.inputs['Color'])
    nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    return m


def emit_attribute_material(name, attr):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    a = nt.nodes.new('ShaderNodeAttribute')
    a.attribute_name = attr
    em = nt.nodes.new('ShaderNodeEmission')
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(a.outputs['Color'], em.inputs['Color'])
    nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    return m


def bake_maps(high, low, px, prefix, stitch_edges=None, wear_attr="wear", extrusion=0.004, ray=0.02, uv="UV1", ao_samples=16,
              edge_lo=0.47, edge_hi=0.60, ao_high=True, ao_distance=0.12):
    """Normal, AO and the wear mask of `low` baked from `high`. Returns dict of file paths; writes PNGs at prefix_{N,AO,Wear}.png."""
    low.data.uv_layers.active = low.data.uv_layers[uv]
    if uv in high.data.uv_layers:
        high.data.uv_layers.active = high.data.uv_layers[uv]
    out = {}
    # make sure every low material has a node tree
    for m in low.data.materials:
        m.use_nodes = True
    img = kit.new_image("bake_n", px, (0.5, 0.5, 1, 1))
    kit.bake_pass(high, low, 'NORMAL', img, margin=8, extrusion=extrusion, ray=ray)
    n_arr = img_to_np(img).copy()
    if stitch_edges:
        sn, H = stitch_normal(low, stitch_edges, px, uv)
        n_arr[..., :3] = combine_normal(n_arr, sn)
    save_np(n_arr, prefix + "_N.png")
    out["N"] = prefix + "_N.png"
    img = kit.new_image("bake_ao", px, (1, 1, 1, 1))
    if ao_high:
        kit.bake_pass(high, low, 'AO', img, margin=8, extrusion=extrusion, ray=ray, samples=ao_samples)
    else:  # the low mesh's own occlusion (the draped high mesh's layers and the coarse surface fight at the folds)
        w = bpy.context.scene.world
        if w:
            w.light_settings.distance = ao_distance
        high.hide_render = True  # it lies on the low mesh: every ray would hit it
        kit.bake_pass(None, low, 'AO', img, margin=8, samples=ao_samples)
        high.hide_render = False
    ao = img_to_np(img)
    save_np(ao, prefix + "_AO.png")
    out["AO"] = prefix + "_AO.png"
    # wear: R convex-edge wear from the high mesh's pointiness, G/B from the low mesh's `wear` colour attribute
    saved = list(high.data.materials)
    pm = pointiness_material(lo=edge_lo, hi=edge_hi)
    high.data.materials.clear()
    high.data.materials.append(pm)
    for p in high.data.polygons:
        p.material_index = 0
    img_r = kit.new_image("bake_wr", px, (0, 0, 0, 1))
    # the low mesh needs an active image node in each of its materials
    kit.bake_pass(high, low, 'EMIT', img_r, margin=8, extrusion=extrusion, ray=ray)
    wr = img_to_np(img_r)[..., 0]
    high.data.materials.clear()
    for m in saved:
        high.data.materials.append(m)
    mats_low = list(low.data.materials)
    em = emit_attribute_material("m_wearattr", wear_attr)
    idx = [p.material_index for p in low.data.polygons]
    low.data.materials.clear()
    low.data.materials.append(em)
    for p in low.data.polygons:
        p.material_index = 0
    img_g = kit.new_image("bake_wg", px, (0, 0, 0, 1))
    kit.bake_pass(None, low, 'EMIT', img_g, margin=8)
    wgb = img_to_np(img_g)
    low.data.materials.clear()
    for m in mats_low:
        low.data.materials.append(m)
    for p, i in zip(low.data.polygons, idx):
        p.material_index = i
    wear = np.stack([wr, wgb[..., 1], wgb[..., 2]], axis=-1)
    save_np(wear, prefix + "_Wear.png")
    out["Wear"] = prefix + "_Wear.png"
    return out


# ------------------------------------------------------------------------------------------------------------- preview materials
def hook_textures(ob, files, uv="UV1", base_colors=None, slots=None):
    """Give each material slot of `ob` a normal-map (and AO-multiplied base colour) from the baked PNGs, for the preview."""
    nimg = bpy.data.images.load(files["N"])
    nimg.colorspace_settings.name = 'Non-Color'
    aimg = bpy.data.images.load(files["AO"])
    aimg.colorspace_settings.name = 'Non-Color'
    for m in ob.data.materials:
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        uvn = nt.nodes.new('ShaderNodeUVMap')
        uvn.uv_map = uv
        tn = nt.nodes.new('ShaderNodeTexImage')
        tn.image = nimg
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.uv_map = uv
        nm.inputs['Strength'].default_value = 1.0
        nt.links.new(uvn.outputs['UV'], tn.inputs['Vector'])
        nt.links.new(tn.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
        ta = nt.nodes.new('ShaderNodeTexImage')
        ta.image = aimg
        nt.links.new(uvn.outputs['UV'], ta.inputs['Vector'])
        mix = nt.nodes.new('ShaderNodeMix')
        mix.data_type = 'RGBA'
        mix.blend_type = 'MULTIPLY'
        mix.inputs['Factor'].default_value = 1.0
        base = bsdf.inputs['Base Color'].default_value
        mix.inputs['A'].default_value = tuple(base)
        nt.links.new(ta.outputs['Color'], mix.inputs['B'])
        nt.links.new(mix.outputs['Result'], bsdf.inputs['Base Color'])


# ------------------------------------------------------------------------------------------------------------- FBX
def export_fbx(rig, meshes, path):
    """Skeletal-mesh FBX in centimetres (the scene is scaled by the caller). meshes: list of objects already parented to rig."""
    kit.only([rig] + list(meshes))
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
                             use_mesh_modifiers=False, mesh_smooth_type="FACE", bake_anim=False, apply_scale_options="FBX_SCALE_NONE")


def to_centimetres(rig, objs):
    grow = Matrix.Scale(100, 4)
    bpy.context.scene.unit_settings.scale_length = 0.01
    rig.data.transform(grow)
    for o in objs:
        o.data.transform(grow)
        if o.parent is None:
            o.parent = rig
        if not any(m.type == 'ARMATURE' for m in o.modifiers):
            o.modifiers.new("rig", "ARMATURE").object = rig
        o.matrix_parent_inverse = Matrix.Identity(4)
