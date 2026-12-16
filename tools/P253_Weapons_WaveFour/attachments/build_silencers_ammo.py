"""Suppressors, ammo boxes and medical pickups (P098 / S081), built with the guns' kit (tools/P253_Weapons_WaveTwo/guns/kit.py), in Blender without a window:

    blender -b --gpu-backend opengl --factory-startup --python tools/P253_Weapons_WaveFour/attachments/build_silencers_ammo.py -- [--only AmmoBox_9mm] [--out assets/attachments] [--render renders/attachments]
    python tools/P253_Weapons_WaveFour/attachments/build_silencers_ammo.py --sheet renders/attachments work/gated/S081/silencers_ammo_4x3.png   (plain Python, Pillow)

Frames (the guns' glTF axes, Y up, metres):
  suppressors: the mount at the origin, the barrel axis along -Z (a gun's muzzle points to -Z); put the origin on the gun's
    `muzzle` anchor. Empties: MuzzleMount (origin, the gun's muzzle) and MuzzleOut (the open end, where the shot leaves).
  ammo boxes, medical props: the base centred on the origin, standing on Y=0, the label on +Z. Empty: Pickup (the middle, for the world pickup).
Each .glb holds one mesh node named after the item; material slots as the guns' (metal, metal_worn, polymer, wood, rubber, glass):
  cardboard and paper = `cardboard` (a slot of this script: flat matte, no grain, worn edges darker; slots.json is untouched), cloth and plastic = `polymer`. `attachments.json` beside them: size, triangles, sockets, fits."""
import json
import math
import sys
import time
from pathlib import Path

try:
    import bmesh
    import bpy
    from mathutils import Matrix, Vector
except ImportError:  # the sheet runs in plain Python
    bpy = None

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
GUNS = ROOT / "tools" / "P253_Weapons_WaveTwo" / "guns"

# worn neutral finishes (linear)
STEEL = (0.20, 0.20, 0.21)
STEEL_DARK = (0.08, 0.08, 0.085)
BLACKED = (0.045, 0.045, 0.05)
RUST = (0.19, 0.15, 0.12)
TAPE = (0.05, 0.05, 0.055)
KRAFT = (0.30, 0.20, 0.11)
KRAFT_DARK = (0.17, 0.115, 0.065)
OFFWHITE = (0.55, 0.52, 0.45)
GREY_BOX = (0.17, 0.17, 0.175)
BRASS = (0.30, 0.21, 0.08)
COPPER = (0.20, 0.10, 0.05)
CREAM = (0.50, 0.47, 0.40)
AMBER = (0.16, 0.075, 0.02)
CORK = (0.26, 0.17, 0.09)
WOODC = (0.17, 0.10, 0.05)
LABEL_DARK = (0.06, 0.055, 0.05)
WAD = (0.13, 0.12, 0.11)

TRI_BUDGET = 900

# name: (display, kind, size note, fits)
META = {
    "Suppressor_Pistol": ("Pistol Suppressor", "suppressor", "p19"),
    "Suppressor_Rifle": ("Rifle Suppressor", "suppressor", "ak47, type95, dragunov, t5000"),
    "Suppressor_OilFilter": ("Oil-Filter Suppressor", "suppressor", "p19, p90, ak47, type95 (taped on, improvised)"),
    "AmmoBox_9mm": ("9mm box", "ammo", "p19, p90"),
    "AmmoBox_45ACP": (".45 ACP box", "ammo", ""),
    "AmmoBox_556": ("5.56 box", "ammo", "type95"),
    "AmmoBox_762": ("7.62 can", "ammo", "ak47, dragunov"),
    "AmmoBox_12Gauge": ("12 gauge shells", "ammo", "spas12, usas12"),
    "BandageRoll": ("Bandage Roll", "medical", ""),
    "PillBottle": ("Pill Bottle", "medical", ""),
    "PlagueCureVial": ("Plague Cure Vial", "medical", ""),
}
NAMES = list(META)


# ------------------------------------------------------------------ helpers (Blender only)

