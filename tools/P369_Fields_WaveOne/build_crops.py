"""P369 (Blender): the crops, the soil ridge, the bales and the fruit trees as glb into assets/foliage/farms, and the
pictures of each crop from the side and from above (assets/textures/crops/T_Far_<crop>_{side,top}.png) that the far
cards and the canopy wear.

    tools\\blender.ps1 -b --factory-startup --python tools\\P369_Fields_WaveOne\\build_crops.py -- [--only corn,wheat,cards,props] [--sheet out.png]

Every mesh has one atlas (atlas.py). UV0 is the atlas; UV1 is (height as a share of the plant, for the wind; how much
light reaches the vertex). Row crops are 2 m of one row along X; patch crops are a square. MACityCrops.cpp holds the
same spacings and sizes.
"""
import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "assets/foliage/farms"
TEXTURES = ROOT / "assets/textures/crops"
ATLAS = json.loads((TEXTURES / "atlas.json").read_text(encoding="utf-8"))
UP = Vector((0, 0, 1))


class Mesh:
    def __init__(self):
        self.v, self.f, self.uv, self.uv1 = [], [], [], []

    def face(self, points, uvs, extra):
        start = len(self.v)
        self.v.extend(Vector(p) for p in points)
        self.f.append(list(range(start, start + len(points))))
        self.uv.append(uvs)
        self.uv1.append(extra)

    def add(self, other, matrix=None):
        start = len(self.v)
        self.v.extend((matrix @ p) if matrix else p.copy() for p in other.v)
        self.f.extend([[i + start for i in f] for f in other.f])
        self.uv.extend(other.uv)
        self.uv1.extend(other.uv1)


def uv(region, s, t):
    """The atlas point at s across and t down the region (kept a pixel inside)."""
    x, y, w, h = ATLAS["regions"][region]
    size = ATLAS["size"]
    s, t = min(max(s, 0.0), 1.0), min(max(t, 0.0), 1.0)
    return ((x + 1 + s * (w - 2)) / size, 1.0 - (y + 1 + t * (h - 2)) / size)


def shade(z, height, ao=None):
    """(height share, light): low and inside is darker."""
    share = min(max(z / height, 0.0), 1.0)
    light = 0.42 + 0.58 * share ** 0.6 if ao is None else ao
    return (share, 1.0 - light)                      # glTF turns V over: Unreal reads UV1.y = light


def quad(mesh, a, b, c, d, region, height, st=((0, 1), (1, 1), (1, 0), (0, 0)), ao=None):
    """a bottom left, b bottom right, c top right, d top left."""
    pts = (a, b, c, d)
    mesh.face(pts, [uv(region, *p) for p in st], [shade(p[2], height, ao) for p in pts])


def card(mesh, foot, across, up, width, length, region, height, ao=None):
    foot, across, up = Vector(foot), Vector(across).normalized(), Vector(up).normalized()
    half, top = across * (width / 2), up * length
    quad(mesh, foot - half, foot + half, foot + half + top, foot - half + top, region, height, ao=ao)


def blade(mesh, base, heading, rise, fall, length, width, region, height, segments=5, fold=0.22, roll=0.0):
    """A leaf that leaves the stalk rising `rise` radians and bends over to `fall`; folded along its midrib."""
    point = Vector(base)
    out = Vector((math.cos(heading), math.sin(heading), 0))
    side = out.cross(UP).normalized()
    side = Matrix.Rotation(roll, 3, out) @ side                # a twisted leaf shows its face to the side too
    rows = []
    for i in range(segments + 1):
        t = i / segments
        angle = rise + (fall - rise) * t ** 1.3
        lift = UP * (math.cos(angle) * fold * width) - out * (math.sin(angle) * fold * width)
        wide = width / 2 * (1.0 - 0.25 * t * t)
        rows.append((point - side * wide + lift, point.copy(), point + side * wide + lift, t))
        point = point + (out * math.cos(angle) + UP * math.sin(angle)) * (length / segments)
    for (l0, m0, r0, t0), (l1, m1, r1, t1) in zip(rows, rows[1:]):
        quad(mesh, l0, m0, m1, l1, region, height, st=((0, 1 - t0), (0.5, 1 - t0), (0.5, 1 - t1), (0, 1 - t1)))
        quad(mesh, m0, r0, r1, m1, region, height, st=((0.5, 1 - t0), (1, 1 - t0), (1, 1 - t1), (0.5, 1 - t1)))


def prism(mesh, points, radii, region, height, sides=4, ao=None):
    rings = []
    for i, p in enumerate(points):
        p = Vector(p)
        axis = (Vector(points[min(i + 1, len(points) - 1)]) - Vector(points[max(i - 1, 0)])).normalized()
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        rings.append([p + (u * math.cos(a) + v * math.sin(a)) * radii[i]
                      for a in (k * math.tau / sides for k in range(sides))])
    for i in range(len(rings) - 1):
        t0, t1 = i / (len(rings) - 1), (i + 1) / (len(rings) - 1)
        for k in range(sides):
            n = (k + 1) % sides
            quad(mesh, rings[i][k], rings[i][n], rings[i + 1][n], rings[i + 1][k], region, height,
                 st=((k / sides, 1 - t0), ((k + 1) / sides, 1 - t0), ((k + 1) / sides, 1 - t1), (k / sides, 1 - t1)),
                 ao=ao)


