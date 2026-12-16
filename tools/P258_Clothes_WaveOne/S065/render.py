"""Pictures of the wardrobe on the standard body with its head (S065), inside Blender, no window:
    blender -b --factory-startup --python render.py -- <wardrobe.blend> <out folder> <job> [<job> ...]
A job is name=piece+piece:views:width, e.g. a=upper_jacket+bottom_leggings:front,quarter,side,back:420
(views: front quarter side back, or turn24 for a turntable). Writes <out>/<name>_<view>.png."""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
from body import BODY_GLB, face_blend, rig_numbers  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT, JOBS = args[0], os.path.abspath(args[1]), args[2:]
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=os.path.abspath(SRC))
scene = bpy.context.scene
garments = {o.name: o for o in scene.collection.objects if o.type == "MESH"}


def flat(name, rgb, rough=0.62):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    shader = m.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*rgb, 1)
    shader.inputs["Roughness"].default_value = rough
    return m


skin = flat("clay_skin", (0.46, 0.38, 0.33))
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=BODY_GLB)
for o in set(bpy.data.objects) - before:
    if o.type == "MESH":
        o.data.materials.clear()
        o.data.materials.append(skin)
_, head_at = rig_numbers()
with bpy.data.libraries.load(face_blend()) as (src, dst):
    dst.objects = ["face_female_standard", "face_female_eye.L", "face_female_eye.R"]
head, *eyes = dst.objects
for o in dst.objects:
    scene.collection.objects.link(o)
for mod in head.modifiers:
    if hasattr(mod, "render_levels"):
        mod.render_levels = 2
lips = flat("clay_lips", (0.40, 0.24, 0.22))
for i in range(len(head.data.materials)):
    head.data.materials[i] = skin if i == 0 else lips
white, iris = flat("eye_white", (0.55, 0.53, 0.5), 0.3), flat("eye_iris", (0.05, 0.04, 0.03), 0.3)
for eye in eyes:
    me = eye.data
    centre = sum((v.co for v in me.vertices), Vector()) / len(me.vertices)
    me.materials.clear()
    me.materials.append(white)
    me.materials.append(iris)
    for p in me.polygons:
        p.material_index = 1 if (p.center - centre).normalized().y < -0.88 else 0
for o in dst.objects:
    if o.parent is None:
        o.location += Vector(head_at)

world = bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
back = world.node_tree.nodes["Background"]
back.inputs[0].default_value = (0.215, 0.215, 0.22, 1)
back.inputs[1].default_value = 1.0
for direction, energy in (((-0.55, -1, 0.8), 2.6), ((1, -0.35, 0.25), 0.9), ((0.5, 1, 0.55), 2.4),
                          ((-1, 0.5, 0.2), 0.8)):
    light = bpy.data.lights.new("s", "SUN")
    light.energy = energy
    light.angle = 0.3
    o = bpy.data.objects.new("s", light)
    o.rotation_euler = Vector(direction).to_track_quat("Z", "Y").to_euler()
    scene.collection.objects.link(o)
camera = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
scene.collection.objects.link(camera)
scene.camera = camera
camera.data.type = "ORTHO"
scene.render.engine = "CYCLES"
scene.cycles.samples = 12
scene.cycles.use_denoising = True
scene.view_settings.view_transform = "Standard"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for device in prefs.devices:
        device.use = True
    scene.cycles.device = "GPU"
except Exception as error:
    print("CPU render:", error)
scene.render.use_persistent_data = True

TURN = {"front": 0, "quarter": 35, "side": 90, "back": 180, "backq": 145}


def shoot(path, turn, width, crop):
    a = math.radians(turn)
    z0, z1 = crop
    camera.location = Vector((0, 0, (z0 + z1) / 2)) + Vector((math.sin(a), -math.cos(a), 0)) * 8
    camera.rotation_euler = (math.pi / 2, 0, a)
    height = int(width * (z1 - z0) / 0.70)
    camera.data.ortho_scale = max(0.70, z1 - z0) if height >= width else 0.70
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


for job in JOBS:
    name, rest = job.split("=")
    pieces, views, width, *crop = rest.split(":")
    wear = pieces.split("+")
    for n, o in garments.items():
        o.hide_render = n not in wear
    crop = tuple(float(v) for v in crop[0].split(",")) if crop else (-0.03, 1.78)
    if views.startswith("turn"):
        count = int(views[4:])
        for k in range(count):
            shoot(os.path.join(OUT, "%s_%02d.png" % (name, k)), 360 * k / count, int(width), crop)
    else:
        for view in views.split(","):
            shoot(os.path.join(OUT, "%s_%s.png" % (name, view)), TURN[view], int(width), crop)
print("RENDERED", OUT)
