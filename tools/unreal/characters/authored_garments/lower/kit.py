"""S127 M1 lower garments: shared Blender helpers (render, meshes, weights, checks). Imported by boots.py and jeans.py.

Everything is in metres, Z up, the character faces -Y (the rig files of S104). Run inside `blender -b`.
"""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
RIGS = {"F": os.path.join(ROOT, "models", "dice", "her_rig.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his_rig.blend")}
BODIES = {"F": os.path.join(ROOT, "models", "dice", "her.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his.blend")}
SEXNAME = {"F": "female", "M": "male"}
OUT_ASSETS = os.path.join(ROOT, "assets", "garments", "wave3")
OUT_LIB = os.path.join(ROOT, "library", "gated", "characters", "M1_garments_lower")


def args():
    import sys
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def log(*a):
    print("[lower]", *a, flush=True)


# ---------------------------------------------------------------------------------------------------------------- meshes
def mesh_from(name, V, F, uv=None, mat=None, smooth=True, collection=True):
    """V (n,3), F list of index lists. uv: per face-corner (k,2) array in face order."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(map(int, f)) for f in F])
    me.update()
    if uv is not None:
        lay = me.uv_layers.new(name="UV0")
        lay.data.foreach_set("uv", np.asarray(uv, float).ravel())
    ob = bpy.data.objects.new(name, me)
    if collection:
        bpy.context.scene.collection.objects.link(ob)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    if mat is not None:
        for p in me.polygons:
            p.material_index = mat
    return ob


def grid_faces(J, N, closed_n=True, off=0):
    """Quad faces of a J x N vertex grid (rows j, columns k), wrapping in k if closed_n. Vertex id = off + j*N + k."""
    F = []
    for j in range(J - 1):
        for k in range(N if closed_n else N - 1):
            k2 = (k + 1) % N
            F.append([off + j * N + k, off + j * N + k2, off + (j + 1) * N + k2, off + (j + 1) * N + k])
    return F


def tri_count(ob):
    me = ob.data
    return sum(len(p.vertices) - 2 for p in me.polygons)


def join(objs, name):
    for o in bpy.data.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    ob.data.name = name
    return ob


def make_mat(name, rgb, rough=0.6, metal=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m


def only(objs):
    for o in bpy.data.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[-1]


def np_mesh(ob):
    me = ob.data
    V = np.array([v.co[:] for v in me.vertices])
    F = [list(p.vertices) for p in me.polygons]
    return V, F


# -------------------------------------------------------------------------------------------------------------- weights
def body_mesh():
    return next(o for o in bpy.data.objects if o.type == 'MESH' and o.parent and o.parent.type == 'ARMATURE') if any(
        o.type == 'MESH' and o.parent and o.parent.type == 'ARMATURE' for o in bpy.data.objects) else next(
        o for o in bpy.data.objects if o.type == 'MESH')


def transfer_weights(src, dst, only_prefix=None, keep=None):
    """dst takes src's vertex groups: nearest-surface interpolation (Data Transfer). `keep` limits to the named groups."""
    dst.vertex_groups.clear()
    for g in src.vertex_groups:
        if keep is None or g.name in keep:
            dst.vertex_groups.new(name=g.name)
    mod = dst.modifiers.new("wt", "DATA_TRANSFER")
    mod.object = src
    mod.use_vert_data = True
    mod.data_types_verts = {"VGROUP_WEIGHTS"}
    mod.vert_mapping = "POLYINTERP_NEAREST"
    only([dst])
    bpy.ops.object.datalayout_transfer(modifier=mod.name)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def limit_and_normalize(ob, max_influences=4, min_weight=0.01):
    only([ob])
    bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=max_influences)
    bpy.ops.object.vertex_group_clean(group_select_mode='ALL', limit=min_weight)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL', lock_active=False)


