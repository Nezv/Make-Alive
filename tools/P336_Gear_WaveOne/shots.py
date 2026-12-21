"""Background Blender: quick look pictures of gear GLBs (P336, Wave One).

  blender -b --factory-startup --python-exit-code 1 --python tools/P336_Gear_WaveOne/shots.py -- <out_dir> <glb> [<glb> ...]

Each file gets <out_dir>/<stem>_{front,side,back,top}.png, Workbench, textured, the object centred in its own box,
orthographic, a 4 cm floor grid off. Only for looking at the source; what Nez sees comes from Unreal.
"""
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:]
out_dir, files = Path(argv[0]), argv[1:]
out_dir.mkdir(parents=True, exist_ok=True)

VIEWS = (('front', (0, -1, 0)), ('side', (1, 0, 0)), ('back', (0, 1, 0)), ('top', (0, 0, 1.0001)))

for f in files:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(f))
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    sh = scene.display.shading
    sh.light = 'STUDIO'
    sh.color_type = 'TEXTURE'
    sh.show_cavity = True
    scene.render.resolution_x = scene.render.resolution_y = 560
    scene.render.film_transparent = False
    scene.world = scene.world or bpy.data.worlds.new('w')
    scene.world.color = (0.12, 0.12, 0.13)
    objs = [o for o in scene.objects if o.type == 'MESH']
    pts = np.concatenate([np.array([o.matrix_world @ v.co for v in o.data.vertices]) for o in objs])
    lo, hi = pts.min(0), pts.max(0)
    c = Vector((lo + hi) / 2)
    size = float(max(hi - lo)) * 1.12
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = size
    cam.data.clip_start = 0.01
    cam.data.clip_end = 100
    for name, eye in VIEWS:
        d = Vector(eye).normalized()
        cam.location = c + d * 5.0
        cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(out_dir / f'{Path(f).stem}_{name}.png')
        bpy.ops.render.render(write_still=True)
    print('SHOTS', Path(f).name, 'centre', tuple(round(float(x), 3) for x in c), 'size', round(size, 3), flush=True)
print('SHOTS done', flush=True)