def ball(mesh, centre, rx, rz, region, height, around=12, rings=7, ribs=0.0, ao=None):
    centre = Vector(centre)

    def at(i, j):
        phi = -math.pi / 2 + math.pi * j / rings
        theta = math.tau * i / around
        r = rx * (1.0 - ribs * (i % 2))
        return centre + Vector((math.cos(theta) * math.cos(phi) * r, math.sin(theta) * math.cos(phi) * r, math.sin(phi) * rz))

    for j in range(rings):
        for i in range(around):
            quad(mesh, at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1), region, height,
                 st=((i / around, 1 - j / rings), ((i + 1) / around, 1 - j / rings),
                     ((i + 1) / around, 1 - (j + 1) / rings), (i / around, 1 - (j + 1) / rings)), ao=ao)


def leaf(mesh, stem, heading, tilt, size, region, height, cup=0.18, roll=0.0):
    """A broad leaf held at its stem end: 2 x 2 quads, the edges lifted (cup)."""
    stem = Vector(stem)
    turn = Matrix.Rotation(heading, 4, "Z") @ Matrix.Rotation(-tilt, 4, "Y") @ Matrix.Rotation(roll, 4, "X")

    def at(s, t):
        side = (s - 0.5) * size
        along = (1.0 - t) * size
        lift = cup * size * ((2 * s - 1) ** 2) - cup * size * 0.6 * (1.0 - t) ** 2
        return stem + turn @ Vector((along, -side, lift))

    for i in range(2):
        for j in range(2):
            s0, s1, t0, t1 = i / 2, (i + 1) / 2, 1 - j / 2, 1 - (j + 1) / 2
            quad(mesh, at(s0, t0), at(s1, t0), at(s1, t1), at(s0, t1), region, height,
                 st=((s0, t0), (s1, t0), (s1, t1), (s0, t1)))


def broken(plant, at, lean, rng):
    """The top above `at` snapped over."""
    turn = (Matrix.Translation((0, 0, at)) @ Matrix.Rotation(rng.uniform(0, math.tau), 4, "Z")
            @ Matrix.Rotation(lean, 4, "X") @ Matrix.Translation((0, 0, -at)))
    for face in plant.f:
        if sum(plant.v[i].z for i in face) / len(face) > at:
            for i in face:
                p = turn @ plant.v[i]
                plant.v[i] = Vector((p.x, p.y, max(p.z, 0.03)))


def stalk_points(rng, h, wobble=0.02):
    x, y = 0.0, 0.0
    points = []
    for i in range(5):
        points.append((x, y, h * i / 4))
        x += rng.uniform(-wobble, wobble)
        y += rng.uniform(-wobble, wobble)
    return points


# ------------------------------------------------------------------------------------------------ the plants
def corn_plant(rng, dry=False, top=2.8):
    m = Mesh()
    h = rng.uniform(2.05, 2.45)
    stalk = stalk_points(rng, h)
    prism(m, stalk, [0.018, 0.016, 0.013, 0.010, 0.006], "stalk_dry" if dry else "stalk_green", top)
    leaves = 15
    for i in range(leaves):
        share = i / (leaves - 1)
        z = 0.08 + share * h * 0.86
        heading = i * math.pi + rng.uniform(-0.35, 0.35)
        old = dry or (i < 3 and rng.random() < 0.7)
        region = f"corn_dry{rng.randrange(2)}" if old else f"corn_leaf{rng.randrange(4)}"
        length = rng.uniform(0.62, 0.95) * (0.75 + 0.5 * math.sin(math.pi * min(share * 0.9 + 0.1, 1)))
        blade(m, (0, 0, z), heading, rng.uniform(0.75, 1.15), rng.uniform(-1.2, -0.5) if not old else rng.uniform(-1.5, -1.1),
              length, rng.uniform(0.13, 0.17), region, top, roll=rng.choice((-1, 1)) * rng.uniform(0.6, 1.3))
    for turn in (0.0, 2.1, 4.2):
        card(m, (stalk[-1][0], stalk[-1][1], h - 0.04), (math.cos(turn), math.sin(turn), 0),
             (math.cos(turn + 1.57) * 0.18, math.sin(turn + 1.57) * 0.18, 1), 0.13, rng.uniform(0.3, 0.42),
             f"tassel{rng.randrange(2)}", top)
    for n in range(rng.choice((1, 1, 2))):
        z = h * (0.42 + 0.1 * n)
        a = rng.uniform(0, math.tau)
        out = Vector((math.cos(a), math.sin(a), 0))
        axis = [Vector((0, 0, z)) + (out * 0.4 + UP) * 0.085 * i for i in range(4)]
        prism(m, axis, [0.014, 0.032, 0.028, 0.006], "husk", top, sides=5)
    return m


