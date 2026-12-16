"""Six procedural grey bush / shrub species (P141, FOL-01 / S051) -> assets/foliage/bushes/<id>[_lod1|_lod2].glb + bushes.json.

Modes (all driven by tools/foliage.ps1; Blender ones go through tools/night/turn.py):
  blender -b --factory-startup --python tools/P141_Foliage_WaveOne/foliage/build_bushes.py -- build  [--only a,b] [--out DIR]
  blender -b --factory-startup --python tools/P141_Foliage_WaveOne/foliage/build_bushes.py -- render [--tiles DIR]   (EEVEE tiles for the sheets)
  python tools/P141_Foliage_WaveOne/foliage/build_bushes.py compose                                                (PIL: tiles -> 4x2 / 3x2 sheets)

Anatomy of a bush: arched woody twig stems (3-5 sided tapered tubes) + leaf-cluster cards. A card is a small fan of
real leaf-shaped blades (geometry silhouette, no alpha texture needed in the grey phase), arched and cupped. Every leaf
vertex gets a SPHERICAL normal (outward from the bush's ellipsoid, +0.22 up) so neighbouring cards shade as one soft
crown: no X-card seams. Blades are oriented so their geometric face looks outwards (two-sided safe).

Vertex colour COLOR_0 (RGBA, linear float, per vertex):
  R = branch sway radial weight (horizontal distance from the root axis / bush radius, ^1.2; 0 at the roots)
  G = leaf flutter weight (0 on wood; 0.15 at a blade base -> 1.0 at the tip, x outward factor)
  B = height above ground / bush height (root-locked bending: 0 at the ground, 1 at the top)
  A = baked ambient occlusion (leaf-occupancy based; 1 = open, ~0.12 = deep inside / ground contact)
Material slots (always the same four, glTF keeps the used ones): wood, leaf_dark, leaf_light, berry.
Coordinates in Blender: metres, Z up, root axis at (0,0,0), roots start 3 cm below ground.
"""
import json
import math
import random
import sys
import time
from pathlib import Path

try:
    import bmesh
    import bpy
    from mathutils import Vector, kdtree
    IN_BLENDER = True
except ImportError:  # compose mode runs in system Python (PIL)
    IN_BLENDER = False

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT_DIR = ROOT / "assets" / "foliage" / "bushes"
GATED = ROOT / "work" / "gated" / "S051_bushes"
TILES = GATED / "tiles"

SLOTS = {  # grey-model slots (SPECS 6.1): slot -> (linear rgb, roughness)
    "wood": ((0.075, 0.072, 0.068), 0.93),
    "leaf_dark": ((0.125, 0.128, 0.126), 0.88),
    "leaf_light": ((0.265, 0.268, 0.264), 0.82),
    "berry": ((0.46, 0.46, 0.47), 0.45),
    "leaf_cluster": ((0.80, 0.80, 0.80), 0.86),
}
SLOT_LIST = list(SLOTS)
WOOD, LDARK, LLIGHT, BERRY, CLUSTER = 0, 1, 2, 3, 4

RING_T = {1: (0.45,), 2: (0.35, 0.72), 3: (0.28, 0.58, 0.82)}


# ----------------------------------------------------------------------------------------------- leaf outlines
def prof_ovate(t):
    return math.sin(math.pi * t ** 0.72) ** 0.85


def prof_elliptic(t):
    return math.sin(math.pi * t) ** 0.8


def prof_lance(t):
    return math.sin(math.pi * t ** 0.8) ** 1.1


def prof_round(t):
    return math.sin(math.pi * t ** 0.9) ** 0.6


PROFILES = {"ovate": prof_ovate, "elliptic": prof_elliptic, "lance": prof_lance, "round": prof_round}

# per species: target LOD0 tris, wood share of the budget per LOD, leaf fan size, leaf look
SPEC = {
    "forest_bramble": dict(
        mode="cards", nice="Forest bramble", height=1.4, seed=1141, tris0=1560, wood=(0.22, 0.22, 0.12), capsule=0.45),
    "broadleaf_undergrowth": dict(
        mode="cards", nice="Broadleaf undergrowth", height=1.2, seed=2141, tris0=1540, wood=(0.14, 0.20, 0.10), capsule=0.35),
    "coastal_scrub": dict(
        mode="cards", nice="Coastal scrub", height=0.9, seed=3141, tris0=1500, wood=(0.18, 0.20, 0.10), capsule=0.40),
    "overgrown_urban_hedge": dict(
        mode="cards", nice="Overgrown urban hedge", height=1.35, seed=4141, tris0=1560, wood=(0.12, 0.20, 0.10), capsule=0.45),
    "berry_thicket": dict(
        mode="cards", nice="Berry thicket", height=1.1, seed=5141, tris0=1520, wood=(0.20, 0.22, 0.12), capsule=0.40),
    "dry_dead_shrub": dict(
        mode="blades", lscale=1.5, rings0=2, nice="Dry dead shrub", height=1.0, seed=6141, tris0=1250, wood=(0.97, 0.97, 0.97), fan=1,
        profile="ovate", wratio=0.5, droop=0.2, cup=0.25, toothed=False, pad=0.02, capsule=0.30,
        sides0=(4, 3, 3, 3), seg0=0.16),
}
LOD_TRIS = {1: 480, 2: 140}
LOD_RINGS = {0: 3, 1: 2, 2: 1}
LOD_SEG = {0: 0.17, 1: 0.24, 2: 0.60}      # wood ring spacing (m)
LOD_RADIUS_MUL = {0: 1.0, 1: 1.25, 2: 1.7}
MAX_LEAF_SCALE = 2.3


# ----------------------------------------------------------------------------------------------- helpers
def ortho_frame(tangent, prev_side=None):
    t = tangent.normalized()
    if prev_side is None:
        ref = Vector((1.0, 0.0, 0.0)) if abs(t.x) < 0.85 else Vector((0.0, 1.0, 0.0))
        side = (ref - t * ref.dot(t)).normalized()
    else:
        side = prev_side - t * prev_side.dot(t)
        if side.length < 1e-5:
            ref = Vector((1.0, 0.0, 0.0)) if abs(t.x) < 0.85 else Vector((0.0, 1.0, 0.0))
            side = (ref - t * ref.dot(t)).normalized()
        else:
            side.normalize()
    return side, t.cross(side).normalized()


def resample(pts, n):
    acc = [0.0]
    for i in range(1, len(pts)):
        acc.append(acc[-1] + (pts[i] - pts[i - 1]).length)
    total = acc[-1]
    out, j = [], 0
    for i in range(n):
        s = total * i / (n - 1)
        while j < len(pts) - 2 and acc[j + 1] < s:
            j += 1
        seg = max(acc[j + 1] - acc[j], 1e-9)
        out.append(pts[j].lerp(pts[j + 1], min(1.0, max(0.0, (s - acc[j]) / seg))))
    return out


class Stem:
    def __init__(self, pts, r0, level):
        self.pts, self.r0, self.level = pts, r0, level
        self.length = sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))

    def at(self, t):
        u = max(0.0, min(0.9999, t)) * (len(self.pts) - 1)
        i = int(u)
        f = u - i
        p = self.pts[i].lerp(self.pts[i + 1], f)
        tan = (self.pts[i + 1] - self.pts[i]).normalized()
        return p, tan

    def radius(self, t):
        return max(0.0018, self.r0 * (1.0 - t) ** 0.85)


class Card:
    def __init__(self, pos, d, size, fan_off=0.0):
        self.pos, self.dir, self.size, self.fan_off = pos, d, size, fan_off
        self.key = 0.0
        self.stem = None
        self.nrm = self.wax = self.hax = None
        self.cell, self.flip = 0, False


class Plan:
    def __init__(self, env):
        self.env = list(env)       # cx, cy, cz, rx, ry, rz (outward-normal ellipsoid)
        self.stems, self.cards, self.thorns, self.berries = [], [], [], []
        self.max_cards = 10 ** 6
        self.cap = 0.0

    def outward(self, p):
        cx, cy, cz, rx, ry, rz = self.env
        v = Vector(((p.x - cx) / rx, (p.y - cy) / ry, (p.z - cz) / rz))
        if v.length < 1e-4:
            return Vector((0.0, 0.0, 1.0))
        return v.normalized()

    def rnorm(self, p):
        cx, cy, cz, rx, ry, rz = self.env
        return Vector(((p.x - cx) / rx, (p.y - cy) / ry, (p.z - cz) / rz)).length

    def fit_height(self, target, pad, rmax=(9.0, 9.0)):
        """Scale the whole plan: z so the crown reaches `target`, x / y so no stem strays past rmax (m)."""
        zmax = max(p.z for s in self.stems for p in s.pts)
        fz = max(0.55, min(1.7, (target - pad) / zmax))
        fx = min(1.0, rmax[0] / max(abs(p.x) for s in self.stems for p in s.pts))
        fy = min(1.0, rmax[1] / max(abs(p.y) for s in self.stems for p in s.pts))
        k = Vector((fx, fy, fz))

        def sc(p):
            return Vector((p.x * k.x, p.y * k.y, p.z * k.z))
        for s in self.stems:
            s.pts = [sc(p) for p in s.pts]
            s.length = sum((s.pts[i + 1] - s.pts[i]).length for i in range(len(s.pts) - 1))
        for c in self.cards:
            c.pos = sc(c.pos)
        self.thorns = [(sc(p), d, s) for p, d, s in self.thorns]
        self.berries = [(sc(p), s) for p, s in self.berries]
        cx, cy, cz, rx, ry, rz = self.env
        self.env = [cx * fx, cy * fy, cz * fz, rx * fx, ry * fy, rz * fz]

    def finish(self, rng):
        rng.shuffle(self.stems)       # fit() keeps level order, so each level is a random subset
        for c in self.cards:
            rn = self.rnorm(c.pos)
            c.key = rng.random() * (0.30 + min(1.4, rn))


