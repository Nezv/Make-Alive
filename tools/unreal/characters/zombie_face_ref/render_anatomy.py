"""Anatomy overlay renders (ClosedJaw): front thirds/fifths/ear lines, profile landmarks.
Lines are 3D curves offset in front of / beside the head. Usage: -- scale (default 1)."""
import sys
from pathlib import Path
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
GATE = ROOT / 'library/gated/characters/zombie_face_ref'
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
world = bpy.data.worlds.new('Ink'); world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (.055, .055, .055, 1)
sc.world = world

def area(name, loc, energy, size, color):
    ld = bpy.data.lights.new(name, 'AREA'); ld.energy, ld.size, ld.color = energy, size, color
    ob = bpy.data.objects.new(name, ld); sc.collection.objects.link(ob); ob.location = loc
    ob.rotation_euler = (Vector((0, -.03, 1.68)) - ob.location).to_track_quat('-Z', 'Y').to_euler()
area('Key', (-.95, -1.7, 2.75), 260, 1.1, (1, .9, .8))
area('Fill', (1.4, -1.2, 1.5), 60, 1.6, (.75, .83, 1))
area('Rim', (.8, 1.3, 2.4), 220, .9, (1, .92, .8))

line_mat = bpy.data.materials.new('AnatomyLine'); line_mat.use_nodes = True
lb = line_mat.node_tree.nodes['Principled BSDF']
lb.inputs['Base Color'].default_value = (1.0, .15, .1, 1)
if 'Emission Color' in lb.inputs: lb.inputs['Emission Color'].default_value = (1.0, .12, .08, 1)
if 'Emission Strength' in lb.inputs: lb.inputs['Emission Strength'].default_value = 1.2

def line(name, p1, p2):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = .0016
    sp = cu.splines.new('POLY'); sp.points.add(1)
    sp.points[0].co = (*p1, 1); sp.points[1].co = (*p2, 1)
    ob = bpy.data.objects.new(name, cu); sc.collection.objects.link(ob)
    cu.materials.append(line_mat)
    return ob

# Measured closed-state landmarks (mm -> m), from measure.py
BROW, NOSEBASE, CHIN, EYE = 1.7323, 1.6492, 1.5683, 1.7230
front_lines, profile_lines = [], []
YF = -.20  # front overlay plane (nose tip at -.152)
for label, zz in (('third_brow', BROW), ('third_nosebase', NOSEBASE), ('third_chin', CHIN), ('eye_line', EYE)):
    front_lines.append(line(label, (-.13, YF, zz), (.13, YF, zz)))
for xx in (-.046, -.031, .031, .046):  # eye centres (IPD 61.5) + outer canthi (eye width ~30mm)
    front_lines.append(line(f'vert_{xx}', (xx, YF, 1.56), (xx, YF, 1.86)))
for xx in (-.020, .020):  # nose-width verticals at the alar wings
    front_lines.append(line(f'nose_{xx}', (xx, YF, 1.56), (xx, YF, 1.70)))
# Profile overlay plane x=+.17: verticals at nose tip / lips / pogonion y-positions
XP = .17
for label, yy in (('nose_tip', -.1577), ('lips_pogonion', -.1332)):
    profile_lines.append(line(label, (XP, yy, 1.52), (XP, yy, 1.80)))
for label, zz in (('p_brow', BROW), ('p_nosebase', NOSEBASE), ('p_chin', CHIN)):
    profile_lines.append(line(label, (XP, -.17, zz), (XP, .06, zz)))

main = bpy.data.objects['SKM_ZombieFaceRef']
main.data.shape_keys.key_blocks['CloseJaw'].value = 1.0

cam_data = bpy.data.cameras.new('Cam'); cam_data.type = 'ORTHO'
cam = bpy.data.objects.new('Cam', cam_data); sc.collection.objects.link(cam); sc.camera = cam

def shot(name, offset, target, ortho, show):
    for o in front_lines: o.hide_render = 'front' not in show
    for o in profile_lines: o.hide_render = 'profile' not in show
    vec = Vector(offset).normalized()
    cam.location = Vector(target) + vec * 4.0
    cam.rotation_euler = (-vec).to_track_quat('-Z', 'Y').to_euler()
    cam_data.ortho_scale = ortho
    sc.render.filepath = str(GATE / f'anatomy_{name}.png')
    bpy.ops.render.render(write_still=True)
    print('SHOT', name, flush=True)

shot('front_closed', (0, -1, 0), (0, -.04, 1.705), .60, 'front')
shot('profile_closed', (1, 0, 0), (0, -.03, 1.705), .60, 'profile')