def sorghum_plant(rng, dry=False, top=3.0):
    m = Mesh()
    h = rng.uniform(2.1, 2.65)
    stalk = stalk_points(rng, h, 0.015)
    prism(m, stalk, [0.013, 0.012, 0.010, 0.008, 0.005], "stalk_dry" if dry else "stalk_green", top)
    for i in range(13):
        z = 0.08 + i / 12 * h * 0.8
        heading = i * math.pi + rng.uniform(-0.35, 0.35)
        old = dry or (i < 2)
        blade(m, (0, 0, z), heading, rng.uniform(0.9, 1.25), rng.uniform(-1.0, -0.3), rng.uniform(0.55, 0.85),
              rng.uniform(0.10, 0.14), f"corn_dry{rng.randrange(2)}" if old else f"corn_leaf{rng.randrange(4)}", top,
              roll=rng.choice((-1, 1)) * rng.uniform(0.6, 1.3))
    head = rng.uniform(0.34, 0.46)
    for turn in (0.0, 1.05, 2.1):
        card(m, (stalk[-1][0], stalk[-1][1], h - 0.06), (math.cos(turn), math.sin(turn), 0), UP, 0.16, head,
             f"sorghum_head{rng.randrange(3)}", top, ao=0.95)
    return m


def sunflower_plant(rng, dry=False, top=2.15):
    m = Mesh()
    h = rng.uniform(1.7, 2.0)
    stalk = stalk_points(rng, h, 0.02)
    prism(m, stalk, [0.020, 0.018, 0.016, 0.014, 0.012], "stalk_dry" if dry else "stalk_green", top)
    heading = rng.uniform(0, math.tau)
    for i in range(24):
        z = 0.12 + i / 23 * h * 0.84
        heading += 2.4
        reach = rng.uniform(0.05, 0.12)
        stem = Vector((math.cos(heading) * reach, math.sin(heading) * reach, z + 0.03))
        prism(m, [(0, 0, z), stem], [0.006, 0.004], "stalk_green", top, sides=3)
        region = f"dry_leaf{rng.randrange(2)}" if dry or (i < 3 and rng.random() < 0.6) else f"sun_leaf{rng.randrange(2)}"
        leaf(m, stem, heading, rng.uniform(-1.0, -0.15), rng.uniform(0.30, 0.44), region, top)
    # the head looks along +X (all of a field's look the same way), nodding a little
    nod = rng.uniform(-0.25, 0.3)
    face = Matrix.Rotation(rng.uniform(-0.35, 0.35), 4, "Z") @ Matrix.Rotation(nod, 4, "Y")
    centre = Vector((stalk[-1][0] + 0.06, stalk[-1][1], h))
    ahead, right, up = face @ Vector((1, 0, 0)), face @ Vector((0, 1, 0)), face @ Vector((0, 0, 1))
    r = rng.uniform(0.11, 0.15)
    share = shade(h, top, 1.0)

    def ring(radius, angle, push):
        return centre + ahead * push + right * (math.cos(angle) * radius) + up * (math.sin(angle) * radius)

    for k in range(10):
        a0, a1 = k * math.tau / 10, (k + 1) * math.tau / 10
        m.face((ring(0, 0, 0.035), ring(r, a0, 0.012), ring(r, a1, 0.012)),
               [uv("disk", 0.5, 0.5), uv("disk", 0.5 + 0.5 * math.cos(a0), 0.5 - 0.5 * math.sin(a0)),
                uv("disk", 0.5 + 0.5 * math.cos(a1), 0.5 - 0.5 * math.sin(a1))], [share] * 3)
        m.face((ring(0, 0, -0.04), ring(r, a1, 0.0), ring(r, a0, 0.0)),
               [uv("stalk_green", 0.5, 0.5), uv("stalk_green", 1, 1), uv("stalk_green", 0, 1)],
               [shade(h, top, 0.7)] * 3)
    if not dry:
        for k in range(20):
            a = k * math.tau / 20 + rng.uniform(-0.08, 0.08)
            out = right * math.cos(a) + up * math.sin(a)
            card(m, ring(r * 0.9, a, 0.01 - 0.006 * (k % 2)), ahead.cross(out), out + ahead * rng.uniform(-0.15, 0.2),
                 0.055, rng.uniform(0.085, 0.115), f"petal{rng.randrange(2)}", top, ao=1.0)
    return m


def soy_plant(rng, dry=False, top=0.65):
    m = Mesh()
    h = rng.uniform(0.42, 0.56)
    for i in range(3):
        a = rng.uniform(0, math.tau)
        prism(m, [(0, 0, 0), (math.cos(a) * 0.07, math.sin(a) * 0.07, h * rng.uniform(0.7, 1.0))], [0.006, 0.003],
              "stalk_green", top, sides=3)
    for i in range(6):
        z = rng.uniform(0.08, h - 0.06)
        heading = rng.uniform(0, math.tau)
        tilt = rng.uniform(-0.2, 0.75)
        centre = Vector((math.cos(heading) * 0.07, math.sin(heading) * 0.07, z))
        leaf(m, centre - Vector((math.cos(heading), math.sin(heading), 0)) * 0.1, heading, tilt, rng.uniform(0.24, 0.32),
             "soy_cluster", top, cup=0.1)
    for i in range(10):
        heading = rng.uniform(0, math.tau)
        stem = (math.cos(heading) * 0.09, math.sin(heading) * 0.09, rng.uniform(0.15, h))
        leaf(m, stem, heading, rng.uniform(-0.6, 0.2), rng.uniform(0.09, 0.13),
             f"dry_leaf{rng.randrange(2)}" if dry else f"soy_leaf{rng.randrange(2)}", top)
    return m


