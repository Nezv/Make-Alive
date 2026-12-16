"""Pictures of the face shell (S029), from the saved file:
    blender -b models/standard_face/wave2/male_face.blend --python-exit-code 1 --python tools/P256_SurvivorBodies_WaveOne/standard_face/wave2/render.py
    (female_face.blend for the female)
-> work/gated/S061/male/*.png (female: female/) (clay views like the reference's light, the variance axes, example colours)."""
import math
import os

import bpy
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
SEX = "female" if "face_female_standard" in bpy.data.objects else "male"
FEMALE = SEX == "female"
OUT = os.path.join(ROOT, "work", "gated", "S061", SEX)
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
head = bpy.data.objects[f"face_{SEX}_standard"]
shown = {head.name, f"face_{SEX}_eye.L", f"face_{SEX}_eye.R"}
for o in list(sc.objects):
    if o.name not in shown:
        bpy.data.objects.remove(o)
for o in sc.objects:
    o.hide_render = False
head.modifiers[0].render_levels = 1              # what the game shows

world = bpy.data.worlds.new("studio")
sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.07, 0.07, 0.07, 1) if FEMALE else (0.09, 0.045, 0.05, 1)
CENTRE = Vector((0, -0.03, 1.505 if FEMALE else 1.548))
LIGHTS = [((-0.6, -0.8, 0.7), (1.0, 0.86, 0.72), 14, 0.35), ((0.9, -0.5, 0.0), (0.7, 0.76, 1.0), 2.5, 0.8),
          ((0.7, 0.6, 0.35), (0.6, 0.68, 1.0), 12, 0.3), ((-0.8, 0.5, 0.1), (1.0, 0.55, 0.4), 6, 0.3)]
lights = []
for _, colour, power, size in LIGHTS:
    data = bpy.data.lights.new("l", "AREA")
    data.energy, data.color, data.size = power, colour, size
    o = bpy.data.objects.new("l", data)
    sc.collection.objects.link(o)
    lights.append(o)
cam = bpy.data.cameras.new("c")
cam.lens = 138
camera = bpy.data.objects.new("c", cam)
sc.collection.objects.link(camera)
sc.camera = camera
sc.render.engine = "CYCLES"
sc.cycles.samples = 48
sc.cycles.use_denoising = True
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for device in prefs.devices:
        device.use = True
    sc.cycles.device = "GPU"
except Exception as error:
    print("CPU render:", error)
sc.view_settings.view_transform = "AgX"


def shot(name, degrees=0.0, width=800, keys=None, skin=None, lips=None, below=0.0, iris=None):
    turn = Matrix.Rotation(math.radians(degrees), 4, "Z") @ Matrix.Rotation(math.radians(below), 4, "X")
    away = turn @ Vector((0, -1.45, 0))
    camera.location = CENTRE + away
    camera.rotation_euler = (-away).to_track_quat("-Z", "Y").to_euler()
    for o, (place, *_rest) in zip(lights, LIGHTS):
        p = turn @ Vector(place)
        o.location = CENTRE + p
        o.rotation_euler = (-p).to_track_quat("-Z", "Y").to_euler()
    for o in sc.objects:
        if o.type == "MESH" and o.data.shape_keys:
            for k in o.data.shape_keys.key_blocks[1:]:
                k.value = (keys or {}).get(k.name, 0.0)
    for slot, colour, plain in (("skin", skin, (0.36, 0.34, 0.32)), ("lips", lips, (0.34, 0.31, 0.29))):
        bpy.data.materials[slot].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (
            *(colour or plain), 1)
    bpy.data.materials["iris"].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (
        *(iris or (0.09, 0.055, 0.035)), 1)
    sc.render.resolution_x, sc.render.resolution_y = width, int(width * 1.25)
    sc.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)


for name, degrees in (("front", 0), ("three_quarter", 35), ("side", 90), ("other_quarter", -35), ("back", 180)):
    shot(name, degrees, 900)
if FEMALE:
    shot("reference_angle", -8, 900, below=17)             # her reference looks down at a low camera
for key in [k.name for k in head.data.shape_keys.key_blocks[1:]]:
    shot(f"key_{key}_a", 20, 400, {key: -1.0})
    shot(f"key_{key}_b", 20, 400, {key: 1.0})
MIXES = [
    ({}, (0.52, 0.30, 0.21), (0.40, 0.17, 0.14)),
    ({"jaw_wide": 0.8, "neck_thick": 1, "nose_big": 0.5, "brow_heavy": 0.6, "chin_long": -0.5},
     (0.23, 0.11, 0.06), (0.18, 0.07, 0.05)),
    ({"face_wide": -0.6, "cheeks_full": -0.7, "nose_hook": 1, "ears_big": 0.8, "mouth_wide": -0.5},
     (0.66, 0.44, 0.33), (0.52, 0.24, 0.21)),
    ({"cheeks_full": 0.9, "face_wide": 0.7, "chin_long": -0.8, "lips_full": 0.8, "ears_big": -0.8, "brow_heavy": -0.8},
     (0.11, 0.05, 0.028), (0.10, 0.035, 0.028)),
    ({"eyes_size": 0.8, "eyes_open": 0.4, "eyes_tilt": -0.6, "nose_up": 0.8, "nose_wide": -0.5, "face_wide": 0.5,
      "cheeks_full": 0.6, "forehead_high": 0.5, "chin_long": -0.6}, (0.60, 0.38, 0.28), (0.45, 0.18, 0.17)),
    ({"eyes_tilt": 0.8, "eyes_apart": 0.6, "eyes_open": -0.5, "cheekbones": 0.9, "brow_arch": 0.8,
      "mouth_wide": 0.5, "lips_full": 0.6}, (0.42, 0.24, 0.13), (0.30, 0.11, 0.09)),
    ({"nose_hook": 0.7, "eyes_apart": -0.6, "eyes_size": -0.6, "chin_wide": 0.8, "brow_height": -0.6,
      "mouth_corners": -0.7, "jaw_wide": 0.6}, (0.30, 0.16, 0.09), (0.22, 0.08, 0.07)),
    ({"nose_wide": 0.8, "lips_full": 0.7, "eyes_size": 0.4, "brow_height": 0.6, "mouth_corners": 0.7,
      "face_wide": -0.3}, (0.16, 0.08, 0.04), (0.14, 0.05, 0.04)),
]
IRISES = [(0.09, 0.055, 0.035), (0.03, 0.017, 0.01), (0.10, 0.17, 0.24), (0.025, 0.012, 0.007),
          (0.11, 0.16, 0.08), (0.17, 0.09, 0.025), (0.16, 0.18, 0.19), (0.05, 0.028, 0.015)]
for i, (keys, skin, lips) in enumerate(MIXES):
    shot(f"mix_{i}", 15, 500, keys, skin, lips, iris=IRISES[i % len(IRISES)])