def grow(rng, p0, d0, length, n, bend, wobble, lean=None, kink=0.0, kink_every=4, floor=0.03):
    pts = [Vector(p0)]
    d = Vector(d0).normalized()
    step = length / n
    for i in range(n):
        d = d + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * wobble
        if kink and i % kink_every == kink_every - 1:
            d = d + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * kink
        d.z -= bend / n
        if lean is not None:
            d = d + lean / n
        d.normalize()
        p = pts[-1] + d * step
        if p.z < floor and i > 2:
            p.z = floor
            pts.append(p)
            break
        pts.append(p)
    return pts


def spawn(P, rng, parent, count, t0, t1, ang, lenf, bend, wobble, level, outb, upb, n=9,
          lean=None, kink=0.0, rmul=0.62, rmin=0.0022):
    kids = []
    for i in range(count):
        t = t0 + (t1 - t0) * (i + rng.random()) / count
        p, tan = parent.at(t)
        u, v = ortho_frame(tan)
        phi = rng.uniform(0, math.tau)
        a = math.radians(rng.uniform(*ang))
        d = tan * math.cos(a) + (u * math.cos(phi) + v * math.sin(phi)) * math.sin(a)
        out = Vector((p.x - P.env[0], p.y - P.env[1], 0.0))
        if out.length > 1e-4:
            d += out.normalized() * outb
        d += Vector((0, 0, upb))
        length = parent.length * rng.uniform(*lenf) * (1.0 - 0.3 * t)
        pts = grow(rng, p, d, length, n, bend, wobble, lean, kink)
        if len(pts) < 3:
            continue
        s = Stem(pts, max(rmin, parent.radius(t) * rmul), level)
        P.stems.append(s)
        kids.append(s)
    return kids


def cards_on(P, rng, stem, count, t0, t1, size, tip=True, zmin=0.10, outw=0.5, upw=0.12, fan_off=0.0):
    ts = [t0 + (t1 - t0) * (i + rng.random()) / count for i in range(count)]
    if tip:
        ts.append(0.985)
    for t in ts:
        p, tan = stem.at(t)
        if p.z < zmin:
            continue
        out = P.outward(p)
        d = tan * (1.0 - outw) + out * outw + Vector((0, 0, upw)) + \
            Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * 0.18
        c = Card(p.copy(), d.normalized(), rng.uniform(*size) * (0.8 if t > 0.98 else 1.0), fan_off)
        c.stem = stem
        P.cards.append(c)


def base_point(rng, az, rad):
    return Vector((math.cos(az) * rad, math.sin(az) * rad, -0.03))


def dir_from(az, elev_deg):
    e = math.radians(elev_deg)
    return Vector((math.cos(az) * math.cos(e), math.sin(az) * math.cos(e), math.sin(e)))


def add_thorns(P, rng, stems, per_stem, length=0.024):
    for s in stems:
        for i in range(per_stem):
            t = 0.1 + 0.75 * (i + rng.random()) / per_stem
            p, tan = s.at(t)
            u, v = ortho_frame(tan)
            phi = rng.uniform(0, math.tau)
            out = u * math.cos(phi) + v * math.sin(phi)
            d = (out * 0.8 - tan * 0.5 + Vector((0, 0, -0.35))).normalized() * length
            P.thorns.append((p + out * s.radius(t) * 0.7, d, s))


# ----------------------------------------------------------------------------------------------- card plans (leaf-cluster atlas)
def halton(i, b):
    f, r = 1.0, 0.0
    while i > 0:
        f /= b
        r += f * (i % b)
        i //= b
    return r


def snoise(x, y, z, s):
    return 0.5 * (math.sin(x * 3.1 + s) * math.cos(y * 2.7 - s * 0.7) + math.sin(z * 3.9 + x * 1.7 + s * 1.3))


def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def make_card(P, rng, pos, size, nhint, hint_w=0.7):
    """A leaf-cluster card: normal biased outward (never inward), height axis up, random roll, random atlas cell."""
    o = Vector(nhint).normalized()
    r = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)))
    r.normalize()
    n = (o * hint_w + r * (1.0 - hint_w) * 1.4).normalized()
    if n.dot(o) < 0.15:
        n = (n + o * 0.8).normalized()
    w = Vector((0, 0, 1)).cross(n)
    if w.length < 0.2:
        w = Vector((1, 0, 0)).cross(n)
    w.normalize()
    h = n.cross(w).normalized()
    roll = rng.uniform(-0.55, 0.55)
    cw, sw = math.cos(roll), math.sin(roll)
    w, h = w * cw + h * sw, h * cw - w * sw
    if h.z < 0.0:
        w, h = -w, -h
    p = Vector(pos)
    p.z = max(p.z, 0.5 * size * max(abs(h.z), abs(w.z)) + 0.012)
    c = Card(p, n, size)
    c.nrm, c.wax, c.hax = n, w, h
    c.cell = rng.randrange(4)
    c.flip = rng.random() < 0.5
    return c


def vol_cards(P, rng, n, center, radii, size, zmin=0.10, shell=0.30, rag=0.12, warp=None, hint_w=0.7, expo=0.3):
    out, i, guard = [], 1, 0
    cx, cy, cz = center
    rx, ry, rz = radii
    while len(out) < n and guard < n * 30:
        guard += 1
        i += 1
        z = 2.0 * halton(i, 2) - 1.0
        az = math.tau * halton(i, 3)
        w = halton(i, 5)
        rxy = math.sqrt(max(0.0, 1.0 - z * z))
        d = Vector((rxy * math.cos(az), rxy * math.sin(az), z))
        rn = (shell + (1.0 - shell) * w ** expo) * (1.0 + rag * snoise(d.x * 2.0, d.y * 2.0, d.z * 2.0, 3.1))
        pos = Vector((cx + d.x * rx * rn, cy + d.y * ry * rn, cz + d.z * rz * rn))
        if warp:
            pos = warp(pos)
        if pos.z < zmin:
            continue
        out.append(make_card(P, rng, pos, size * rng.uniform(0.85, 1.15), P.outward(pos), hint_w))
    return out


def cane_cards(P, rng, stems, per, size, t0=0.4, zmin=0.10, hint_w=0.55):
    out = []
    for s in stems:
        for j in range(per):
            t = t0 + (1.0 - t0) * (j + rng.random()) / per
            p, _ = s.at(t)
            if p.z < zmin:
                continue
            o = P.outward(p)
            out.append(make_card(P, rng, p + o * 0.05, size * rng.uniform(0.85, 1.1), o, hint_w))
    rng.shuffle(out)
    return out


def interleave(a, b, every=4):
    out, bi = [], 0
    for i, c in enumerate(a):
        out.append(c)
        if (i + 1) % every == 0 and bi < len(b):
            out.append(b[bi])
            bi += 1
    return out + b[bi:]


def squash_stems(P, zmax, rmax):
    """Scale the woody stems (and their thorns) down so they stay inside the crown."""
    zs = max(p.z for s in P.stems for p in s.pts)
    rs = max(math.hypot(p.x, p.y) for s in P.stems for p in s.pts)
    fz, fr = min(1.0, zmax / zs), min(1.0, rmax / rs)
    k = Vector((fr, fr, fz))

    def sc(p):
        return Vector((p.x * k.x, p.y * k.y, p.z * k.z))
    for s in P.stems:
        s.pts = [sc(p) for p in s.pts]
        s.length = sum((s.pts[i + 1] - s.pts[i]).length for i in range(len(s.pts) - 1))
    P.thorns = [(sc(p), d, s) for p, d, s in P.thorns]


def arching_canes(P, rng, n, elev, length, bend, r0, base_r=0.06, nseg=18):
    canes = []
    for i in range(n):
        az = (i + rng.uniform(-0.3, 0.3)) / n * math.tau
        pts = grow(rng, base_point(rng, az, base_r), dir_from(az, rng.uniform(*elev)), rng.uniform(*length), nseg, bend, 0.05)
        s = Stem(pts, r0, 0)
        P.stems.append(s)
        canes.append(s)
    return canes


def plan_forest_bramble(rng):
    P = Plan((0, 0, 0.58, 1.05, 1.0, 0.68))
    P.mode = "cards"
    canes = arching_canes(P, rng, 8, (52, 76), (1.5, 1.9), 1.7, 0.0165)
    for s in canes:
        spawn(P, rng, s, 2, 0.30, 0.85, (40, 70), (0.20, 0.32), 0.8, 0.05, 1, 0.3, 0.1, n=6)
    add_thorns(P, rng, canes, 3)
    squash_stems(P, 1.22, 1.00)
    vol = vol_cards(P, rng, 560, (0, 0, 0.58), (1.05, 1.0, 0.68), 0.34, zmin=0.10, shell=0.25)
    P.cards = interleave(vol, cane_cards(P, rng, canes, 14, 0.34, 0.45), 4)
    rng.shuffle(P.stems)
    return P


