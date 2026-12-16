"""The eight melee weapons (P097 / S080), built with the guns' kit (tools/P253_Weapons_WaveTwo/guns/kit.py), in Blender without a window:

    blender -b --factory-startup --python tools/P253_Weapons_WaveFour/melee/build_melee_weapons.py -- [--only machete,katana] [--out assets/melee] [--render renders/melee]
    python tools/P253_Weapons_WaveFour/melee/build_melee_weapons.py --sheet renders/melee work/gated/S080/melee_weapons_4x2.png   (plain Python, Pillow)

Frame of every weapon = the grey proxies of S119 (tools/P259_NewGame_WaveTwo/characters/poses/melee/make_melee.py), so the pose
attachments (assets/poses/melee_11_20/attachments.json) fit them unchanged: the butt at the origin, the handle along the
long axis, the working edge on +X, the flat of the blade across the third axis; metres. Built in the game's glTF axes
(Y up): handle +Y, edge +X, thickness Z; in Blender (the proxies' frame) that is handle +Z, edge +X, thickness Y.

Each .glb holds one mesh node named after the weapon (materials per slot: metal, metal_worn, wood, rubber), and
empties: GripSocket (the hand that holds it in the S119 poses), GripSocket_Off (the second hand, two-handers),
BladeBase and BladeTip (the trace: the damaging part runs from one to the other, on the edge for blades, on the axis
for blunt ones). `melee.json` beside them: per weapon its numbers, triangles and sockets."""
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

# finishes (linear)
STEEL = (0.34, 0.34, 0.36)
STEEL_DARK = (0.14, 0.14, 0.15)
BLACKED = (0.07, 0.07, 0.078)
BARE = (0.52, 0.52, 0.54)
RUST = (0.19, 0.15, 0.12)
ASH = (0.30, 0.18, 0.085)
HICKORY = (0.20, 0.105, 0.045)
RUBBER = (0.022, 0.022, 0.024)
TAPE = (0.035, 0.035, 0.038)
CORD = (0.03, 0.03, 0.032)
BRASS = (0.30, 0.21, 0.08)

TRI_BUDGET = 2200

# per weapon: display name, hands, role (SPECS 2.14), the proxy's length in S119 (m)
META = {
    "machete": ("Machete", "1H", "slash / sever", 0.60),
    "knife": ("Combat Knife", "1H", "fast / stealth", 0.335),
    "tire_iron": ("Tire Iron", "1H", "durable blunt", 0.52),
    "crowbar": ("Steel Crowbar", "1H", "blunt + pries locked doors", 0.76),
    "katana": ("Katana", "2H", "high-sever cleave", 0.985),
    "fire_axe": ("Fire Axe", "2H", "heavy limb-chopper", 0.90),
    "shovel": ("Shovel", "2H", "wide knockback", 1.07),
    "bat": ("Wooden Baseball Bat", "2H", "high-stagger blunt", 0.86),
}
NAMES = list(META)
# the S119 weapon each is the model of (the poses' item names)
PROXY = {"machete": "machete", "knife": "kitchen_knife", "tire_iron": "tire_iron", "crowbar": "crowbar", "katana": "katana",
         "fire_axe": "fire_axe", "shovel": "shovel", "bat": "baseball_bat"}


# ------------------------------------------------------------------ helpers (Blender only)

def setup():
    global kit, gbuild, grender
    sys.path.insert(0, str(GUNS))
    import build as gbuild  # noqa: F811
    import kit  # noqa: F811
    import render as grender  # noqa: F811
    globals().update(kit=kit, gbuild=gbuild, grender=grender)


def lathe_y(prof, n=16, **kw):
    kw.setdefault("bev", 0.0)
    kw.setdefault("seg", 1)
    return kit.lathe(prof, (0, 0, 0), "y", n, **kw)


def oval(piece, sz):
    """Squeezed across the flat (z): a handle wider along the edge than across the flats."""
    piece.transform(Matrix.Diagonal((1.0, 1.0, sz, 1.0)))
    return piece


