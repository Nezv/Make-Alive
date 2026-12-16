"""S081: silencers, the pistol laser, and ammo as loot props, built from tools/P253_Weapons_WaveTwo/guns/kit.py (read, never changed).

The game's axes everywhere (x right, y up, z back, forward is -z, metres). Hard edges and flat planes: turned
parts have few sides, bevels are one chamfer.

Origins:
    silencers   the gun's `muzzle` anchor (put the piece there, no rotation); their own `muzzle` anchor is the
                new mouth, where the flash and smoke now come out
    laser       its mount under the P19's rail (LASER_MOUNT in the gun's space); anchor `laser` is the beam's start
    loot props  the bottom centre of the pose they rest in, y up"""
import math

import bmesh
from mathutils import Matrix, Vector

from kit import Gun, Piece, cyl, fillet, lathe, prism, rrect, section

# finishes (linear), the shipped guns' own where they have one
GUNMETAL = (0.12, 0.12, 0.13)
BLUED = (0.09, 0.095, 0.11)
BLACK = (0.028, 0.028, 0.031)
GREY = (0.065, 0.068, 0.072)
OLIVE = (0.06, 0.066, 0.04)
TAN = (0.26, 0.19, 0.105)
BAKELITE = (0.085, 0.026, 0.012)
BARE = (0.52, 0.52, 0.54)
PRIMER = (0.30, 0.27, 0.22)           # a primer's dull nickel: darker than the case, so heads don't read pale
BRASS = (0.62, 0.43, 0.15)
COPPER = (0.55, 0.22, 0.11)
STEELCASE = (0.2, 0.17, 0.09)        # lacquered steel, olive-brass
GREENCASE = (0.13, 0.15, 0.09)
RED = (0.35, 0.018, 0.012)
DARKTIP = (0.025, 0.025, 0.028)
CARD = (0.36, 0.25, 0.13)
CARD_IN = (0.16, 0.11, 0.06)
PAPER = (0.62, 0.55, 0.4)
LENS_RED = (0.5, 0.01, 0.008)


def M(tint=GUNMETAL, bev=0.0008, **kw):
    return dict(slot="metal", tint=tint, bev=bev, seg=1, **kw)


def B(tint=BRASS, bev=0.0, **kw):
    return dict(slot="metal_worn", tint=tint, bev=bev, seg=1, **kw)


def P(tint=BLACK, bev=0.0008, **kw):
    return dict(slot="polymer", tint=tint, bev=bev, seg=1, **kw)


