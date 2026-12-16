"""Pictures of the male clothes (S067), no window:
    blender -b models/wardrobe/S067/wardrobe.blend --python-exit-code 1 --python tools/P258_Clothes_WaveOne/S067/render.py --
        --shots name=upper+bottom,... --views 0,35,90,180 --out <folder> [--width 460] [--samples 24]
A shot is one outfit; upper and bottom are variant names. Files: <out>/<shot>_<degrees>.png."""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

A = sys.argv[sys.argv.index("--") + 1:]


def opt(name, default):
    return A[A.index(name) + 1] if name in A else default


OUT = opt("--out", "renders")
WIDTH, SAMPLES = int(opt("--width", 460)), int(opt("--samples", 24))
VIEWS = [float(v) for v in opt("--views", "0,35,90,180").split(",")]
ZOOM = float(opt("--zoom", 1.0))
LOOK = float(opt("--look", 0.9))
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
world = bpy.data.worlds.new("studio")
sc.world = world
world.use_nodes = True
nodes = world.node_tree.nodes
nodes["Background"].inputs[0].default_value = (0.29, 0.30, 0.34, 1)
nodes["Background"].inputs[1].default_value = 0.85
CENTRE = Vector((0, 0, LOOK))
LIGHTS = [((-1.6, -2.2, 1.6), (1.0, 0.95, 0.9), 75, 0.9), ((2.4, -0.8, 0.4), (0.75, 0.82, 1.0), 25, 1.4),
          ((1.4, 2.0, 1.2), (0.65, 0.72, 1.0), 90, 0.8), ((-2.0, 1.4, 0.2), (1.0, 0.65, 0.55), 35, 0.8)]
lights = []
for _, colour, power, size in LIGHTS:
    data = bpy.data.lights.new("l", "AREA")
    data.energy, data.color, data.size = power, colour, size
    o = bpy.data.objects.new("l", data)
    sc.collection.objects.link(o)
    lights.append(o)
cam = bpy.data.cameras.new("c")
cam.lens = 135
cam.sensor_fit = "VERTICAL"
cam.sensor_height = 36
camera = bpy.data.objects.new("c", cam)
sc.collection.objects.link(camera)
sc.camera = camera
sc.render.engine = "CYCLES"
sc.cycles.samples = SAMPLES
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
sc.render.resolution_x, sc.render.resolution_y = WIDTH, int(WIDTH * 2.1)
pieces = [o for o in sc.objects if o.name.startswith(("male_upper_", "male_bottom_"))]

for shot in opt("--shots", "suit=suit_jacket+suit_trousers").split(","):
    label, outfit = shot.split("=")
    wanted = set()
    for k, part in zip(("upper", "bottom"), outfit.split("+")):
        if part:
            wanted.add(f"male_{k}_{part}")
    missing = wanted - {o.name for o in pieces}
    if missing:
        raise SystemExit(f"not built: {missing}")
    for o in pieces:
        o.hide_render = o.name not in wanted
    for degrees in VIEWS:
        turn = Matrix.Rotation(math.radians(degrees), 4, "Z")
        camera.location = CENTRE + turn @ Vector((0, -7.5, 0.25))
        camera.rotation_euler = (CENTRE - camera.location).to_track_quat("-Z", "Y").to_euler()
        cam.lens = 36 * (camera.location - CENTRE).length * ZOOM / 1.98
        for o, (place, *_rest) in zip(lights, LIGHTS):
            p = turn @ Vector(place)
            o.location = CENTRE + p
            o.rotation_euler = (-p).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.abspath(os.path.join(OUT, f"{label}_{int(degrees):03d}.png"))
        bpy.ops.render.render(write_still=True)
