"""Background Blender: a fitted garment's FBXs for Unreal (P258, Wave Four).

  P258_ITEM=<item> SEX=F|M blender -b --factory-startup --python export.py      (through tools/night/turn.py)

Reads work/gated/P258_fit/<item>_<S>.blend (fit.py). Writes into work/gated/P258_fit/fbx/:
  SKM_<Item>_<S>_LOD0..3.fbx   the garment skinned to the MetaHuman rig, one material slot "cloth", centimetres (the
                               export of tools/P258_Clothes_WaveThree/characters/mutable/bl_merge_slots.py)
  SM_hide_<Item>_<S>.fbx       a closed static mesh for Mutable's Clip With Mesh: everything between the skin and the
                               garment where the garment covers the body in the fit pose (the skin, the polo and the
                               jeans' waist under it), so no layer under the garment can show through it in any pose. Body vertices within
                               TRIM of the garment's hem, cuffs and neck are left out, so the cut stays under the cloth.
"""
import json
import os
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from items import CAP, ITEM, NAME, ROOT  # noqa: E402

SEX = os.environ.get('SEX', 'F')
SRC = ROOT / f'work/gated/P258_fit/{NAME}_{SEX}.blend'
OUT = ROOT / 'work/gated/P258_fit/fbx'
OUT.mkdir(parents=True, exist_ok=True)
FIT = ITEM['fit']
REACH = FIT.get('hide_reach', 0.10)     # m: a body vertex is covered when the garment is outside it within this
TRIM = FIT.get('hide_trim', 0.025)      # m: ... and not this near one of the garment's open edges
OVER = FIT.get('hide_over', 0.04)       # m: the volume's outside reaches this far past the garment, so the polo and the
                                        # jeans go where they come through the cloth too (the skin is under it)
OPENING = 0.25                          # m: a run of open edges this long is one of the garment's own edges
FACING = 0.6                            # the cloth over a body vertex lies within about 50 degrees of straight out from it
INSIDE = 0.012                          # m: and reaches this far into the body
MAXF = 5000                             # Mutable finds bigger shells "not closed" (P005); each clips three layers, so kept light
LODS = 4
log = lambda *a: print('EXPORT', *a, flush=True)  # noqa: E731

bpy.ops.wm.open_mainfile(filepath=str(SRC))
rig = bpy.data.objects['root']
skin = next(o for o in bpy.data.objects if o.name.endswith('_skin'))
lods = [bpy.data.objects[f'{NAME}_{SEX}_LOD{i}'] for i in range(LODS)]
grid = bpy.data.objects[f'{NAME}_{SEX}_grid']            # the garment's outside alone: its open edges are the real hem and cuffs
for pb in rig.pose.bones:
    pb.matrix_basis = Matrix.Identity(4)
bpy.context.view_layer.update()

# ---- the hide volume ---------------------------------------------------------------------------------------------------
# Which skin the garment covers, and how far out it is, is read in the pose fit.py fitted in (arms down in the sleeves,
# as the game holds them); the volume itself is built on the rest pose's skin, where Mutable clips. Read in the rest
# pose (arms raised to the A-pose) the shoulders came through the sleeves' tops and stayed, with the polo, uncut.


def posed_coords(obj):
    """obj's vertex positions in the fit pose (its own vertex order)."""
    M = {n: Matrix(m) for n, m in json.loads(rig['fit_pose']).items()}
    for pb in rig.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    for pb in rig.pose.bones:       # parents first: pose_bones is in hierarchy order
        pb.matrix = M[pb.name]
        bpy.context.view_layer.update()
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    V = [v.co.copy() for v in me.vertices]
    ev.to_mesh_clear()
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    return V


cloth_fit, skin_fit = posed_coords(grid), posed_coords(skin)
cb = bmesh.new()
cb.from_mesh(grid.data)
cb.verts.ensure_lookup_table()
for v in cb.verts:
    v.co = cloth_fit[v.index]
ARM = ('upperarm', 'lowerarm', 'hand', 'thumb', 'index', 'middle', 'ring', 'pinky')