def setup():
    global kit, gbuild, grender, melee
    sys.path.insert(0, str(GUNS))
    sys.path.insert(0, str(ROOT / "tools" / "P253_Weapons_WaveFour" / "melee"))
    import build as gbuild  # noqa: F811
    import kit  # noqa: F811
    import render as grender  # noqa: F811
    import build_melee_weapons as melee  # noqa: F811
    melee.setup()
    # a flat matte `cardboard` slot of our own (the guns' slots.json stays untouched): no grain, no bump, the worn edges go darker
    import materials as gmat  # noqa: E402
    if "cardboard" not in kit.SLOTS:
        kit.SLOTS.append("cardboard")
    _slots = gmat.slots

    def slots_plus():
        d = _slots()
        d["cardboard"] = {"metallic": 0.0, "rough": 0.88, "edge_metallic": 0.0, "edge_rough": 0.95, "edge": [0.0, 0.0, 0.0],
                          "bare": 0.0, "gain": 0.62, "grain": 0.0, "grime": 0.25, "porous": 0.0}
        return d
    gmat.slots = slots_plus
    globals().update(kit=kit, gbuild=gbuild, grender=grender, melee=melee)


def lz(prof, n=20, **kw):
    """A turned shape along the barrel axis (z), the mount at 0; prof [(z, r)]."""
    kw.setdefault("bev", 0.0)
    kw.setdefault("seg", 1)
    return kit.lathe(prof, (0, 0, 0), "z", n, **kw)


def ly(prof, n=20, **kw):
    """A turned shape standing up (y); prof [(y, r)]."""
    kw.setdefault("bev", 0.0)
    kw.setdefault("seg", 1)
    return kit.lathe(prof, (0, 0, 0), "y", n, **kw)


def box(sx, sy, sz, cx, cy, cz, r=0.0015, **kw):
    kw.setdefault("bev", 0.0)
    kw.setdefault("seg", 1)
    return kit.rbox((sx, sy, sz), (cx, cy, cz), r if r >= 0.0015 else 0.0, **kw)


# ------------------------------------------------------------------ suppressors (along -z)

def suppressor_pistol():
    g = kit.Gun("Suppressor_Pistol")
    L = 0.170
    prof = [(0.0, 0), (0.0, 0.0102), (-0.012, 0.0102), (-0.012, 0.0178), (-0.040, 0.0182)]
    z = -0.040
    for _ in range(5):                                            # shallow rings along the can
        prof += [(z - 0.012, 0.0182), (z - 0.012, 0.0189), (z - 0.020, 0.0189), (z - 0.020, 0.0182)]
        z -= 0.022
    prof += [(-L + 0.006, 0.0182), (-L, 0.0172), (-L, 0.0)]
    can = lz(prof, 12, slot="metal", tint=BLACKED)
    cap = lz([(-L + 0.0005, 0.0100), (-L + 0.0005, 0.0172), (-L - 0.002, 0.0172), (-L - 0.002, 0.0100), (-L + 0.0005, 0.0100)], 12, slot="metal_worn", tint=STEEL_DARK)
    g.body(can, cap)
    g.anchor(MuzzleMount=(0, 0, 0), MuzzleOut=(0, 0, -L - 0.002))
    return g


def suppressor_rifle():
    g = kit.Gun("Suppressor_Rifle")
    L = 0.255
    prof = [(0.0, 0), (0.0, 0.0125), (-0.028, 0.0125), (-0.028, 0.0215), (-0.050, 0.0230)]
    z = -0.050
    for _ in range(5):
        prof += [(z - 0.014, 0.0230), (z - 0.014, 0.0238), (z - 0.024, 0.0238), (z - 0.024, 0.0230)]
        z -= 0.030
    prof += [(-L + 0.010, 0.0230), (-L, 0.0215), (-L, 0.0)]
    can = lz(prof, 14, slot="metal", tint=BLACKED)
    bandd = lz([(-0.012, 0.0126), (-0.012, 0.0222), (-0.030, 0.0222), (-0.030, 0.0126)], 14, slot="metal_worn", tint=STEEL, tex="knurl")
    g.body(can, bandd)
    g.anchor(MuzzleMount=(0, 0, 0), MuzzleOut=(0, 0, -L))
    return g