def cabbage_plant(rng, dry=False, top=0.45):
    m = Mesh()
    r = rng.uniform(0.11, 0.15)
    ball(m, (0, 0, r * 0.95), r, r * 0.92, "cabbage_core", top, around=10, rings=6, ao=0.95)
    for i in range(11):
        heading = i * 2.4 + rng.uniform(-0.2, 0.2)
        outer = i < 6
        leaf(m, (math.cos(heading) * 0.03, math.sin(heading) * 0.03, 0.04 if outer else 0.09), heading,
             rng.uniform(0.1, 0.45) if outer else rng.uniform(0.85, 1.25), rng.uniform(0.27, 0.36) if outer else 0.22,
             f"dry_leaf{rng.randrange(2)}" if dry and outer else f"cab_leaf{rng.randrange(2)}", top, cup=0.3)
    return m


ROWS = {  # crop: (plant, spacing in the row, jitter)
    "corn": (corn_plant, 0.148, 0.035),
    "sorghum": (sorghum_plant, 0.11, 0.03),
    "sunflower": (sunflower_plant, 0.22, 0.04),
    "soy": (soy_plant, 0.16, 0.03),
    "cabbage": (cabbage_plant, 0.50, 0.04),
}


def row_tile(crop, variant):
    plant, spacing, jitter = ROWS[crop]
    rng = random.Random(f"{crop}{variant}")
    m = Mesh()
    n = max(1, round(2.0 / spacing))
    for i in range(n):
        x = -1.0 + (i + 0.5) * 2.0 / n + rng.uniform(-jitter, jitter)
        worn = variant == 2 and rng.random() < 0.3
        one = plant(rng, dry=worn and rng.random() < 0.55)
        if worn and rng.random() < 0.5 and crop in ("corn", "sorghum", "sunflower"):
            broken(one, rng.uniform(0.7, 1.4), rng.uniform(1.6, 2.6), rng)
        size = rng.uniform(0.9, 1.08)
        if crop == "sunflower":
            turn = 0.0
        elif crop in ("corn", "sorghum"):                  # the leaves' plane stays near the row's own direction
            turn = rng.choice((0.0, math.pi)) + rng.uniform(-0.3, 0.3)
        else:
            turn = rng.uniform(0, math.tau)
        m.add(one, Matrix.Translation((x, rng.uniform(-jitter, jitter), 0))
              @ Matrix.Rotation(rng.uniform(-0.06, 0.06), 4, "X") @ Matrix.Rotation(rng.uniform(-0.06, 0.06), 4, "Y")
              @ Matrix.Rotation(turn, 4, "Z")
              @ Matrix.Scale(size, 4))
    return m


def wheat_tile(variant):
    rng = random.Random(f"wheat{variant}")
    m = Mesh()
    top = 1.15
    for row in range(8):
        for i in range(10):
            x = -0.8 + (i + 0.5) * 0.16 + rng.uniform(-0.04, 0.04)
            y = -0.7 + row * 0.2 + rng.uniform(-0.03, 0.03)
            h = rng.uniform(0.9, 1.06)
            flat = variant == 2 and math.hypot(x - 0.2, y + 0.1) < 0.45
            lean = Vector((0.9, 0.35, 0.3)).normalized() if flat else Vector((rng.uniform(-0.07, 0.07), rng.uniform(-0.07, 0.07), 1))
            a = rng.uniform(0, math.pi)
            for turn in (a, a + 1.57):
                card(m, (x, y, 0), (math.cos(turn), math.sin(turn), 0), lean, 0.27, h, f"wheat_tuft{rng.randrange(2)}", top)
            for _ in range(2):
                foot = Vector((x + rng.uniform(-0.08, 0.08), y + rng.uniform(-0.08, 0.08), 0))
                axis = (lean + Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), 0))).normalized()
                neck = foot + axis * (h * rng.uniform(0.82, 0.94))
                b = rng.uniform(0, math.pi)
                card(m, foot, (math.cos(b), math.sin(b), 0), axis, 0.012, (neck - foot).length, "stalk_straw", top)
                region = f"wheat_ear{rng.randrange(4)}"
                for turn in (b, b + 1.57):
                    card(m, neck - axis * 0.01, (math.cos(turn), math.sin(turn), 0), axis, 0.05, rng.uniform(0.15, 0.2),
                         region, top, ao=1.0)
            if rng.random() < 0.6:
                blade(m, (x, y, rng.uniform(0.05, 0.4)), rng.uniform(0, math.tau), 1.2, -0.6, rng.uniform(0.25, 0.4), 0.02,
                      f"straw{rng.randrange(4)}", top, segments=3)
    return m


