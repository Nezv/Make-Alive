"""S081's pictures, inside Blender (background, no window): the guns' own studio light (tools/guns/render.py).

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1 \
        --python tools/night/S081/pictures.py -- [--only ref,guns,pieces,ammo,turn]

Writes models/night/S081/shots/*.png; sheet.py lays them out."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "tools" / "guns")]

import build as gunbuild  # noqa: E402
import guninfo  # noqa: E402
import kit  # noqa: E402
import materials  # noqa: E402
import models  # noqa: E402
import parts  # noqa: E402
import render as studio  # noqa: E402

SHOTS = ROOT / "models" / "night" / "S081" / "shots"
GUN = dict(zip(models.NAMES, models.BUILDERS))
PROPS = {n: (k, b) for n, k, b in parts.props()}
MATS = None


def scene():
    global MATS
    coll = gunbuild.fresh()
    MATS = materials.make()
    return coll


def add(builder, at=(0, 0, 0), yaw=0.0):
    """A built thing in the scene, moved to `at` (the game's axes) and turned by `yaw` about the vertical."""
    g = builder()
    objs = kit.build(g, bpy.context.scene.collection, MATS)
    parts.finish(g, objs)
    m = Matrix.Translation((at[0], -at[2], at[1])) @ Matrix.Rotation(yaw, 4, "Z")
    for o in objs:
        if o.type == "MESH":
            o.data.color_attributes.active_color = o.data.color_attributes["Col"]
            o.data.color_attributes.render_color_index = o.data.color_attributes.active_color_index
        o.matrix_world = m @ o.matrix_world
    bpy.context.view_layer.update()
    return [o for o in objs if o.type == "MESH"]


def stage(objs, samples=48):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.eevee.taa_render_samples = samples
    if hasattr(sc.eevee, "use_raytracing"):
        sc.eevee.use_raytracing = True
    sc.view_settings.exposure = 0.35                 # black on grey has to read on a phone
    studio.world()
    lo, hi = studio.bounds(objs)
    studio.backdrop(lo.z - 0.0005)
    c = (lo + hi) / 2
    r = max(hi - lo)
    s = max(0.35, r) / 0.8                           # the lights stand off in proportion to the subject
    for name, off, energy, size in (("key", (0.5, 0.9, 1.3), 22, 0.5), ("rim", (-0.6, -0.7, 0.6), 18, 0.5),
                                    ("fill", (1.0, -0.6, 0.2), 6, 1.2)):
        lamp = studio.light(name, "AREA", c + Vector(off) * s, energy * s * s, size * s, c)
        if name == "fill":
            lamp.data.specular_factor = 0.0
    sun = studio.light("sun", "SUN", c + Vector((0, 0, 2)), 0.6, target=c + Vector((-0.25, 0.15, -1)))
    sun.data.angle = math.radians(4)
    return lo, hi


def camera(lo, hi, yaw, pitch, w, h, margin=1.08, lens=85):
    """A camera looking from the right side (+x) turned by yaw towards the muzzle and raised by pitch, fitted so
    the box lo..hi fills the picture."""
    c = (lo + hi) / 2
    d = bpy.data.cameras.new("cam")
    d.lens = lens
    d.clip_start = 0.005
    cam = bpy.data.objects.new("cam", d)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    dirv = Vector((math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), math.sin(pitch)))
    right = Vector((-math.sin(yaw), math.cos(yaw), 0))
    up = dirv.cross(right)
    tx = d.sensor_width / 2 / d.lens
    ty = tx * h / w
    dist = 0.0
    for i in range(8):
        p = Vector((hi.x if i & 1 else lo.x, hi.y if i & 2 else lo.y, hi.z if i & 4 else lo.z)) - c
        near = p.dot(dirv)
        dist = max(dist, near + abs(p.dot(right)) * margin / tx, near + abs(p.dot(up)) * margin / ty)
    cam.location = c + dirv * dist
    studio.look(cam, c)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = w, h
    return cam


def shoot(path):
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print(f"shot {path.name}", flush=True)


def suppressed(gid):
    objs = add(GUN[gid])
    objs += add(lambda: parts.silencer(gid), guninfo.anchors(gid)["muzzle"])
    return objs


def shot_ref():
    """The reference's view: the P19 with its silencer and laser."""
    scene()
    objs = suppressed("p19")
    objs += add(parts.laser, parts.LASER_MOUNT)
    lo, hi = stage(objs, 64)
    camera(lo, hi, math.radians(14), math.radians(8), 960, 540, 1.3)
    shoot(SHOTS / "ref_p19.png")
    camera(lo, hi, math.radians(50), math.radians(14), 960, 540, 1.1)
    shoot(SHOTS / "ref_p19_front.png")


def shot_guns():
    for gid in parts.SILENCERS:
        scene()
        objs = suppressed(gid)
        if gid == "p19":
            objs += add(parts.laser, parts.LASER_MOUNT)
        lo, hi = stage(objs, 32)
        camera(lo, hi, 0.0, math.radians(7), 960, 420, 1.06)
        shoot(SHOTS / f"gun_{gid}.png")