def set_weights(ob, groups):
    """groups: {name: np.array(n) of weights}; replaces every group."""
    ob.vertex_groups.clear()
    n = len(ob.data.vertices)
    for name, w in groups.items():
        g = ob.vertex_groups.new(name=name)
        for i in np.nonzero(w > 0.004)[0]:
            g.add([int(i)], float(w[i]), 'REPLACE')


# -------------------------------------------------------------------------------------------------------------- render
def setup_render(size=(600, 800), engine='BLENDER_EEVEE', world=(0.07, 0.07, 0.08), strength=0.7):
    sc = bpy.context.scene
    sc.render.engine = engine
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.image_settings.file_format = 'PNG'
    sc.render.film_transparent = False
    sc.render.resolution_percentage = 100
    w = sc.world or bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    n = w.node_tree.nodes.get("Background")
    n.inputs[0].default_value = (*world, 1)
    n.inputs[1].default_value = strength
    try:
        sc.view_settings.view_transform = 'Standard'
    except Exception:
        pass
    for nm, rot, e, col in (("k", (52, 0, 35), 3.2, (1.0, 0.97, 0.93)), ("f", (72, 0, -65), 1.1, (0.85, 0.9, 1.0)),
                            ("r", (62, 0, 165), 1.6, (1, 1, 1)), ("b", (-40, 0, 20), 0.7, (1, 1, 1))):
        L = bpy.data.objects.get("L" + nm)
        if L is None:
            ld = bpy.data.lights.new("L" + nm, 'SUN')
            L = bpy.data.objects.new("L" + nm, ld)
            sc.collection.objects.link(L)
        L.data.energy = e
        L.data.color = col
        L.rotation_euler = [math.radians(a) for a in rot]
    cam = bpy.data.objects.get("lowercam")
    if cam is None:
        cd = bpy.data.cameras.new("lowercam")
        cam = bpy.data.objects.new("lowercam", cd)
        sc.collection.objects.link(cam)
    sc.camera = cam
    return sc, cam


def shoot(path, target, azimuth, elevation, dist, lens=70.0, show=None, size=None, ortho=None):
    """One picture from `azimuth` (deg, 0 = from the front of the character, i.e. from -Y) and `elevation`."""
    sc, cam = setup_render(size or (sc_size()))
    if size:
        sc.render.resolution_x, sc.render.resolution_y = size
    cam.data.type = 'PERSP' if ortho is None else 'ORTHO'
    cam.data.lens = lens
    if ortho:
        cam.data.ortho_scale = ortho
    cam.data.clip_start = 0.02
    cam.data.clip_end = 40
    a, e = math.radians(azimuth), math.radians(elevation)
    t = Vector(target)
    pos = t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist
    cam.location = pos
    cam.rotation_euler = (t - pos).to_track_quat('-Z', 'Y').to_euler()
    if show is not None:
        for o in bpy.data.objects:
            if o.type == 'MESH':
                o.hide_render = o not in show
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


def sc_size():
    sc = bpy.context.scene
    return sc.render.resolution_x, sc.render.resolution_y


def bake_pass(high, low, kind, img, margin=8, extrusion=0.006, ray=0.03, samples=8):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples if kind == 'AO' else 1
    mats = low.data.materials
    nodes = []
    for m in mats:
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


def new_image(name, px, color=(0, 0, 0, 1)):
    im = bpy.data.images.new(name, px, px, alpha=False, float_buffer=False)
    im.generated_color = color
    return im


def save_image(img, path):
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()


# -------------------------------------------------------------------------------------------------------------- checks
def mesh_report(ob):
    """Counts of manifold/zero-area problems on a mesh object."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.edges.ensure_lookup_table()
    nonman = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    boundary = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    zero = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
    loose = sum(1 for v in bm.verts if not v.link_edges)
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    bm.free()
    return {"tris": tris, "verts": len(ob.data.vertices), "nonmanifold_edges": nonman, "boundary_edges": boundary,
            "zero_area_faces": zero, "loose_verts": loose}
