"""Background Blender, for diagnosis only (P258): one garment at each step of the pipeline, same angle, same light.

  P258_ITEM=<item> SEX=F blender -b --factory-startup --python stages.py [-- <deg> <deg> ...]

Tiles, left to right: the source (Tripo's surface and textures), LOD0 with the baked textures, LOD0 as clay, the fitted
LOD0 in the fit pose, the same as clay, and in the rig's rest pose (GEO=1: the first three only). Writes work/gated/P258_fit/diag/<item>_<S>_stages_<deg>.png.
"""
import json
import os
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from items import CACHE, ITEM, NAME, ROOT, TEX  # noqa: E402

SEX = os.environ.get('SEX', 'F')
FITDIR = ROOT / 'work/gated/P258_fit'
OUT = FITDIR / 'diag'
OUT.mkdir(parents=True, exist_ok=True)
args = [float(a) for a in sys.argv[sys.argv.index('--') + 1:]] if '--' in sys.argv else [30, 210]
W, H = 700, 860

GEO = os.environ.get('GEO') == '1'          # before the fit: the source and LOD0 only
rest = fit = None


def frozen(name):
    """The fitted garment as the rig poses it now, as a plain mesh."""
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(fitted.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


if GEO:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
else:
    bpy.ops.wm.open_mainfile(filepath=str(FITDIR / f'{NAME}_{SEX}.blend'))
    scene = bpy.context.scene
    rig = bpy.data.objects['root']
    fitted = bpy.data.objects[f'{NAME}_{SEX}_LOD0']
    rest = frozen('rest')
    for pb in rig.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    M = {n: Matrix(m) for n, m in json.loads(rig['fit_pose']).items()}
    for pb in rig.pose.bones:
        pb.matrix = M[pb.name]
        bpy.context.view_layer.update()
    fit = frozen('fit')
with bpy.data.libraries.load(str(CACHE / 'reduce.blend')) as (src, dst):
    dst.objects = ['closed']
with bpy.data.libraries.load(str(CACHE / 'lods.blend')) as (s2, d2):
    d2.objects = [f'{NAME}_LOD0']
source, lod0 = dst.objects[0], d2.objects[0]
for o in (source, lod0):
    scene.collection.objects.link(o)
for o in scene.objects:
    o.hide_render = True

scene.render.engine = 'CYCLES'
scene.cycles.samples = 24
scene.cycles.use_denoising = True
scene.cycles.device = 'CPU'
scene.render.resolution_x, scene.render.resolution_y = W, H
scene.view_settings.view_transform = 'Standard'
world = bpy.data.worlds.new('w')
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.35, 0.36, 0.38, 1)
scene.world = world
clay = bpy.data.materials.new('clay')
clay.use_nodes = True
clay.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.4, 0.4, 0.4, 1)
clay.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.6
for i, (e, d) in enumerate(((3.2, (-50, 0, -35)), (1.2, (-65, 0, 60)))):
    L = bpy.data.lights.new(f'sun{i}', 'SUN')
    L.energy = e
    L.angle = 0.15
    lo = bpy.data.objects.new(f'sun{i}', L)
    lo['deg'] = d
    scene.collection.objects.link(lo)
suns = [o for o in scene.objects if o.type == 'LIGHT']
for s in suns:
    s.hide_render = False
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
cam.data.type = 'ORTHO'
scene.collection.objects.link(cam)
scene.camera = cam
box = np.array([source.matrix_world @ Vector(c) for c in source.bound_box])
unit = 1.15 * max(np.ptp(box[:, 2]), np.ptp(box[:, 0]) * H / W)

tiles = [('source', source, None), ('LOD0', lod0, None), ('LOD0 clay', lod0, clay)]
if not GEO:
    tiles += [('fit', fit, None), ('fit clay', fit, clay), ('rest', rest, None)]
for deg in args:
    a = np.radians(deg)
    strips = []
    for label, o, over in tiles:
        c = np.array([o.matrix_world @ Vector(p) for p in o.bound_box]).mean(0)
        keep = [m for m in o.data.materials]
        if over:
            for i in range(len(keep)):
                o.data.materials[i] = over
        o.hide_render = False
        cam.data.ortho_scale = unit
        eye = Vector(c) + Vector((np.sin(a), -np.cos(a), 0.15)) * 4
        cam.location = eye
        cam.rotation_euler = (Vector(c) - eye).to_track_quat('-Z', 'Y').to_euler()
        for s in suns:                                   # the light turns with the camera
            d = s['deg']
            s.rotation_euler = (np.radians(-d[0]), 0, a + np.radians(d[2]))
        p = OUT / '_t.png'
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(str(p))
        px = np.empty(W * H * 4, np.float32)
        img.pixels.foreach_get(px)
        strips.append(px.reshape(H, W, 4))
        bpy.data.images.remove(img)
        o.hide_render = True
        for i, m in enumerate(keep):
            o.data.materials[i] = m
    sheet = np.concatenate(strips, 1)
    im = bpy.data.images.new('sheet', sheet.shape[1], sheet.shape[0])
    im.pixels.foreach_set(sheet.ravel())
    im.filepath_raw = str(OUT / f'{NAME}_{SEX}_stages_{int(deg)}.png')
    im.file_format = 'PNG'
    im.save()
    print('STAGES', im.filepath_raw, flush=True)
(OUT / '_t.png').unlink()