def suppressor_oilfilter():
    """A car oil filter on a threaded adapter, wrapped in duct tape: short, fat, ugly."""
    g = kit.Gun("Suppressor_OilFilter")
    adapter = lz([(0.0, 0), (0.0, 0.0105), (-0.030, 0.0105), (-0.030, 0.0165), (-0.045, 0.0165), (-0.045, 0.0)], 10, slot="metal_worn", tint=STEEL_DARK)
    can = lz([(-0.040, 0), (-0.040, 0.0390), (-0.046, 0.0420), (-0.050, 0.0420), (-0.176, 0.0420), (-0.182, 0.0390), (-0.182, 0.0)], 16, slot="metal", tint=RUST)
    ridge = lz([(-0.040, 0.0390), (-0.040, 0.0445), (-0.046, 0.0445), (-0.046, 0.0390)], 16, slot="metal_worn", tint=STEEL)
    tape = []
    for y0, y1 in ((-0.070, -0.100), (-0.104, -0.134), (-0.138, -0.166)):
        tape.append(lz([(y0, 0.0420), (y0, 0.0434), (y1, 0.0434), (y1, 0.0420)], 16, slot="rubber", tint=TAPE, tex="stipple"))
    flap = box(0.012, 0.0010, 0.034, 0.0, 0.0443, -0.118, r=0.0004, slot="rubber", tint=TAPE)       # a loose tail of tape on top
    flap.move(0, 0, 0)
    stud = lz([(-0.182, 0.0), (-0.182, 0.0120), (-0.188, 0.0120), (-0.188, 0.0)], 10, slot="metal_worn", tint=STEEL_DARK)
    g.body(adapter, can, ridge, *tape, flap, stud)
    g.anchor(MuzzleMount=(0, 0, 0), MuzzleOut=(0, 0, -0.188))
    return g


# ------------------------------------------------------------------ ammo boxes (standing on y=0, label on +z)

def lidded(g, sx, sy, sz, body_tint, lid_tint, lid_h, band_tint, label_tint, slot="cardboard"):
    """A cardboard box: base, a lid slightly larger, a band round the middle, a label plate on the front."""
    base = box(sx, sy - lid_h, sz, 0, (sy - lid_h) / 2, 0, r=0.0016, slot=slot, tint=body_tint)
    lid = box(sx + 0.002, lid_h, sz + 0.002, 0, sy - lid_h / 2, 0, r=0.0016, slot=slot, tint=lid_tint)
    band = box(sx + 0.001, (sy - lid_h) * 0.30, sz + 0.001, 0, (sy - lid_h) * 0.5, 0, r=0.0014, slot=slot, tint=band_tint)
    label = box(sx * 0.62, (sy - lid_h) * 0.62, 0.0012, 0, (sy - lid_h) * 0.5, sz / 2 + 0.0008, r=0.0006, slot="polymer", tint=label_tint)
    g.body(base, lid, band, label)
    return base, lid


def rounds_row(g, n, r, h, x0, dx, y, z, tint, slot="metal_worn"):
    for i in range(n):
        g.body(ly([(0, r), (h * 0.7, r), (h, r * 0.45), (h, 0)], 8, slot=slot, tint=tint)).move(x0 + dx * i, y, z)


def ammo_9mm():
    g = kit.Gun("AmmoBox_9mm")
    sx, sy, sz = 0.112, 0.036, 0.070
    lidded(g, sx, sy, sz, KRAFT, KRAFT_DARK, 0.011, OFFWHITE, LABEL_DARK)
    g.anchor(Pickup=(0, sy / 2, 0))
    return g


def ammo_45():
    g = kit.Gun("AmmoBox_45ACP")
    sx, sy, sz = 0.122, 0.040, 0.082
    lidded(g, sx, sy, sz, OFFWHITE, KRAFT_DARK, 0.010, COPPER, LABEL_DARK)
    g.body(box(0.034, 0.0008, 0.040, -sx * 0.30, sy + 0.0003, 0.0, r=0.0004, slot="polymer", tint=LABEL_DARK))
    g.anchor(Pickup=(0, sy / 2, 0))
    return g


