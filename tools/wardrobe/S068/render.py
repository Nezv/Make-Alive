"""Pictures of the hair and beards (S068), inside Blender, no window (Workbench):
    blender -b --factory-startup --python-exit-code 1 --python tools/wardrobe/S068/render.py --
        --shots label=swept+boxed,... [--views 0,35,90,180] [--out <folder>] [--size 420,470] [--span 0.40]
        [--wave baseline] [--suit] [--turn 24]
A shot is one head with a hair and a beard (either may be empty). --suit stands the head on the standard body in
S067's suit (models/wardrobe/S067/wardrobe.blend). --turn N: N frames all round instead of --views.
Files: <out>/<label>_<degrees>.png."""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build  # noqa: E402
from build import ROOT, hs  # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:]
SKIN, EYE = (0.50, 0.46, 0.43, 1), (0.045, 0.035, 0.03, 1)


def opt(name, default):
    return A[A.index(name) + 1] if name in A else default


OUT = os.path.abspath(opt("--out", f"{ROOT}/models/wardrobe/S068/renders"))
SIZE = [int(x) for x in opt("--size", "420,470").split(",")]
SPAN = float(opt("--span", 0.40))
VIEWS = [float(v) for v in opt("--views", "0,35,90,180").split(",")]
if "--turn" in A:
    VIEWS = [i * 360 / int(opt("--turn", 24)) for i in range(int(opt("--turn", 24)))]
SUIT = "--suit" in A
SHOTS = [s.split("=") for s in opt("--shots", "ref=swept+boxed").split(",")]
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
wave = opt("--wave", "baseline")
wave = wave if wave == "baseline" else int(wave)
only = {n for _, s in SHOTS for n in s.split("+") if n}
made = build.make(only)
at = build.head_at()
keys = dict((k, float(v)) for k, v in (s.split("=") for s in opt("--keys", "").split(",") if s))
SCALE = float(opt("--scale", 1.0))
std = hs.standard("male")
mid_std = (std.surfaces["scalp"].lo + std.surfaces["scalp"].hi) / 2
at = tuple(Vector(at) + Vector(mid_std) * (1 - SCALE))     # a smaller head stays in the frame
head = hs.load("male", wave, scale=SCALE, at=at)
if keys:
    names = [k.name for k in head.obj.data.shape_keys.key_blocks[1:]]
    if "all" in keys:
        keys = {n: keys["all"] for n in names}
    for n, v in keys.items():
        head.obj.data.shape_keys.key_blocks[n].value = v
    for e in head.eyes:
        for k in (e.data.shape_keys.key_blocks[1:] if e.data.shape_keys else []):
            k.value = keys.get(k.name, 0.0)
    head = hs.read(head.obj, "male", head.eyes)
if "--stretch" in A:                                       # the mesh itself, as a rebuilt head would be
    wide, tall = (float(x) for x in opt("--stretch", "").split(","))
    o = head.obj
    home = o.matrix_world.copy()
    squash = Matrix.Diagonal((wide, wide, tall, 1.0))
    pivot = home @ Vector(mid_std)
    for q in (o, *head.eyes):
        q.matrix_world = Matrix.Translation(pivot) @ squash @ Matrix.Translation(-pivot) @ q.matrix_world
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    head = hs.read(o, "male", head.eyes)


def paint(o, colour, name):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = colour
    o.data.materials.clear()
    o.data.materials.append(mat)


paint(head.obj, SKIN, "skin")
for e in head.eyes:
    paint(e, EYE, "eye")
pieces = {name: build.dress(name, part, head) for name, (kind, part) in made.items()}
if SUIT:
    with bpy.data.libraries.load(f"{ROOT}/models/wardrobe/S067/wardrobe.blend") as (src, dst):
        dst.objects = [n for n in src.objects if n in ("male_upper_suit_jacket", "male_bottom_suit_trousers")]
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=f"{ROOT}/library/gated/S029/standard_pair/male_smooth.glb")
    for o in set(bpy.context.scene.objects) - before:
        if o.type == "MESH":
            paint(o, SKIN, "body")

sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
shading = sc.display.shading
shading.light, shading.color_type = "STUDIO", "MATERIAL"
shading.show_cavity = False
sc.display.render_aa = "16"
sc.view_settings.view_transform = "Standard"
sc.world = bpy.data.worlds.new("w")
sc.world.color = (0.27, 0.29, 0.34)
cam = bpy.data.cameras.new("c")
cam.type = "ORTHO"
camera = bpy.data.objects.new("c", cam)
sc.collection.objects.link(camera)
sc.camera = camera
sc.render.resolution_x, sc.render.resolution_y = SIZE
cam.ortho_scale = SPAN
mid = head.to_world(head.surfaces["scalp"].lo[None] * 0.5 + head.surfaces["scalp"].hi[None] * 0.5)[0]
centre = Vector((0, mid[1] - 0.005, mid[2] - float(opt("--drop", 0.055))))

for label, outfit in SHOTS:
    wanted = {f"male_{k}_{n}" for k, n in zip(("hair", "beard"), outfit.split("+")) if n}
    assert wanted <= set(pieces), f"unknown: {wanted - set(pieces)}"
    for name, o in pieces.items():
        o.hide_render = name not in wanted
    for degrees in VIEWS:
        a = math.radians(degrees)
        d = Vector((math.sin(a), -math.cos(a), 0.05)).normalized()
        camera.location = centre + d * 3
        camera.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = f"{OUT}/{label}_{int(round(degrees)):03d}.png"
        bpy.ops.render.render(write_still=True)
print("RENDERED", OUT)
