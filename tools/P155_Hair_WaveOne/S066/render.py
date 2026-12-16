"""Pictures of the female hair on the standard body (S066), inside Blender, no window:
    blender -b --factory-startup --python-exit-code 1 --python tools/P155_Hair_WaveOne/S066/render.py -- <out folder> <job> [...]
A job is name=variant[,jacket]:views:width:frame[:key=value;...]
views: front,quarter,side,back,backq or turn24. frame: head, bust or full. keys: wave=2 scale=0.85 stretch=1.12x0.92
at=s063 sliders=<value for all>. Writes <out>/<name>_<view>.png."""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import hair  # noqa: E402
import head_standard as hs  # noqa: E402
import scene as setup  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
OUT, JOBS = os.path.abspath(args[0]), args[1:]
os.makedirs(OUT, exist_ok=True)
TURN = {"front": 0, "quarter": 35, "side": 90, "back": 180, "backq": 145}
FRAMES = {"head": (1.36, 1.74, 0.40), "bust": (1.04, 1.76, 0.56), "full": (-0.03, 1.78, 0.70)}


def stage():
    sc = bpy.context.scene
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.use_nodes = True
    back = world.node_tree.nodes["Background"]
    back.inputs[0].default_value = (0.215, 0.215, 0.22, 1)
    for direction, energy in (((-0.55, -1, 0.8), 2.6), ((1, -0.35, 0.25), 0.9), ((0.5, 1, 0.55), 2.4),
                              ((-1, 0.5, 0.2), 0.8)):
        light = bpy.data.lights.new("s", "SUN")
        light.energy, light.angle = energy, 0.3
        o = bpy.data.objects.new("s", light)
        o.rotation_euler = Vector(direction).to_track_quat("Z", "Y").to_euler()
        sc.collection.objects.link(o)
    camera = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(camera)
    sc.camera = camera
    camera.data.type = "ORTHO"
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 12
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "Standard"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for device in prefs.devices:
            device.use = True
        sc.cycles.device = "GPU"
    except Exception as error:
        print("CPU render:", error)
    return camera


def skin_up(body, head):
    skin = hair.material("clay_skin", (0.46, 0.38, 0.33), 0.62)
    lips = hair.material("clay_lips", (0.40, 0.24, 0.22), 0.62)
    body.data.materials.clear()
    body.data.materials.append(skin)
    for m in head.obj.modifiers:
        if hasattr(m, "render_levels"):
            m.render_levels = 2
    for i in range(len(head.obj.data.materials)):
        head.obj.data.materials[i] = skin if i == 0 else lips
    white = hair.material("eye_white", (0.55, 0.53, 0.5), 0.3)
    iris = hair.material("eye_iris", (0.05, 0.04, 0.03), 0.3)
    for eye in head.eyes:
        me = eye.data
        centre = sum((v.co for v in me.vertices), Vector()) / len(me.vertices)
        me.materials.clear()
        me.materials.append(white)
        me.materials.append(iris)
        for p in me.polygons:
            p.material_index = 1 if (p.center - centre).normalized().y < -0.88 else 0


for job in JOBS:
    name, rest = job.split("=", 1)
    what, views, width, frame, *extra = rest.split(":")
    how = dict(x.split("=") for x in extra[0].split(";")) if extra else {}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    hs._standards.clear()
    builder = hair.Builder()
    variant, *wear = what.split(",")
    piece = builder.build(variant)
    stretch = tuple(float(v) for v in how["stretch"].split("x")) if "stretch" in how else (1.0, 1.0)
    body, at, (bv, bt) = setup.body(stretch, setup.S063_AT if how.get("at") == "s063" else None)
    wave = int(how["wave"]) if "wave" in how else "baseline"
    keys = None
    if "sliders" in how:
        probe = bpy.data.libraries.load(hs.face_path("female", wave))
        with probe as (src, dst):
            dst.objects = ["face_female_standard"]
        names = [k.name for k in dst.objects[0].data.shape_keys.key_blocks[1:]]
        bpy.data.objects.remove(dst.objects[0])
        keys = {n: float(how["sliders"]) for n in names}
    scale = float(how.get("scale", 1.0))
    if scale != 1.0:                          # shrunk about the foot of the neck, so it stays on the body
        std = builder.std
        foot = np.array((0.0, std.v[std.v[:, 2] < std.v[:, 2].min() + 0.01, 1].mean(), std.v[:, 2].min()))
        at = tuple(np.array(at) + foot * (1 - scale))
    head = hs.load("female", wave, keys=keys, scale=scale, at=at)
    ride = at[2] - setup.head_at()[2] if "stretch" in how else 0.0
    skin_up(body, head)
    obstacles = [(bv, bt, False)]
    if "jacket" in wear:
        cloth = hair.material("clay_cloth", (0.045, 0.045, 0.05), 0.75)
        for o in setup.import_glb(setup.JACKET):
            o.data.materials.clear()
            o.data.materials.append(cloth)
            obstacles.append((*setup.mesh_data(o), True))
    _, _, piece = setup.dress(variant, head, hair.Obstacle(obstacles), piece)
    print("TRIANGLES", variant, piece.triangles)
    camera = stage()
    sc = bpy.context.scene
    z0, z1, wide = FRAMES[frame]
    z0, z1 = z0 + ride, z1 + ride
    for view in (range(int(views[4:])) if views.startswith("turn") else views.split(",")):
        turn = 360 * view / int(views[4:]) if views.startswith("turn") else TURN[view]
        a = math.radians(turn)
        camera.location = Vector((0, 0, (z0 + z1) / 2)) + Vector((math.sin(a), -math.cos(a), 0)) * 8
        camera.rotation_euler = (math.pi / 2, 0, a)
        px = int(width)
        py = int(px * (z1 - z0) / wide)
        camera.data.ortho_scale = max(wide, z1 - z0)
        sc.render.resolution_x, sc.render.resolution_y = px, py
        label = "%02d" % view if views.startswith("turn") else view
        sc.render.filepath = os.path.join(OUT, f"{name}_{label}.png")
        bpy.ops.render.render(write_still=True)
print("RENDERED", OUT)