def ammo_556():
    """A small steel can, latched: 5.56 comes in them for the army."""
    g = kit.Gun("AmmoBox_556")
    sx, sy, sz = 0.185, 0.105, 0.080
    can = box(sx, sy - 0.020, sz, 0, (sy - 0.020) / 2, 0, r=0.004, slot="metal", tint=GREY_BOX)
    lid = box(sx + 0.004, 0.020, sz + 0.004, 0, sy - 0.010, 0, r=0.004, slot="metal", tint=STEEL_DARK)
    for sgn in (-1, 1):
        g.body(box(0.006, 0.050, 0.004, sgn * sx * 0.30, sy * 0.55, sz / 2 + 0.002, r=0.001, slot="metal_worn", tint=STEEL))
    for k in (-1, 1):
        g.body(box(0.003, 0.008, sz * 0.9, k * sx * 0.36, sy + 0.001, 0, r=0.0008, slot="metal", tint=STEEL_DARK))
    handle = kit.sweep([(0.0, 0.0), (0.0, 0.016), (0.040, 0.016), (0.040, 0.0)], 0.004, 0.004, 0.0, round_=True, n=6, slot="metal_worn", tint=STEEL, bev=0.0, seg=1)
    handle.rot("Y", math.pi / 2)
    handle.move(0.0, sy + 0.001, 0.020)
    label = box(0.058, 0.026, 0.0012, 0, sy * 0.40, sz / 2 + 0.0008, r=0.0005, slot="polymer", tint=OFFWHITE)
    g.body(can, lid, label)
    g.anchor(Pickup=(0, sy / 2, 0))
    return g


def ammo_762():
    """A wooden crate, rope handle on the end: the Eastern surplus 7.62 spam can's older cousin."""
    g = kit.Gun("AmmoBox_762")
    sx, sy, sz = 0.215, 0.115, 0.120
    crate = box(sx, sy, sz, 0, sy / 2, 0, r=0.002, slot="wood", tint=WOODC, tex="lines_x")
    for sgn in (-1, 1):                                                       # end battens
        g.body(box(0.014, sy + 0.004, sz + 0.003, sgn * (sx / 2 - 0.016), sy / 2, 0, r=0.0015, slot="wood", tint=KRAFT_DARK, tex="lines_x"))
    for k in (-1, 1):                                                         # a slat line on the lid
        g.body(box(sx * 0.8, 0.0012, 0.002, 0, sy + 0.0004, k * sz * 0.22, r=0.0006, slot="wood", tint=KRAFT_DARK))
    stencil = box(0.070, 0.030, 0.0010, 0.012, sy * 0.52, sz / 2 + 0.0006, r=0.0005, slot="polymer", tint=OFFWHITE)
    cord = kit.sweep([(0.0, 0.0), (0.0, 0.020), (0.030, 0.020), (0.030, 0.0)], 0.005, 0.005, 0.0, round_=True, n=6, slot="rubber", tint=TAPE, bev=0.0, seg=1)
    cord.rot("Y", math.pi / 2)
    cord.move(0.0, sy * 0.72, sz / 2 + 0.002)
    g.body(crate, stencil, cord)
    g.anchor(Pickup=(0, sy / 2, 0))
    return g


def ammo_12g():
    """A 25-round box of 12 gauge: a flap open, the heads of the shells showing (two rows of five)."""
    g = kit.Gun("AmmoBox_12Gauge")
    sx, sy, sz = 0.128, 0.058, 0.092
    base = box(sx, sy, sz, 0, sy / 2, 0, r=0.0016, slot="cardboard", tint=OFFWHITE)
    stripe = box(sx + 0.001, 0.018, sz + 0.001, 0, sy * 0.62, 0, r=0.0014, slot="cardboard", tint=KRAFT_DARK)
    label = box(sx * 0.62, 0.028, 0.0012, 0, sy * 0.45, sz / 2 + 0.0008, r=0.0006, slot="polymer", tint=LABEL_DARK)
    tray = box(sx - 0.010, 0.0016, sz - 0.010, 0, sy + 0.0004, 0, r=0.0008, slot="cardboard", tint=KRAFT_DARK)
    g.body(base, stripe, label, tray)
    for row in (-1, 1):
        for i in range(5):
            x = (i - 2) * 0.0225
            z = row * 0.0205
            hd = ly([(0, 0.0102), (0.004, 0.0102), (0.004, 0.0092), (0.0105, 0.0092), (0.0105, 0)], 6, slot="metal_worn", tint=BRASS)
            hd.move(x, sy, z)
            g.body(hd)
    g.anchor(Pickup=(0, sy / 2, 0))
    return g


