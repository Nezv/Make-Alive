"""Pictures of the head standard, no window:
    blender -b --factory-startup --python-exit-code 1 --python tools/P155_Hair_WaveOne/head/render.py -- [out folder]
-> surfaces.png (scalp, beard, hairline per head), pieces.png (the same test pieces placed on every head),
heads_turn.gif (needs the system Python with Pillow)."""
import math
import os
import subprocess
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import head_standard as hs  # noqa: E402
import pieces  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = hs._root()
OUT = os.path.abspath(args[0]) if args else f"{ROOT}/work/gated/S069"
FRAMES = f"{ROOT}/models/wardrobe/S069/frames"
os.makedirs(OUT, exist_ok=True)
os.makedirs(FRAMES, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"
sc.display.shading.color_type = "OBJECT"
sc.display.shading.show_cavity = True
sc.display.shading.show_object_outline = False
sc.view_settings.view_transform = "Standard"
sc.world = bpy.data.worlds.new("w")
sc.world.color = (0.05, 0.05, 0.055)
sc.render.film_transparent = False
cam = bpy.data.cameras.new("c")
cam.type = "ORTHO"
camera = bpy.data.objects.new("c", cam)
sc.collection.objects.link(camera)
sc.camera = camera

SKIN, SCALP, BEARD, LINE, HAIR, BAND = (0.55, 0.52, 0.5, 1), (0.12, 0.35, 0.75, 1), (0.75, 0.35, 0.1, 1), \
    (1, 0.9, 0.1, 1), (0.16, 0.13, 0.12, 1), (0.5, 0.12, 0.1, 1)


def mesh(name, v, faces, colour):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(v).tolist(), [], [tuple(int(i) for i in f) for f in faces])
    o = bpy.data.objects.new(name, me)
    o.color = colour
    sc.collection.objects.link(o)
    return o


def show(head):
    head.obj.color = SKIN
    for e in head.eyes:
        e.color = (0.08, 0.07, 0.07, 1)
    return [head.obj, *head.eyes]


def clear(objects):
    for o in objects:
        bpy.data.objects.remove(o)


def shot(path, head, around, size=(400, 440), span=0.46, drop=0.035):
    s = head.surfaces["scalp"]
    centre = head.to_world(((s.lo + s.hi) / 2)[None])[0]
    centre = Vector((0, centre[1] - 0.01, centre[2] - drop - 0.025))
    a = math.radians(around)
    d = Vector((math.sin(a), -math.cos(a), 0.06)).normalized()
    camera.location = centre + d * 2
    camera.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.ortho_scale = span
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def tiles(name, rows):
    """rows: [[png, ...]] -> one picture."""
    grid = []
    for row in rows:
        line = []
        for p in row:
            im = bpy.data.images.load(p)
            w, h = im.size
            a = np.zeros(w * h * 4, np.float32)
            im.pixels.foreach_get(a)
            line.append(a.reshape(h, w, 4))
            bpy.data.images.remove(im)
        grid.append(np.concatenate(line, 1))
    a = np.concatenate(grid[::-1], 0)
    im = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=True)
    im.pixels.foreach_set(a.ravel())
    im.filepath_raw = f"{OUT}/{name}.png"
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


rows = []
for sex, wave in [("male", "baseline"), ("male", 2), ("female", "baseline"), ("female", 2)]:
    head = hs.load(sex, wave)
    shown = show(head)
    for name, colour in (("scalp", SCALP), ("beard", BEARD)):
        if name in head.surfaces:
            v, n, tris = head.surface(name)
            shown.append(mesh(name, v + n * 0.0006, tris, colour))
    p, n = head.edge("scalp", 96)
    pts, faces = pieces.tube(np.concatenate([p + n * 0.0015, (p + n * 0.0015)[:1]]), 0.0016, 5)
    shown.append(mesh("hairline", pts, faces, LINE))
    row = []
    for angle in (0, 45, 90, 180):
        row.append(f"{FRAMES}/surf_{sex}_{wave}_{angle}.png")
        shot(row[-1], head, angle, span=0.34, drop=0.0)
    rows.append(row)
    clear(shown)