def arm_share(obj, of=ARM):
    """Per vertex, how much of its weight is an arm's."""
    arm = {g.index for g in obj.vertex_groups if g.name.startswith(of)}
    return [sum(g.weight for g in v.groups if g.group in arm) / max(sum(g.weight for g in v.groups), 1e-6) for v in obj.data.vertices]


# a sleeve hanging beside the hip does not cover it: the trunk's skin looks at the trunk's cloth, an arm's at its sleeve,
# the shoulder's at both (without it the jeans were cut open at the hips)
cloth_arm, skin_arm, skin_upper, skin_hand = arm_share(grid), arm_share(skin), arm_share(skin, ARM[:1]), arm_share(skin, ARM[2:])
cb.faces.ensure_lookup_table()


def only(test):
    F = [[v.index for v in f.verts] for f in cb.faces if test(max(cloth_arm[v.index] for v in f.verts))]
    return BVHTree.FromPolygons([v.co[:] for v in cb.verts], F)


over_all, over_trunk, over_arm = only(lambda s: True), only(lambda s: s < 0.9), only(lambda s: s > 0.1)
rim, todo = set(), {e for e in cb.edges if e.is_boundary}         # the hem, the cuffs, the neck and an open front: a slit
while todo:                                                       # or a pinhole in the cloth is still covered
    ring, stack = [], [todo.pop()]
    while stack:
        e = stack.pop()
        ring.append(e)
        for f in {f for v in e.verts for f in v.link_edges if f in todo}:
            todo.discard(f)
            stack.append(f)
    if sum(e.calc_length() for e in ring) > OPENING:
        rim.update(v.index for e in ring for v in e.verts)
kd = KDTree(len(rim))
for i in rim:
    kd.insert(cb.verts[i].co, i)
kd.balance()
bb = bmesh.new()
bb.from_mesh(skin.data)
orig = bb.verts.layers.int.new('orig')
for v in bb.verts:
    v[orig] = v.index
bmesh.ops.remove_doubles(bb, verts=bb.verts, dist=1e-5)       # the body's UV seams are split vertices
bb.verts.index_update()
bb.verts.ensure_lookup_table()
bb.faces.ensure_lookup_table()
bb.normal_update()
bf = bb.copy()                                                # the same skin in the fit pose
bf.verts.ensure_lookup_table()
for v, w in zip(bf.verts, bb.verts):
    v.co = skin_fit[w[orig]]
bf.normal_update()
outer = {}
for v in bf.verts:
    share = skin_arm[bb.verts[v.index][orig]]
    if skin_hand[bb.verts[v.index][orig]] > 0.5:              # a long sleeve's volume over the hand cut the fingers off
        continue
    tree = over_trunk if share < 0.1 else over_arm if share > 0.9 else over_all
    loc, nrm, idx, dist = tree.find_nearest(v.co, REACH)
    if loc is None or kd.find(loc)[2] < TRIM:
        continue
    if v.normal.dot(loc - v.co) >= FACING * dist:
        outer[v.index] = dist + OVER
    elif skin_upper[bb.verts[v.index][orig]] > 0.5:           # the upper arm's inner side, where the sleeve and the side are one piece
        outer[v.index] = 0.004                                # with no cloth between: seen through an open front
    # else nothing over this vertex: a collar beside the throat or an open front's edge beside the breastbone is not
faces = [f for f in bb.faces if all(v.index in outer for v in f.verts)]
# drop the specks: keep connected pieces of 60 faces or more
fset, seen, keep = {f.index for f in faces}, set(), []
for f in faces:
    if f.index in seen:
        continue
    comp, stack = [], [f]
    seen.add(f.index)
    while stack:
        c = stack.pop()
        comp.append(c)
        for e in c.edges:
            for n in e.link_faces:
                if n.index in fset and n.index not in seen:
                    seen.add(n.index)
                    stack.append(n)
    if len(comp) >= 60:
        keep += comp