# ------------------------------------------------------------------ medical pickups

def bandage():
    g = kit.Gun("BandageRoll")
    r, h = 0.0295, 0.042
    roll = ly([(0, 0.0112), (0, r), (0.0015, r + 0.0007), (h - 0.0015, r + 0.0007), (h, r), (h, 0.0112), (0.0, 0.0112)], 28, closed=True, slot="polymer", tint=CREAM, tex="lines_z")
    core = ly([(0.0005, 0.0112), (0.0005, 0.0118), (h - 0.0005, 0.0118), (h - 0.0005, 0.0112)], 16, slot="polymer", tint=KRAFT_DARK)
    pin = kit.cyl(0.0012, 0.0, 0.0135, at=(0, 0), axis="y", n=6, slot="metal", tint=STEEL, bev=0.0, seg=1)
    pin.move(r * 0.95, h - 0.001, 0)
    band = ly([(h * 0.35, r + 0.0007), (h * 0.35, r + 0.0016), (h * 0.62, r + 0.0016), (h * 0.62, r + 0.0007)], 28, slot="polymer", tint=OFFWHITE)
    tail = box(0.052, 0.0012, 0.024, r + 0.020, 0.0006, 0, r=0.0004, slot="polymer", tint=CREAM)
    tail.rot("Y", 0.0)
    g.body(roll, core, band, tail)
    g.anchor(Pickup=(0, h / 2, 0))
    return g


def pills():
    g = kit.Gun("PillBottle")
    r, h = 0.0165, 0.082
    prof = [(0, 0), (0, r - 0.002), (0.002, r), (h - 0.0245, r), (h - 0.0245, r - 0.002), (h - 0.0225, r - 0.0015)]
    bottle = ly([(0, 0), (0, r - 0.002), (0.002, r), (0.052, r), (0.060, r - 0.004), (0.0625, r - 0.0065), (0.0625, 0)], 24, slot="polymer", tint=AMBER)
    del prof
    cap = ly([(0.0585, 0.0), (0.0585, r - 0.0022), (h - 0.001, r - 0.0022), (h, r - 0.0042), (h, 0)], 24, slot="polymer", tint=OFFWHITE, tex="knurl")
    label = ly([(0.012, r + 0.0006), (0.012, r + 0.0010), (0.048, r + 0.0010), (0.048, r + 0.0006)], 24, slot="polymer", tint=CREAM)
    strip = ly([(0.030, r + 0.0010), (0.030, r + 0.0014), (0.038, r + 0.0014), (0.038, r + 0.0010)], 24, slot="polymer", tint=LABEL_DARK)
    g.body(bottle, cap, label, strip)
    g.anchor(Pickup=(0, h / 2, 0))
    return g