tiles("surfaces", rows)


def dressed(sex, **how):
    head = hs.load(sex, **how)
    shown = show(head)
    for name, (p, faces, surface) in pieces.make(sex).items():
        colour = BAND if name == "band" else HAIR if name != "cap" else (0.26, 0.2, 0.17, 1)
        shown.append(mesh(name, hs.place(p, head, surface, faces=faces), faces, colour))
    return head, shown


rows = []
for sex in ("male", "female"):
    for o in list(sc.objects):
        if o is not camera:
            bpy.data.objects.remove(o)
    probe = hs.load(sex, 2)
    names = [k.name for k in probe.obj.data.shape_keys.key_blocks[1:]]
    base = [k.name for k in hs.load(sex).obj.data.shape_keys.key_blocks[1:]]
    for o in list(sc.objects):
        if o is not camera:
            bpy.data.objects.remove(o)
    variants = [{}, {"wave": 2}, {"wave": 2, "keys": {n: 1.0 for n in names}},
                {"wave": 2, "keys": {n: -1.0 for n in names}}, {"keys": {n: 1.0 for n in base}},
                {"wave": 2, "scale": 0.85}]
    for angle in (35, 120):
        row = []
        for i, how in enumerate(variants):
            full = hs.standard(sex)
            if "scale" in how:                                  # shrunk about its own middle, to stay in frame
                s = full.surfaces["scalp"]
                how = dict(how, at=tuple((s.lo + s.hi) / 2 * (1 - how["scale"])))
            head, shown = dressed(sex, **how)
            row.append(f"{FRAMES}/piece_{sex}_{i}_{angle}.png")
            shot(row[-1], full, angle, size=(330, 400))             # one framing, so the smaller head looks smaller
            clear(shown)
        rows.append(row)
tiles("pieces", rows)

# turntable: wave one beside wave two, male and female
shown, spots = [], [("male", "baseline", -0.39), ("male", 2, -0.13), ("female", "baseline", 0.13), ("female", 2, 0.39)]
turn = []
for sex, wave, x in spots:
    head, objects = dressed(sex, wave=wave)
    pivot = bpy.data.objects.new("pivot", None)
    sc.collection.objects.link(pivot)
    s = head.surfaces["scalp"]
    middle = Vector((0, float(s.lo[1] + s.hi[1]) / 2, float(s.hi[2])))
    for o in objects:
        world = o.matrix_world.copy()
        o.parent = pivot
        o.matrix_world = world
    bpy.context.view_layer.update()
    turn.append((pivot, middle, x))
cam.ortho_scale = 1.05
camera.location = (0, -3, 0)
camera.rotation_euler = (math.pi / 2, 0, 0)
sc.render.resolution_x, sc.render.resolution_y = 960, 380
for f in range(24):
    for pivot, middle, x in turn:
        pivot.matrix_world = Matrix.Translation((x, 0, 0.12)) @ Matrix.Rotation(f / 24 * 2 * math.pi, 4, "Z") \
            @ Matrix.Translation(-middle)
    sc.render.filepath = f"{FRAMES}/turn_{f:02d}.png"
    bpy.ops.render.render(write_still=True)
GIF = """import glob, sys
from PIL import Image
frames = [Image.open(f).convert("RGB") for f in sorted(glob.glob(sys.argv[1] + "/turn_*.png"))]
frames[0].save(sys.argv[2], save_all=True, append_images=frames[1:], duration=110, loop=0, optimize=True)"""
subprocess.run(["python", "-c", GIF, FRAMES, f"{OUT}/heads_turn.gif"], check=True, cwd=FRAMES)
print("RENDERED", OUT)