def pumpkin_tile(variant):
    rng = random.Random(f"pumpkin{variant}")
    m = Mesh()
    top = 0.45
    for i in range(95):
        x, y = rng.uniform(-1.15, 1.15), rng.uniform(-1.15, 1.15)
        z = rng.uniform(0.07, 0.36)
        heading = rng.uniform(0, math.tau)
        prism(m, [(x, y, 0.02), (x, y, z)], [0.008, 0.006], "stalk_green", top, sides=3)
        worn = variant == 2 and rng.random() < 0.4
        leaf(m, (x - math.cos(heading) * 0.14, y - math.sin(heading) * 0.14, z), heading, rng.uniform(-0.3, 0.3),
             rng.uniform(0.27, 0.40), f"dry_leaf{rng.randrange(2)}" if worn else f"pump_leaf{rng.randrange(2)}", top)
    for i in range(6):
        x, y = rng.uniform(-0.9, 0.9), rng.uniform(-0.9, 0.9)
        r = rng.uniform(0.15, 0.25)
        ball(m, (x, y, r * 0.7), r, r * 0.75, "pumpkin_skin", top, around=14, rings=7, ribs=0.07, ao=0.95)
        prism(m, [(x, y, r * 1.4), (x + 0.02, y, r * 1.4 + 0.08)], [0.024, 0.016], "pumpkin_stem", top, sides=5)
    for i in range(7):
        x, y, a = rng.uniform(-1.1, 1.1), rng.uniform(-1.1, 1.1), rng.uniform(0, math.tau)
        points = []
        for _ in range(5):
            points.append((x, y, 0.025))
            a += rng.uniform(-0.6, 0.6)
            x, y = x + math.cos(a) * 0.22, y + math.sin(a) * 0.22
        prism(m, points, [0.011] * 5, "stalk_green", top, sides=3)
    return m


def stubble_tile(variant):
    rng = random.Random(f"stubble{variant}")
    m = Mesh()
    top = 0.2
    for row in range(8):
        for i in range(30):
            x = -0.8 + (i + 0.5) * (1.6 / 30) + rng.uniform(-0.02, 0.02)
            y = -0.7 + row * 0.2 + rng.uniform(-0.02, 0.02)
            a = rng.uniform(0, math.pi)
            card(m, (x, y, 0), (math.cos(a), math.sin(a), 0), (rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), 1),
                 0.022, rng.uniform(0.09, 0.19), "stalk_straw", top)
    for i in range(70):                                      # straw left lying
        at = Vector((rng.uniform(-0.8, 0.8), rng.uniform(-0.8, 0.8), rng.uniform(0.012, 0.06)))
        a = rng.uniform(0, math.tau)
        along = Vector((math.cos(a), math.sin(a), rng.uniform(-0.05, 0.05)))
        card(m, at, along.cross(UP), along, rng.uniform(0.012, 0.022), rng.uniform(0.15, 0.35), "stalk_straw", top, ao=0.85)
    return m


def weed(variant):
    rng = random.Random(f"weed{variant}")
    m = Mesh()
    top = 0.4
    for i in range(14 if variant == 0 else 6):
        blade(m, (rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), 0), rng.uniform(0, math.tau), rng.uniform(1.0, 1.45),
              rng.uniform(-0.6, 0.3), rng.uniform(0.14, 0.36), rng.uniform(0.015, 0.03),
              f"straw_green{rng.randrange(2)}", top, segments=3)
    for i in range(3 if variant == 0 else 12):
        heading = rng.uniform(0, math.tau)
        leaf(m, (0, 0, rng.uniform(0.02, 0.14)), heading, rng.uniform(0.0, 0.5), rng.uniform(0.07, 0.12),
             f"soy_leaf{rng.randrange(2)}", top)
    return m


def fruit_tree(variant):
    rng = random.Random(f"tree{variant}")
    m = Mesh()
    top = 3.8
    prism(m, [(0, 0, 0), (0.02, 0.01, 0.5), (0.0, 0.03, 0.95), (0.03, 0.02, 1.3)], [0.17, 0.13, 0.115, 0.10], "bark", top, sides=8, ao=0.8)
    centre = Vector((0, 0, 2.35))
    for i in range(6):
        a = i * math.tau / 6 + rng.uniform(-0.3, 0.3)
        end = centre + Vector((math.cos(a) * rng.uniform(0.7, 1.2), math.sin(a) * rng.uniform(0.7, 1.2), rng.uniform(-0.25, 0.6)))
        mid = Vector((0, 0, 1.25)).lerp(end, 0.5) + Vector((0, 0, 0.22))
        prism(m, [(0, 0, 1.2), mid, end], [0.07, 0.045, 0.015], "bark", top, sides=5, ao=0.6)

    def inside(shell):
        while True:
            p = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
            if shell < p.length < 1.0:
                return centre + Vector((p.x * 1.65, p.y * 1.65, p.z * 1.15)), p.length

    for i in range(230):
        p, depth = inside(0.25)
        turn = Matrix.Rotation(rng.uniform(0, math.tau), 3, "Z") @ Matrix.Rotation(rng.uniform(-1.1, 1.1), 3, "X")
        across, up = turn @ Vector((1, 0, 0)), turn @ Vector((0, 0, 1))
        size = rng.uniform(0.45, 0.65)
        card(m, p - up * size / 2, across, up, size, size, "tree_cluster", top, ao=0.35 + 0.65 * depth)
    for i in range(70):
        p, depth = inside(0.75)
        ball(m, p - Vector((0, 0, 0.08)), 0.043, 0.04, "apple_red" if variant == 0 else "apple_green", top, around=6, rings=4, ao=0.9)
    return m


