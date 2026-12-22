"""P005 (Blender -b): the skin-hiding volume of one Wave 3 garment: SM_hide_<g>_<S>.fbx (closed static mesh, centimetres, same frame as the
garment FBXs). Mutable's Clip With Mesh removes the body faces whose vertices lie inside it.

  blender -b assets/garments/wave3/overcoat/overcoat_<S>_master.blend --python bl_hide_proxy.py -- <g> <S>

The body (her_skin / his_skin, 60,816 tris, the MetaHuman body) lives in the overcoat, jeans and boots masters; the garment's LOD0 is appended from
its own master when it is not in this file. A body vertex is "covered" when the garment's surface is outside it (along the vertex normal) within
REACH metres; vertices closer than TRIM to a garment's open edge (hem, cuff, collar, front opening, pocket mouths) are left alone, so the cut is
always hidden under the cloth. The covered faces are lifted 2 mm, solidified 12 mm inward (a closed shell) and exported."""
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

g, sex = sys.argv[sys.argv.index("--") + 1:][:2]
ROOT = r"C:\Users\Nez\Desktop\GitHub\Make Alive"
OUT = os.path.join(ROOT, "work", "gated", "characters", "M1_pilot", "fbx")
os.makedirs(OUT, exist_ok=True)
REACH = {"polo": 0.040, "overcoat": 0.080, "jeans": 0.120, "boots": 0.035}[g]
TRIM = {"polo": 0.018, "overcoat": 0.020, "jeans": 0.015, "boots": 0.012}[g]

body = bpy.data.objects.get("her_skin" if sex == "F" else "his_skin")
assert body, "no body in this file"
name = {"polo": "polo_%s_LOD0", "overcoat": "SKM_overcoat_%s_LOD0", "jeans": "SKM_jeans_%s_LOD0", "boots": "SKM_boots_%s_LOD0"}[g] % sex
cloth = bpy.data.objects.get(name)
if cloth is None:  # appended from the garment's own master
    src = os.path.join(ROOT, "assets", "garments", "wave3", g, "%s_%s_master.blend" % (g, sex))
    with bpy.data.libraries.load(src) as (data_from, data_to):
        data_to.objects = [name]
    cloth = data_to.objects[0]
    bpy.context.scene.collection.objects.link(cloth)
bb_ready = True


def world_bm(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    return bm


cb, bb = world_bm(cloth), world_bm(body)
bmesh.ops.remove_doubles(bb, verts=bb.verts, dist=1e-5)  # the body's UV seams are split vertices: weld them so the covered region is one piece
cb.faces.ensure_lookup_table(); cb.verts.ensure_lookup_table(); bb.verts.ensure_lookup_table(); bb.faces.ensure_lookup_table()
bb.normal_update()
bvh = BVHTree.FromBMesh(cb)
edge_pts = {v.index for e in cb.edges if e.is_boundary for v in e.verts}
if g == "jeans":  # only the waist and the two hems are open: the skin left round the pockets' edges came through the thighs in a wide stance (P258)
    top = max(v.co.z for v in cb.verts)
    edge_pts = {i for i in edge_pts if cb.verts[i].co.z > top - 0.05 or cb.verts[i].co.z < 0.15}
kd = KDTree(len(edge_pts))
for i in edge_pts:
    kd.insert(cb.verts[i].co, i)
kd.balance()
covered = set()
for v in bb.verts:
    loc, nrm, idx, dist = bvh.find_nearest(v.co, REACH)
    if loc is None:
        continue

    if v.normal.dot(loc - v.co) <= 0:  # the cloth is behind this vertex: not covered
        continue
    near = kd.find(loc)
    if near[2] < TRIM:
        continue
    covered.add(v.index)
faces = [f for f in bb.faces if all(v.index in covered for v in f.verts)]
print("COVERED verts", len(covered), "faces", len(faces), "of", len(bb.faces))
# keep the connected pieces with at least 150 faces (specks come from the nearest-point test on thin parts)
fset = set(f.index for f in faces)
seen, keep = set(), []
for f in faces:
    if f.index in seen:
        continue
    comp, stack = [], [f]
    seen.add(f.index)
    while stack:
        c = stack.pop(); comp.append(c)
        for e in c.edges:
            for n in e.link_faces:
                if n.index in fset and n.index not in seen:
                    seen.add(n.index); stack.append(n)
    cs = [v.co for c in comp for v in c.verts]
    if len(comp) > 20: print('COMP', len(comp), 'z %.2f..%.2f x %.2f..%.2f y %.2f..%.2f' % (min(c.z for c in cs), max(c.z for c in cs), min(c.x for c in cs), max(c.x for c in cs), min(c.y for c in cs), max(c.y for c in cs)))
    if len(comp) >= 60:
        keep += comp
print("KEPT faces", len(keep))
nbm = bmesh.new()
vmap = {}
for f in keep:
    for v in f.verts:
        if v.index not in vmap:
            vmap[v.index] = nbm.verts.new(v.co + v.normal * 0.002)
    nbm.faces.new([vmap[v.index] for v in f.verts])
bmesh.ops.remove_doubles(nbm, verts=nbm.verts, dist=1e-6)
mesh = bpy.data.meshes.new("hide")
nbm.to_mesh(mesh)
proxy = bpy.data.objects.new("SM_hide_%s_%s" % (g, sex), mesh)
bpy.context.scene.collection.objects.link(proxy)
sol = proxy.modifiers.new("solid", 'SOLIDIFY')
sol.thickness = 0.012; sol.offset = -1.0; sol.use_rim = True; sol.use_even_offset = False
bpy.context.view_layer.objects.active = proxy
bpy.ops.object.modifier_apply(modifier="solid")
bm = bmesh.new(); bm.from_mesh(proxy.data)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
nonman = sum(1 for e in bm.edges if not e.is_manifold)
xs = [v.co for v in bm.verts]
print("BBOX x %.3f..%.3f y %.3f..%.3f z %.3f..%.3f" % (min(c.x for c in xs), max(c.x for c in xs), min(c.y for c in xs), max(c.y for c in xs), min(c.z for c in xs), max(c.z for c in xs)))
print("PROXY verts", len(bm.verts), "tris~", sum(len(f.verts) - 2 for f in bm.faces), "non-manifold edges", nonman)
bm.to_mesh(proxy.data); bm.free()
# Mutable's Clip With Mesh found the 27k- and 50k-face shells "not closed" and removed almost nothing: keep every shell to MAXF faces (a collapse decimate keeps it closed)
MAXF = 12000
npoly = len(proxy.data.polygons)
if npoly > MAXF:
    dec = proxy.modifiers.new("dec", 'DECIMATE')
    dec.ratio = MAXF / npoly
    dec.use_collapse_triangulate = True
    bpy.context.view_layer.objects.active = proxy
    bpy.ops.object.modifier_apply(modifier="dec")
    bm = bmesh.new(); bm.from_mesh(proxy.data)
    print("DECIMATED", npoly, "->", len(bm.faces), "non-manifold edges", sum(1 for e in bm.edges if not e.is_manifold))
    bm.free()
proxy.data.transform(Matrix.Scale(100, 4))
for o in bpy.data.objects:
    o.select_set(False)
proxy.select_set(True)
bpy.context.view_layer.objects.active = proxy
bpy.context.scene.unit_settings.scale_length = 0.01
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "SM_hide_%s_%s.fbx" % (g, sex)), use_selection=True, object_types={"MESH"}, use_mesh_modifiers=False,
                         mesh_smooth_type="FACE", bake_anim=False, apply_scale_options="FBX_SCALE_NONE", add_leaf_bones=False)
print("DONE hide", g, sex)