log(f'hide: {len(outer)} body vertices covered, {len(keep)} of {len(bb.faces)} faces kept')
# a closed shell: the covered faces lifted to just under the garment, the same faces pushed into the body, and the rim
nbm = bmesh.new()
top, bot = {}, {}
for f in keep:
    for v in f.verts:
        if v.index not in top:
            top[v.index] = nbm.verts.new(v.co + v.normal * outer[v.index])
            bot[v.index] = nbm.verts.new(v.co - v.normal * INSIDE)
for f in keep:
    ids = [v.index for v in f.verts]
    nbm.faces.new([top[i] for i in ids])
    nbm.faces.new([bot[i] for i in reversed(ids)])
kept = {f.index for f in keep}
for e in bb.edges:
    lf = [f for f in e.link_faces if f.index in kept]
    if len(lf) == 1:                                              # a rim edge of the kept region
        a, b = e.verts
        f = lf[0]
        loop = [v.index for v in f.verts]
        ia, ib = loop.index(a.index), loop.index(b.index)
        if (ib - ia) % len(loop) != 1:                            # the face runs a -> b: the rim runs b -> a on top
            a, b = b, a
        nbm.faces.new([top[b.index], top[a.index], bot[a.index], bot[b.index]])
bmesh.ops.recalc_face_normals(nbm, faces=nbm.faces)
me = bpy.data.meshes.new('hide')
nbm.to_mesh(me)
hide = bpy.data.objects.new(f'SM_hide_{CAP}_{SEX}', me)
bpy.context.scene.collection.objects.link(hide)
# One skin around all of it: where the shells of an arm and of the trunk run through each other, Mutable's inside test (it
# counts the faces above a point) said "outside", and an edge with one face or three put holes in the jeans' thighs.
for voxel in (0.007, 0.0065, 0.0075, 0.006, 0.008):
    trial = hide.copy()
    trial.data = hide.data.copy()
    bpy.context.scene.collection.objects.link(trial)
    bpy.context.view_layer.objects.active = trial
    mod = trial.modifiers.new('one', 'REMESH')
    mod.mode, mod.voxel_size = 'VOXEL', voxel
    bpy.ops.object.modifier_apply(modifier='one')
    dec = trial.modifiers.new('dec', 'DECIMATE')
    dec.ratio = min(1, MAXF / (2 * len(trial.data.polygons)))
    dec.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier='dec')
    check = bmesh.new()
    check.from_mesh(trial.data)
    bad = sum(1 for e in check.edges if len(e.link_faces) != 2) + sum(1 for f in check.faces if f.calc_area() < 1e-9)
    at = {tuple(round(c * 1e5) for c in v.co) for v in check.verts}
    bad += len(check.verts) - len(at)
    log(f'hide: voxel {voxel * 1000:.1f} mm, {len(check.faces)} faces, {bad} faults')
    check.free()
    if not bad:
        break
else:
    raise SystemExit('EXPORT: no closed hide volume')
hide.name = 'open'
trial.name = f'SM_hide_{CAP}_{SEX}'
hide = trial

# ---- the FBXs ----------------------------------------------------------------------------------------------------------
grow = Matrix.Scale(100, 4)
bpy.context.scene.unit_settings.scale_length = 0.01
cloth = bpy.data.materials.new('cloth')
rig.data.transform(grow)
for o in lods + [hide]:
    o.data.transform(grow)
    o.matrix_parent_inverse = Matrix.Identity(4)
    o.data.materials.clear()
    o.data.materials.append(cloth)


def export(path, objs, types):
    for ob in bpy.data.objects:
        ob.select_set(False)
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objs[-1]
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, object_types=types, add_leaf_bones=False,
                             use_mesh_modifiers=False, mesh_smooth_type='FACE', bake_anim=False,
                             apply_scale_options='FBX_SCALE_NONE', colors_type='LINEAR')


for i, o in enumerate(lods):
    export(OUT / f'SKM_{CAP}_{SEX}_LOD{i}.fbx', [rig, o], {'ARMATURE', 'MESH'})
    log(f'LOD{i}: {len(o.data.polygons)} faces, {len(o.vertex_groups)} bones')
export(OUT / f'SM_hide_{CAP}_{SEX}.fbx', [hide], {'MESH'})
log('done', OUT)