def loft(rings, tip=None, **kw):
    """Rings of (x, y, z) points, the same count each, joined; the first capped, the last capped or run to a tip."""
    bm = bmesh.new()
    vr = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(vr[0])
    for a, b in zip(vr, vr[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(list(reversed(vr[0])))
    if tip is None:
        bm.faces.new(vr[-1])
    else:
        t = bm.verts.new(tip)
        for i in range(n):
            bm.faces.new((vr[-1][i], vr[-1][(i + 1) % n], t))
    return kit.Piece(kit._finish(bm), **kw)


def hull(pts, **kw):
    """The convex solid of some points (a wedge, a pick)."""
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in pts]
    res = bmesh.ops.convex_hull(bm, input=vs, use_existing_faces=False)
    if res["geom_interior"]:
        bmesh.ops.delete(bm, geom=res["geom_interior"], context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(1.0), verts=bm.verts, edges=bm.edges)
    return kit.Piece(kit._finish(bm), **kw)


def ring4(y, xs, xe, t, edge_t=0.001):
    """A flat-ground blade section at height y: spine x=xs (t thick), edge x=xe."""
    return [(xs, y, -t / 2), (xe, y, -edge_t / 2), (xe, y, edge_t / 2), (xs, y, t / 2)]


def ring6(y, xs, xe, t, edge_t=0.001, ridge=0.62):
    """A katana section: a spine, a ridge line (shinogi) and the edge."""
    xm = xs + (xe - xs) * ridge
    return [(xs, y, -t / 2), (xm, y, -t / 2), (xe, y, -edge_t / 2), (xe, y, edge_t / 2), (xm, y, t / 2), (xs, y, t / 2)]


def interp(table, y):
    for (y0, r0), (y1, r1) in zip(table, table[1:]):
        if y0 <= y <= y1:
            return r0 + (r1 - r0) * (y - y0) / (y1 - y0) if y1 > y0 else r1
    return table[-1][1]


def rivet(y, r, half, **kw):
    kw.setdefault("slot", "metal_worn")
    kw.setdefault("tint", BARE)
    kw.setdefault("bev", 0.0)
    return kit.cyl(r, -half, half, at=(0, y), axis="z", n=8, **kw)


# ------------------------------------------------------------------ the weapons: Gun objects, one part ("body")

def machete():
    g = kit.Gun("machete")
    handle = oval(lathe_y([(0, 0), (0, 0.0150), (0.008, 0.0178), (0.018, 0.0165), (0.032, 0.0150), (0.07, 0.0158), (0.105, 0.0152),
                           (0.130, 0.0148), (0.135, 0)], 14, slot="rubber", tint=RUBBER, tex="stipple"), 0.80)
    st = [(0.133, -0.022, 0.022, 0.0045), (0.20, -0.022, 0.025, 0.0035), (0.30, -0.022, 0.034, 0.003), (0.40, -0.022, 0.041, 0.003),
          (0.49, -0.022, 0.046, 0.003), (0.54, -0.022, 0.040, 0.003), (0.575, -0.020, 0.022, 0.003)]
    blade = loft([ring4(*s) for s in st], tip=(0.006, 0.600, 0.0), slot="metal", tint=STEEL, bev=0.0005, seg=1)
    guard = kit.rbox((0.036, 0.010, 0.034), (0.0, 0.1385, 0.0), 0.002, slot="metal", tint=STEEL_DARK, bev=0.0006, seg=1)
    pommel = lathe_y([(0, 0), (0, 0.0128), (0.005, 0.0146), (0.010, 0.0146), (0.012, 0)], 12, slot="metal", tint=STEEL_DARK)
    g.body(handle, blade, guard, pommel, *(rivet(y, 0.0035, 0.0126) for y in (0.035, 0.078, 0.118)))
    g.anchor(GripSocket=(0, 0.07, 0), BladeBase=(0.022, 0.14, 0), BladeTip=(0.006, 0.60, 0))
    return g


def knife():
    g = kit.Gun("knife")
    prof = [(0, 0), (0, 0.0100)]
    for k in range(7):                                    # grooves along the handle: grip on a fighting knife
        y = 0.020 + 0.0145 * k
        prof += [(y, 0.0105), (y + 0.005, 0.0112), (y + 0.0095, 0.0102)]
    prof += [(0.118, 0.0102), (0.121, 0)]
    handle = oval(lathe_y(prof, 12, slot="rubber", tint=RUBBER, tex="stipple"), 0.78)
    st = [(0.126, -0.016, 0.019, 0.0048), (0.20, -0.016, 0.022, 0.0045), (0.26, -0.016, 0.021, 0.0042), (0.295, -0.014, 0.016, 0.004),
          (0.315, -0.009, 0.008, 0.0035)]
    blade = loft([ring4(*s, edge_t=0.0008) for s in st], tip=(-0.002, 0.335, 0.0), slot="metal", tint=BLACKED, bev=0.0004, seg=1)
    guard = kit.rbox((0.044, 0.008, 0.018), (0.003, 0.1235, 0.0), 0.0015, slot="metal", tint=STEEL_DARK, bev=0.0005, seg=1)
    pommel = lathe_y([(0, 0), (0, 0.0118), (0.003, 0.0132), (0.009, 0.0128), (0.011, 0.0100), (0.011, 0)], 12, slot="metal", tint=STEEL_DARK)
    g.body(handle, blade, guard, pommel)
    g.anchor(GripSocket=(0, 0.06, 0), BladeBase=(0.019, 0.128, 0), BladeTip=(-0.002, 0.335, 0))
    return g


def tire_iron():
    g = kit.Gun("tire_iron")
    socket = lathe_y([(0.0, 0.0105), (0.0, 0.0195), (0.040, 0.0195), (0.046, 0.0105), (0.046, 0.0)], 6, closed=True, phase=math.pi / 6,
                     slot="metal_worn", tint=STEEL_DARK, bev=0.0005, seg=1)
    shaft = lathe_y([(0.044, 0.0), (0.044, 0.0095), (0.46, 0.0095), (0.46, 0.0)], 12, slot="metal", tint=STEEL)
    # the shaft flattens into the pry end: a chisel with a notch, bent a little towards +x
    flat = loft([[(0.0095 * math.cos(a), y, 0.0095 * math.sin(a)) for a in [2 * math.pi * i / 12 for i in range(12)]] if w is None else
                 [(w * math.cos(a), y, th * math.sin(a)) for a in [2 * math.pi * i / 12 for i in range(12)]]
                 for y, w, th in [(0.455, None, None), (0.472, 0.0150, 0.0055), (0.488, 0.0172, 0.0040)]], slot="metal", tint=STEEL)
    tip = kit.section([(-0.0172, 0.486), (0.0172, 0.486), (0.0180, 0.525), (0.0070, 0.525), (0.0, 0.510), (-0.0070, 0.525), (-0.0180, 0.525)],
                      -0.0036, 0.0036, slot="metal", tint=STEEL, bev=0.0006, seg=1)
    g.body(socket, shaft, flat, tip)
    g.anchor(GripSocket=(0, 0.06, 0), BladeBase=(0, 0.40, 0), BladeTip=(0, 0.525, 0))
    return g


def crowbar():
    g = kit.Gun("crowbar")
    # the chisel end: a flat blade flaring out of the octagonal bar
    def sec(y, rx, rz):
        return [(rx * math.cos(2 * math.pi * i / 8 + math.pi / 8), y, rz * math.sin(2 * math.pi * i / 8 + math.pi / 8)) for i in range(8)]
    chisel = loft([sec(0.0, 0.0182, 0.0016), sec(0.026, 0.0172, 0.0050), sec(0.075, 0.0130, 0.0108), sec(0.115, 0.0128, 0.0128)],
                  slot="metal", tint=STEEL_DARK, bev=0.0005, seg=1)
    # the bar, bent over into the hook (the nail claw), curling towards +x; swept in (z, y) then turned a quarter
    path = [(0.0, 0.10), (0.0, 0.625, 0.055), (0.088, 0.735, 0.032), (0.128, 0.690)]
    bar = kit.sweep(path, 0.0256, 0.0256, 0.0, round_=True, n=8, slot="metal", tint=STEEL_DARK, bev=0.0005, seg=1)
    bar.rot("Y", math.pi / 2)
    d = (0.128 - 0.088, 0.690 - 0.735)
    ln = math.hypot(*d)
    d = (d[0] / ln, d[1] / ln)
    slot_cut = kit.rbox((0.0065, 0.050, 0.04), (0, 0, 0), 0.001)
    slot_cut.rot("Z", math.atan2(-d[0], d[1]))
    slot_cut.move(0.128 - d[0] * 0.024, 0.690 - d[1] * 0.024, 0.0)
    bar.cut(slot_cut)
    g.body(chisel, bar)
    g.anchor(GripSocket=(0, 0.09, 0), BladeBase=(0.0, 0.60, 0), BladeTip=(0.128, 0.690, 0))
    return g


def katana():
    g = kit.Gun("katana")
    GRIP, GUARD, LEN, SORI = 0.27, 0.278, 0.985, 0.024
    prof = [(0, 0), (0.004, 0.0146)]
    k = 0
    y = 0.012
    while y < GRIP - 0.024:                               # the cord wrap, diamond by diamond
        prof += [(y, 0.0138), (y + 0.0125, 0.0148)]
        y += 0.025
        k += 1
    prof += [(GRIP - 0.012, 0.0140), (GRIP, 0.0140), (GRIP, 0)]
    wrap = oval(lathe_y(prof, 8, slot="rubber", tint=CORD, tex="lines_x"), 0.74)
    kashira = lathe_y([(-0.010, 0), (-0.010, 0.0120), (-0.006, 0.0158), (0.006, 0.0160), (0.012, 0.0148), (0.012, 0)], 12, slot="metal", tint=STEEL_DARK)
    oval(kashira, 0.74)
    fuchi = oval(lathe_y([(GRIP - 0.014, 0), (GRIP - 0.014, 0.0146), (GRIP - 0.012, 0.0158), (GRIP, 0.0158), (GRIP, 0)], 12, slot="metal", tint=STEEL_DARK), 0.74)
    tsuba = lathe_y([(GRIP, 0), (GRIP, 0.0300), (GRIP + 0.0012, 0.0388), (GRIP + 0.0066, 0.0388), (GRIP + 0.0078, 0.0300), (GRIP + 0.0078, 0)], 16,
                    slot="metal", tint=STEEL_DARK, bev=0.0006)
    habaki = kit.rbox((0.034, 0.030, 0.0105), (0.0, GUARD + 0.0215, 0.0), 0.002, slot="metal_worn", tint=BRASS, bev=0.0005, seg=1)

    def c(yy, z0):
        u = (yy - z0) / (LEN - z0)
        return -SORI * u * u
    y0, yk = GUARD + 0.03, LEN - 0.048
    rings = []
    n = 14
    for i in range(n + 1):
        yy = y0 + (yk - y0) * i / n
        w = 0.031 - 0.007 * (yy - y0) / (yk - y0)
        rings.append(ring6(yy, c(yy, y0) - w / 2, c(yy, y0) + w / 2, 0.0066))
    for f in (0.35, 0.65, 0.88):                          # the tip (kissaki): the edge sweeps up to meet the spine
        yy = yk + (LEN - yk) * f
        w = 0.024 * (1 - f ** 1.6)
        xs = c(yy, y0) - 0.012 * (1 - f) - 0.0005
        rings.append(ring6(yy, xs, xs + w, 0.0066 * (1 - f * 0.5)))
    blade = loft(rings, tip=(c(LEN, y0) - 0.013, LEN, 0.0), slot="metal_worn", tint=(0.62, 0.62, 0.64), bev=0.0004, seg=1)
    g.body(wrap, kashira, fuchi, tsuba, habaki, blade)
    g.anchor(GripSocket=(0, 0.215, 0), GripSocket_Off=(0, 0.065, 0), BladeBase=(c(y0, y0) + 0.0155, y0, 0),
             BladeTip=(c(LEN, y0) - 0.013, LEN, 0))
    return g


def fire_axe():
    g = kit.Gun("fire_axe")
    haft_r = [(0, 0.0165), (0.006, 0.0215), (0.03, 0.0192), (0.10, 0.0165), (0.30, 0.0158), (0.60, 0.0152), (0.80, 0.0152), (0.905, 0.0150)]
    haft = oval(lathe_y([(0, 0)] + haft_r + [(0.905, 0)], 16, slot="wood", tint=HICKORY, tex="lines_z"), 0.84)
    grip_t = [(0.06, 0.0), (0.06, 1)]
    wrap = oval(lathe_y([(0.07, 0), (0.07, interp(haft_r, 0.07) + 0.0007), (0.30, interp(haft_r, 0.30) + 0.0007), (0.30, 0)], 16,
                        slot="rubber", tint=TAPE, tex="stipple"), 0.84)
    del grip_t
    cy = 0.84
    eye = kit.rbox((0.048, 0.122, 0.042), (0.0, cy, 0.0), 0.005, slot="metal", tint=STEEL_DARK, bev=0.0008, seg=1)
    blade = hull([(0.020, cy - 0.060, -0.021), (0.020, cy - 0.060, 0.021), (0.020, cy + 0.060, 0.021), (0.020, cy + 0.060, -0.021),
                  (0.118, cy - 0.082, -0.0016), (0.118, cy - 0.082, 0.0016), (0.118, cy + 0.082, 0.0016), (0.118, cy + 0.082, -0.0016),
                  (0.126, cy, -0.0016), (0.126, cy, 0.0016)], slot="metal", tint=STEEL_DARK, bev=0.0006, seg=1)
    pick = hull([(-0.020, cy - 0.021, -0.016), (-0.020, cy - 0.021, 0.016), (-0.020, cy + 0.021, 0.016), (-0.020, cy + 0.021, -0.016),
                 (-0.128, cy - 0.016, 0.0), (-0.128, cy - 0.012, 0.0)], slot="metal", tint=STEEL_DARK, bev=0.0006, seg=1)
    g.body(haft, wrap, eye, blade, pick)
    g.anchor(GripSocket=(0, 0.20, 0), GripSocket_Off=(0, 0.48, 0), BladeBase=(0.020, cy, 0), BladeTip=(0.126, cy, 0))
    return g


def shovel():
    g = kit.Gun("shovel")
    shaft = lathe_y([(0.005, 0), (0.005, 0.0160), (0.74, 0.0160), (0.74, 0)], 12, slot="wood", tint=ASH, tex="lines_z")
    tgrip = kit.lathe([(-0.070, 0), (-0.070, 0.0115), (-0.064, 0.0165), (-0.050, 0.0172), (0.050, 0.0172), (0.064, 0.0165), (0.070, 0.0115),
                       (0.070, 0)], (0, 0.012, 0), "z", 14, slot="wood", tint=ASH, tex="lines_z")
    tcap = kit.rbox((0.026, 0.020, 0.040), (0, 0.016, 0), 0.004, slot="metal", tint=STEEL_DARK, bev=0.0006, seg=1)
    socket = lathe_y([(0.70, 0), (0.70, 0.0178), (0.735, 0.0186), (0.80, 0.0245), (0.82, 0.0255), (0.82, 0)], 12, slot="metal", tint=RUST)
    oval(socket, 1.0)
    # the blade: a dished spade, face on +x, a narrow neck at the socket, shoulders, a rounded point
    prof = [(0.795, 0.020, 0.0), (0.830, 0.060, 0.5), (0.865, 0.1075, 1.0), (0.925, 0.1085, 1.0), (0.985, 0.098, 1.0), (1.030, 0.070, 0.9),
            (1.058, 0.036, 0.6)]
    t = 0.0026
    rings = []
    for yy, hw, dish in prof:
        d = 0.015 * dish
        front, back = [], []
        for i in range(7):
            u = -1 + 2 * i / 6
            xz = 0.014 - d * (1 - u * u)
            front.append((xz + t / 2, yy, u * hw))
            back.append((xz - t / 2, yy, u * hw))
        rings.append(front + list(reversed(back)))
    blade = loft(rings, tip=(0.010, 1.072, 0.0), slot="metal", tint=RUST, bev=0.0004, seg=1)
    step = kit.rbox((0.012, 0.010, 0.150), (0.026, 0.840, 0.0), 0.0025, slot="metal", tint=RUST, bev=0.0004, seg=1)
    g.body(shaft, tgrip, tcap, socket, blade, step)
    g.anchor(GripSocket=(0, 0.03, 0), GripSocket_Off=(0, 0.50, 0), BladeBase=(0.0, 0.86, 0), BladeTip=(0.010, 1.072, 0))
    return g


def bat():
    g = kit.Gun("bat")
    prof = [(0.0, 0.0140), (0.006, 0.0215), (0.014, 0.0226), (0.026, 0.0196), (0.045, 0.0146), (0.09, 0.0128), (0.20, 0.0125), (0.30, 0.0129),
            (0.40, 0.0168), (0.50, 0.0238), (0.60, 0.0296), (0.68, 0.0326), (0.76, 0.0336), (0.82, 0.0326), (0.850, 0.0282), (0.860, 0.0190)]
    wood = lathe_y([(0, 0)] + prof + [(0.860, 0)], 20, slot="wood", tint=ASH, tex="lines_z")
    ys = [0.07 + 0.0275 * i for i in range(9)]
    tape = lathe_y([(ys[0], 0)] + [(y, interp(prof, y) + 0.0007) for y in ys] + [(ys[-1], 0)], 20, slot="rubber", tint=TAPE, tex="stipple")
    g.body(wood, tape)
    g.anchor(GripSocket=(0, 0.09, 0), GripSocket_Off=(0, 0.24, 0), BladeBase=(0, 0.52, 0), BladeTip=(0, 0.855, 0))
    return g


BUILDERS = {"machete": machete, "knife": knife, "tire_iron": tire_iron, "crowbar": crowbar, "katana": katana, "fire_axe": fire_axe,
            "shovel": shovel, "bat": bat}


# ------------------------------------------------------------------ build, export, pictures (Blender)

def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"only": None, "out": str(ROOT / "assets" / "melee"), "render": None, "size": 1280}
    i = 0
    while i < len(a):
        if a[i] == "--only":
            out["only"] = a[i + 1].split(",")
        elif a[i] == "--out":
            out["out"] = a[i + 1]
        elif a[i] == "--render":
            out["render"] = a[i + 1]
        elif a[i] == "--size":
            out["size"] = int(a[i + 1])
        else:
            i += 1
            continue
        i += 2
    return out


