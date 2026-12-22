"""Background Blender: check pictures of a fitted garment (P258, Wave Four). Internal checks only: what Nez sees comes
from Unreal.

  P258_ITEM=<item> SEX=F|M blender -b --factory-startup --python fitview.py -- <out.png> [pose ...]

pose: rest (the bind pose), fit (the pose the garment was fitted in), or a melee pose id (bat_shoulder, crowbar_low, ...,
from work/gated/P258_fit/poses_<S>.npz, written by poses.py). Each pose is one row of
front, side, back and close views under the left and the right arm; the cloth is drawn red where it is inside the skin or the polo.
Writes <out>_<pose>_<view>.png; sheet.py-style joining is left to the caller (Blender's Python has no PIL).
"""
import json
import math
import os
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fitkit as fk  # noqa: E402
from items import NAME, ROOT  # noqa: E402

SEX = os.environ.get('SEX', 'F')
args = sys.argv[sys.argv.index('--') + 1:]
out, poses = Path(args[0]), args[1:] or ['rest', 'fit']
bpy.ops.wm.open_mainfile(filepath=str(ROOT / f'work/gated/P258_fit/{NAME}_{SEX}.blend'))
rig = bpy.data.objects['root']
skin = next(o for o in bpy.data.objects if o.name.endswith('_skin'))
polo = next(o for o in bpy.data.objects if o.name.startswith('polo_'))
cloth = bpy.data.objects[f'{NAME}_{SEX}_LOD0']
stand = [o for o in bpy.data.objects if o.get('stand_in')]
for o in bpy.data.objects:
    if o.type == 'MESH' and o not in (skin, polo, cloth) and o not in stand:
        o.hide_render = True


POSES = np.load(ROOT / f'work/gated/P258_fit/poses_{SEX}.npz')
POSE_IDS = [str(x) for x in POSES['ids']]


def set_pose(name):
    """rest, fit (the pose fit.py fitted in) or a melee pose (poses.py: his hands fitted to the grips as in the game)."""
    for pb in rig.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    if name == 'rest':
        return
    if name == 'fit':
        M = {n: Matrix(m) for n, m in json.loads(rig['fit_pose']).items()}
    else:
        k = POSE_IDS.index(name)
        M = {str(n): Matrix(POSES['M'][k, j].tolist()) for j, n in enumerate(POSES['bones'])}
    for pb in rig.pose.bones:       # parents first: pose_bones is in hierarchy order
        pb.matrix = M[pb.name]
        bpy.context.view_layer.update()


def evaluated(obj):
    """The object as its armature leaves it: vertices and triangles."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    V = np.array([v.co[:] for v in me.vertices])
    T = np.array([p.vertices[:3] for p in me.polygons] + [(p.vertices[0], p.vertices[2], p.vertices[3]) for p in me.polygons if len(p.vertices) == 4])
    ev.to_mesh_clear()
    return V, T


def mark_inside():
    """Vertex colour on the cloth: red where it is inside the skin or the polo, yellow where it passes through itself
    (an armpit into the chest), else grey. Returns (vertices inside, triangles through the cloth)."""
    Vc, Tc = evaluated(cloth)
    Vs, Ts = evaluated(skin)
    inside = np.zeros(len(Vc), bool)
    Vq, Tq = evaluated(polo)
    Tq, _ = fk.outward(Vq, Tq, Vs, Ts)
    for V, T in ((Vs, Ts), (Vq, Tq)):
        bvh = BVHTree.FromPolygons([tuple(v) for v in V], [tuple(t) for t in T])
        for i, p in enumerate(Vc):
            loc, nrm, _, d = bvh.find_nearest(Vector(p), 0.05)
            if loc is not None and (Vector(p) - loc).dot(nrm) < -0.001:
                inside[i] = True
    bc = BVHTree.FromPolygons([tuple(v) for v in Vc], [tuple(t) for t in Tc])
    through = np.zeros(len(Vc), bool)
    n_pairs = 0
    for a, b in bc.overlap(bc):
        if a < b and not set(Tc[a]) & set(Tc[b]):
            through[Tc[a]] = through[Tc[b]] = True
            n_pairs += 1
    me = cloth.data
    ca = me.color_attributes.get('check') or me.color_attributes.new('check', 'FLOAT_COLOR', 'POINT')
    col = np.tile([0.55, 0.57, 0.6, 1], (len(Vc), 1))
    col[inside] = [0.85, 0.1, 0.1, 1]
    col[through] = [0.95, 0.8, 0.1, 1]
    ca.data.foreach_set('color', col.astype(np.float32).ravel())
    me.color_attributes.active_color = ca
    return int(inside.sum()), n_pairs


scene = bpy.context.scene
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'VERTEX'
scene.display.shading.show_cavity = True
scene.render.resolution_x, scene.render.resolution_y = 520, 640
scene.render.film_transparent = False
scene.world = scene.world or bpy.data.worlds.new('w')
for o, rgb in [(skin, (0.78, 0.6, 0.5, 1)), (polo, (0.35, 0.33, 0.3, 1))] + [(o, (0.7, 0.55, 0.47, 1)) for o in stand]:
    me = o.data
    ca = me.color_attributes.get('check') or me.color_attributes.new('check', 'FLOAT_COLOR', 'POINT')
    ca.data.foreach_set('color', np.tile(rgb, len(me.vertices)).astype(np.float32))
    me.color_attributes.active_color = ca
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.type = 'ORTHO'
VIEWS = (('front', (0, -3, 1.2), 0.95), ('side', (3, 0, 1.2), 0.95), ('back', (0, 3, 1.2), 0.95), ('pit', (0.9, -1.6, 0.95), 0.42),
         ('pitr', (-0.9, -1.6, 0.95), 0.42))
for pose in poses:
    set_pose(pose)
    bad, crossed = mark_inside()
    chest = rig.pose.bones['spine_05'].head
    row = []
    for view, eye, size in VIEWS:
        target = Vector((chest.x, chest.y, chest.z - 0.12))
        if view in ('pit', 'pitr'):
            side = 'l' if view == 'pit' else 'r'
            target = rig.pose.bones['upperarm_' + side].head + Vector((0.02 if side == 'r' else -0.02, 0, -0.1))
        cam.location = target + Vector(eye) - Vector((0, 0, 1.2)) + Vector((0, 0, 0.0))
        cam.data.ortho_scale = size
        cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
        path = out.with_name(f'{out.stem}_{pose}_{view}.png')
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        row.append(path)
    print('VIEW', pose, 'cloth vertices inside skin or polo:', bad, '| cloth triangle pairs through each other:', crossed, flush=True)
print('VIEW done', out)