def ridge():
    """One ridge of ploughed earth, 2 m along X, 1 wide, 1 high (the game scales Y by the row spacing, Z by the
    ridge's height); its noise repeats every 2 m."""
    rng = random.Random("ridge")
    m = Mesh()
    nx, ny = 24, 9
    lump = [[rng.uniform(-1, 1) for _ in range(ny + 1)] for _ in range(nx)]

    def at(i, j):
        y = -0.5 + j / ny
        base = max(0.0, math.cos(math.pi * y)) ** 1.3
        z = base * (0.92 + 0.14 * lump[i % nx][j]) + (0.05 * lump[i % nx][j] if 0 < j < ny else 0.0)
        side = 0.015 * lump[(i + 7) % nx][j] if 0 < j < ny else 0.0
        return Vector((-1.0 + i * 2.0 / nx, y + side, max(z, 0.0) - 0.04))

    for i in range(nx):
        for j in range(ny):
            quad(m, at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1), "stalk_dry", 1.0, ao=1.0)
    for i in range(16):                                                        # clods
        x, y = rng.uniform(-0.95, 0.95), rng.uniform(-0.4, 0.4)
        ball(m, (x, y, max(0.0, math.cos(math.pi * y)) * 0.8), rng.uniform(0.025, 0.05), rng.uniform(0.2, 0.42),
             "stalk_dry", 1.0, around=5, rings=3, ao=1.0)
    return m


def bale_round():
    rng = random.Random("bale")
    m = Mesh()
    sides, r, half = 24, 0.72, 0.6
    bumps = [rng.uniform(0.965, 1.035) for _ in range(sides)]

    def at(k, y, radius):
        a = k * math.tau / sides
        b = bumps[k % sides]
        return Vector((math.cos(a) * radius * b, y, r - 0.03 + math.sin(a) * radius * b))

    for k in range(sides):
        for (y0, r0), (y1, r1) in (((-half, r * 0.95), (-half * 0.75, r)), ((-half * 0.75, r), (half * 0.75, r)),
                                   ((half * 0.75, r), (half, r * 0.95))):
            u0, u1 = (k % 8) / 8, (k % 8 + 1) / 8
            quad(m, at(k, y0, r0), at(k + 1, y0, r0), at(k + 1, y1, r1), at(k, y1, r1), "straw_mat", 1.45,
                 st=((u0, (y0 + half) / 1.2), (u1, (y0 + half) / 1.2), (u1, (y1 + half) / 1.2), (u0, (y1 + half) / 1.2)))
        for y, order in ((-half, (k, k + 1)), (half, (k + 1, k))):
            a, b = (at(order[0], y, r * 0.95), at(order[1], y, r * 0.95))
            m.face((Vector((0, y, r - 0.03)), a, b),
                   [uv("straw_mat", 0.25, 0.5)] + [uv("straw_mat", 0.25 + p.x * 0.33, 0.5 - (p.z - r) * 0.65) for p in (a, b)],
                   [shade(r, 1.45, 0.75)] + [shade(p.z, 1.45, 0.95) for p in (a, b)])
    return m


def bale_square():
    m = Mesh()
    x, y, z = 0.55, 0.27, 0.42
    c = [Vector((sx * x, sy * y, sz)) for sz in (0.0, z) for sy in (-1, 1) for sx in (-1, 1)]
    for a, b, d, e in ((0, 1, 5, 4), (3, 2, 6, 7), (1, 3, 7, 5), (2, 0, 4, 6), (4, 5, 7, 6)):
        quad(m, c[a], c[b], c[d], c[e], "straw_mat", z, st=((0, 0.9), (0.55, 0.9), (0.55, 0.35), (0, 0.35)))
    for sx in (-0.28, 0.28):                                                   # twine
        for sy in (-y - 0.004, y + 0.004):
            card(m, (sx, sy, 0.0), (1, 0, 0), UP, 0.015, z, "stalk_dry", z, ao=0.5)
        quad(m, Vector((sx - 0.008, -y, z + 0.004)), Vector((sx + 0.008, -y, z + 0.004)), Vector((sx + 0.008, y, z + 0.004)),
             Vector((sx - 0.008, y, z + 0.004)), "stalk_dry", z, ao=0.5)
    return m


