"""Render ZombieFaceRef in the reference's 3/4 roar view + front/profile/closed.
Usage: blender -b --factory-startup --python-exit-code 1 --python render_match.py -- [scale]
scale e.g. 0.5 for quick iteration (default 1)."""
import sys, math
from pathlib import Path
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
GATE = ROOT / 'library/gated/characters/zombie_face_ref'
GATE.mkdir(parents=True, exist_ok=True)
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
SCALE = float(args[0]) if args else 1.0

bpy.ops.wm.open_mainfile(filepath=str(ROOT / 'assets/characters/zombie_face_ref/ZombieFaceRef.blend'))
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.samples = max(4, int(24 * SCALE))
sc.cycles.max_bounces = 2
sc.cycles.use_denoising = True
sc.render.resolution_x = int(760 * SCALE)
sc.render.resolution_y = int(760 * SCALE)
sc.render.image_settings.file_format = 'PNG'
sc.view_settings.view_transform = 'AgX'
sc.view_settings.look = 'AgX - Medium High Contrast'
sc.view_settings.exposure = -1.15
world = bpy.data.worlds.new('Ink')
world.color = (.055, .055, .055)
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (.055, .055, .055, 1)
sc.world = world

def area(name, loc, target, energy, size, color):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy, ld.size, ld.color = energy, size, color
    ob = bpy.data.objects.new(name, ld)
    sc.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat('-Z', 'Y').to_euler()
    return ob

area('Key', (-.95, -1.7, 2.75), (0, -.03, 1.66), 260, 1.1, (1, .9, .8))
area('Fill', (1.4, -1.2, 1.5), (0, -.03, 1.66), 60, 1.6, (.75, .83, 1))
area('Rim', (.8, 1.3, 2.4), (0, 0, 1.7), 220, .9, (1, .92, .8))

cam_data = bpy.data.cameras.new('Cam')
cam_data.type = 'ORTHO'
cam = bpy.data.objects.new('Cam', cam_data)
sc.collection.objects.link(cam)
sc.camera = cam

main = bpy.data.objects['SKM_ZombieFaceRef']
closejaw = main.data.shape_keys.key_blocks['CloseJaw']

def shot(name, cam_offset, target, ortho, jaw):
    closejaw.value = jaw
    vec = Vector(cam_offset).normalized()
    cam.location = Vector(target) + vec * 4.0
    cam.rotation_euler = (-vec).to_track_quat('-Z', 'Y').to_euler()
    cam_data.ortho_scale = ortho
    sc.render.filepath = str(GATE / f'match_{name}.png')
    bpy.ops.render.render(write_still=True)
    print('SHOT', name, flush=True)

T = (0, -.03, 1.655)
shot('roar',   (.62, -1.0, .34), T, .62, 0.0)   # reference-like 3/4 scream
shot('closed', (.62, -1.0, .34), T, .62, 1.0)   # same view, jaw closed
shot('front',  (0.0, -1.0, .10), T, .62, 0.0)
shot('profile', (1.0, -.12, .08), T, .62, 0.0)
shot('wide',   (.53, -1.0, .30), (0, -.06, 1.50), 1.05, 0.0)  # head+shoulders bust
