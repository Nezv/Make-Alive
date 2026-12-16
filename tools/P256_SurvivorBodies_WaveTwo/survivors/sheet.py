"""Pictures of the rigged survivors (S029), inside Blender, from rig.py's blends:
    blender -b --factory-startup --python tools/P256_SurvivorBodies_WaveTwo/survivors/sheet.py -- <rig out folder>
-> work/gated/S029/rigged/*.png: both bodies with their faces from the front, quarter and side; the faces close.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SRC = sys.argv[sys.argv.index("--") + 1]
OUT = os.path.join(ROOT, "work", "gated", "S029", "rigged")
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
people = {}
for sex in ("male", "female"):
    with bpy.data.libraries.load(f"{SRC}/{sex}.blend") as (src, dst):
        dst.objects = ["root", f"{sex}_body", f"{sex}_head"]
    for o in dst.objects:
        scene.collection.objects.link(o)
    people[sex] = dst.objects

world = bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.36, 0.38, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.7
for direction, energy in (((-0.5, -1, 0.9), 2.4), ((1, -0.3, 0.3), 0.9), ((0.4, 1, 0.6), 1.2)):
    light = bpy.data.lights.new("s", "SUN")
    light.energy = energy
    o = bpy.data.objects.new("s", light)
    o.rotation_euler = Vector(direction).to_track_quat("Z", "Y").to_euler()
    scene.collection.objects.link(o)
camera = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
scene.collection.objects.link(camera)
scene.camera = camera
camera.data.type = "ORTHO"
scene.render.engine = "CYCLES"
scene.cycles.samples = 24
scene.cycles.use_denoising = True
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for device in prefs.devices:
        device.use = True
    scene.cycles.device = "GPU"
except Exception as error:
    print("CPU render:", error)


def shoot(name, target, turn, width, size):
    a = math.radians(turn)
    camera.location = Vector(target) + Vector((math.sin(a), -math.cos(a), 0)) * 8
    camera.rotation_euler = (math.pi / 2, 0, a)
    camera.data.ortho_scale = width
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)


def show(sex):
    for other, objects in people.items():
        for o in objects:
            o.hide_render = other != sex


for sex, (rig, body, head) in people.items():
    show(sex)
    top = max((head.matrix_world @ v.co).z for v in head.data.vertices)
    for view, turn in (("front", 0), ("quarter", 35), ("side", 90)):
        shoot(f"{sex}_{view}", (0, 0, 0.95), turn, 1.95, (900, 1000))
    for view, turn in (("front", 0), ("quarter", 35), ("side", 90), ("back", 180)):
        shoot(f"{sex}_face_{view}", (0, 0, top - 0.19), turn, 0.5, (700, 700))
print("SHEET done", OUT)