def build_weapon(name):
    g, objs = gbuild.build_one(BUILDERS[name])
    for o in objs:
        if o.type == "MESH":
            o.name = name
            o.data.name = name
    return g, objs


def extent(objs):
    lo, hi = grender.bounds(objs)
    return lo, hi


def hand_reference(x0, zc):
    """A flat open hand, life size (19 cm long, 9 cm across), wrist at x0, fingers towards +x, lying in the picture plane."""
    bm = bmesh.new()

    def box(cx, cz, lx, lz, rot=0.0):
        m = Matrix.Translation((cx, 0.0, cz)) @ Matrix.Rotation(rot, 4, "Y") @ Matrix.Diagonal((lx, 0.016, lz, 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    box(x0 + 0.050, zc, 0.100, 0.088)
    for k, (length, dz) in enumerate(((0.076, 0.033), (0.088, 0.011), (0.082, -0.011), (0.066, -0.033))):
        box(x0 + 0.100 + length / 2, zc + dz, length, 0.0205)
    box(x0 + 0.040, zc + 0.062, 0.062, 0.022, rot=math.radians(-35))
    me = bpy.data.meshes.new("hand")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("hand_reference", me)
    bpy.context.scene.collection.objects.link(ob)
    mat = bpy.data.materials.new("hand")
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.30, 0.215, 0.17, 1)
    b.inputs["Roughness"].default_value = 0.7
    me.materials.append(mat)
    return ob


def picture(name, g, objs, path, size):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.eevee.taa_render_samples = 64
    if hasattr(sc.eevee, "use_raytracing"):
        sc.eevee.use_raytracing = True
    # lay the weapon along the picture: Blender's +Z (the handle) turned to +X, the edge down
    rot = Matrix.Rotation(math.pi / 2, 4, "Y")
    for o in objs:
        o.matrix_world = rot @ o.matrix_world
    bpy.context.view_layer.update()
    lo, hi = extent(objs)
    hand = hand_reference(lo.x - 0.02, lo.z - 0.075)
    both = objs + [hand]
    lo, hi = extent(both)
    c = (lo + hi) / 2
    grender.world()
    bpy.context.scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.1
    # a dark wall behind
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
    direction = Vector((-0.30, -0.85, -0.35)).normalized()
    cam.location = c + direction * 3.0
    grender.look(cam, c)
    w, h = hi.x - lo.x, hi.z - lo.z
    cd.ortho_scale = max(w, h * 16 / 9) * 1.16 + 0.04
    sc.render.resolution_x = size
    sc.render.resolution_y = size * 9 // 16
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main():
    a = args()
    setup()
    out = Path(a["out"])
    out.mkdir(parents=True, exist_ok=True)
    info_path = out / "melee.json"
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else {}
    for name in NAMES:
        if a["only"] and name not in a["only"]:
            continue
        t = time.time()
        g, objs = build_weapon(name)
        gbuild.export(objs, out / f"{name}.glb")
        tris = gbuild.kit.triangles(objs)
        lo, hi = extent(objs)
        disp, hands, role, proxy_len = META[name]
        sock = {e.name: [round(v, 4) for v in g.anchors[e.name]] for e in objs if e.type == "EMPTY"}
        info[name] = {"name": disp, "hands": hands, "role": role, "length_m": round(hi.z - lo.z, 4), "proxy_length_m": proxy_len,
                      "butt_at_origin_m": round(lo.z, 4), "edge_side": "+x", "handle_axis": "+y (glTF)", "proxy_item": PROXY[name],
                      "triangles": tris, "sockets": sock}
        print(f"melee {name}: {tris} triangles, length {hi.z - lo.z:.3f} m (S119 proxy {proxy_len}), butt z {lo.z:+.4f}, "
              f"{'OVER BUDGET ' if tris > TRI_BUDGET else ''}in {time.time() - t:.1f}s", flush=True)
        if a["render"]:
            rd = Path(a["render"])
            rd.mkdir(parents=True, exist_ok=True)
            picture(name, g, objs, rd / f"{name}.png", a["size"])
            print(f"rendered {name}", flush=True)
    info = {k: info[k] for k in NAMES if k in info}
    info_path.write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8", newline="\n")


# ------------------------------------------------------------------ the sheet (plain Python)

def sheet(src, dst):
    from PIL import Image, ImageDraw, ImageFont
    info = json.loads((ROOT / "assets" / "melee" / "melee.json").read_text(encoding="utf-8"))

    def font(size):
        for f in ("arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf"):
            try:
                return ImageFont.truetype(f, size)
            except OSError:
                pass
        return ImageFont.load_default()
    W, H, L = 800, 450, 46
    sh = Image.new("RGB", (4 * W, 2 * (H + L)), (24, 24, 26))
    d = ImageDraw.Draw(sh)
    for i, name in enumerate(NAMES):
        r, col = divmod(i, 4)
        x, y = col * W, r * (H + L)
        im = Image.open(Path(src) / f"{name}.png").convert("RGB").resize((W, H), Image.LANCZOS)
        sh.paste(im, (x, y + L))
        e = info[name]
        d.text((x + 14, y + 8), f"{i + 1}  {e['name']}", fill=(235, 235, 235), font=font(26))
        d.text((x + W - 14, y + 14), f"{e['hands']} · {round(e['length_m'] * 100)} cm · {e['triangles']} tris", fill=(160, 160, 165),
               font=font(18), anchor="ra")
        d.text((x + 14, y + L + H - 26), e["role"] + "   (hand = life size)", fill=(150, 150, 155), font=font(16))
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    sh.save(dst, optimize=True)
    print(f"sheet: {dst} ({sh.width}x{sh.height})")


if __name__ == "__main__":
    if bpy is not None:
        main()
    elif len(sys.argv) >= 4 and sys.argv[1] == "--sheet":
        sheet(sys.argv[2], sys.argv[3])