# ------------------------------------------------------------------------------------------- files and pictures
def material(name="crop"):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(TEXTURES / "T_Crop_Atlas.png"))
    second = nodes.new("ShaderNodeUVMap")
    second.uv_map = "data"
    split = nodes.new("ShaderNodeSeparateXYZ")
    light = nodes.new("ShaderNodeMath")
    light.operation = "SUBTRACT"
    light.inputs[0].default_value = 1.0
    mul = nodes.new("ShaderNodeVectorMath")
    mul.operation = "SCALE"
    emit = nodes.new("ShaderNodeEmission")
    clear = nodes.new("ShaderNodeBsdfTransparent")
    cut = nodes.new("ShaderNodeMath")
    cut.operation = "GREATER_THAN"
    cut.inputs[1].default_value = 0.4
    mix = nodes.new("ShaderNodeMixShader")
    links.new(second.outputs[0], split.inputs[0])
    links.new(split.outputs[1], light.inputs[1])
    links.new(tex.outputs["Color"], mul.inputs[0])
    links.new(light.outputs[0], mul.inputs["Scale"])
    links.new(mul.outputs[0], emit.inputs["Color"])
    links.new(tex.outputs["Alpha"], cut.inputs[0])
    links.new(cut.outputs[0], mix.inputs["Fac"])
    links.new(clear.outputs[0], mix.inputs[1])
    links.new(emit.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs["Surface"])
    return mat


def make_object(name, mesh, mats=("crop",), index=None):
    """index: which of mats each face wears."""
    data = bpy.data.meshes.new(name)
    data.from_pydata([tuple(v) for v in mesh.v], [], mesh.f)
    main, extra = data.uv_layers.new(name="atlas"), data.uv_layers.new(name="data")
    loop = 0
    for face, (a, b) in enumerate(zip(mesh.uv, mesh.uv1)):
        for i in range(len(a)):
            main.data[loop].uv = a[i]
            extra.data[loop].uv = b[i]
            loop += 1
    for slot in mats:
        data.materials.append(material(slot))
    for face, slot in zip(data.polygons, index or []):
        face.material_index = slot
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def export(name, mesh, mats=("crop",), index=None):
    obj = make_object(name, mesh, mats, index)
    if name == "soil_ridge":
        skin = bmesh.new()
        skin.from_mesh(obj.data)
        bmesh.ops.remove_doubles(skin, verts=skin.verts, dist=0.002)
        for face in skin.faces:
            face.smooth = True
        skin.to_mesh(obj.data)
        skin.free()
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    # the file only needs the slots' names (the game has its own materials): swap the preview materials for bare ones
    data = obj.data
    worn = list(data.materials)
    bare = []
    for i, slot in enumerate(mats):
        worn[i].name = f"preview_{slot}"
        mat = bpy.data.materials.new(slot)
        data.materials[i] = mat
        bare.append(mat)
    bpy.ops.export_scene.gltf(filepath=str(MODELS / f"{name}.glb"), export_format="GLB", use_selection=True,
                              export_materials="EXPORT", export_image_format="NONE", export_yup=True, export_normals=True)
    bpy.data.objects.remove(obj)
    bpy.data.meshes.remove(data)
    for mat, old, slot in zip(bare, worn, mats):
        bpy.data.materials.remove(mat)
        old.name = slot
    return sum(len(f) - 2 for f in mesh.f)


def render(objects, centre, direction, width, height, size, path):
    """An orthographic picture, width x height metres, looking along `direction`."""
    scene = bpy.context.scene
    camera = bpy.data.cameras.new("cam")
    camera.type = "ORTHO"
    aspect = width / height
    px = size
    res = (px, max(8, round(px / aspect))) if aspect >= 1 else (max(8, round(px * aspect)), px)
    scene.render.resolution_x, scene.render.resolution_y = res
    camera.ortho_scale = max(width, height)
    camera.clip_end = 100.0
    obj = bpy.data.objects.new("cam", camera)
    scene.collection.objects.link(obj)
    direction = Vector(direction).normalized()
    obj.location = Vector(centre) - direction * 30.0
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = obj
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(obj)


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12
    scene.cycles.transparent_max_bounces = 96
    scene.cycles.use_denoising = False
    scene.cycles.filter_width = 1.0
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"


# crop: (rows' spacing or the patch's side, the card's height)
FAR = {"corn": (0.65, 2.75), "sorghum": (0.65, 3.0), "sunflower": (0.6, 2.15), "soy": (0.5, 0.62), "cabbage": (0.75, 0.45),
       "wheat": (1.6, 1.15), "pumpkin": (2.4, 0.45), "stubble": (1.6, 0.2)}
TILES = {"wheat": wheat_tile, "pumpkin": pumpkin_tile, "stubble": stubble_tile}