def plan_broadleaf(rng):
    P = Plan((0, 0, 0.57, 0.68, 0.68, 0.51))
    P.mode = "cards"
    for i in range(10):
        az = (i + rng.uniform(-0.3, 0.3)) / 10 * math.tau
        pts = grow(rng, base_point(rng, az, 0.08), dir_from(az, rng.uniform(66, 84)), rng.uniform(0.55, 0.95), 10, 0.35, 0.05)
        P.stems.append(Stem(pts, 0.0115, 0))
    P.cards = vol_cards(P, rng, 560, (0, 0, 0.57), (0.68, 0.68, 0.51), 0.36, zmin=0.13, shell=0.35)
    rng.shuffle(P.stems)
    return P


def plan_coastal(rng):
    P = Plan((0.12, 0, 0.37, 0.92, 0.62, 0.40))
    P.mode = "cards"
    lean = Vector((0.85, 0.12, 0.0))
    for i in range(12):
        az = (i + rng.uniform(-0.3, 0.3)) / 12 * math.tau
        pts = grow(rng, base_point(rng, az, 0.05), dir_from(az, rng.uniform(34, 60)), rng.uniform(0.55, 0.95), 10, 0.45, 0.10,
                   lean=lean, kink=0.14)
        P.stems.append(Stem(pts, 0.011, 0))

    def warp(p):                      # wind from -x: stunted windward face, long mounded leeward side
        s = smoothstep((p.x + 0.8) / 1.7)
        return Vector((p.x, p.y, 0.04 + (p.z - 0.04) * (0.66 + 0.50 * s)))
    P.cards = vol_cards(P, rng, 560, (0.12, 0, 0.37), (0.92, 0.62, 0.40), 0.30, zmin=0.06, shell=0.30, warp=warp)
    rng.shuffle(P.stems)
    return P


def plan_hedge(rng):
    X, Y = 0.68, 0.34
    P = Plan((0, 0, 0.58, 0.78, 0.46, 0.66))
    P.mode = "cards"
    for i in range(14):
        x = (i + rng.random()) / 14 * 2.0 * X - X
        pts = grow(rng, Vector((x, rng.uniform(-0.2, 0.2), -0.03)), Vector((x * 0.1, rng.uniform(-0.1, 0.1), 1.0)),
                   rng.uniform(0.45, 0.80), 8, 0.1, 0.03)
        P.stems.append(Stem(pts, 0.0085, 0))

    def top(x):
        return 1.08 + 0.10 * math.sin(5.0 * x + 1.0) + 0.05 * math.sin(11.0 * x + 2.0) - 0.20 * (abs(x) / X) ** 4

    areas = [1.63, 1.63, 0.92, 0.82, 0.82]
    tot = sum(areas)
    out = []
    for i in range(2, 900):
        if len(out) >= 700:
            break
        f = halton(i, 2) * tot
        face = 0
        while f > areas[face]:
            f -= areas[face]
            face += 1
        u, v, dp = halton(i, 3), halton(i, 5), 0.20 * halton(i, 7) ** 1.5
        interior = halton(i, 11) < 0.25
        if interior:
            x, y = (u * 2 - 1) * X, (v * 2 - 1) * Y * 0.8
            z = 0.12 + halton(i, 13) * (top(x) - 0.2)
            hint = Vector((0, y, 0.3))
            hw = 0.4
        else:
            hw = 0.85
            if face in (0, 1):
                x = (u * 2 - 1) * X
                z = 0.05 + v * (top(x) - 0.05)
                sgn = -1.0 if face == 0 else 1.0
                y = sgn * (Y - dp) + 0.05 * math.sin(x * 6.5 + z * 3.2)
                hint = Vector((0, sgn, 0.15))
            elif face == 2:
                x, y = (u * 2 - 1) * X, (v * 2 - 1) * Y * 0.9
                z = top(x) - dp * 0.6 + 0.04 * math.sin(x * 9.0 + y * 7.0)
                hint = Vector((0, 0, 1))
            else:
                sgn = -1.0 if face == 3 else 1.0
                y = (u * 2 - 1) * Y
                x = sgn * (X - dp)
                z = 0.05 + v * (top(x) - 0.05)
                hint = Vector((sgn, 0, 0.15))
        out.append(make_card(P, rng, Vector((x, y, z)), 0.30 * rng.uniform(0.85, 1.15), hint, hw))
    P.cards = out
    rng.shuffle(P.stems)
    return P


def plan_berry(rng):
    P = Plan((0, 0, 0.50, 0.76, 0.74, 0.49))
    P.mode = "cards"
    canes = arching_canes(P, rng, 9, (46, 70), (1.2, 1.5), 1.2, 0.0125, base_r=0.07)
    for s in canes:
        spawn(P, rng, s, 2, 0.25, 0.85, (35, 65), (0.22, 0.34), 0.6, 0.05, 1, 0.3, 0.1, n=6)
    squash_stems(P, 0.84, 0.72)
    vol = vol_cards(P, rng, 540, (0, 0, 0.50), (0.76, 0.74, 0.49), 0.34, zmin=0.09, shell=0.32)
    P.cards = interleave(vol, cane_cards(P, rng, canes, 10, 0.34, 0.45), 4)
    shell = [c for c in vol if P.rnorm(c.pos) > 0.85 and 0.25 < c.pos.z < 0.78]
    for c in shell[:14]:
        P.berries.append((c.pos + c.nrm * 0.03 - c.hax * 0.06, None))
    rng.shuffle(P.stems)
    return P


def plan_dead(rng):
    P = Plan((0, 0, 0.5, 0.60, 0.60, 0.55))
    prim = []
    n = 14
    for i in range(n):
        az = (i + rng.uniform(-0.3, 0.3)) / n * math.tau
        pts = grow(rng, base_point(rng, az, 0.05), dir_from(az, rng.uniform(46, 84)),
                   rng.uniform(0.85, 1.2), 12, 0.35, 0.05, kink=0.30, kink_every=3)
        s = Stem(pts, 0.0095, 0)
        P.stems.append(s)
        prim.append(s)
    sec = []
    for s in prim:
        sec += spawn(P, rng, s, 5, 0.15, 0.92, (30, 76), (0.28, 0.48), 0.3, 0.06, 1, 0.30, 0.15, n=8, kink=0.25,
                     rmul=0.55, rmin=0.0035)
    ter = []
    for s in sec:
        ter += spawn(P, rng, s, 3, 0.15, 0.92, (30, 76), (0.30, 0.50), 0.25, 0.06, 2, 0.25, 0.10, n=6, kink=0.25,
                     rmul=0.55, rmin=0.0028)
    qua = []
    for s in ter:
        qua += spawn(P, rng, s, 2, 0.20, 0.92, (30, 76), (0.32, 0.50), 0.2, 0.06, 3, 0.2, 0.05, n=5, kink=0.2,
                     rmul=0.55, rmin=0.0022)
    # a handful of brittle curled dead leaves still hanging on
    twigs = ter + qua
    rng.shuffle(twigs)
    for s in twigs[:16]:
        cards_on(P, rng, s, 0, 0.9, 1.0, (0.06, 0.085), tip=True, zmin=0.2, outw=0.4)
    P.max_cards = 14
    P.fit_height(1.0, 0.02, (0.55, 0.55))
    P.finish(rng)
    return P


PLANS = {
    "forest_bramble": plan_forest_bramble,
    "broadleaf_undergrowth": plan_broadleaf,
    "coastal_scrub": plan_coastal,
    "overgrown_urban_hedge": plan_hedge,
    "berry_thicket": plan_berry,
    "dry_dead_shrub": plan_dead,
}


# ----------------------------------------------------------------------------------------------- LOD fitting
def wood_tris(stem, lod, sides_by_level, seg):
    n = max(3, int(round(stem.length / seg)) + 1)
    return n, sides_by_level(stem.level) * (2 * n - 3)


def sides_for(lod, sp=None):
    if lod == 0:
        tab = (sp or {}).get("sides0", (4, 3, 3, 3))
        return lambda lv: tab[min(lv, 3)]
    if lod == 1:
        return lambda lv: 4 if lv == 0 else 3
    return lambda lv: 3


