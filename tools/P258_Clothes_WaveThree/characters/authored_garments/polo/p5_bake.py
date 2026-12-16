"""Stage 5 (Blender -b): bakes (N, AO, Wear on UV1, 2K), master .blend and the four LOD FBXs for one sex.
Env: SEX (F|M), OUT (work dir), PX (default 2048). Reads <OUT>/polo_<SEX>_prep.blend. Writes into assets/garments/wave3/polo/."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFilter

import pkit
from pkit import OUTA, only

sex = os.environ.get("SEX", "F")
OUT = os.environ["OUT"]
PX = int(os.environ.get("PX", "2048"))
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, f"polo_{sex}_prep.blend"))
sc = bpy.context.scene
rig = bpy.data.objects["root"]
low = bpy.data.objects[f"polo_{sex}_LOD0"]
lods = [bpy.data.objects[f"polo_{sex}_LOD{i}"] for i in range(4)]
skin = [o for o in bpy.data.objects if o.name.endswith("_skin")][0]
os.makedirs(OUTA, exist_ok=True)


def img_to_np(img):
    a = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)


def save_np(arr, path):
    a = np.clip(arr[..., :3], 0, 1)
    Image.fromarray((a[::-1] * 255 + 0.5).astype(np.uint8)).save(path)


def new_image(name, px, color):
    im = bpy.data.images.new(name, px, px, alpha=False, float_buffer=False)
    im.generated_color = color
    return im


def bake_pass(high, lo, kind, img, margin=8, extrusion=0.004, ray=0.02, samples=8):
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples if kind == "AO" else 1
    nodes = []
    for m in lo.data.materials:
        nt = m.node_tree
        nd = nt.nodes.new("ShaderNodeTexImage")
        nd.image = img
        nt.nodes.active = nd
        nodes.append((nt, nd))
    for o in bpy.data.objects:
        o.select_set(False)
    if high is not None:
        high.select_set(True)
    lo.select_set(True)
    bpy.context.view_layer.objects.active = lo
    bs = sc.render.bake
    bs.use_selected_to_active = high is not None
    bs.cage_extrusion = extrusion
    bs.max_ray_distance = ray
    bs.margin = margin
    bs.use_clear = False
    bpy.ops.object.bake(type=kind)
    for nt, nd in nodes:
        nt.nodes.remove(nd)


def emit_mat(name, build):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    col = build(nt)
    em = nt.nodes.new("ShaderNodeEmission")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(col, em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


def point_build(nt):
    g = nt.nodes.new("ShaderNodeNewGeometry")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.47
    mr.inputs["From Max"].default_value = 0.60
    nt.links.new(g.outputs["Pointiness"], mr.inputs["Value"])
    return mr.outputs["Result"]


def attr_build(nt):
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_name = "wear"
    return a.outputs["Color"]


# ---- the high poly: subsurf the draped LOD0, then rib grooves and a pique grain --------------------------------------------------------
only([low])
hi = low.copy()
hi.data = low.data.copy()
hi.name = hi.data.name = f"polo_{sex}_high"
bpy.context.scene.collection.objects.link(hi)
hi.parent = None
hi.modifiers.clear()
for p in hi.data.polygons:
    p.use_smooth = True
only([hi])
sm = hi.modifiers.new("sub", "SUBSURF")
sm.levels = 2
sm.render_levels = 2
sm.subdivision_type = "CATMULL_CLARK"
bpy.ops.object.modifier_apply(modifier=sm.name)
me = hi.data
nv = len(me.vertices)
V = np.array([v.co[:] for v in me.vertices])
Nrm = np.array([v.normal[:] for v in me.vertices])
part = np.zeros(nv, int)
pa = me.attributes["part"].data
for p in me.polygons:
    pv = pa[p.index].value
    for vi in p.vertices:
        if pv in (1, 2, 3, 4):
            part[vi] = pv
        elif part[vi] == 0:
            part[vi] = 0
meta = json.loads(low["meta"]) if "meta" in low else {}
ax = np.array(meta.get("arm_axis", [0.8, 0.0, -0.6]))
ax = ax / np.linalg.norm(ax)
upl = np.array(meta.get("upperarm", [0.15, 0.02, 1.35]))
RIB = 0.0042
disp = np.zeros(nv)
hem = part == 1
ang = np.arctan2(V[:, 0], V[:, 1] + 0.0)
disp[hem] = 0.00045 * np.sin(2 * math.pi * (ang[hem] * 0.12) / RIB)
for pid, sd in ((2, 1), (3, -1)):
    m_ = part == pid
    q = V[m_] * np.array([sd, 1, 1]) - upl
    q = q - np.outer(q @ ax, ax)
    e1 = np.cross(ax, [0, 0, 1.0]); e1 /= np.linalg.norm(e1)
    e2 = np.cross(ax, e1)
    th = np.arctan2(q @ e2, q @ e1)
    r = np.linalg.norm(q, axis=1)
    disp[m_] = 0.00045 * np.sin(2 * math.pi * th * r / RIB)
col_ = part == 4
disp[col_] = 0.0003 * np.sin(2 * math.pi * (V[col_, 0] + V[col_, 1]) / 0.004)
# pique grain over the jersey: small bumps in world coordinates
jer = part == 0
grain = (np.sin(V[:, 0] * 520) * np.sin(V[:, 2] * 520) + np.sin(V[:, 1] * 520) * np.sin(V[:, 2] * 470)) * 0.00012
disp[jer] += grain[jer]
for i, v in enumerate(me.vertices):
    v.co = Vector(V[i] + Nrm[i] * disp[i])
me.update()
print("high verts", nv, "tris", len(me.polygons) * 2)

# ---- stitch lines: edges whose both ends carry the same tag ----------------------------------------------------------------------------
st = low.data.attributes["stitch"].data
sv = np.array([d.value for d in st])
edges = [tuple(e.vertices) for e in low.data.edges if sv[e.vertices[0]] > 0 and sv[e.vertices[0]] == sv[e.vertices[1]] and sv[e.vertices[0]] != 5]
print("stitch edges", len(edges))


def stitch_normal(ob, edges, px, uv_name="UV1", dash=0.0034, gap=0.0024, width=0.0012, strength=2.2, ss=2):
    me_ = ob.data
    want = {frozenset(e) for e in edges}
    uv = me_.uv_layers[uv_name].data
    co = np.array([v.co[:] for v in me_.vertices])
    found = {}
    for p in me_.polygons:
        n = p.loop_total
        for i in range(n):
            l0, l1 = p.loop_start + i, p.loop_start + (i + 1) % n
            a, b = me_.loops[l0].vertex_index, me_.loops[l1].vertex_index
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
        k = float(np.linalg.norm(ua - ub)) / L
        n = max(1, int(round(L / (dash + gap))))
        for i in range(n):
            t0 = max((i + 0.5) / n - 0.5 * dash / L, 0)
            t1 = min((i + 0.5) / n + 0.5 * dash / L, 1)
            p0, p1 = ua + (ub - ua) * t0, ua + (ub - ua) * t1
            dr.line([(p0[0] * S, (1 - p0[1]) * S), (p1[0] * S, (1 - p1[1]) * S)], fill=255, width=max(1, int(round(width * k * S))))
    im = im.resize((px, px), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.8))
    H = np.asarray(im, np.float32)[::-1] / 255.0
    gy, gx = np.gradient(H)
    n = np.stack([-gx * strength * 2, -gy * strength * 2, np.ones_like(H)], axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n


# ---- bakes ---------------------------------------------------------------------------------------------------------------------------------------------
low.data.uv_layers.active = low.data.uv_layers["UV1"]
for m in low.data.materials:
    m.use_nodes = True
prefix = os.path.join(OUTA, f"T_polo_{sex}")
img = new_image("bake_n", PX, (0.5, 0.5, 1, 1))
bake_pass(hi, low, "NORMAL", img)
n_arr = img_to_np(img).copy()
sn = stitch_normal(low, edges, PX)
b = n_arr[..., :3] * 2 - 1
r = np.stack([b[..., 0] + sn[..., 0], b[..., 1] + sn[..., 1], b[..., 2] * np.maximum(sn[..., 2], 0.2)], axis=-1)
r /= np.linalg.norm(r, axis=-1, keepdims=True)
n_arr[..., :3] = r * 0.5 + 0.5
save_np(n_arr, prefix + "_N.png")
print("baked N")
# AO: cosine-hemisphere rays per vertex against the garment itself (Cycles' own AO bake reads the warped quads as self-occluding), baked through an emission pass
from mathutils.bvhtree import BVHTree
_bm = bmesh.new()
_bm.from_mesh(low.data)
_bm.verts.ensure_lookup_table()
_bvh = BVHTree.FromBMesh(_bm)
rng = np.random.default_rng(7)
NS, MAXD = 48, 0.045
_ao = np.ones(len(_bm.verts))
for v in _bm.verts:
    n = np.array(v.normal[:])
    n /= max(np.linalg.norm(n), 1e-9)
    t = np.cross(n, [0.0, 0.0, 1.0] if abs(n[2]) < 0.9 else [1.0, 0.0, 0.0])
    t /= np.linalg.norm(t)
    bt = np.cross(n, t)
    occ = 0.0
    o = np.array(v.co[:]) + n * 0.0012
    for _ in range(NS):
        u1, u2 = rng.random(2)
        r_, ph = math.sqrt(u1), 2 * math.pi * u2
        d = t * (r_ * math.cos(ph)) + bt * (r_ * math.sin(ph)) + n * math.sqrt(max(0.0, 1 - u1))
        hit = _bvh.ray_cast(Vector(o), Vector(d), MAXD)
        if hit[0] is not None:
            occ += 1.0 - hit[3] / MAXD
    _ao[v.index] = 1.0 - occ / NS
_bm.free()
# a little smoothing across the mesh so the faceted quads do not show
_ed = np.array([e.vertices[:] for e in low.data.edges])
_deg = np.bincount(_ed.ravel(), minlength=len(_ao)).astype(float)
for _ in range(2):
    acc = np.zeros_like(_ao)
    np.add.at(acc, _ed[:, 0], _ao[_ed[:, 1]])
    np.add.at(acc, _ed[:, 1], _ao[_ed[:, 0]])
    _ao = 0.5 * _ao + 0.5 * acc / np.maximum(_deg, 1)
print("vertex AO mean", float(_ao.mean()), "min", float(_ao.min()))
aa = low.data.color_attributes.new("aov", "BYTE_COLOR", "POINT")
acol = np.stack([_ao, _ao, _ao, np.ones_like(_ao)], 1).astype(np.float32)
aa.data.foreach_set("color", acol.ravel())
mats_low0 = list(low.data.materials)
idx0 = [p.material_index for p in low.data.polygons]


def aov_build(nt):
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_name = "aov"
    return a.outputs["Color"]


low.data.materials.clear()
low.data.materials.append(emit_mat("m_aov", aov_build))
for p in low.data.polygons:
    p.material_index = 0
img = new_image("bake_ao", PX, (1, 1, 1, 1))
bake_pass(None, low, "EMIT", img)
low.data.materials.clear()
for m in mats_low0:
    low.data.materials.append(m)
for p, i in zip(low.data.polygons, idx0):
    p.material_index = i
save_np(img_to_np(img), prefix + "_AO.png")
low.data.color_attributes.remove(aa)
print("baked AO")
# wear: R = convex edges from the high poly's pointiness, G = the TearZone A channel (band / hem edge wear)
ca = low.data.color_attributes["TearZone"]
tz = np.array([c.color[:] for c in ca.data])
wa = low.data.color_attributes.new("wear", "BYTE_COLOR", "POINT")
wcol = np.zeros((len(tz), 4), np.float32)
wcol[:, 1] = tz[:, 3]
wcol[:, 3] = 1
wa.data.foreach_set("color", wcol.ravel())
saved_hi = list(hi.data.materials)
pm = emit_mat("m_point", point_build)
hi.data.materials.clear()
hi.data.materials.append(pm)
for p in hi.data.polygons:
    p.material_index = 0
img_r = new_image("bake_wr", PX, (0, 0, 0, 1))
bake_pass(hi, low, "EMIT", img_r)
wr = img_to_np(img_r)[..., 0]
hi.data.materials.clear()
for m in saved_hi:
    hi.data.materials.append(m)
mats_low = list(low.data.materials)
idx = [p.material_index for p in low.data.polygons]
low.data.materials.clear()
low.data.materials.append(emit_mat("m_wearattr", attr_build))
for p in low.data.polygons:
    p.material_index = 0
img_g = new_image("bake_wg", PX, (0, 0, 0, 1))
bake_pass(None, low, "EMIT", img_g)
wg = img_to_np(img_g)
low.data.materials.clear()
for m in mats_low:
    low.data.materials.append(m)
for p, i in zip(low.data.polygons, idx):
    p.material_index = i
save_np(np.stack([wr, wg[..., 1], wg[..., 2]], axis=-1), prefix + "_Wear.png")
print("baked Wear")
low.data.color_attributes.remove(wa)

# ---- hook the maps up for the preview, drop the helpers, master .blend, FBXs --------------------------------------------------------------------
nimg = bpy.data.images.load(prefix + "_N.png")
nimg.colorspace_settings.name = "Non-Color"
aimg = bpy.data.images.load(prefix + "_AO.png")
aimg.colorspace_settings.name = "Non-Color"
for ob in lods:
    ob.data.uv_layers.active = ob.data.uv_layers["UV0"]
    ob.data.materials.clear()
    for m in mats_low:
        ob.data.materials.append(m)
for m in mats_low:
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf is None:
        continue
    uvn = nt.nodes.new("ShaderNodeUVMap")
    uvn.uv_map = "UV1"
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = nimg
    nmn = nt.nodes.new("ShaderNodeNormalMap")
    nmn.uv_map = "UV1"
    nt.links.new(uvn.outputs["UV"], tn.inputs["Vector"])
    nt.links.new(tn.outputs["Color"], nmn.inputs["Color"])
    nt.links.new(nmn.outputs["Normal"], bsdf.inputs["Normal"])
bpy.data.objects.remove(hi, do_unlink=True)
bpy.data.objects.remove(skin, do_unlink=True)
for o in bpy.data.objects:
    if o.type == "MESH" and o not in lods:
        bpy.data.objects.remove(o, do_unlink=True)
sc.render.engine = "BLENDER_EEVEE"
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUTA, f"polo_{sex}_master.blend"), copy=True)
print("saved master")

# FBX in centimetres, one file per LOD (rig + that LOD)
grow = Matrix.Scale(100, 4)
sc.unit_settings.scale_length = 0.01
rig.data.transform(grow)
for o in lods:
    o.data.transform(grow)
    o.matrix_parent_inverse = Matrix.Identity(4)
for i, ob in enumerate(lods):
    only([rig, ob])
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUTA, f"SKM_polo_{sex}_LOD{i}.fbx"), use_selection=True, object_types={"ARMATURE", "MESH"},
                             add_leaf_bones=False, use_mesh_modifiers=False, mesh_smooth_type="FACE", bake_anim=False, apply_scale_options="FBX_SCALE_NONE")
print("exported fbx", [len(o.data.polygons) for o in lods])
print("DONE", sex)