def cards(crop):
    """The middle distance: a tile of the same size as the near one, made of its pictures. Slot "side" wears
    T_Far_<crop>_side (along the row and across it), slot "top" wears _top, held a little under the plants' tops."""
    size, tall = FAR[crop]
    m, index = Mesh(), []

    def put(points, uvs, slot):
        m.face(points, uvs, [(min(max(p[2] / tall, 0.0), 1.0), 0.0) for p in points])      # light 1: it is in the picture
        index.append(slot)

    def upright(ax, ay, bx, by, u0, u1):
        put(((ax, ay, 0), (bx, by, 0), (bx, by, tall), (ax, ay, tall)), ((u0, 0), (u1, 0), (u1, 1), (u0, 1)), 0)

    def lid(x, y, u1, v0, v1):
        z = tall * 0.72
        put(((-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)), ((0, v0), (u1, v0), (u1, v1), (0, v1)), 1)

    half = size / 2
    if crop in TILES:                                          # pictures 2 sizes long
        upright(-half, 0, half, 0, 0.0, 0.5)
        upright(0, -half, 0, half, 0.5, 1.0)
        lid(half, half, 0.5, 0.0, 1.0)
    else:                                                      # pictures 4 m long, the top one two rows deep
        upright(-1.0, 0, 1.0, 0, 0.0, 0.5)
        upright(0, -half, 0, half, 0.6 - half / 4, 0.6 + half / 4)
        lid(1.0, half, 0.5, 0.0, 0.5)
    return m, index


def far_pictures(crop, meshes):
    size, tall = FAR[crop]
    patch = crop in TILES
    length = size * 2 if patch else 4.0
    placed = []

    def put(mesh, x, y):
        obj = make_object("p", mesh)
        obj.location = (x, y, 0)
        placed.append(obj)

    half = length / 2
    step = size if patch else 2.0
    for repeat in (-length, 0.0, length):                  # one row (or patch row), repeating along X
        put(meshes[0], repeat - half + step / 2, 0)
        put(meshes[1], repeat - half + step * 1.5, 0)
    render(placed, (0, 0, tall / 2), (0, 1, 0), length, tall, 1024, TEXTURES / f"T_Far_{crop}_side.png")
    for obj in placed:
        bpy.data.objects.remove(obj)
    placed.clear()
    deep = size if patch else size * 2
    for x in (-length, 0.0, length):
        for y in (-deep, 0.0, deep):
            if patch:
                put(meshes[0], x - half + step / 2, y)
                put(meshes[1], x - half + step * 1.5, y)
            else:
                for row, offset in enumerate((-size / 2, size / 2)):
                    put(meshes[row], x - 1.0, y + offset)
                    put(meshes[1 - row], x + 1.0, y + offset)
    render(placed, (0, 0, 0), (0, 0, -1), length, deep, 1024, TEXTURES / f"T_Far_{crop}_top.png")
    for obj in placed:
        bpy.data.objects.remove(obj)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only = argv[argv.index("--only") + 1].split(",") if "--only" in argv else None
    MODELS.mkdir(parents=True, exist_ok=True)
    setup()
    counts = {}
    for crop in FAR:
        if only and crop not in only:
            continue
        meshes = [TILES[crop](v) if crop in TILES else row_tile(crop, v) for v in range(3)]
        for v, mesh in enumerate(meshes):
            counts[f"crop_{crop}_{v}"] = export(f"crop_{crop}_{v}", mesh)
        far_pictures(crop, meshes)
        print("CROPS", crop, [counts[f"crop_{crop}_{v}"] for v in range(3)])
    if not only or "cards" in only:
        for crop in FAR:
            mesh, index = cards(crop)
            counts[f"cards_{crop}"] = export(f"cards_{crop}", mesh, ("side", "top"), index)
    if not only or "props" in only:
        for name, mesh in (("weed_0", weed(0)), ("weed_1", weed(1)), ("soil_ridge", ridge()), ("bale_round", bale_round()),
                           ("bale_square", bale_square()), ("fruit_tree_0", fruit_tree(0)), ("fruit_tree_1", fruit_tree(1))):
            counts[name] = export(name, mesh)
    path = MODELS / "crops.json"
    old = json.loads(path.read_text(encoding="utf-8"))["triangles"] if path.exists() else {}
    path.write_text(json.dumps({"built_by": "tools/P369_Fields_WaveOne/build_crops.py", "licence": "see assets/textures/crops/sources.json",
                                "triangles": {**old, **counts}}, indent=1), encoding="utf-8")
    if "--sheet" in argv:
        x = 0.0
        shown = []
        for crop, v in (("corn", 0), ("sorghum", 0), ("sunflower", 0), ("wheat", 0), ("soy", 0), ("cabbage", 0),
                        ("pumpkin", 0), ("stubble", 0)):
            mesh = TILES[crop](v) if crop in TILES else row_tile(crop, v)
            obj = make_object("s", mesh)
            obj.location = (x, 0, 0)
            obj.rotation_euler = (0, 0, 0.5)
            shown.append(obj)
            x += 2.4
        for mesh in (fruit_tree(0), bale_round(), bale_square(), weed(0)):
            x += 0.9
            obj = make_object("s", mesh)
            obj.location = (x, 0, 0)
            shown.append(obj)
            x += 1.0
        bpy.context.scene.render.film_transparent = False
        world = bpy.data.worlds.new("w")
        world.use_nodes = True
        world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.35, 0.45, 0.6, 1)
        bpy.context.scene.world = world
        render(shown, (x / 2 - 1.0, 0, 1.6), (0, 1, -0.22), x + 1.0, (x + 1.0) * 0.28, 2400, argv[argv.index("--sheet") + 1])


main()