def srgb(hexa):
    """An sRGB hex colour as linear."""
    c = [int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


def box(size, centre, bev=0.0006, slot="metal", tint=GUNMETAL):
    """A sharp box with a one-flat chamfer (12 triangles, 44 with the chamfer)."""
    sx, sy, sz = (v / 2 for v in size)
    cx, cy, cz = centre
    return prism([(cz - sz, cy - sy), (cz + sz, cy - sy), (cz + sz, cy + sy), (cz - sz, cy + sy)], cx - sx, cx + sx,
                 slot=slot, tint=tint, bev=min(bev, min(sx, sy, sz) * 0.6), seg=1)


def cap(x, y, z, r, n, slot="metal_worn", tint=BARE):
    """A flat n-sided disc facing up (n - 2 triangles)."""
    bm = bmesh.new()
    bm.faces.new([bm.verts.new((x + r * math.cos(2 * math.pi * i / n), y, z - r * math.sin(2 * math.pi * i / n)))
                  for i in range(n)])
    return Piece(bm, slot=slot, tint=tint, bev=0)


def tube(x, z, y0, y1, r, n, slot="metal_worn", tint=BRASS):
    """An upright n-sided stub closed at the top only (its foot is hidden): 3n - 2 triangles."""
    bm = bmesh.new()
    ring = lambda y: [bm.verts.new((x + r * math.cos(2 * math.pi * i / n), y, z - r * math.sin(2 * math.pi * i / n)))
                      for i in range(n)]
    a, b = ring(y0), ring(y1)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(b)
    return Piece(bm, slot=slot, tint=tint, bev=0)


def move_all(g, x=0.0, y=0.0, z=0.0):
    for pieces in g.parts.values():
        for p in pieces:
            p.move(x, y, z)


def rot_all(g, axis, angle):
    for pieces in g.parts.values():
        for p in pieces:
            p.rot(axis, angle)


def bounds_of(g):
    lo, hi = [1e9] * 3, [-1e9] * 3
    for pieces in g.parts.values():
        for p in pieces:
            for v in p.bm.verts:
                for i in range(3):
                    lo[i] = min(lo[i], v.co[i])
                    hi[i] = max(hi[i], v.co[i])
    return lo, hi


def rest(g):
    """Puts the prop's bottom centre on the origin. Returns the shift made."""
    lo, hi = bounds_of(g)
    shift = (-(lo[0] + hi[0]) / 2, -lo[1], -(lo[2] + hi[2]) / 2)
    move_all(g, *shift)
    for k, v in list(g.anchors.items()):
        g.anchors[k] = tuple(v[i] + shift[i] for i in range(3))
    return shift


def finish(g, objs):
    """kit marks every narrow face as an edge worn to bare steel; on pieces this small that is most of them, and
    brass and copper come out silver. `g.wear` says how much of it stays (1: as the guns, 0: none)."""
    wear = getattr(g, "wear", 0.0)
    for o in objs:
        if o.type != "MESH":
            continue
        for d in o.data.color_attributes["Col"].data:
            c = d.color
            if c[3] > 0.5:
                d.color = (c[0], c[1], c[2], 0.5 + (c[3] - 0.5) * wear)


# ================================================================== silencers

# sleeve: how far the silencer's back reaches over the gun's muzzle device, behind the muzzle anchor
# hole: the radius of that device (the rear recess clears it) · bore: the bullet's hole · front: length ahead
SILENCERS = {
    "p19":      dict(sleeve=0.0046, hole=0.0, bore=0.0052, front=0.142, r=0.0165),
    "p90":      dict(sleeve=0.036, hole=0.0116, bore=0.0040, front=0.118, r=0.0168),
    "type95":   dict(sleeve=0.045, hole=0.0118, bore=0.0042, front=0.135, r=0.0182),
    "ak47":     dict(sleeve=0.034, hole=0.0108, bore=0.0052, front=0.185, r=0.0205),
    "usas12":   dict(sleeve=0.030, hole=0.0155, bore=0.0105, front=0.200, r=0.0265),
    "spas12":   dict(sleeve=0.025, hole=0.0135, bore=0.0105, front=0.190, r=0.0240),
    "t5000":    dict(sleeve=0.062, hole=0.0176, bore=0.0058, front=0.200, r=0.0250),
    "dragunov": dict(sleeve=0.062, hole=0.0105, bore=0.0052, front=0.185, r=0.0188),
}


def turned(stations, n=16, **kw):
    """A turned part from stations [(forward distance, radius)] (forward = -z); closed on the axis at both ends."""
    pts = [(-f, r) for f, r in stations]
    return lathe(pts, (0, 0, 0), "z", n, **kw)


def can_profile(s, body, front_in=0.007, back_chamfer=0.002):
    """A can's stations from the bottom of the rear recess round the outside to the bottom of the bore:
    `body` is the outside [(forward, radius)], the rear recess and the bore are added at its two ends."""
    back, front = body[0], body[-1]
    out = []
    if s["hole"] > 0:
        hr = (s["hole"] + 0.0004) / math.cos(math.pi / 16)
        deep = 0.004                                   # just past the muzzle anchor
        out += [(deep, 0.0), (deep, hr), (back[0], hr)]
    else:
        out += [(back[0], 0.0)]
    out += body
    out += [(front[0], s["bore"] + 0.0016), (front[0] - 0.0016, s["bore"]), (front[0] - front_in, s["bore"]),
            (front[0] - front_in, 0.0)]
    return out


def groove(f, r, w=0.003, d=0.0012):
    return [(f, r), (f + d, r - d), (f + w - d, r - d), (f + w, r)]


def band_up(f, r, w=0.006, h=0.0012):
    return [(f, r), (f + h, r + h), (f + w - h, r + h), (f + w, r)]


def silencer(gid):
    s = SILENCERS[gid]
    g = Gun(f"sil_{gid}")
    g.wear = 0.35
    r, f1 = s["r"], s["front"]
    f0 = -s["sleeve"]
    if gid == "p19":
        # the reference: a collar, two smooth tubes parted by a ring, a rounded end cap
        # the collar's back sits against the slide's front, as in the reference
        body = [(f0, r - 0.001), (f0 + 0.0014, r + 0.0008), (0.018, r + 0.0008), (0.0192, r - 0.0014),
                (0.021, r - 0.0014), (0.022, r), *groove(0.078, r, 0.006, 0.0016), (f1 - 0.016, r),
                (f1 - 0.0148, r + 0.0008), (f1 - 0.003, r + 0.0008), (f1, r - 0.0022)]
        g.body(turned(can_profile(s, body), **M(BLACK, 0.0)))
    elif gid == "p90":
        # short and stout: a clamp collar over the flash hider, three raised rings
        body = [(f0, r - 0.0012), (f0 + 0.0012, r), (0.006, r), *band_up(0.006, r, 0.006), (0.040, r),
                *band_up(0.040, r, 0.004), (0.070, r), *band_up(0.070, r, 0.004), (f1 - 0.008, r), (f1, r - 0.004)]
        g.body(turned(can_profile(s, body), **M(BLACK, 0.0)))
        g.body(box((0.008, 0.007, 0.018), (0, -r - 0.002, 0.014), 0.0012))       # clamp lug
        g.body(cyl(0.0022, -0.0052, 0.0052, (-r - 0.002, 0.014), "x", 8, **B(BARE)))             # its screw
    elif gid == "type95":
        # a knurled rear nut, a long smooth tube, a stepped nose
        body = [(f0, r - 0.001), (f0 + 0.001, r + 0.001), (-0.006, r + 0.001), (-0.005, r - 0.0015), (0.0, r - 0.0015),
                (0.001, r), *groove(0.030, r), *groove(0.037, r), (f1 - 0.030, r), (f1 - 0.027, r - 0.003),
                (f1 - 0.003, r - 0.003), (f1, r - 0.006)]
        g.body(turned(can_profile(s, body), **M(GREY, 0.0)))
        g.body(turned([(f0 + 0.004, r - 0.0006), (f0 + 0.005, r + 0.002), (-0.012, r + 0.002),
                       (-0.011, r - 0.0006)], closed=True, **M(BLACK, 0.0, tex="knurl")))
    elif gid == "ak47":
        # the long Soviet can: two wide bands, wrench flats at the back, a flat nose
        body = [(f0, r - 0.003), (f0 + 0.003, r - 0.001), (f0 + 0.016, r - 0.001), (f0 + 0.018, r),
                (0.020, r), *band_up(0.020, r, 0.012, 0.0014), (0.112, r), *band_up(0.112, r, 0.012, 0.0014),
                (f1 - 0.024, r), (f1 - 0.022, r - 0.0016), (f1 - 0.004, r - 0.0016), (f1, r - 0.0055)]
        g.body(turned(can_profile(s, body), **M(BLUED, 0.0)))
        for side in (-1, 1):
            g.body(box((0.003, 0.02, 0.016), (side * (r - 0.0014), 0, -(f0 + 0.009))))
    elif gid == "usas12":
        # a squared shotgun can in three modules, held by two rods
        def sq(f_a, f_b, h, tint, c):
            pts = [(-h + c, -h), (h - c, -h), (h, -h + c), (h, h - c), (h - c, h), (-h + c, h), (-h, h - c),
                   (-h, -h + c)]
            return section(pts, -f_b, -f_a, **M(tint, 0.0008))

        hr = (s["hole"] + 0.0004) / math.cos(math.pi / 16)
        rear = sq(f0, 0.014, r - 0.001, GREY, 0.007)
        rear.cut(cyl(hr, -0.004, -f0 + 0.01, (0, 0), n=16))
        g.body(rear)
        cuts = [0.016, 0.076, 0.078, 0.138, 0.140, f1]
        for k in range(3):
            a, b = cuts[2 * k], cuts[2 * k + 1]
            mod = sq(a, b, r - 0.001, BLACK, 0.007)
            if k == 2:
                mod.cut(cyl(s["bore"] + 0.001, -f1 - 0.01, -f1 + 0.014, (0, 0), n=14))
            g.body(mod)
        for a in (0.015, 0.077, 0.139):
            g.body(sq(a - 0.0015, a + 0.0015, r - 0.004, GUNMETAL, 0.006))
        for x in (-1, 1):
            for y in (-1, 1):
                g.body(cyl(0.0024, -f1 - 0.0012, -f1 + 0.003, (x * (r - 0.0085), y * (r - 0.0085)), n=8, **B(BARE)))
    elif gid == "spas12":
        # round, in four ribbed segments, slim enough to clear the tube magazine's cap
        body = [(f0, r - 0.0025), (f0 + 0.0025, r - 0.0004)]
        for k in range(4):
            a = 0.004 + k * 0.045
            body += [(a, r - 0.0004), *groove(a + 0.004, r - 0.0004, 0.005, 0.0022)]
        body += [(f1 - 0.006, r - 0.0004), (f1, r - 0.005)]
        g.body(turned(can_profile(s, body, front_in=0.012), **M(GREY, 0.0)))
        g.body(turned([(f1 - 0.0002, s["bore"] + 0.0018), (f1 + 0.0012, s["bore"] + 0.003),
                       (f1 + 0.0012, r - 0.007), (f1 - 0.0002, r - 0.006)], closed=True, **M(BLACK, 0.0)))
    elif gid == "t5000":
        # the big .338 can in the rifle's olive: fluted back half, black end cap and rear collar
        body = [(f0, r - 0.002), (f0 + 0.002, r), (0.004, r), (0.006, r - 0.0018), (0.008, r), (f1 - 0.022, r),
                (f1 - 0.020, r - 0.0015), (f1 - 0.004, r - 0.0015), (f1, r - 0.006)]
        g.body(turned(can_profile(s, body, front_in=0.012), **M(OLIVE, 0.0)))
        for k in range(8):
            a = k * math.pi / 4 + math.pi / 8
            g.body(box((0.005, 0.0022, 0.07), (0, r - 0.0004, -0.047), 0.0006, tint=BLACK).rot("Z", a))
        g.body(turned([(f1 - 0.019, r - 0.002), (f1 - 0.018, r + 0.0004), (f1 - 0.006, r + 0.0004),
                       (f1 - 0.005, r - 0.002)], closed=True, **M(BLACK, 0.0)))
    elif gid == "dragunov":
        # slim and long: a rear collar, evenly spaced thin grooves, a tapered nose
        body = [(f0, r - 0.0015), (f0 + 0.0015, r + 0.001), (f0 + 0.018, r + 0.001), (f0 + 0.020, r - 0.0004)]
        for a in (0.0, 0.05, 0.10):
            body += [*groove(a + 0.018, r - 0.0004, 0.004, 0.0014)]
        body += [(f1 - 0.020, r - 0.0004), (f1 - 0.004, r - 0.005), (f1, r - 0.007)]
        g.body(turned(can_profile(s, body), **M(BLUED, 0.0)))
    mouth = f1 + (0.0012 if gid == "spas12" else 0.0)
    g.anchor(muzzle=(0, 0, -mouth))
    return g


# ================================================================== the pistol laser

# under the P19 frame's rail (y 0.0118, z -0.134..-0.086), in the gun's space
LASER_MOUNT = (0.0, 0.0118, -0.108)


def laser():
    """The reference's module under the dust cover: a rail clamp, a stepped emitter tube with a collar and a red
    lens, a lower block that reaches back to a paddle switch by the trigger guard."""
    g = Gun("laser_p19")
    g.wear = 0.2
    yc = -0.0125                                       # the emitter's axis, below the rail
    # clamp on the rail: two jaws under a floor, and a cross screw
    g.body(box((0.0246, 0.0036, 0.036), (0, -0.0019, 0.002), 0.0008, "polymer", BLACK))
    for s in (-1, 1):
        g.body(box((0.0014, 0.0054, 0.036), (s * 0.01155, 0.0012, 0.002), 0.0005, "polymer", BLACK))
    g.body(cyl(0.0027, -0.0136, 0.0136, (-0.0030, -0.006), "x", 8, **B(BARE)))
    # the housing: a faceted block tapering to the back
    g.body(prism([(-0.024, -0.0032), (-0.024, -0.0215), (0.006, -0.0215), (0.016, -0.017), (0.024, -0.009),
                  (0.022, -0.0032)], -0.0095, 0.0095, **P(BLACK, 0.0016)))
    # emitter tube out front: a collar round the lens bore, then the step into the housing
    g.body(lathe([(-0.040, 0.0046), (-0.040, 0.0074), (-0.0385, 0.0088), (-0.032, 0.0088), (-0.031, 0.007),
                  (-0.022, 0.007), (-0.022, 0.0046)], (0, yc, 0), "z", 14, closed=True, **M(GUNMETAL, 0.0)))
    g.body(lathe([(-0.0378, 0.0), (-0.0368, 0.0045), (-0.036, 0.0045), (-0.036, 0.0)], (0, yc, 0), "z", 14,
                 slot="glass", tint=LENS_RED, bev=0))
    # the lower block reaching back towards the trigger guard, where the thumb switch is
    g.body(prism([(0.008, -0.0215), (0.030, -0.019), (0.030, -0.0145), (0.020, -0.012), (0.008, -0.012)],
                 -0.0062, 0.0062, **P(BLACK, 0.0012)))
    # side screws, a switch paddle each side
    for s in (-1, 1):
        g.body(cyl(0.0024, min(s * 0.0093, s * 0.0108), max(s * 0.0093, s * 0.0108), (-0.013, -0.012), "x", 8,
                   **B(BARE)))
        g.body(prism([(0.019, -0.0125), (0.029, -0.0145), (0.029, -0.0185), (0.019, -0.0185)],
                     min(s * 0.0056, s * 0.0082), max(s * 0.0056, s * 0.0082), **P(GREY, 0.0005)))
    g.anchor(laser=(0, yc, -0.040))
    return g


# ================================================================== ammunition

# per calibre, millimetres: case length, overall length, rim, base, shoulder diameter and where it ends,
# neck diameter and where it starts, bullet diameter. `box` and `stripe` are the first game's.
CALIBRES = {
    "9x19":    dict(label="9 mm", case=19.15, oal=29.7, rim=9.96, base=9.93, sh=None, neck=9.65, bullet=9.0,
                    nose="round", casing=BRASS, jacket=COPPER, box=15, stripe="e0c040", guns=["p19"]),
    "57x28":   dict(label="5.7", case=28.9, oal=40.5, rim=7.8, base=7.95, sh=(22.4, 7.9), neck=6.4, bullet=5.7,
                    nose="point", casing=GREENCASE, jacket=COPPER, tip=(0.05, 0.1, 0.3), box=50, stripe="4080e0",
                    guns=["p90"]),
    "58x42":   dict(label="5.8", case=42.2, oal=58.0, rim=10.4, base=10.45, sh=(31.5, 9.6), neck=6.7, bullet=6.0,
                    nose="point", casing=GREENCASE, jacket=COPPER, box=30, stripe="30b0a0", guns=["type95"]),
    "762x39":  dict(label="7.62", case=38.7, oal=56.0, rim=11.35, base=11.35, sh=(30.5, 10.1), neck=8.6,
                    bullet=7.9, nose="point", casing=STEELCASE, jacket=COPPER, box=30, stripe="d04030",
                    guns=["ak47"]),
    "9x39":    dict(label="9x39", case=38.8, oal=56.0, rim=11.35, base=11.35, sh=(31.5, 10.6), neck=9.9,
                    bullet=9.25, nose="long", casing=STEELCASE, jacket=COPPER, tip=DARKTIP, box=20,
                    stripe="9050c0", guns=["asval"]),
    "12ga":    dict(label="12 gauge", case=16.0, oal=62.0, rim=22.4, base=20.6, hull=20.2, nose="shell",
                    casing=BRASS, jacket=RED, box=8, stripe="f08020", guns=["usas12", "spas12"]),
    "338":     dict(label=".338", case=69.2, oal=93.5, rim=14.9, base=14.9, sh=(54.0, 13.8), neck=9.4, bullet=8.6,
                    nose="boat", casing=BRASS, jacket=COPPER, box=5, stripe="e8e8e8", guns=["t5000"]),
    "762x54r": dict(label="7.62R", case=53.7, oal=77.2, rim=14.4, base=12.4, sh=(40.0, 11.6), neck=8.5,
                    bullet=7.9, nose="point", casing=STEELCASE, jacket=COPPER, box=10, stripe="50b040",
                    guns=["dragunov"], rimmed=True),
}


def round_stations(c, simple=False):
    """(case stations, bullet stations, tip stations) as [(distance from the base, radius)], metres.
    simple: without the rim's groove, for the handful."""
    k = 0.0005                                          # mm diameter -> m radius
    if c["nose"] == "shell":
        case = [(0, 0), (0, c["rim"] * k - 0.0006), (0.0006, c["rim"] * k), (0.0022, c["rim"] * k),
                (0.0022, c["base"] * k), (c["case"] * 0.001, c["base"] * k), (c["case"] * 0.001, 0)]
        L, h = c["oal"] * 0.001, c["hull"] * k
        hull = [(0.0158, 0), (0.0158, h), (L - 0.003, h), (L, h - 0.0022), (L, h - 0.0045), (L - 0.0016, 0)]
        return case, hull, None
    rim, base, cl, oal = c["rim"] * k, c["base"] * k, c["case"] * 0.001, c["oal"] * 0.001
    neck, br = c["neck"] * k, c["bullet"] * k
    t = 0.0016 if c.get("rimmed") else 0.0012
    inner = min(rim, base) - 0.0008
    case = [(0, 0), (0, rim - 0.0004), (0.0004, rim), (t, rim), (t + 0.0003, inner), (t + 0.0016, inner),
            (t + 0.0024, base)]
    if simple:
        case = [(0, 0), (0, rim), (t, rim), (t + 0.0005, inner)]
    if c.get("sh"):
        s_at, s_d = c["sh"]
        s_at *= 0.001
        neck_at = s_at + (s_d * k - neck) * 1.5
        case += [(s_at, s_d * k), (neck_at, neck), (cl, neck)]
    else:
        case += [(cl, neck)]
    case += [(cl, 0)]
    lo, run = cl - 0.002, oal - cl
    top = None
    if c["nose"] == "round":
        bul = [(lo, 0), (lo, br), (cl + run * 0.28, br), (cl + run * 0.62, br * 0.87), (cl + run * 0.87, br * 0.58),
               (oal, br * 0.22), (oal, 0)]
    else:
        shank = {"point": 0.12, "long": 0.2, "boat": 0.12}[c["nose"]]
        a = cl + run * shank
        ogive = [(a, br), (a + (oal - a) * 0.45, br * 0.8), (a + (oal - a) * 0.78, br * 0.48),
                 (oal, br * (0.1 if c["nose"] != "long" else 0.2))]
        if c.get("tip"):
            cut = ogive[2]
            bul = [(lo, 0), (lo, br), *ogive[:3], (cut[0], 0)]
            top = [(cut[0], 0), cut, ogive[3], (ogive[3][0], 0)]
        else:
            bul = [(lo, 0), (lo, br), *ogive, (oal, 0)]
    return case, bul, top


def cartridge(cal, n=10, base_ring=True, simple=False):
    """One round standing on its base at the origin (+y up). Returns its pieces."""
    c = CALIBRES[cal]
    case, bul, top = round_stations(c, simple)

    def up(st, **kw):
        return lathe(st, (0, 0, 0), "y", n, **kw)

    out = [up(case, **B(c["casing"]))]
    if c["nose"] == "shell":
        out.append(up(bul, **P(c["jacket"], 0.0)))
    else:
        out.append(up(bul, **B(c["jacket"])))
    if top:
        out.append(up(top, **B(c["tip"])))
    if base_ring:
        r = c["rim"] * 0.0005                           # the primer, a flat disc facing back
        out.append(cap(0, 0.00025, 0, r * 0.34, 6).transform(Matrix.Rotation(math.pi, 4, "X")))
    return out


def lie(piece, x, z, yaw, radius, roll=0.0):
    """A standing round laid on its side: its base at (x, z), pointing by yaw (0: -z), resting at height radius."""
    piece.rot("Y", roll).rot("X", -math.pi / 2).rot("Y", yaw)
    return piece.move(x, radius, z)


def round_radius(cal):
    c = CALIBRES[cal]
    return max(c["rim"], c["base"]) * 0.0005


def round_prop(cal):
    g = Gun(f"round_{cal}")
    r = round_radius(cal)
    for p in cartridge(cal, n=12):
        g.body(lie(p, 0, CALIBRES[cal]["oal"] * 0.0005, 0.0, r))
    rest(g)
    return g


# where the loose rounds fall: (x, z, yaw degrees), x and z in rounds' lengths
SCATTER = [(-0.55, 0.40, -12), (-0.14, 0.52, 14), (0.34, 0.30, 52), (0.50, -0.42, 168), (-0.36, -0.50, 100),
           (0.10, -0.16, -68)]


def loose_prop(cal):
    """A small handful lying on the floor: five or six rounds."""
    c = CALIBRES[cal]
    g = Gun(f"loose_{cal}")
    L = c["oal"] * 0.001
    count = 4 if cal == "12ga" else 6
    r = round_radius(cal)
    n = 8
    for i in range(count):
        x, z, yaw = SCATTER[i]
        a = math.radians(yaw)
        cx, cz = x * L * 1.5, z * L * 1.5
        bx, bz = cx + math.sin(a) * L / 2, cz + math.cos(a) * L / 2
        for p in cartridge(cal, n=n, simple=True):
            g.body(lie(p, bx, bz, a, r))
    rest(g)
    return g


# box layout: columns x rows of rounds standing base up
GRID = {"9x19": (5, 3), "57x28": (10, 5), "58x42": (6, 5), "762x39": (6, 5), "9x39": (5, 4), "12ga": (4, 2),
        "338": (5, 1), "762x54r": (5, 2)}


def head(cal, x, y, z, n, rim_step):
    """What shows of a round standing nose down in its carton: the case head and primer, a stub of the case."""
    c = CALIBRES[cal]
    r = c["rim"] * 0.0005
    stub = 0.012 if cal != "12ga" else 0.014
    out = []
    if rim_step:
        out.append(tube(x, z, y - stub, y - 0.0016, r * 0.9, n, tint=c["casing"] if cal != "12ga" else RED,
                        slot="metal_worn" if cal != "12ga" else "polymer"))
        out.append(tube(x, z, y - 0.0018, y, r, n, tint=c["casing"], slot="polymer"))
    else:
        out.append(tube(x, z, y - stub, y, r, n, tint=c["casing"], slot="polymer"))
    out.append(cap(x, y + 0.0003, z, r * 0.36, n if rim_step else 6, tint=PRIMER if cal != "12ga" else COPPER))
    return out


def silhouette(cal, cx, cy, z, length):
    """The calibre's round as a flat dark shape on a label, lying along x, `length` long (pictogram, no words)."""
    c = CALIBRES[cal]
    case, bul, top = round_stations(c)
    prof = case[1:-1] + [q for q in bul[1:-1] if q[0] > case[-1][0]] + (top[1:-1] if top else [])
    if c["nose"] == "shell":
        prof = case[1:-1] + bul[2:-1]
    scale = length / (c["oal"] * 0.001)
    up = [(cx - length / 2 + d * scale, cy + r * scale) for d, r in prof]
    down = [(a, 2 * cy - b) for a, b in reversed(up)]
    pts = up + down
    clean = [pts[0]]
    for p in pts[1:]:
        if abs(p[0] - clean[-1][0]) > 1e-5 or abs(p[1] - clean[-1][1]) > 1e-5:
            clean.append(p)
    from kit import _extrude
    bm = _extrude([Vector(p) for p in clean], lambda a, b, d: (a, b, d), z, z + 0.0006)
    return Piece(bm, slot="polymer", tint=DARKTIP, bev=0)


def box_prop(cal):
    """An open carton: the rounds standing nose down in it (heads showing), the lid hinged back, a stripe in the
    game's colour for the calibre, and the round's shape on a paper label."""
    c = CALIBRES[cal]
    g = Gun(f"box_{cal}")
    cols, rows = GRID[cal]
    pitch = c["rim"] * 0.001 + (0.0012 if cal != "338" else 0.004)
    wall = 0.0014
    W, D = cols * pitch + 2 * wall + 0.002, rows * pitch + 2 * wall + 0.002
    H = c["oal"] * 0.001 + 0.004
    if cal == "338":
        D = rows * pitch + 0.016
    stripe = srgb(c["stripe"])

    def slab(x0, x1, y0, y1, z0, z1, tint, bev=0.0004):
        return box((x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), bev, "polymer", tint)

    hw, hd = W / 2, D / 2
    g.body(slab(-hw, hw, 0, wall, -hd, hd, CARD))
    g.body(slab(-hw, hw, 0, H, hd - wall, hd, CARD))
    g.body(slab(-hw, hw, 0, H, -hd, -hd + wall, CARD))
    g.body(slab(-hw, -hw + wall, 0, H, -hd + wall, hd - wall, CARD))
    g.body(slab(hw - wall, hw, 0, H, -hd + wall, hd - wall, CARD))
    # the dark tray the rounds stand in, a little below the rim
    g.body(slab(-hw + wall, hw - wall, H - 0.009, H - 0.0075, -hd + wall, hd - wall, CARD_IN, 0))
    # stripe all round
    sy0, sy1, o = H * 0.62, H * 0.84, 0.0004
    for z in (-hd - o, hd):
        g.body(slab(-hw - o, hw + o, sy0, sy1, z, z + o, stripe, 0))
    for x in (-hw - o, hw):
        g.body(slab(x, x + o, sy0, sy1, -hd, hd, stripe, 0))
    # label on the front (+z) with the round's shape
    lw = min(W * 0.86, 0.075)
    lh = min(H * 0.44, 0.024)
    ly = H * 0.32
    g.body(slab(-lw / 2, lw / 2, ly - lh / 2, ly + lh / 2, hd, hd + 0.0005, PAPER, 0))
    c_len = min(lw * 0.82, lh * 0.8 * c["oal"] / c["rim"])
    g.body(silhouette(cal, 0, ly, hd + 0.0005, c_len))
    # the lid, hinged at the back, open
    lid = [slab(-hw - 0.0006, hw + 0.0006, H, H + wall, -hd - 0.0006, hd + 0.0006, CARD),
           slab(-hw - 0.0006, hw + 0.0006, H - 0.008, H, hd - 0.0008 + 0.0006, hd + 0.0006 + 0.0008, CARD),
           slab(-hw * 0.9, hw * 0.9, H - 0.0006, H, -hd * 0.88, hd * 0.88, stripe, 0)]
    for p in lid:
        g.body(p.rot("X", -math.radians(112), (0, H, -hd - 0.0006)))
    count = cols * rows
    n = 6 if count > 30 else 8 if count > 16 else 10
    x0, z0 = -(cols - 1) * pitch / 2, -(rows - 1) * pitch / 2
    for i in range(cols):
        for j in range(rows):
            for p in head(cal, x0 + i * pitch, H - 0.0022, z0 + j * pitch, n, count <= 16):
                g.body(p)
    rest(g)
    return g


# ------------------------------------------------------------------ magazines

def plate_at(spine, half, w, tint, slot):
    """A floor plate across the low end of a curved magazine's spine."""
    a, b = spine[-2], spine[-1]
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    n = (-t[1], t[0])
    hw = half + 0.0022
    c0 = (b[0] - t[0] * 0.004, b[1] - t[1] * 0.004)
    c1 = (b[0] + t[0] * 0.005, b[1] + t[1] * 0.005)
    pts = [(c0[0] + n[0] * hw, c0[1] + n[1] * hw), (c1[0] + n[0] * hw, c1[1] + n[1] * hw),
           (c1[0] - n[0] * hw, c1[1] - n[1] * hw), (c0[0] - n[0] * hw, c0[1] - n[1] * hw)]
    return prism(pts, -w / 2 - 0.0013, w / 2 + 0.0013, slot=slot, tint=tint, bev=0.0012, seg=1)


def top_round(g, cal, at_y, at_z, x=0.0):
    """The round showing in the lips: lying along the barrel (-z), its middle at (x, at_y, at_z)."""
    L = CALIBRES[cal]["oal"] * 0.001
    for p in cartridge(cal, n=8, base_ring=False):
        p.rot("X", -math.pi / 2)
        g.mag(p.move(x, at_y, at_z + L / 2))


def lips(g, z0, z1, y, w, tint, slot):
    for s in (-1, 1):
        g.mag(prism([(z0, y - 0.002), (z0 + 0.004, y + 0.0035), (z1 - 0.004, y + 0.0035), (z1, y - 0.002)],
                    min(s * w * 0.5, s * w * 0.28), max(s * w * 0.5, s * w * 0.28), slot=slot, tint=tint, bev=0.0004,
                    seg=1))


def curved(g, p0, p1, p2, half, w, tint, slot, ribs=1, n=7):
    """A curved box magazine along a side-view spine, with `ribs` raised flats on each side."""
    from kit import band
    spine = []
    for i in range(n + 1):
        t = i / n
        a, b, c = (1 - t) ** 2, 2 * (1 - t) * t, t * t
        spine.append((a * p0[0] + b * p1[0] + c * p2[0], a * p0[1] + b * p1[1] + c * p2[1]))
    g.mag(prism(band(spine, half), -w / 2, w / 2, slot=slot, tint=tint, bev=0.0016, seg=1))
    inner = spine[1:-1]
    for s in (-1, 1):
        for k in range(ribs):
            off = 0.0 if ribs == 1 else (k - (ribs - 1) / 2) * half * 0.9
            sp = []
            for i, p in enumerate(inner):
                a, b = inner[max(i - 1, 0)], inner[min(i + 1, len(inner) - 1)]
                L = math.hypot(b[0] - a[0], b[1] - a[1])
                nz, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
                sp.append((p[0] + nz * off, p[1] + ny * off))
            rh = half * (0.5 if ribs == 1 else 0.2)
            g.mag(prism(band(sp, rh), min(s * (w / 2 - 0.0004), s * (w / 2 + 0.0012)),
                        max(s * (w / 2 - 0.0004), s * (w / 2 + 0.0012)), slot=slot, tint=tint, bev=0.0006, seg=1))
    g.mag(plate_at(spine, half, w, tint, slot))


def straight(g, pts, w, tint, slot, plate=None, plate_w=None, ribs=()):
    g.mag(prism(pts, -w / 2, w / 2, slot=slot, tint=tint, bev=0.0015, seg=1))
    for y, z0, z1 in ribs:
        g.mag(box((w + 0.002, 0.004, z1 - z0), (0, y, (z0 + z1) / 2), 0.0008, slot, tint))
    if plate:
        pw = plate_w or w + 0.003
        g.mag(prism(plate, -pw / 2, pw / 2, slot="polymer", tint=GREY, bev=0.0014, seg=1))


# the shipped guns' magazines (tools/P253_Weapons_WaveTwo/guns/models.py): the same side views, in the gun's own space
def mag_body(gid):
    g = Gun(f"mag_{gid}")
    g.wear = 0.25
    if gid == "p19":
        straight(g, [(-0.003, 0.034), (0.032, 0.034), (0.052, -0.096), (0.013, -0.096)], 0.0216, BLUED, "metal",
                 plate=[(0.009, -0.095), (0.058, -0.095), (0.062, -0.102), (0.058, -0.108), (0.008, -0.108),
                        (0.005, -0.1)], plate_w=0.0316)
        for k in range(5):                              # witness holes, both sides
            y = 0.0 - k * 0.018
            for s in (-1, 1):
                g.mag(cyl(0.0022, min(s * 0.0104, s * 0.0112), max(s * 0.0104, s * 0.0112),
                          (y, 0.027 - y * 0.155), "x", 8, **M(DARKTIP, 0.0)))
        lips(g, -0.002, 0.03, 0.034, 0.0216, BLUED, "metal")
        top_round(g, "9x19", 0.0372, 0.0135)
    elif gid == "p90":
        g.mag(section(fillet(rrect(0.05, 0.026, 0.006, 0, 0.0715), quarter=2), -0.068, 0.212, **P(TAN, 0.002)))
        g.mag(section(fillet(rrect(0.052, 0.028, 0.006, 0, 0.0715), quarter=2), -0.078, -0.064, **P(GREY, 0.0015)))
        g.mag(section(fillet(rrect(0.051, 0.03, 0.007, 0, 0.0715), quarter=2), 0.2, 0.222, **P(GREY, 0.002)))
        # the window's rounds, lying across, seen from above (the P90 carries them sideways)
        for k in range(14):
            z = -0.052 + k * 0.0152
            g.mag(lathe([(-0.019, 0.0), (-0.019, 0.0038), (0.006, 0.0038), (0.009, 0.0028), (0.012, 0.0027),
                         (0.021, 0.0006), (0.021, 0.0)], (0, 0.0842, z), "x", 6, **B(GREENCASE)))
        for s in (-1, 1):
            g.mag(box((0.003, 0.0016, 0.23), (s * 0.0222, 0.0852, 0.07), 0.0, "polymer", TAN))
        g.mag(box((0.03, 0.012, 0.02), (0, 0.056, -0.066), 0.0015, "polymer", GREY))     # the feed turret
    elif gid == "type95":
        curved(g, (0.165, -0.012), (0.172, -0.1), (0.142, -0.19), 0.026, 0.0255, GREY, "polymer", ribs=1)
        lips(g, 0.142, 0.188, -0.012, 0.0255, GREY, "polymer")
        top_round(g, "58x42", -0.0095, 0.165)
    elif gid == "ak47":
        curved(g, (-0.058, -0.004), (-0.064, -0.11), (-0.13, -0.198), 0.028, 0.025, BAKELITE, "polymer", ribs=2)
        g.mag(box((0.016, 0.008, 0.01), (0, -0.003, -0.087), 0.0012, "polymer", BAKELITE))
        lips(g, -0.083, -0.033, -0.004, 0.025, BAKELITE, "polymer")
        top_round(g, "762x39", -0.0012, -0.058)
    elif gid == "asval":
        curved(g, (-0.032, -0.004), (-0.036, -0.075), (-0.062, -0.135), 0.024, 0.0245, GREY, "polymer", ribs=1)
        lips(g, -0.054, -0.01, -0.004, 0.0245, GREY, "polymer")
        top_round(g, "9x39", -0.0012, -0.032)
    elif gid == "usas12":
        straight(g, [(-0.088, -0.01), (-0.094, -0.208), (-0.006, -0.212), (-0.01, -0.01)], 0.042, GUNMETAL, "metal",
                 plate=[(-0.098, -0.205), (-0.098, -0.222), (-0.002, -0.226), (-0.002, -0.209)],
                 ribs=[(-0.08, -0.096, -0.004), (-0.15, -0.098, -0.004)])
        lips(g, -0.084, -0.014, -0.01, 0.042, GUNMETAL, "metal")
        # the top shell
        for p in cartridge("12ga", n=10, base_ring=False):
            p.rot("X", -math.pi / 2)
            g.mag(p.move(0, -0.0145, -0.018))
    elif gid == "t5000":
        straight(g, [(-0.016, -0.018), (-0.019, -0.09), (0.058, -0.09), (0.055, -0.018)], 0.03, GUNMETAL, "metal",
                 plate=[(-0.021, -0.088), (-0.021, -0.096), (0.06, -0.096), (0.06, -0.088)],
                 ribs=[(-0.045, -0.012, 0.05), (-0.065, -0.013, 0.05)])
        lips(g, -0.014, 0.053, -0.018, 0.03, GUNMETAL, "metal")
        # the .338's case is longer than the shipped magazine: shown a touch short, inside it
        for p in cartridge("338", n=10, base_ring=False):
            p.rot("X", -math.pi / 2)
            p.transform(Matrix.Diagonal((0.8, 0.8, 0.78, 1.0)))
            g.mag(p.move(0, -0.0135, 0.054))
    elif gid == "dragunov":
        curved(g, (-0.045, -0.006), (-0.049, -0.07), (-0.066, -0.118), 0.034, 0.027, GUNMETAL, "metal", ribs=2)
        lips(g, -0.075, -0.015, -0.006, 0.027, GUNMETAL, "metal")
        top_round(g, "762x54r", -0.0028, -0.046)
    return g


MAGS = ["p19", "p90", "type95", "ak47", "asval", "usas12", "t5000", "dragunov"]    # spas12: a tube, no magazine
MAG_CAL = {g: cal for cal, c in CALIBRES.items() for g in c["guns"] if g in MAGS}


def mag_prop(gid):
    """The magazine lying flat, as loot (on its side, the gun's +x up; the P90's as it sits). g.in_gun: the shift and roll that put it back."""
    g = mag_body(gid)
    roll = 0.0 if gid == "p90" else 90.0                 # the P90's is wide and flat: window up, as it falls
    rot_all(g, "Z", math.radians(roll))                  # at 90: gun (x, y, z) -> (-y, x, z)
    shift = rest(g)
    g.in_gun = {"roll_z_deg": roll, "then_shift": [round(v, 5) for v in shift]}
    return g


# ================================================================== the list

def props():
    """Every prop: (file name, kind, builder)."""
    out = [(f"sil_{gid}", "silencer", lambda gid=gid: silencer(gid)) for gid in SILENCERS]
    out.append(("laser_p19", "laser", laser))
    for cal in CALIBRES:
        out.append((f"round_{cal}", "round", lambda cal=cal: round_prop(cal)))
        out.append((f"loose_{cal}", "loose", lambda cal=cal: loose_prop(cal)))
        out.append((f"box_{cal}", "box", lambda cal=cal: box_prop(cal)))
    out += [(f"mag_{gid}", "magazine", lambda gid=gid: mag_prop(gid)) for gid in MAGS]
    return out