def shot_pieces():
    """Each silencer and the laser alone, three-quarter front."""
    for gid in list(parts.SILENCERS) + ["laser"]:
        scene()
        if gid == "laser":
            objs = add(parts.laser, (0, 0.03, 0))
        else:
            objs = add(lambda: parts.silencer(gid), (0, parts.SILENCERS[gid]["r"] + 0.006, 0))
        lo, hi = stage(objs, 32)
        camera(lo, hi, math.radians(38), math.radians(18), 480, 300, 1.12)
        shoot(SHOTS / f"piece_{gid}.png")


def footprint(name):
    g = PROPS[name][1]()
    return parts.bounds_of(g)


def row(names, z, gap):
    """Props set side by side along the game's z (the picture's width), centred on z = 0, at x = z. Cartons turn
    their label (+z) towards the first camera (+x)."""
    sizes = []
    for n in names:
        lo, hi = footprint(n)
        if n.startswith("box_"):                     # turned: x = old z, z = -old x
            lo, hi = [lo[2], lo[1], -hi[0]], [hi[2], hi[1], -lo[0]]
        sizes.append((lo, hi))
    total = sum(hi[2] - lo[2] for lo, hi in sizes) + gap * (len(names) - 1)
    objs, at = [], total / 2
    for n, (lo, hi) in zip(names, sizes):
        mid = (lo[2] + hi[2]) / 2
        objs += add(PROPS[n][1], (z, 0, at - (hi[2] - lo[2]) / 2 - mid), math.pi / 2 if n.startswith("box_") else 0.0)
        at -= hi[2] - lo[2] + gap
    return objs


def shot_ammo():
    """One picture a calibre, all at the same scale: the box, the loose handful, one round, the magazines."""
    for cal, c in parts.CALIBRES.items():
        scene()
        mags = [f"mag_{g}" for g in c["guns"] if g in parts.MAGS]
        objs = row([f"box_{cal}", f"loose_{cal}", f"round_{cal}"] + mags, 0.0, 0.028)
        stage(objs, 32)
        # the same frame for every calibre, so their sizes compare
        lo, hi = Vector((-0.09, -0.29, 0.0)), Vector((0.09, 0.29, 0.07))
        camera(lo, hi, math.radians(0), math.radians(38), 960, 400, 1.0)
        shoot(SHOTS / f"ammo_{cal}.png")


def loot_table():
    """Everything laid out together, rows from back to front (x runs towards the first camera)."""
    scene()
    objs = []
    for i, gid in enumerate(parts.SILENCERS):
        z = 0.21 - (i % 4) * 0.14
        x = -0.30 + (i // 4) * 0.075
        lo, hi = footprint_of(lambda: parts.silencer(gid))
        objs += add(lambda: parts.silencer(gid), (x, -lo[1], z - (lo[2] + hi[2]) / 2))
    lo, hi = footprint_of(parts.laser)
    objs += add(parts.laser, (-0.2625, -lo[1], -0.33))
    cals = list(parts.CALIBRES)
    objs += row([f"mag_{g}" for g in parts.MAGS], -0.115, 0.018)
    objs += row([f"box_{c}" for c in cals], 0.03, 0.016)
    objs += row([f"loose_{c}" for c in cals], 0.14, 0.012)
    objs += row([f"round_{c}" for c in cals], 0.22, 0.03)
    return objs


def footprint_of(builder):
    return parts.bounds_of(builder())


def shot_turn():
    objs = loot_table()
    lo, hi = stage(objs, 16)
    c = (lo + hi) / 2
    r = max(math.hypot(v.x - c.x, v.y - c.y) for o in objs for v in (o.matrix_world @ p.co for p in o.data.vertices))
    cam = camera(Vector((c.x - r, c.y - r, lo.z)), Vector((c.x + r, c.y + r, hi.z)), 0.0, math.radians(40), 800, 500,
                 1.0, 70)
    dist = (cam.location - c).length * 0.92
    frames = 40
    pitch = math.radians(40)
    for i in range(frames):
        a = 2 * math.pi * i / frames
        cam.location = c + Vector((math.cos(a) * math.cos(pitch), math.sin(a) * math.cos(pitch), math.sin(pitch))) * dist
        studio.look(cam, c)
        shoot(SHOTS / f"turn_{i:02d}.png")
    cam.location = c + Vector((math.cos(0) * math.cos(1.1), 0, math.sin(1.1))) * dist
    studio.look(cam, c)
    bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 960, 640
    bpy.context.scene.eevee.taa_render_samples = 48
    shoot(SHOTS / "table.png")


def main():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    pick = a[a.index("--only") + 1].split(",") if "--only" in a else ["ref", "guns", "pieces", "ammo", "turn"]
    SHOTS.mkdir(parents=True, exist_ok=True)
    for what in pick:
        {"ref": shot_ref, "guns": shot_guns, "pieces": shot_pieces, "ammo": shot_ammo, "turn": shot_turn}[what]()


main()