def fit(P, sp, lod):
    """Pick stems / cards / extras so the triangle count lands just under the target."""
    target = sp["tris0"] if lod == 0 else LOD_TRIS[lod]
    sides = sides_for(lod, sp)
    seg = sp.get("seg0", LOD_SEG[0]) if lod == 0 else LOD_SEG[lod]
    extras_tris = 0
    wood_budget = sp["wood"][lod] * target
    stems, used = [], 0
    for s in sorted(P.stems, key=lambda s: s.level):          # stable: level, then creation order
        n, t = wood_tris(s, lod, sides, seg)
        if used + t > wood_budget:
            continue
        stems.append((s, n))
        used += t
    inc = {id(s) for s, _ in stems}
    thorns = [(p, d) for p, d, s in P.thorns if id(s) in inc] if lod == 0 else []
    thorns = thorns[:30]
    extras_tris += 3 * len(thorns)
    berries = [p for p, s in P.berries if lod == 0 and id(s) in inc or lod == 1][:12 if lod == 0 else 7]
    extras_tris += 6 * 3 * len(berries) if lod == 0 else 6 * len(berries)
    fan = sp["fan"] if lod == 0 else (min(sp["fan"], 2) if lod == 1 else 1)
    rings = sp.get("rings0", 3) if lod == 0 else LOD_RINGS[lod]
    per_card = fan * 2 * rings
    cand = [c for c in P.cards if lod > 0 or c.stem is None or id(c.stem) in inc]   # LOD0 cards stay on drawn twigs
    n_cards = max(0, int((target - used - extras_tris) // per_card))
    n_cards = min(n_cards, P.max_cards, len(cand))
    cards = sorted(cand, key=lambda c: -c.key)[:n_cards]
    return dict(stems=stems, cards=cards, fan=fan, rings=rings, thorns=thorns, berries=berries,
                wood_used=used, extras=extras_tris, leaves=n_cards * fan,
                tris=used + extras_tris + n_cards * per_card, sides=sides)


def fit_cards(P, sp, lod):
    """Cards mode: wood first (by level), then as many leaf-cluster cards as the budget allows (4 tris LOD0, 2 after)."""
    target = sp["tris0"] if lod == 0 else LOD_TRIS[lod]
    sides = sides_for(lod, sp)
    seg = sp.get("seg0", LOD_SEG[0]) if lod == 0 else LOD_SEG[lod]
    wood_budget = sp["wood"][lod] * target
    stems, used = [], 0
    for s in sorted(P.stems, key=lambda s: s.level):
        n, t = wood_tris(s, lod, sides, seg)
        if used + t > wood_budget:
            continue
        stems.append((s, n))
        used += t
    inc = {id(s) for s, _ in stems}
    thorns = ([(p, d) for p, d, s in P.thorns if id(s) in inc] if lod == 0 else [])[:30]
    berries = [p for p, s in P.berries if s is None or id(s) in inc][:12 if lod == 0 else 7]
    if lod == 2:
        berries = []
    extras = 3 * len(thorns) + (18 if lod == 0 else 6) * len(berries)
    per_card = 4 if lod == 0 else 2
    n_cards = min(len(P.cards), max(0, int((target - used - extras) // per_card)))
    return dict(stems=stems, cards=P.cards[:n_cards], per_card=per_card, thorns=thorns, berries=berries,
                wood_used=used, extras=extras, leaves=n_cards, tris=used + extras + n_cards * per_card, sides=sides)


# ----------------------------------------------------------------------------------------------- geometry
class Mesher:
    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.flut = self.bm.verts.layers.float.new("flut")
        self.lid = self.bm.verts.layers.int.new("lid")
        self.kind = self.bm.verts.layers.int.new("kind")   # 0 wood, 1 leaf, 2 berry
        self.flid = self.bm.faces.layers.int.new("flid")
        self.occ = []                                       # (centre, leaf id) AO occluders
        self.n_leaf = 0

    def vert(self, co, flut=0.0, lid=-1, kind=0):
        v = self.bm.verts.new(co)
        v[self.flut], v[self.lid], v[self.kind] = flut, lid, kind
        return v

    def face(self, verts, mat, uvs=None, lid=-1, flip_to=None):
        if flip_to is not None:
            c = (verts[1].co - verts[0].co).cross(verts[2].co - verts[0].co)
            if c.dot(flip_to) < 0:
                verts = list(reversed(verts))
                if uvs:
                    uvs = list(reversed(uvs))
        f = self.bm.faces.new(verts)
        f.material_index = mat
        f.smooth = True
        f[self.flid] = lid
        if uvs:
            for lp, uv in zip(f.loops, uvs):
                lp[self.uv].uv = uv
        return f

    def tube(self, pts, radii, sides):
        rings, side = [], None
        for i in range(len(pts) - 1):
            tang = pts[i + 1] - pts[i] if i == 0 else pts[i + 1] - pts[i - 1]
            side, up = ortho_frame(tang, side)
            rings.append([self.vert(pts[i] + (side * math.cos(math.tau * k / sides) + up * math.sin(math.tau * k / sides)) * radii[i])
                          for k in range(sides)])
        apex = self.vert(pts[-1])
        arc = [0.0]
        for i in range(1, len(pts)):
            arc.append(arc[-1] + (pts[i] - pts[i - 1]).length)
        for i in range(len(rings) - 1):
            for k in range(sides):
                kn = (k + 1) % sides
                u0, u1 = k / sides, (k + 1) / sides
                self.face([rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]], WOOD,
                          [(u0, arc[i] * 3), (u1, arc[i] * 3), (u1, arc[i + 1] * 3), (u0, arc[i + 1] * 3)])
        for k in range(sides):
            kn = (k + 1) % sides
            self.face([rings[-1][k], rings[-1][kn], apex], WOOD,
                      [(k / sides, arc[-2] * 3), ((k + 1) / sides, arc[-2] * 3), ((k + 0.5) / sides, arc[-1] * 3)])

    def leaf(self, base, a, nhint, L, W, prof, rings, droop, cup, toothed, flmul):
        a = a.normalized()
        n = nhint - a * nhint.dot(a)
        if n.length < 1e-4:
            n = Vector((0, 0, 1)) - a * a.z
            if n.length < 1e-4:
                n = Vector((1, 0, 0))
        n.normalize()
        s = a.cross(n).normalized()
        n = s.cross(a).normalized()
        lid = self.n_leaf
        self.n_leaf += 1
        down = Vector((0, 0, -1))
        vb = self.vert(base, 0.15 * flmul, lid, 1)
        prev = None
        ts = RING_T[rings]
        for k, t in enumerate(ts):
            w = prof(t)
            if toothed:
                w *= (1.0, 0.74, 1.0)[k % 3]
            c = base + a * (L * t) + down * (droop * L * t * t)
            hw = 0.5 * W * w
            lv = self.vert(c - s * hw + n * (cup * hw), (0.25 + 0.7 * t) * flmul, lid, 1)
            rv = self.vert(c + s * hw + n * (cup * hw), (0.25 + 0.7 * t) * flmul, lid, 1)
            ww = 0.5 * prof(t)
            uvl, uvr = (0.5 - ww, t), (0.5 + ww, t)
            if prev is None:
                self.face([vb, lv, rv], LLIGHT, [(0.5, 0.0), uvl, uvr], lid, n)
            else:
                self.face([prev[0], lv, rv, prev[1]], LLIGHT, [prev[2], uvl, uvr, prev[3]], lid, n)
            prev = (lv, rv, uvl, uvr)
        tip = base + a * L + down * (droop * L)
        vt = self.vert(tip, 1.0 * flmul, lid, 1)
        self.face([prev[0], vt, prev[1]], LLIGHT, [prev[2], (0.5, 1.0), prev[3]], lid, n)
        self.occ.append((base + a * (L * 0.5) + down * (droop * L * 0.25), lid))

    def card(self, c, smul, tris, flmul):
        """Leaf-cluster card: V-folded 4-tri strip (LOD0) or flat 2-tri quad; UVs point into one atlas cell."""
        size = c.size * smul
        hs = 0.5 * size
        n, w, h, p = c.nrm, c.wax, c.hax, c.pos
        lid = self.n_leaf
        self.n_leaf += 1
        cu, cv = c.cell % 2, c.cell // 2
        u0, u1 = cu * 0.5 + 0.012, cu * 0.5 + 0.488
        v0, v1 = cv * 0.5 + 0.012, cv * 0.5 + 0.488
        if c.flip:
            u0, u1 = u1, u0
        um = 0.5 * (u0 + u1)
        fb, ft = 0.28 * flmul, 0.95 * flmul
        bl = self.vert(p - w * hs - h * hs, fb, lid, 1)
        br = self.vert(p + w * hs - h * hs, fb, lid, 1)
        tl = self.vert(p - w * hs + h * hs, ft, lid, 1)
        tr = self.vert(p + w * hs + h * hs, ft, lid, 1)
        if tris == 4:
            ridge = n * (0.12 * size)
            bm = self.vert(p - h * hs + ridge, fb, lid, 1)
            tm = self.vert(p + h * hs + ridge, ft, lid, 1)
            self.face([bl, bm, tm], CLUSTER, [(u0, v0), (um, v0), (um, v1)], -1, n)
            self.face([bl, tm, tl], CLUSTER, [(u0, v0), (um, v1), (u0, v1)], -1, n)
            self.face([bm, br, tr], CLUSTER, [(um, v0), (u1, v0), (u1, v1)], -1, n)
            self.face([bm, tr, tm], CLUSTER, [(um, v0), (u1, v1), (um, v1)], -1, n)
        else:
            self.face([bl, br, tr], CLUSTER, [(u0, v0), (u1, v0), (u1, v1)], -1, n)
            self.face([bl, tr, tl], CLUSTER, [(u0, v0), (u1, v1), (u0, v1)], -1, n)
        self.occ.append((Vector(p), lid))

    def thorn(self, p, d):
        t = d.normalized()
        u, v = ortho_frame(t)
        base = [self.vert(p + (u * math.cos(math.tau * k / 3) + v * math.sin(math.tau * k / 3)) * 0.0045) for k in range(3)]
        apex = self.vert(p + d)
        for k in range(3):
            self.face([base[k], base[(k + 1) % 3], apex], WOOD)

    def berry(self, c, r):
        top, bot = self.vert(c + Vector((0, 0, r * 1.05)), 0.0, -1, 2), self.vert(c - Vector((0, 0, r * 1.05)), 0.0, -1, 2)
        eq = [self.vert(c + Vector((math.cos(math.tau * k / 3), math.sin(math.tau * k / 3), 0)) * r, 0.0, -1, 2) for k in range(3)]
        for k in range(3):
            kn = (k + 1) % 3
            self.face([eq[k], eq[kn], top], BERRY)
            self.face([eq[kn], eq[k], bot], BERRY)
        self.occ.append((Vector(c), -2))


def build_mesh(P, sp, lod, name, mats):
    fn = fit_cards if sp["mode"] == "cards" else fit
    F = fn(P, sp, lod)
    f0 = fn(P, sp, 0) if lod else F
    rng = random.Random(sp["seed"] * 7 + lod)
    M = Mesher()
    rmul = LOD_RADIUS_MUL[lod]
    for s, n in F["stems"]:
        pts = resample(s.pts, n)
        radii = [s.radius(i / (n - 1)) * rmul for i in range(n - 1)]
        M.tube(pts, radii, F["sides"](s.level))
    for p, d in F["thorns"]:
        M.thorn(p, d)
    for p in F["berries"]:
        for off in ((0, 0, 0), (0.026, 0.01, 0.012), (-0.012, 0.024, 0.006)):
            if lod == 1 and off != (0, 0, 0):
                continue
            M.berry(Vector(p) + Vector(off), 0.019 if lod == 0 else 0.028)
    scale = 1.0
    if lod:
        scale = max(1.0, min(MAX_LEAF_SCALE, math.sqrt(max(1, f0["leaves"]) / max(1, F["leaves"]))))
        if sp["mode"] == "cards":
            scale = max(1.0, min(2.6, scale))
    if sp["mode"] == "cards":
        for c in F["cards"]:
            M.card(c, scale, F["per_card"], 0.55 + 0.45 * min(1.0, P.rnorm(c.pos)))
        ob = finalize(M, P, sp, name, mats, F)
        ob["cards"] = len(F["cards"])
        return ob
    prof = PROFILES[sp["profile"]]
    for c in F["cards"]:
        out = P.outward(c.pos)
        nh = (out * 0.55 + Vector((0, 0, 0.45))).normalized()
        side = c.dir.cross(Vector((0, 0, 1)))
        if side.length < 1e-3:
            side = Vector((1, 0, 0))
        side.normalize()
        fl = 0.55 + 0.45 * min(1.0, P.rnorm(c.pos))
        fan = F["fan"]
        for j in range(fan):
            th = (j - (fan - 1) / 2.0) * 0.62 + rng.uniform(-0.12, 0.12)
            a = (c.dir * math.cos(th) + side * math.sin(th) + Vector((0, 0, rng.uniform(-0.05, 0.25)))).normalized()
            L = c.size * sp["lscale"] * scale * rng.uniform(0.88, 1.08)
            M.leaf(c.pos + a * 0.01, a, nh, L, L * sp["wratio"], prof, F["rings"], sp["droop"] * rng.uniform(0.7, 1.2),
                   sp["cup"], sp["toothed"] and lod == 0, fl)
    return finalize(M, P, sp, name, mats, F)


def finalize(M, P, sp, name, mats, F):
    bm = M.bm
    bm.verts.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if f[M.flid] < 0 and f.material_index == WOOD])
    verts = list(bm.verts)
    height = max(1e-3, max(v.co.z for v in verts))
    hmax = max(1e-3, max(math.hypot(v.co.x, v.co.y) for v in verts))
    flut = [v[M.flut] for v in verts]
    lids = [v[M.lid] for v in verts]
    kinds = [v[M.kind] for v in verts]
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    face_lid = [f[M.flid] for f in bm.faces]
    bm.free()
    me.update()
    # spherical outward normals on leaves, geometry normals on wood / berries
    normals = []
    up = Vector((0, 0, 0.22))
    for i, v in enumerate(me.vertices):
        if kinds[i] == 1:
            n = (P.outward(v.co) + up).normalized()
        else:
            n = v.normal.copy()
        normals.append(n)
    # AO from leaf occupancy
    kd = kdtree.KDTree(len(M.occ))
    for i, (c, _) in enumerate(M.occ):
        kd.insert(c, i)
    kd.balance()
    R = 0.38
    aok = 0.20 if sp["mode"] == "cards" else 0.42
    ao = []
    for i, v in enumerate(me.vertices):
        occ = 0.0
        for co, idx, dist in kd.find_range(v.co, R):
            if M.occ[idx][1] == lids[i] and lids[i] >= 0:
                continue
            if dist < 0.02:
                continue
            d = (co - v.co) / dist
            cv = d.dot(normals[i])
            if cv > 0.0:
                occ += (1.0 - dist / R) * (0.35 + 0.65 * cv) * aok
        a = max(0.12, min(1.0, 1.0 - occ))
        if v.co.z < 0.30:
            a *= 0.55 + 0.45 * max(0.0, v.co.z) / 0.30
        ao.append(max(0.10, a))
    attr = me.color_attributes.new(name="WindWeights", type="FLOAT_COLOR", domain="POINT")
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = 0
    for i, v in enumerate(me.vertices):
        r = min(1.0, math.hypot(v.co.x, v.co.y) / hmax) ** 1.2
        b = max(0.0, min(1.0, v.co.z / height))
        g = max(0.0, min(1.0, flut[i])) if kinds[i] == 1 else 0.0
        attr.data[i].color = (r, g, b, ao[i])
    keep_idx = [pl.material_index for pl in me.polygons]
    me.materials.clear()
    for slot in SLOT_LIST:
        me.materials.append(mats[slot])
    for pl, mi in zip(me.polygons, keep_idx):
        pl.material_index = mi
    # leaf light / dark by mean AO of the blade
    leaf_ao = {}
    for i, l in enumerate(lids):
        if l >= 0:
            leaf_ao.setdefault(l, []).append(ao[i])
    for pi, poly in enumerate(me.polygons):
        l = face_lid[pi]
        if l >= 0:
            m = sum(leaf_ao[l]) / len(leaf_ao[l])
            h = (l * 2654435761 % 1000) / 1000.0
            poly.material_index = LLIGHT if m + (h - 0.5) * 0.28 > 0.60 else LDARK
        poly.use_smooth = True
    me.normals_split_custom_set_from_vertices([tuple(n) for n in normals])
    me.calc_loop_triangles()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob["tri_budget"] = F["tris"]
    return ob


# ----------------------------------------------------------------------------------------------- leaf-cluster atlas (PIL)
TEX_DIR = OUT_DIR / "textures"
CELL, ATLAS = 512, 1024

LEAF_STYLE = {   # leaf outline, size as a fraction of the cell, leaves per cluster, sprig count, grey range
    "forest_bramble": dict(shape="ovate", toothed=True, size=0.20, ratio=0.60, n=(14, 18), twigs=(4, 5), shade=(0.30, 0.74), spread=(34, 62), seed=11),
    "broadleaf_undergrowth": dict(shape="ovate", toothed=False, size=0.25, ratio=0.66, n=(9, 13), twigs=(3, 4), shade=(0.34, 0.80), spread=(34, 62), seed=12),
    "coastal_scrub": dict(shape="lance", toothed=False, size=0.30, ratio=0.28, n=(15, 20), twigs=(5, 6), shade=(0.32, 0.76), spread=(20, 46), seed=13),
    "overgrown_urban_hedge": dict(shape="elliptic", toothed=False, size=0.16, ratio=0.52, n=(18, 20), twigs=(5, 6), shade=(0.28, 0.72), spread=(30, 58), seed=14),
    "berry_thicket": dict(shape="round", toothed=False, size=0.22, ratio=0.80, n=(11, 15), twigs=(4, 5), shade=(0.34, 0.80), spread=(34, 62), seed=15),
}


def _leaf_poly(p, ang, L, ratio, prof, toothed, curve):
    ax, ay = math.sin(ang), -math.cos(ang)
    nx, ny = math.cos(ang), math.sin(ang)
    N = 18
    left, right, rib = [], [], []
    for i in range(N + 1):
        t = i / N
        w = 0.5 * L * ratio * prof(t)
        if toothed and 0 < i < N:
            w *= 1.0 + 0.17 * (1 if i % 2 else -1)
        cx = p[0] + ax * L * t + nx * curve * L * t * t
        cy = p[1] + ay * L * t + ny * curve * L * t * t
        left.append((cx - nx * w, cy - ny * w))
        right.append((cx + nx * w, cy + ny * w))
        rib.append((cx, cy))
    return left + right[::-1], rib


def draw_cluster(st, rng, S=1024):
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    prof = PROFILES[st["shape"]]
    root = (S * (0.5 + rng.uniform(-0.04, 0.04)), S * 0.95)
    n_tw, n_leaf = rng.randint(*st["twigs"]), rng.randint(*st["n"])
    per = max(1, round(n_leaf / n_tw))
    leaves = []
    inside = lambda x, y: ((x - S * 0.5) / (S * 0.465)) ** 2 + ((y - S * 0.52) / (S * 0.465)) ** 2 <= 1.0
    for k in range(n_tw):
        a0 = math.radians(-56.0 + 112.0 * (k + 0.5) / n_tw + rng.uniform(-8, 8))
        length = S * rng.uniform(0.46, 0.78) * (1.0 - 0.30 * abs(a0) / math.radians(60))
        bend = math.radians(rng.uniform(-22, 22))
        pts, (x, y) = [root], root
        for j in range(1, 13):
            th = a0 + bend * j / 12
            x += math.sin(th) * length / 12
            y -= math.cos(th) * length / 12
            pts.append((x, y))
        d.line(pts, fill=(48, 48, 48, 255), width=max(3, int(S * 0.011)))
        for j in range(per):
            t = 0.30 + 0.70 * (j + rng.random() * 0.6) / per
            idx = min(12, int(t * 12))
            th = a0 + bend * t
            side = 1.0 if j % 2 else -1.0
            leaves.append((pts[idx], th + side * math.radians(rng.uniform(*st["spread"]))))
        leaves.append((pts[-1], a0 + bend + math.radians(rng.uniform(-12, 12))))
    rng.shuffle(leaves)
    leaves = leaves[:n_leaf + n_tw]
    leaves.sort(key=lambda it: -it[0][1])            # lower leaves first: upper ones sit on top
    lo, hi = st["shade"]
    for p, ang in leaves:
        L = st["size"] * S * rng.uniform(0.85, 1.15)
        ax, ay = math.sin(ang), -math.cos(ang)
        if not inside(p[0] + ax * L, p[1] + ay * L):
            L *= 0.55
            if not inside(p[0] + ax * L, p[1] + ay * L):
                continue
        poly, rib = _leaf_poly(p, ang, L, st["ratio"], prof, st["toothed"], rng.uniform(-0.18, 0.18))
        lum = lo + (hi - lo) * (0.55 * rng.random() + 0.45 * (1.0 - p[1] / S))
        v = int(255 * lum)
        d.polygon(poly, fill=(v, v, v, 255))
        d.line(rib[:-1], fill=(int(v * 0.62),) * 3 + (255,), width=max(2, int(S * 0.007)))
    return img


def mode_atlas():
    from PIL import Image, ImageFilter
    import numpy as np
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    for sid, st in LEAF_STYLE.items():
        rng = random.Random(st["seed"] * 101)
        atlas = Image.new("RGBA", (ATLAS, ATLAS), (0, 0, 0, 0))
        for cell in range(4):
            cl = draw_cluster(st, rng).resize((CELL, CELL), Image.LANCZOS)
            atlas.paste(cl, ((cell % 2) * CELL, (cell // 2) * CELL))
        a = np.asarray(atlas, dtype=np.float32) / 255.0
        al, lum = a[..., 3], a[..., 0]
        pre = Image.fromarray((lum * al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(7))
        ab = Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(7))
        fill = np.asarray(pre, dtype=np.float32) / np.maximum(np.asarray(ab, dtype=np.float32), 1.0)
        out_l = np.where(al > 0.5, lum, np.clip(fill, 0.0, 1.0))      # bleed colour under transparent texels (clean mips)
        rgba = np.dstack([out_l, out_l, out_l, al])
        Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), "RGBA").save(TEX_DIR / f"{sid}_leaves.png", optimize=True)
        print(f"ATLAS {sid} {ATLAS}x{ATLAS} coverage {float((al > 0.5).mean()):.2f}", flush=True)


def load_atlas(sid):
    p = TEX_DIR / f"{sid}_leaves.png"
    if not p.exists():
        raise SystemExit(f"missing {p}: run  python tools/P141_Foliage_WaveOne/foliage/build_bushes.py atlas  first")
    img = bpy.data.images.load(str(p))
    img.alpha_mode = "STRAIGHT"
    return img


def set_alpha_cut(m):
    m.use_backface_culling = False
    for attr, val in (("surface_render_method", "DITHERED"), ("blend_method", "HASHED")):
        try:
            setattr(m, attr, val)
        except (AttributeError, TypeError):
            pass


def cluster_material(img, display=False, mask=False):
    """Leaf-cluster material: atlas colour + alpha cut. `display` multiplies the baked AO (vertex alpha); `mask` renders black."""
    m = bpy.data.materials.new("leaf_cluster")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Linear"
    b.inputs["Roughness"].default_value = 0.86
    nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    if mask:
        b.inputs["Base Color"].default_value = (0, 0, 0, 1)
        b.inputs["Roughness"].default_value = 1.0
    elif display:
        at = nt.nodes.new("ShaderNodeAttribute")
        at.attribute_name = "WindWeights"
        madd = nt.nodes.new("ShaderNodeMath")
        madd.operation = "MULTIPLY_ADD"
        madd.inputs[1].default_value = 0.65
        madd.inputs[2].default_value = 0.35
        comb = nt.nodes.new("ShaderNodeCombineColor")
        mul = nt.nodes.new("ShaderNodeVectorMath")
        mul.operation = "MULTIPLY"
        nt.links.new(at.outputs["Alpha"], madd.inputs[0])
        for i in range(3):
            nt.links.new(madd.outputs["Value"], comb.inputs[i])
        nt.links.new(tex.outputs["Color"], mul.inputs[0])
        nt.links.new(comb.outputs["Color"], mul.inputs[1])
        nt.links.new(mul.outputs["Vector"], b.inputs["Base Color"])
    else:
        nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    set_alpha_cut(m)
    return m


def make_materials(img=None, display=False):
    out = {}
    for name, (rgb, rough) in SLOTS.items():
        if name == "leaf_cluster" and img is not None:
            out[name] = cluster_material(img, display)
            continue
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
        b.inputs["Roughness"].default_value = rough
        out[name] = m
    return out


def export_glb(ob, path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(
        filepath=str(path), export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
        export_normals=True, export_texcoords=True, export_vertex_color="ACTIVE",
        export_active_vertex_color_when_no_material=True, export_materials="EXPORT", export_image_format="AUTO",
        export_extras=False, export_cameras=False, export_lights=False, export_animations=False,
        export_skins=False, export_morph=False)
    force_mask(path)


def force_mask(path):
    """The leaf-cluster material is an alpha CUT: rewrite the exporter's BLEND to MASK (cutoff 0.5) so engines sort/shadow it as foliage."""
    import struct
    b = Path(path).read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + n])
    for m in j.get("materials", []):
        if m.get("alphaMode") == "BLEND":
            m["alphaMode"], m["alphaCutoff"] = "MASK", 0.5
    js = json.dumps(j, separators=(",", ":")).encode("utf-8")
    js += b" " * (-len(js) % 4)
    rest = b[20 + n:]
    out = b[:8] + struct.pack("<I", 12 + 8 + len(js) + len(rest)) + struct.pack("<I", len(js)) + b[16:20] + js + rest
    Path(path).write_bytes(out)


def parse_args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    mode = a[0] if a else "build"
    opt = {"only": None, "out": str(OUT_DIR), "tiles": str(TILES)}
    rest = a[1:]
    for k, v in zip(rest[::2], rest[1::2]):
        if k == "--only":
            opt["only"] = v.split(",")
        elif k == "--out":
            opt["out"] = v
        elif k == "--tiles":
            opt["tiles"] = v
    return mode, opt


def new_bush(sid, lod=0, display=True):
    """Build the bush mesh in the current scene. Returns (object, plan)."""
    sp = SPEC[sid]
    img = load_atlas(sid) if sp["mode"] == "cards" else None
    mats = make_materials(img, display)
    P = PLANS[sid](random.Random(sp["seed"]))
    return build_mesh(P, sp, lod, f"{sid}_lod{lod}", mats), P


# ----------------------------------------------------------------------------------------------- build mode
def mode_build(opt):
    out = Path(opt["out"])
    out.mkdir(parents=True, exist_ok=True)
    info = {}
    jf = out / "bushes.json"
    if jf.exists():
        for e in json.loads(jf.read_text(encoding="utf-8")):
            info[e["id"]] = e
    for sid, sp in SPEC.items():
        if opt["only"] and sid not in opt["only"]:
            continue
        t0 = time.time()
        lods, bounds, used, ncards = {}, None, set(), 0
        for lod in (0, 1, 2):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            ob, P = new_bush(sid, lod, display=False)
            fname = f"{sid}.glb" if lod == 0 else f"{sid}_lod{lod}.glb"
            export_glb(ob, out / fname)
            me = ob.data
            tris = len(me.loop_triangles)
            lods[f"lod{lod}"] = {"file": fname, "triangles": tris, "vertices": len(me.vertices)}
            used |= {SLOT_LIST[p.material_index] for p in me.polygons}
            if lod == 0:
                xs = [v.co.x for v in me.vertices]
                ys = [v.co.y for v in me.vertices]
                zs = [v.co.z for v in me.vertices]
                bounds = {"width_m": round(max(xs) - min(xs), 2), "depth_m": round(max(ys) - min(ys), 2),
                          "height_m": round(max(zs), 2), "min_z_m": round(min(zs), 2)}
                ncards = int(ob.get("cards", 0))
        entry = {
            "id": sid, "name": sp["nice"], "target_height_m": sp["height"],
            "lods": lods, "bounds": bounds,
            "slots": [s for s in SLOT_LIST if s in used],
            "collision_capsule": {"radius_m": sp["capsule"], "height_m": round(sp["height"] * 0.6, 2),
                                  "note": "walk-through shrub; use as a slow/trip volume only"},
            "wind_channels": {
                "R": "branch sway radial weight (horizontal distance from root axis / bush radius, ^1.2)",
                "G": "leaf flutter weight (0 on wood, 0.28 card bottom -> 0.95 card top, x outward factor)",
                "B": "height above ground / bush height (root-locked bending)",
                "A": "baked ambient occlusion (card occupancy; 1 open .. 0.1 enclosed)",
            },
            "normals": "leaf vertices carry spherical outward normals (+0.22 up); cards face outward; double-sided",
        }
        if sp["mode"] == "cards":
            entry["leaf_cluster_atlas"] = {
                "file": f"textures/{sid}_leaves.png", "size_px": ATLAS, "cells": "2x2 (512 px), 9-20 small leaves per cluster",
                "alpha": "cut-out (glTF alphaMode MASK, cutoff 0.5), double-sided",
                "card": "V-folded 4-tri strip at LOD0, flat 2-tri quad at LOD1-2; UVMap0 points into one cell",
                "cards_lod0": ncards}
            entry["uv"] = "UVMap0: card -> one atlas cell; wood u around, v = 3 x arclength m"
        else:
            entry["uv"] = "UVMap0 per blade 0..1 (u across, v along); wood u around, v = 3 x arclength m; no texture (geometry leaves)"
        if info.get(sid, {}).get("cover"):
            entry["cover"] = info[sid]["cover"]
        info[sid] = entry
        print(f"BUSH {sid}: LOD0={lods['lod0']['triangles']} LOD1={lods['lod1']['triangles']} "
              f"LOD2={lods['lod2']['triangles']} tris | {bounds['width_m']}x{bounds['depth_m']}x{bounds['height_m']} m "
              f"(target {sp['height']}) cards={ncards} in {time.time() - t0:.1f}s", flush=True)
    ordered = [info[k] for k in SPEC if k in info]
    jf.write_text(json.dumps(ordered, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"BUSHES done: {len(ordered)} species in {out}", flush=True)


# ----------------------------------------------------------------------------------------------- render mode
def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def add_light(name, kind, loc, energy, target, size=3.0, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, kind)
    ld.energy, ld.color = energy, color
    if kind == "AREA":
        ld.size = size
    else:
        ld.angle = math.radians(5)
    ob = bpy.data.objects.new(name, ld)
    ob.location = Vector(loc)
    bpy.context.scene.collection.objects.link(ob)
    look_at(ob, target)


def grey_mat(name, rgb, rough=0.8, emit=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = rough
    if emit is not None:
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (*emit, 1.0)
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return m


def limb(a, b, r, mat, parent=None):
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=r, depth=d.length, location=(a + b) / 2)
    o = bpy.context.active_object
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    o.data.materials.append(mat)
    if parent is not None:
        o.parent = parent
    return o


def sphere(c, r, mat, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=r, location=c)
    o = bpy.context.active_object
    o.data.materials.append(mat)
    if parent is not None:
        o.parent = parent
    return o


def add_figure():
    """Plain 1.75 m standing human stand-in at x = +1.2."""
    mat = grey_mat("figure", (0.30, 0.33, 0.40), 0.7)
    X = 1.2
    limb((X, -0.09, 0.0), (X, -0.09, 0.86), 0.075, mat)
    limb((X, 0.09, 0.0), (X, 0.09, 0.86), 0.075, mat)
    limb((X, 0, 0.86), (X, 0, 1.48), 0.16, mat)
    limb((X, -0.22, 1.42), (X, -0.25, 0.80), 0.045, mat)
    limb((X, 0.22, 1.42), (X, 0.25, 0.80), 0.045, mat)
    sphere((X, 0, 1.64), 0.11, mat)


def add_crouched(y0, mat, parent=None):
    """Crouched figure (1.1 m to the top of the head) facing -y (toward the camera); y0 = its centre line."""
    parts = []
    for sx in (-1.0, 1.0):
        ankle = (sx * 0.10, y0 + 0.05, 0.10)
        knee = (sx * 0.12, y0 - 0.22, 0.50)
        hip = (sx * 0.09, y0 + 0.22, 0.36)
        shoulder = (sx * 0.19, y0 + 0.00, 0.84)
        elbow = (sx * 0.20, y0 - 0.06, 0.62)
        hand = (sx * 0.14, y0 - 0.20, 0.52)
        parts += [limb(ankle, knee, 0.058, mat, parent), limb(knee, hip, 0.080, mat, parent),
                  limb(shoulder, elbow, 0.045, mat, parent), limb(elbow, hand, 0.04, mat, parent)]
    parts.append(limb((0, y0 + 0.22, 0.37), (0, y0, 0.84), 0.15, mat, parent))
    parts.append(sphere((0, y0 - 0.03, 0.98), 0.10, mat, parent))
    return parts


def studio(figure):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.eevee.taa_render_samples = 48
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.20, 0.23, 0.29, 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    sc.world = w
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=14.0, depth=0.2, location=(0, 0, -0.1))
    bpy.context.active_object.data.materials.append(grey_mat("ground", (0.085, 0.088, 0.09), 0.95))
    add_light("sun", "SUN", (5, -7, 9), 3.2, (0, 0, 0.6), color=(1.0, 0.95, 0.88))
    add_light("rim", "AREA", (-5, 6, 4), 900.0, (0, 0, 0.7), size=5, color=(0.7, 0.82, 1.0))
    add_light("fill", "AREA", (4, -1, 1.6), 260.0, (0, 0, 0.7), size=5, color=(0.85, 0.9, 1.0))
    if figure:
        add_figure()


def render_to(path, eye, target, lens, size=(720, 720)):
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cd.clip_end = 100.0
    cam = bpy.data.objects.new("cam", cd)
    cam.location = Vector(eye)
    sc.collection.objects.link(cam)
    sc.camera = cam
    look_at(cam, target)
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)


def debug_material(kind, img=None):
    """Emission view of a vertex channel / normal; with `img` the atlas alpha cuts the cards out."""
    m = bpy.data.materials.new("dbg_" + kind)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    if img is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(tex.outputs["Alpha"], mix.inputs[0])
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(em.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        set_alpha_cut(m)
    else:
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    if kind == "N":
        g = nt.nodes.new("ShaderNodeNewGeometry")
        mad = nt.nodes.new("ShaderNodeVectorMath")
        mad.operation = "MULTIPLY_ADD"
        mad.inputs[1].default_value = (0.5, 0.5, 0.5)
        mad.inputs[2].default_value = (0.5, 0.5, 0.5)
        nt.links.new(g.outputs["Normal"], mad.inputs[0])
        nt.links.new(mad.outputs["Vector"], em.inputs["Color"])
    else:
        at = nt.nodes.new("ShaderNodeAttribute")
        at.attribute_name = "WindWeights"
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        comb = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(at.outputs["Color"], sep.inputs["Color"])
        ch = {"R": "Red", "G": "Green", "B": "Blue"}.get(kind)
        for i in range(3):
            nt.links.new(sep.outputs[ch] if ch else at.outputs["Alpha"], comb.inputs[i])
        nt.links.new(comb.outputs["Color"], em.inputs["Color"])
    return m


def mode_render(opt):
    tiles = Path(opt["tiles"])
    tiles.mkdir(parents=True, exist_ok=True)
    for sid, sp in SPEC.items():
        studio(True)
        ob, P = new_bush(sid, 0, display=True)
        ob.rotation_euler = (0, 0, math.radians(20))
        bpy.context.view_layer.update()
        render_to(tiles / f"{sid}.png", (0.75, -3.7, 1.15), (0.6, 0, 0.84), 40.0)
        print(f"RENDERED {sid}", flush=True)
    sid = "forest_bramble"
    for tag in ("lod0", "lod1", "lod2", "A", "R", "G", "B", "N"):
        studio(False)
        lod = int(tag[3]) if tag.startswith("lod") else 0
        ob, P = new_bush(sid, lod, display=True)
        ob.rotation_euler = (0, 0, math.radians(20))
        if not tag.startswith("lod"):
            img = bpy.data.images[f"{sid}_leaves.png"]
            plain = debug_material(tag)
            for i in range(len(ob.data.materials)):
                ob.data.materials[i] = plain
            ob.data.materials[CLUSTER] = debug_material(tag, img)
        bpy.context.view_layer.update()
        render_to(tiles / f"diag_{tag}.png", (0.4, -4.2, 1.2), (0, 0, 0.66), 46.0)
        print(f"RENDERED diag_{tag}", flush=True)


# ----------------------------------------------------------------------------------------------- cover mode
COVER_AZ = (0.0, 60.0, 120.0)


def cover_scene(sid, az, mask):
    """Bush at the origin, crouched 1.1 m figure just behind it; the whole set is turned by `az` degrees."""
    if mask:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        sc.render.engine = "BLENDER_EEVEE"
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"
        sc.eevee.taa_render_samples = 64
        w = bpy.data.worlds.new("w")
        sc.world = w
        w.use_nodes = True
        w.node_tree.nodes["Background"].inputs["Color"].default_value = (0, 0, 0, 1)
        w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0
    else:
        studio(False)
    sp = SPEC[sid]
    img = load_atlas(sid) if sp["mode"] == "cards" else None
    mats = make_materials(img, display=not mask)
    P = PLANS[sid](random.Random(sp["seed"]))
    ob = build_mesh(P, sp, 0, sid, mats)
    if mask:
        black = grey_mat("black", (0, 0, 0), 1.0, emit=(0, 0, 0))
        for i in range(len(ob.data.materials)):
            ob.data.materials[i] = black
        if img is not None:
            ob.data.materials[CLUSTER] = cluster_material(img, mask=True)
    ob.rotation_euler = (0, 0, math.radians(az))   # the bush turns; figure and camera stay (figure straight behind it)
    bpy.context.view_layer.update()
    ymax = max((ob.matrix_world @ v.co).y for v in ob.data.vertices)
    y0 = ymax + 0.36
    fig = grey_mat("fig", (0.95, 0.42, 0.12), 0.6, emit=(1, 1, 1) if mask else None)
    add_crouched(y0, fig)
    bpy.context.view_layer.update()
    return ob


def mask_sum(path):
    import numpy as np
    img = bpy.data.images.load(str(path))
    arr = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(arr)
    s = float(arr.reshape(-1, 4)[:, 0].sum())
    bpy.data.images.remove(img)
    return s


def mode_cover(opt):
    tiles = Path(opt["tiles"])
    tiles.mkdir(parents=True, exist_ok=True)
    res = {}
    for sid in SPEC:
        hidden = []
        for az in COVER_AZ:
            sums = []
            for hide_bush in (True, False):
                ob = cover_scene(sid, az, mask=True)
                ob.hide_render = hide_bush
                sc = bpy.context.scene
                sc.render.image_settings.file_format = "OPEN_EXR"
                sc.render.image_settings.color_depth = "32"
                p = tiles / "_mask.exr"
                render_to(p, (0, -10.0, 1.6), (0, 0.3, 0.65), 100.0, (1000, 1000))
                sums.append(mask_sum(p))
            hidden.append(round(100.0 * (1.0 - sums[1] / max(sums[0], 1e-6)), 1))
        res[sid] = {"hidden_pct": hidden, "azimuths_deg": list(COVER_AZ),
                    "mean_pct": round(sum(hidden) / len(hidden), 1), "min_pct": min(hidden)}
        cover_scene(sid, 0.0, mask=False)
        render_to(tiles / f"cover_{sid}.png", (0, -10.0, 1.6), (0, 0.3, 0.65), 100.0)
        print(f"COVER {sid}: hidden {hidden} mean {res[sid]['mean_pct']}", flush=True)
    (tiles / "cover.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8", newline="\n")
    (tiles / "_mask.exr").unlink(missing_ok=True)


# ----------------------------------------------------------------------------------------------- compose mode (PIL)
def mode_compose():
    from PIL import Image, ImageDraw, ImageFont
    jf = OUT_DIR / "bushes.json"
    meta = {e["id"]: e for e in json.loads(jf.read_text(encoding="utf-8"))}
    cover = json.loads((TILES / "cover.json").read_text(encoding="utf-8")) if (TILES / "cover.json").exists() else {}
    for sid, c in cover.items():
        if sid in meta:
            meta[sid]["cover"] = {"crouched_figure_m": 1.10, "view_distance_m": 10.0, "figure_gap_behind_bush_m": 0.16,
                                  "hidden_pct_by_azimuth_deg": dict(zip([str(int(a)) for a in c["azimuths_deg"]], c["hidden_pct"])),
                                  "hidden_pct_mean": c["mean_pct"], "hidden_pct_worst": c["min_pct"]}
    if cover:
        jf.write_text(json.dumps([meta[k] for k in SPEC if k in meta], indent=2) + "\n", encoding="utf-8", newline="\n")

    def font(sz):
        for p in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"):
            if Path(p).exists():
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    def grid(tiles, labels, cols, rows, path, title, sub):
        tw, th = tiles[0].size
        pad, hdr, lh = 12, 66, 34
        W = cols * tw + (cols + 1) * pad
        H = hdr + rows * (th + lh) + (rows + 1) * pad
        cv = Image.new("RGB", (W, H), (16, 18, 22))
        d = ImageDraw.Draw(cv)
        d.text((pad, 10), title, fill=(235, 238, 242), font=font(22))
        d.text((pad, 40), sub, fill=(158, 166, 178), font=font(14))
        for i, (im, tx) in enumerate(zip(tiles, labels)):
            r, c = divmod(i, cols)
            x, y = pad + c * (tw + pad), hdr + pad + r * (th + lh + pad)
            cv.paste(im, (x, y))
            d.rectangle([x, y + th, x + tw, y + th + lh], fill=(24, 28, 34))
            d.text((x + 10, y + th + 7), tx, fill=(220, 224, 232), font=font(15))
        path.parent.mkdir(parents=True, exist_ok=True)
        cv.save(path)
        print("SHEET", path)

    tiles, labels = [], []
    for i, (sid, sp) in enumerate(SPEC.items()):
        m = meta[sid]
        l = m["lods"]
        tiles.append(Image.open(TILES / f"{sid}.png").convert("RGB"))
        labels.append(f"{i + 1}. {sp['nice']} · {m['bounds']['height_m']:.2f} m · LOD "
                      f"{l['lod0']['triangles']} / {l['lod1']['triangles']} / {l['lod2']['triangles']} tris")
    grid(tiles, labels, 3, 2, GATED / "bushes_6species_3x2.png",
         "Make Alive · P141 / S051 bushes (grey wave 1, leaf alpha on) · 1.75 m figure at the right of each bush",
         "Leaf-cluster atlas cards (9-20 small leaves each) in a dense crown; vertex colour R sway / G flutter / B height / A AO")
    if cover:
        ct, cl = [], []
        for i, (sid, sp) in enumerate(SPEC.items()):
            c = cover[sid]
            ct.append(Image.open(TILES / f"cover_{sid}.png").convert("RGB"))
            cl.append(f"{i + 1}. {sp['nice']} {meta[sid]['bounds']['height_m']:.2f} m · hidden {c['mean_pct']:.0f}% "
                      f"(front {c['hidden_pct'][0]:.0f}%, worst {c['min_pct']:.0f}%)")
        grid(ct, cl, 3, 2, GATED / "bushes_cover_3x2.png",
             "Make Alive · P141 bushes as cover · crouched 1.1 m figure (orange) 16 cm behind each bush, seen from 10 m",
             "Hidden = share of the figure's pixels covered by the bush; label = mean of 3 view azimuths (0 / 60 / 120 deg)")
    dt, dl = [], []
    names = {"lod0": "LOD0", "lod1": "LOD1", "lod2": "LOD2", "A": "A = baked AO", "R": "R = sway radial",
             "G": "G = leaf flutter", "B": "B = height above ground", "N": "spherical normals (no card seams)"}
    for tag, nm in names.items():
        dt.append(Image.open(TILES / f"diag_{tag}.png").convert("RGB"))
        dl.append(f"forest_bramble · {nm}")
    grid(dt, dl, 4, 2, GATED / "bushes_lod_channels_4x2.png",
         "Make Alive · P141 / S051 bushes · LOD silhouettes and baked vertex channels (forest_bramble)",
         "Top: LOD0 -> LOD1 -> LOD2, AO · Bottom: R, G, B channels, world-space normal colour")
    at, al = [], []
    for sid in LEAF_STYLE:
        im = Image.open(TEX_DIR / f"{sid}_leaves.png").convert("RGBA")
        bg = Image.new("RGBA", im.size, (92, 104, 120, 255))
        bg.alpha_composite(im)
        at.append(bg.convert("RGB").resize((720, 720), Image.LANCZOS))
        al.append(f"{sid}_leaves.png · {ATLAS}x{ATLAS}, 4 clusters")
    at.append(Image.new("RGB", (720, 720), (24, 28, 34)))
    al.append("dry_dead_shrub: geometry leaves, no atlas")
    grid(at, al, 3, 2, GATED / "bushes_atlas_3x2.png", "Make Alive · P141 leaf-cluster atlases (alpha over mid grey)",
         "Each 512 px cell holds one sprig cluster of 9-20 small leaves; transparent texels carry bled colour for clean mips")


if __name__ == "__main__":
    if IN_BLENDER:
        md, op = parse_args()
        {"build": mode_build, "render": mode_render, "cover": mode_cover}[md](op)
    else:
        {"atlas": mode_atlas, "compose": mode_compose}[sys.argv[1] if len(sys.argv) > 1 else "compose"]()