def vial():
    """The plague cure: a glass ampoule of a pale liquid, corked, a metal collar and a paper tag."""
    g = kit.Gun("PlagueCureVial")
    r, h = 0.0095, 0.088
    glass = ly([(0, 0), (0, 0.0065), (0.0020, r - 0.0010), (0.0040, r), (0.062, r), (0.070, 0.0075), (0.0715, 0.0065), (0.0715, 0.0)], 12, slot="glass", tint=(0.55, 0.57, 0.55))
    liquid = ly([(0.0030, 0), (0.0030, r - 0.0020), (0.0050, r - 0.0012), (0.050, r - 0.0012), (0.050, 0)], 10, slot="glass", tint=(0.55, 0.38, 0.12))
    collar = ly([(0.0640, 0.0066), (0.0640, 0.0100), (0.0750, 0.0100), (0.0750, 0.0068), (0.0640, 0.0066)], 12, slot="metal_worn", tint=BRASS)
    cork = ly([(0.0735, 0), (0.0735, 0.0072), (h - 0.002, 0.0080), (h, 0.0070), (h, 0)], 10, slot="wood", tint=CORK)
    tag = box(0.016, 0.022, 0.0010, 0.0, 0.034, r + 0.0006, r=0.0004, slot="cardboard", tint=OFFWHITE)
    cross = box(0.0095, 0.0024, 0.0012, 0.0, 0.034, r + 0.0011, r=0.0003, slot="polymer", tint=LABEL_DARK)
    cross2 = box(0.0024, 0.0095, 0.0012, 0.0, 0.034, r + 0.0011, r=0.0003, slot="polymer", tint=LABEL_DARK)
    g.body(glass, liquid, collar, cork, tag, cross, cross2)
    g.anchor(Pickup=(0, h / 2, 0))
    return g


BUILDERS = {"Suppressor_Pistol": suppressor_pistol, "Suppressor_Rifle": suppressor_rifle, "Suppressor_OilFilter": suppressor_oilfilter,
            "AmmoBox_9mm": ammo_9mm, "AmmoBox_45ACP": ammo_45, "AmmoBox_556": ammo_556, "AmmoBox_762": ammo_762,
            "AmmoBox_12Gauge": ammo_12g, "BandageRoll": bandage, "PillBottle": pills, "PlagueCureVial": vial}


# ------------------------------------------------------------------ build, export, pictures (Blender)

def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"only": None, "out": str(ROOT / "assets" / "attachments"), "render": None, "size": 1280}
    i = 0
    while i < len(a):
        key = {"--only": "only", "--out": "out", "--render": "render", "--size": "size"}.get(a[i])
        if key:
            out[key] = a[i + 1].split(",") if key == "only" else (int(a[i + 1]) if key == "size" else a[i + 1])
            i += 2
        else:
            i += 1
    return out


def build_item(name):
    g, objs = gbuild.build_one(BUILDERS[name])
    for o in objs:
        if o.type == "MESH":
            o.name = name
            o.data.name = name
    return g, objs


def picture(name, kind, objs, path, size):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.eevee.taa_render_samples = 64
    if hasattr(sc.eevee, "use_raytracing"):
        sc.eevee.use_raytracing = True
    if kind == "suppressor":      # the barrel axis (Blender +y = the game's -z) turned to the picture's +x
        rot = Matrix.Rotation(-math.pi / 2, 4, "Z")
        for o in objs:
            o.matrix_world = rot @ o.matrix_world
        bpy.context.view_layer.update()
        # the picture plane is XZ (camera on -y): swing the barrel (x) upright items need no turn
    lo, hi = melee.extent(objs)
    if kind == "suppressor":
        hand = melee.hand_reference(lo.x - 0.20, (lo.z + hi.z) / 2 - 0.045)
    else:
        hand = melee.hand_reference(lo.x - 0.215, lo.z + 0.0)
    both = objs + [hand]
    lo, hi = melee.extent(both)
    c = (lo + hi) / 2
    grender.world()
    bpy.context.scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.1
    bpy.ops.mesh.primitive_plane_add(size=8, location=(0, hi.y + 0.35, 0), rotation=(math.pi / 2, 0, 0))
    wall = bpy.context.object
    m = bpy.data.materials.new("wall")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.055, 0.055, 0.058, 1)
    b.inputs["Roughness"].default_value = 0.9
    wall.data.materials.append(m)
    grender.light("key", "AREA", c + Vector((0.4, -0.8, 1.2)), 24, 0.5, c)
    grender.light("rim", "AREA", c + Vector((-0.6, 0.6, 0.7)), 18, 0.5, c)
    grender.light("fill", "AREA", c + Vector((0.9, -0.5, 0.1)), 6, 1.2, c).data.specular_factor = 0.0
    sun = grender.light("sun", "SUN", c + Vector((0, -0.4, 2)), 0.6, target=c + Vector((-0.25, 0.1, -1)))
    sun.data.angle = math.radians(4)
    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    direction = Vector((-0.30, -0.85, -0.35 if kind == "suppressor" else 0.30)).normalized()
    cam.location = c + direction * 3.0
    grender.look(cam, c)
    w, h = hi.x - lo.x, hi.z - lo.z
    cd.ortho_scale = max(w, h * 16 / 9) * 1.14 + 0.03
    sc.render.resolution_x = size
    sc.render.resolution_y = size * 9 // 16
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main():
    a = args()
    setup()
    out = Path(a["out"])
    out.mkdir(parents=True, exist_ok=True)
    info_path = out / "attachments.json"
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else {}
    for name in NAMES:
        if a["only"] and name not in a["only"]:
            continue
        t = time.time()
        g, objs = build_item(name)
        gbuild.export(objs, out / f"{name}.glb")
        tris = gbuild.kit.triangles(objs)
        lo, hi = melee.extent(objs)
        disp, kind, fits = META[name]
        sock = {k: [round(v, 4) for v in g.anchors[k]] for k in g.anchors}
        size = [round(hi.x - lo.x, 4), round(hi.z - lo.z, 4), round(hi.y - lo.y, 4)]    # game x, y (up), z (depth)
        info[name] = {"name": disp, "kind": kind, "fits": fits, "size_m_xyz": [size[0], size[1], size[2]], "triangles": tris, "sockets": sock}
        print(f"attach {name}: {tris} triangles, {size[0]*100:.1f} x {size[1]*100:.1f} x {size[2]*100:.1f} cm (x, up, depth), "
              f"{'OVER BUDGET ' if tris > TRI_BUDGET else ''}in {time.time() - t:.1f}s", flush=True)
        if a["render"]:
            rd = Path(a["render"])
            rd.mkdir(parents=True, exist_ok=True)
            picture(name, kind, objs, rd / f"{name}.png", a["size"])
            print(f"rendered {name}", flush=True)
    info = {k: info[k] for k in NAMES if k in info}
    info_path.write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8", newline="\n")


# ------------------------------------------------------------------ the sheet (plain Python): 4 columns x 2 rows, 8 headline items

SHEET = NAMES


def sheet(src, dst):
    from PIL import Image, ImageDraw, ImageFont
    info = json.loads((ROOT / "assets" / "attachments" / "attachments.json").read_text(encoding="utf-8"))

    def font(size):
        for f in ("arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf"):
            try:
                return ImageFont.truetype(f, size)
            except OSError:
                pass
        return ImageFont.load_default()
    W, H, L = 800, 450, 46
    sh = Image.new("RGB", (4 * W, 3 * (H + L)), (24, 24, 26))
    d = ImageDraw.Draw(sh)
    for i, name in enumerate(SHEET):
        r, col = divmod(i, 4)
        x, y = col * W, r * (H + L)
        sh.paste(Image.open(Path(src) / f"{name}.png").convert("RGB").resize((W, H), Image.LANCZOS), (x, y + L))
        e = info[name]
        sx, sy, sz = e["size_m_xyz"]
        dims = f"{round(max(sx, sz) * 100, 1)} cm long" if e["kind"] == "suppressor" else f"{sx*100:.1f}x{sy*100:.1f}x{sz*100:.1f} cm"
        d.text((x + 14, y + 8), f"{i + 1}  {e['name']}", fill=(235, 235, 235), font=font(26))
        d.text((x + W - 14, y + 14), f"{dims} · {e['triangles']} tris", fill=(160, 160, 165), font=font(18), anchor="ra")
        d.text((x + 14, y + L + H - 26), "(hand = life size)" + (f"   fits {e['fits']}" if e["fits"] else ""), fill=(150, 150, 155), font=font(15))
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    sh.save(dst, optimize=True)
    print(f"sheet: {dst} ({sh.width}x{sh.height})")


if __name__ == "__main__":
    if bpy is not None:
        main()
    elif len(sys.argv) >= 4 and sys.argv[1] == "--sheet":
        sheet(sys.argv[2], sys.argv[3])
