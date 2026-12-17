"""The vans family (P202b): cargo van, ambulance, 4x4 and pickup, each intact / crashed / burned, LOD0-2, on P202a's kit.

After references 5 (the boxy four-door 4x4) and 7 (van and ambulance on one chassis); the pickup in the sedan's style (a
square late-70s/80s full-size). Slab sides with chamfered edges, big bumpers, wheels in trapezoid arches, flat glass.
Shut lines, handles and liveries are in the trim atlas (atlas_vans.py), not in the mesh.

Every body is made the same way: a lower shell lofted along the length (underside, sills, arches, sides to the belt or the
box top), a greenhouse lofted on its top edge (windows are faces of it, glass or paint), caps, then the parts. The
ambulance's box is a second shell lofted behind the cab, its front reaching over the cab roof.
"""
import math

import kit
from kit import BODY, DOOR, INTERIOR, WHEEL, Builder
from atlas_vans import DOORS

FAMILY = "vans"
MODELS = ("van", "ambulance", "suv4x4", "pickup")
LIVERY = {m: m for m in MODELS}
PAINT = {"van": "White", "ambulance": "OffWhite", "suv4x4": "Khaki", "pickup": "FadedBrown"}
BUDGET = {"lod0": 12000, "lod1": 3000, "lod2": 400, "interior": 1500, "states_extra": 0.10}
REAR = 4          # the rear doors' part (one island, its hinge empty `rear_doors`)

# The reference ratios, read off the three-quarter views of refs 7 (van, ambulance) and 5 (4x4) with the wheel as the
# yardstick: the wheel ellipse's width over its height gives the side's foreshortening (about 0.53 on ref 7), lengths along
# the side are divided by it. The pickup's are those of the sedan's era and style (a full-size 80s pickup's).
REFERENCE = {
    "van": {"length_over_width": 2.55, "length_over_height": 2.43, "wheelbase_over_length": 0.64,
            "front_overhang_over_length": 0.13, "rear_overhang_over_length": 0.23, "wheel_dia_over_length": 0.145,
            "glass_height_over_height": 0.37, "body_bottom_over_height": 0.15, "hood_over_length": 0.20,
            "roof_over_length": 0.68},
    "ambulance": {"length_over_width": 2.73, "length_over_height": 2.22, "wheelbase_over_length": 0.62,
                  "front_overhang_over_length": 0.125, "rear_overhang_over_length": 0.255, "wheel_dia_over_length": 0.123,
                  "glass_height_over_height": 0.29, "body_bottom_over_height": 0.12, "hood_over_length": 0.17,
                  "box_over_length": 0.62},
    "suv4x4": {"length_over_width": 2.47, "length_over_height": 2.54, "wheelbase_over_length": 0.60,
               "front_overhang_over_length": 0.17, "rear_overhang_over_length": 0.23, "wheel_dia_over_length": 0.165,
               "glass_height_over_height": 0.27, "body_bottom_over_height": 0.23, "hood_over_length": 0.27,
               "roof_over_length": 0.60},
    "pickup": {"length_over_width": 2.65, "length_over_height": 2.94, "wheelbase_over_length": 0.62,
               "front_overhang_over_length": 0.17, "rear_overhang_over_length": 0.21, "wheel_dia_over_length": 0.14,
               "glass_height_over_height": 0.33, "body_bottom_over_height": 0.20, "hood_over_length": 0.30,
               "roof_over_length": 0.13, "bed_over_length": 0.40},
}


class Spec:
    pass


def _spec(model):
    s = Spec()
    s.model = model
    s.rear_tuck = True
    s.hw_box = None
    if model == "van":
        s.BUMP_F, s.L_FRONT, s.L_REAR, s.BUMP_R = 2.55, 2.47, -2.50, -2.55
        s.HW, s.ZB, s.CREASE = 1.00, 0.31, 0.56
        s.AXLE_F, s.AXLE_R, s.TYRE_R, s.TYRE_W, s.TRACK = 1.89, -1.37, 0.36, 0.24, 0.82
        s.A_F, s.A_R = 0.51, 0.55
        s.TOP = [(2.47, 1.00), (2.30, 1.05), (1.45, 1.20), (0.0, 1.20), (-2.50, 1.20)]
        s.ROOF, s.ROOF_HW, s.WIN_HW = 1.98, 0.88, 0.955
        s.WS_BASE, s.ROOF_F = 1.45, 0.95
        s.GST = [(1.45, True), (0.95, False), (0.42, False), (0.34, False), (-1.05, False), (-2.50, False)]
        s.GLASS = {(0, 0), (0, 4), (0, 2), (1, 0), (1, 4)}
        s.WIN_DOWN = (1, 4)
        s.INNER_K = 3                      # inner skin over greenhouse segments k < 3 (the cab)
        s.DOOR = DOORS["van"]["front"][:2]
        s.FLOOR = 0.52
        s.rear_tuck = False
        s.RACK = 2.10
        s.H = 2.10
    elif model == "ambulance":
        s.BUMP_F, s.L_FRONT, s.L_REAR, s.BUMP_R = 2.85, 2.77, -3.08, -3.15
        s.HW, s.ZB, s.CREASE = 1.00, 0.33, 0.60
        s.AXLE_F, s.AXLE_R, s.TYRE_R, s.TYRE_W, s.TRACK = 2.10, -1.62, 0.37, 0.25, 0.84
        s.A_F, s.A_R = 0.52, 0.56
        s.TOP = [(2.77, 1.02), (2.60, 1.07), (1.75, 1.22), (0.72, 1.22)]
        s.ROOF, s.ROOF_HW, s.WIN_HW = 2.00, 0.88, 0.955
        s.WS_BASE, s.ROOF_F = 1.75, 1.25
        s.GST = [(1.75, True), (1.25, False), (0.80, False), (0.72, False)]
        s.GLASS = {(0, 0), (0, 4), (0, 2), (1, 0), (1, 4)}
        s.WIN_DOWN = (1, 4)
        s.INNER_K = 3
        s.DOOR = DOORS["ambulance"]["front"][:2]
        s.FLOOR = 0.54
        s.rear_tuck = False
        s.BOX_F, s.OVH_F, s.ZH0, s.BOX_TOP, s.hw_box = 0.72, 1.10, 2.05, 2.62, 1.10
        s.H = 2.72
    elif model == "suv4x4":
        s.BUMP_F, s.L_FRONT, s.L_REAR, s.BUMP_R = 2.35, 2.24, -2.12, -2.20
        s.HW, s.ZB, s.CREASE = 0.90, 0.43, 0.94
        s.AXLE_F, s.AXLE_R, s.TYRE_R, s.TYRE_W, s.TRACK = 1.55, -1.27, 0.39, 0.27, 0.78
        s.A_F, s.A_R = 0.56, 0.56
        s.TOP = [(2.24, 1.13), (0.97, 1.20), (-2.12, 1.20)]
        s.ROOF, s.ROOF_HW, s.WIN_HW = 1.70, 0.80, 0.855
        s.WS_BASE, s.ROOF_F = 0.97, 0.80
        s.GST = [(0.97, True), (0.80, False), (-0.18, False), (-0.26, False), (-1.05, False), (-1.13, False),
                 (-2.02, False), (-2.10, True)]
        s.GLASS = {(0, 0), (0, 4), (0, 2), (1, 0), (1, 4), (3, 0), (3, 4), (5, 0), (5, 4), (6, 2)}
        s.WIN_DOWN = (1, 4)
        s.INNER_K = 7
        s.DOOR = DOORS["suv4x4"]["front"][:2]
        s.FLOOR = 0.64
        s.SPARE = (-2.12 - 0.04, 0.99, 0.35, 0.20)       # its inner face y, centre z, radius, width
        s.H = 1.86
    else:  # pickup
        s.BUMP_F, s.L_FRONT, s.L_REAR, s.BUMP_R = 2.65, 2.56, -2.58, -2.65
        s.HW, s.ZB, s.CREASE = 1.00, 0.36, 0.78
        s.AXLE_F, s.AXLE_R, s.TYRE_R, s.TYRE_W, s.TRACK = 1.75, -1.54, 0.37, 0.24, 0.82
        s.A_F, s.A_R = 0.53, 0.53
        s.TOP = [(2.56, 1.10), (2.40, 1.12), (0.97, 1.21), (-0.32, 1.17), (-2.58, 1.15)]
        s.ROOF, s.ROOF_HW, s.WIN_HW = 1.80, 0.84, 0.92
        s.WS_BASE, s.ROOF_F = 0.97, 0.45
        s.GST = [(0.97, True), (0.45, False), (-0.10, False), (-0.24, False), (-0.32, True)]
        s.GLASS = {(0, 0), (0, 4), (0, 2), (1, 0), (1, 4), (3, 2)}
        s.WIN_DOWN = (1, 4)
        s.INNER_K = 4
        s.DOOR = DOORS["pickup"]["front"][:2]
        s.FLOOR = 0.56
        s.BED_F, s.BED_FLOOR, s.TG_IN = -0.44, 0.68, -2.58 + 0.07
        s.H = 1.80
    s.P0X = s.TRACK - s.TYRE_W / 2 - 0.06
    return s


SPECS = {m: _spec(m) for m in MODELS}
BODY_SIZE = {m: {"length": round(s.BUMP_F - s.BUMP_R + (0.15 if m == "suv4x4" else 0.0), 3),
                 "width": round(2 * (s.hw_box or s.HW) + (0.10 if m == "suv4x4" else 0.0), 3), "height": s.H}
             for m, s in SPECS.items()}


# the shaping per LOD (kit.soften): edges split to ~0.55 m, a crown on the big panels, rounded creases
SOFT = {0: dict(lmax=0.55, crown=0.016, crown_side=0.035, bevel=0.04, bevel_seg=2), 1: dict(lmax=1.2, crown=0.01, bevel=0)}


# ------------------------------------------------------------------ profiles

def top_z(s, y):
    pts = s.TOP
    if y >= pts[0][0]:
        return pts[0][1]
    for (ya, za), (yb, zb) in zip(pts, pts[1:]):
        if yb <= y <= ya:
            return za + (zb - za) * (ya - y) / (ya - yb)
    return pts[-1][1]


def arch_profile(s, ax, A, lod, zb):
    """The arch's outline front to rear [(y, top z)]: a circle (radius tyre + 12 cm) round the wheel's centre, the ends
    on the shell's bottom at +-A (a little wider than the circle there, a steep jamb)."""
    Rw = s.TYRE_R + 0.12
    W = Rw + s.TYRE_R
    if lod == 0:
        fr = (0.97, 0.88, 0.74, 0.55, 0.32, 0.0, -0.32, -0.55, -0.74, -0.88, -0.97)
    else:
        fr = (0.93, 0.70, 0.35, 0.0, -0.35, -0.70, -0.93)
    half = math.sqrt(max(Rw * Rw - (zb - s.TYRE_R) ** 2, 0.0))
    d_end = min(A, half + 0.01)
    prof = [(A, zb)]
    for f in fr:
        dy = f * d_end
        z = s.TYRE_R + math.sqrt(max(Rw * Rw - dy * dy, 0.0))
        prof.append((dy, max(z, zb + 0.02)))
    prof.append((-A, zb))
    return [(ax + d, w) for d, w in prof]


def well_at(s, y, arches, lod, zb):
    if lod == 2:
        return None
    for ax, A in arches:
        if abs(y - ax) < A - 1e-6:
            prof = arch_profile(s, ax, A, lod, zb)
            for (ya, wa), (yb, wb) in zip(prof, prof[1:]):
                if yb - 1e-9 <= y <= ya + 1e-9:
                    return wa + (wb - wa) * (ya - y) / max(ya - yb, 1e-9)
    return None


def hw_at(s, y, hw):
    if y >= s.L_FRONT - 1e-6:
        return hw * 0.965
    if s.rear_tuck and y <= s.L_REAR + 1e-6:
        return hw * 0.965
    return hw


def half_ring(s, y, lod, arches, hw, zt, zb, crease, end=False):
    """The left half of the shell's section at y, bottom middle to the top edge: [(x, z)]."""
    h = hw_at(s, y, hw)
    if end:
        zb = zb + 0.10
    if lod == 2:
        return [(0.80 * h, zb), (h, crease), (0.97 * h, zt)]
    well = well_at(s, y, arches, lod, zb)
    if well is not None:
        p0, p1, p2 = (s.P0X, zb), (s.P0X, well), (0.97 * h, well)
    else:
        p0, p1, p2 = (s.P0X, zb), (0.82 * h, zb), (0.965 * h, zb + 0.07)
    p3 = (h, max(crease, p2[1] + 0.04))
    p5 = (0.97 * h, zt)
    if lod == 1:
        return [p0, p1, p2, p3, p5]
    return [p0, p1, p2, p3, (0.995 * h, zt - 0.05), p5]


def full(h, y):
    return [(-x, y, z) for x, z in reversed(h)] + [(x, y, z) for x, z in h]


def topx(s, y, hw=None):
    return 0.97 * hw_at(s, y, hw or s.HW)


# ------------------------------------------------------------------ faces

def quad(b, pts, slot, part, mode, out=None):
    """A face from up to four corners, repeated corners dropped (a zero-length band between two rings at one y)."""
    clean = []
    for p in pts:
        if not clean or sum((p[j] - clean[-1][j]) ** 2 for j in range(3)) > 1e-10:
            clean.append(p)
    if len(clean) > 2 and sum((clean[0][j] - clean[-1][j]) ** 2 for j in range(3)) < 1e-10:
        clean.pop()
    if len(clean) < 3:
        return None
    return b.face(clean, slot, part, mode, out=out)


def shell(b, ys, rings, door=None, top_caps=(), extra_edge=None, plain=None, part_of=None, gone=None):
    """Rings (front to rear) skinned; top caps between the two top edges where top_caps(y0, y1) says so (extra points
    along a cap's edge at y: extra_edge(y) -> list from left to right)."""
    n = len(rings[0])
    nh = n // 2
    for k in range(len(ys) - 1):
        ym = (ys[k] + ys[k + 1]) / 2
        a, c = rings[k], rings[k + 1]
        for i in range(n - 1):
            part = BODY
            if door and door[1] < ym < door[0] and i <= nh - 4 and b.lod == 0:
                part = DOOR
            if gone and gone(ym, i, n):
                continue
            quad(b, [a[i], a[i + 1], c[i + 1], c[i]], "paint", part, 0)
        if top_caps(ys[k], ys[k + 1]):
            ea = extra_edge(ys[k]) if extra_edge else []
            ec = extra_edge(ys[k + 1]) if extra_edge else []
            # left top front, (front edge points right to left), ..., right top rear
            pts = [a[-1]] + list(reversed(ea)) + [a[0], c[0]] + ec + [c[-1]]
            quad_n(b, pts, "paint", BODY, plain, out=(0, 0, 1))


def quad_n(b, pts, slot, part, mode, out=None):
    clean = []
    for p in pts:
        if not clean or sum((p[j] - clean[-1][j]) ** 2 for j in range(3)) > 1e-10:
            clean.append(p)
    if len(clean) > 2 and sum((clean[0][j] - clean[-1][j]) ** 2 for j in range(3)) < 1e-10:
        clean.pop()
    if len(clean) < 3:
        return None
    return b.face(clean, slot, part, mode, out=out)


def gring(s, y, base):
    zt = top_z(s, y)
    tx = topx(s, y)
    if base:
        return [(tx, y, zt), (tx - 0.09, y, zt), (tx - 0.17, y, zt), (-tx + 0.17, y, zt), (-tx + 0.09, y, zt), (-tx, y, zt)]
    return [(tx, y, zt), (s.WIN_HW, y, s.ROOF - 0.07), (s.ROOF_HW, y, s.ROOF), (-s.ROOF_HW, y, s.ROOF),
            (-s.WIN_HW, y, s.ROOF - 0.07), (-tx, y, zt)]


def base_edge(s, gst):
    """extra_edge for the shell's caps: a greenhouse base ring's inner points, left to right."""
    bases = {round(y, 4): gring(s, y, True) for y, base in gst if base}

    def fn(y):
        g = bases.get(round(y, 4))
        return list(reversed(g[1:-1])) if g else []
    return fn


def inner(p):
    return (p[0] * 0.955, p[1], p[2] - 0.035)


def greenhouse(b, s, gst, state, lod):
    intact, burned = state == "intact", state == "burned"
    grings = [gring(s, y, base) for y, base in gst]
    plain = b.mode("solid", "plain_paint")
    nk = len(grings) - 1

    def g_slot(k, i):
        if (k, i) in s.GLASS:
            if burned:
                return None
            if intact and lod == 0 and (k, i) == s.WIN_DOWN:
                return None
            return "glass"
        return "paint"

    for k in range(nk):
        a, c = grings[k], grings[k + 1]
        for i in range(5):
            slot = g_slot(k, i)
            if slot is None:
                continue
            mode = plain if (i == 2 and slot == "paint") else 0
            if lod == 0 and slot == "glass":
                continue                                  # set into its frame (kit.window_glass)
            quad(b, [a[i], a[i + 1], c[i + 1], c[i]], slot, BODY, mode)
    if lod == 0:
        kit.window_glass(b, grings, g_slot, state,
                         broken=(lambda i, k0, k1: {2: 0.9, 0: 0.5}.get(i, 0.0)) if state == "crashed" else None)
    if lod != 0:
        return grings

    def opening(k, i):
        return g_slot(k, i) != "paint"

    lining = b.mode("isolid", "char" if burned else "headliner")
    for k in range(min(nk, s.INNER_K)):
        a, c = grings[k], grings[k + 1]
        for i in range(5):
            if opening(k, i):
                continue
            q = [inner(p) for p in (a[i], a[i + 1], c[i + 1], c[i])]
            quad(b, q[::-1], "interior", INTERIOR, lining)
    rubber = b.mode("solid", "rubber")
    for k in range(nk):
        a, c = grings[k], grings[k + 1]
        for i in range(5):
            if not opening(k, i):
                continue
            centre = [sum(p[j] for p in (a[i], a[i + 1], c[i + 1], c[i])) / 4 for j in range(3)]
            for (p, q), (k2, i2) in (((a[i], a[i + 1]), (k - 1, i)), ((a[i + 1], c[i + 1]), (k, i + 1)),
                                     ((c[i + 1], c[i]), (k + 1, i)), ((c[i], a[i]), (k, i - 1))):
                if 0 <= k2 < nk and 0 <= i2 < 5 and opening(k2, i2):
                    continue
                if sum((p[j] - q[j]) ** 2 for j in range(3)) < 1e-6:
                    continue
                mid = [(p[j] + q[j]) / 2 for j in range(3)]
                quad(b, [p, q, inner(q), inner(p)], "trim", BODY, rubber, out=tuple(centre[j] - mid[j] for j in range(3)))
    return grings


# ------------------------------------------------------------------ parts

def mirror(b, side, x, y, z, tall=0.22, part=BODY):
    """A van-sized door mirror (kit.mirror, bigger)."""
    kit.mirror(b, side, y, z, part, x=x, tall=tall * 0.75)


def rack(b, s, y0, y1, hw, z0, posts, bars, lamps=0):
    """A roof rack: two rails on posts, cross bars; lamps on the front bar (4x4)."""
    if b.lod == 2:
        return
    blk = b.mode("solid", "black_plastic")
    zr = z0 + 0.06
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (hw - 0.04), sx * hw))
        b.box(x0, x1, y1, y0, zr, zr + 0.04, "trim", BODY, blk)
        if b.lod == 0:
            for k in range(posts):
                yy = y0 - 0.05 - (y0 - y1 - 0.10) * k / max(posts - 1, 1)
                b.box(x0, x1, yy - 0.03, yy + 0.03, z0, zr, "trim", BODY, blk, skip=("-z", "+z"))
    nb = bars if b.lod == 0 else 2
    for k in range(nb):
        yy = y0 - 0.12 - (y0 - y1 - 0.24) * k / max(nb - 1, 1)
        b.box(-(hw - 0.04), hw - 0.04, yy - 0.02, yy + 0.02, zr + 0.01, zr + 0.035, "trim", BODY, blk, skip=("-x", "+x"))
    if lamps and b.lod == 0:
        lamp = b.mode("fit", "headlamp", "+y", "black_plastic")
        for k in range(lamps):
            x = -0.45 + 0.9 * k / (lamps - 1)
            b.box(x - 0.08, x + 0.08, y0 - 0.14, y0 - 0.05, zr + 0.03, zr + 0.10, "trim", BODY,
                  lambda key: lamp if key == "+y" else blk, skip=("-z",))


def flare(b, s, ax, A, side):
    """A black arch flare 10 cm wide standing 5 cm off the side, round the arch's opening (4x4)."""
    prof = arch_profile(s, ax, A, min(b.lod, 1), s.ZB)
    if b.lod == 2:
        return
    blk = b.mode("solid", "black_plastic")
    xi, xo = side * s.HW, side * (s.HW + 0.05)
    cy, cz = ax, s.TYRE_R
    lows, highs = [], []
    for y, z in prof:
        dy, dz = y - cy, z - cz
        ln = math.hypot(dy, dz) or 1.0
        lows.append((y, z))
        highs.append((y + dy / ln * 0.10, z + dz / ln * 0.10))
    for j in range(len(prof) - 1):
        (ya, za), (yb, zb) = lows[j], lows[j + 1]
        (ha, ga), (hb, gb) = highs[j], highs[j + 1]
        mid = ((ya + yb) / 2 - cy, (za + zb) / 2 - cz)
        quad(b, [(xo, ya, za), (xo, yb, zb), (xo, hb, gb), (xo, ha, ga)], "trim", BODY, blk, out=(side, 0, 0))
        quad(b, [(xi, ha, ga), (xo, ha, ga), (xo, hb, gb), (xi, hb, gb)], "trim", BODY, blk, out=(0, mid[0], mid[1]))
        quad(b, [(xi, ya, za), (xo, ya, za), (xo, yb, zb), (xi, yb, zb)], "trim", BODY, blk, out=(0, -mid[0], -mid[1]))
    for j, sgn in ((0, 1), (len(prof) - 1, -1)):
        (y, z), (h, g) = lows[j], highs[j]
        quad(b, [(xi, y, z), (xo, y, z), (xo, h, g), (xi, h, g)], "trim", BODY, blk, out=(0, sgn, 0))


def spare_wheel(b, y_in, cz, r, w, burned):
    """The spare on the tailgate: a low cylinder along y, the wheel picture on its back face."""
    n = (12, 8, 4)[b.lod]
    y_out = y_in - w
    cell = "rim_burnt" if burned else "wheel_disc"
    if burned:
        r = r * 0.62
    disc = b.mode("fit", cell, "-y", "rubber")

    def ring(y):
        return [(math.cos(2 * math.pi * k / n + math.pi / n) * r, y, cz + math.sin(2 * math.pi * k / n + math.pi / n) * r)
                for k in range(n)]
    ri, ro = ring(y_in), ring(y_out)
    band = b.mode("solid", "steel" if burned else "rubber")
    for k in range(n):
        j = (k + 1) % n
        mx = (ri[k][0] + ri[j][0]) / 2
        mz = (ri[k][2] + ri[j][2]) / 2 - cz
        quad(b, [ri[k], ri[j], ro[j], ro[k]], "trim", BODY, band, out=(mx, 0, mz))
    b.face(ro, "trim", BODY, disc, out=(0, -1, 0))
    # the carrier: a bar from the tailgate
    if b.lod == 0:
        b.box(-0.05, 0.05, y_out + 0.02, y_in + 0.05, cz - 0.04, cz + 0.04, "trim", BODY, b.mode("solid", "steel"),
              skip=("+y",))


def cab_interior(b, s, state, rear_y, seats, bulkhead=None):
    """Floor, firewall, door cards, dash, wheel, seats (and the bulkhead or the rear wall), all on the interior atlas."""
    burned = state == "burned"
    M = (lambda c: b.mode("isolid", "char" if burned else c))
    seat = b.mode("isolid", "char_seat" if burned else "seat")
    ws, fl = s.WS_BASE, s.FLOOR
    zt_ws, zt_r = top_z(s, ws), top_z(s, rear_y)
    xf = s.HW - 0.12
    b.face([(-xf, ws, fl), (xf, ws, fl), (xf, rear_y, fl), (-xf, rear_y, fl)], "interior", INTERIOR, M("carpet"),
           out=(0, 0, 1))
    tw = topx(s, ws)
    b.face([(-tw, ws, zt_ws), (tw, ws, zt_ws), (xf, ws, fl), (-xf, ws, fl)], "interior", INTERIOR, M("dash"), out=(0, -1, 0))
    tr = topx(s, rear_y)
    if bulkhead:
        b.face(bulkhead, "interior", INTERIOR, M("seat_dark"), out=(0, 1, 0))
    elif bulkhead is None:
        b.face([(-tr, rear_y, zt_r), (tr, rear_y, zt_r), (xf, rear_y, fl), (-xf, rear_y, fl)], "interior", INTERIOR,
               M("seat_dark"), out=(0, 1, 0))
    cab = sorted({y for y in b.notes["ys"] if rear_y - 1e-6 <= y <= ws + 1e-6} | {rear_y, ws}, reverse=True)
    for sx in (-1, 1):
        for ya, yb in zip(cab, cab[1:]):
            q = [(sx * topx(s, ya), ya, top_z(s, ya)), (sx * topx(s, yb), yb, top_z(s, yb)), (sx * xf, yb, fl), (sx * xf, ya, fl)]
            ym = (ya + yb) / 2
            part = DOOR if (sx < 0 and s.DOOR[1] < ym < s.DOOR[0]) else INTERIOR
            b.face(q, "interior", part, M("door_card"), out=(-sx, 0, 0))
    gauges = b.mode("ifit", "char" if burned else "gauges", "-y", "char" if burned else "dash")
    zd = zt_ws - 0.04
    b.box(-xf, xf, ws - 0.30, ws, zd - 0.20, zd, "interior", INTERIOR, gauges, skip=("+y",))
    kit.steering_wheel(b, (-0.42, ws - 0.50, zd + 0.02), 0.20, tilt_deg=40, part=INTERIOR, mode=M("wheel"))
    for x0, x1, y_front, y_back, top in seats:
        b.box(x0, x1, y_back + 0.12, y_front, fl, fl + 0.30, "interior", INTERIOR, seat, skip=("-z",))
        b.hexa([(x0, y_back, fl + 0.30), (x1, y_back, fl + 0.30), (x1, y_back + 0.14, fl + 0.30), (x0, y_back + 0.14, fl + 0.30)],
               [(x0, y_back - 0.08, top), (x1, y_back - 0.08, top), (x1, y_back + 0.04, top), (x0, y_back + 0.04, top)],
               "interior", INTERIOR, seat, skip=("bottom",))
    if state == "crashed":
        kit.pillow(b, (-0.42, ws - 0.68, zd + 0.02), (0.46, 0.26, 0.40), "interior", INTERIOR, b.mode("isolid", "airbag"))


def front_end(b, s, model, chrome, guards):
    z0, z1 = s.ZB + 0.02, s.ZB + 0.24
    hw = s.HW
    kit.bumper(b, s.BUMP_F, z0, z1, hw + 0.02, 0.18, front=True, chrome=chrome, guards=guards)
    zg0 = z1 + 0.05
    zg1 = min(top_z(s, s.L_FRONT) - 0.12, zg0 + 0.34)
    kit.panel_box(b, -0.50, 0.50, zg0, zg1, s.L_FRONT, 0.025, "grille")
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.54, sx * (hw - 0.09)))
        kit.panel_box(b, x0, x1, zg1 - 0.17, zg1, s.L_FRONT, 0.02, "headlamp")
        kit.panel_box(b, x0, x1, zg0, zg0 + 0.07, s.L_FRONT, 0.015, "amber")
    if b.lod == 0:
        kit.panel_box(b, -0.16, 0.16, z0 + 0.04, z0 + 0.18, s.BUMP_F + 0.022, 0.006, "plate")
        kit.bezel(b, -0.50, 0.50, zg0, zg1, s.L_FRONT, 0.034, 0.02)
        for sx in (-1, 1):
            x0, x1 = sorted((sx * 0.54, sx * (hw - 0.09)))
            kit.bezel(b, x0, x1, zg1 - 0.17, zg1, s.L_FRONT, 0.03, 0.016)


def details(b, s, model, state):
    """Door handles (where the atlas paints them), wipers, the underside, a burned-out engine bay."""
    if b.lod:
        return
    hw = s.HW
    doors = {"van": [("front", hw), ("slide", hw)], "ambulance": [("front", hw), ("side", s.hw_box or hw)],
             "suv4x4": [("front", hw), ("rear", hw)], "pickup": [("front", hw)]}[model]
    for name, x in doors:
        ya, yb, za, zb = DOORS[model][name]
        yh, zh = yb + 0.12, min(zb - 0.16, za + 0.64)
        for side in (-1, 1):
            kit.door_handle(b, side, side * (x + 0.012), yh, zh, 0.15, part=DOOR if (side < 0 and name == "front") else BODY)
    zt = top_z(s, s.WS_BASE)
    sl = math.atan2(s.ROOF - zt, s.WS_BASE - s.ROOF_F)
    kit.wipers(b, (-0.55, s.WS_BASE - 0.01, zt + 0.012), (-0.02, s.WS_BASE - 0.01, zt + 0.012),
               (0.0, -math.cos(sl), math.sin(sl)), (0.0, math.sin(sl), math.cos(sl)), 0.55)
    kit.underside(b, s.AXLE_F, s.AXLE_R, hw=0.5, zb=s.ZB, track=s.TRACK, tail_y=s.BUMP_R + 0.06, wheel_r=s.TYRE_R,
                  tail_pipe_x=-0.6)
    if state == "burned":
        kit.engine_bay(b, s.WS_BASE, s.L_FRONT - 0.2, s.ZB + 0.10, 0.72)


def rear_doors_detail(b, s, y, z0, z1, hw, win):
    """Shut line, handle, windows and plate on the rear doors (all on the doors' island)."""
    blk = b.mode("solid", "black_plastic")
    if b.lod < 2:
        kit.panel_box(b, -0.008, 0.008, z0 + 0.02, z1 - 0.03, y, 0.003, "black_plastic", front=False, part=REAR)
        for sx in (-1, 1):
            x0, x1 = sorted((sx * 0.10, sx * (hw - 0.22)))
            kit.panel_box(b, x0, x1, win[0], win[1], y, 0.004, "glass_dark", front=False, part=REAR)
    else:
        kit.panel_box(b, -(hw - 0.22), hw - 0.22, win[0], win[1], y, 0.004, "glass_dark", front=False, part=REAR)
    if b.lod == 0:
        kit.panel_box(b, -0.15, 0.15, z0 + 0.06, z0 + 0.21, y, 0.006, "plate", front=False, part=REAR)
        b.box(0.03, 0.16, y - 0.03, y - 0.004, z0 + 0.40, z0 + 0.44, "trim", REAR, blk, skip=("+y",))


# ------------------------------------------------------------------ the build

def stations(s, lod, lo, hi, arches, extra):
    ys = {round(s.L_FRONT, 4) if hi >= s.L_FRONT else round(hi, 4), round(lo, 4)}
    if hi >= s.L_FRONT and lod < 2:
        ys.add(round(s.L_FRONT - 0.07, 4))
    if s.rear_tuck and lo <= s.L_REAR and lod < 2:
        ys.add(round(s.L_REAR + 0.07, 4))
    for ax, A in arches:
        if lod < 2:
            ys |= {round(y, 4) for y, _ in arch_profile(s, ax, A, lod, s.ZB)}
    ys |= {round(y, 4) for y in extra if lo - 1e-6 <= y <= hi + 1e-6}
    return sorted((y for y in ys if lo - 1e-6 <= y <= hi + 1e-6), reverse=True)


def build(model, state, lod):
    s = SPECS[model]
    b = Builder(LIVERY[model], lod, state)
    b.detail = True
    b.notes["model"] = model
    intact, crashed, burned = state == "intact", state == "crashed", state == "burned"
    plain = b.mode("solid", "plain_paint")
    amb = model == "ambulance"
    gst = s.GST
    if lod == 2 and model == "suv4x4":
        gst = [(0.97, True), (0.80, False), (-2.02, False), (-2.10, True)]
    gys = [g[0] for g in gst]
    door_ys = list(s.DOOR) if lod == 0 else []
    arches_lower = [(s.AXLE_F, s.A_F)] if amb else [(s.AXLE_F, s.A_F), (s.AXLE_R, s.A_R)]
    rear_end = s.BOX_F if amb else s.L_REAR
    extra = gys + door_ys + [s.L_REAR]
    if model == "pickup":
        extra += [s.BED_F, s.TG_IN]
    ys = stations(s, lod, rear_end, s.L_FRONT, arches_lower, extra)
    b.notes["ys"] = ys

    def ring_at(y):
        end = y in (s.L_FRONT,) or (s.rear_tuck and abs(y - s.L_REAR) < 1e-6)
        return full(half_ring(s, y, lod, arches_lower, s.HW, top_z(s, y), s.ZB, s.CREASE, end), y)
    rings = [ring_at(y) for y in ys]
    g0 = gst[0][0]
    g_last = gst[-1][0]

    def caps(y0, y1):
        if y1 >= s.WS_BASE - 1e-6:
            return not (burned and lod == 0)              # the hood (burned away: the engine shows)
        if model == "pickup" and y0 <= s.GST[-1][0] + 1e-6 and y1 >= s.BED_F - 1e-6:
            return True                                   # the strip between the cab and the bed
        if model == "suv4x4" and y0 <= g_last + 1e-6:
            return True                                   # the tailgate's top lip
        return False
    def gone(ym, i, n):
        """A burned-out shell: the front doors' skins are gone (open frames, the cab's inside shows)."""
        return burned and lod == 0 and s.DOOR[1] < ym < s.DOOR[0] and (i <= n // 2 - 4 or i >= n - 4)
    shell(b, ys, rings, door=s.DOOR if lod == 0 else None, top_caps=caps, extra_edge=base_edge(s, gst), plain=plain,
          gone=gone)
    # the front panel
    b.face(list(reversed(rings[0])), "paint", BODY, plain, out=(0, 1, 0))
    grings = greenhouse(b, s, gst, state, lod)
    # the rear: van (doors on the greenhouse's end), 4x4 and pickup (the tailgate)
    h_end = half_ring(s, s.L_REAR, lod, arches_lower, s.HW, top_z(s, s.L_REAR), s.ZB, s.CREASE,
                      end=s.rear_tuck)
    ci = len(h_end) - (3 if lod == 0 else 2)
    if model == "van":
        last = rings[-1]
        n = len(last)
        nh = n // 2
        frame = last[nh - 1 - ci: nh + ci + 1]
        b.face(frame, "paint", BODY, plain, out=(0, -1, 0))
        yd = s.L_REAR - 0.001
        up = [(x, yd, z) for x, _, z in last[nh + ci:]] + [(x, yd, z) for x, _, z in grings[-1][1:-1]] + \
             [(x, yd, z) for x, _, z in last[:nh - ci]]
        b.face(up, "paint", REAR, plain, out=(0, -1, 0))
        rear_doors_detail(b, s, s.L_REAR - 0.001, s.CREASE, s.ROOF - 0.06, s.HW, (1.30, 1.74))
        b.empty("rear_doors", (-0.97 * s.HW, s.L_REAR, s.CREASE))
    elif model in ("suv4x4", "pickup"):
        b.face(rings[-1], "paint", BODY, plain, out=(0, -1, 0))
    if amb:
        _box_body(b, s, state, lod, plain)
    # pickup bed
    if model == "pickup":
        _bed(b, s, ys, lod, plain)
    # interiors
    if lod == 0:
        if model == "van":
            yb = s.GST[3][0]
            gb = gring(s, yb, False)
            xf = s.HW - 0.12
            bulk = [(-xf, yb, s.FLOOR), (xf, yb, s.FLOOR), gb[0], inner(gb[0]), inner(gb[1]), inner(gb[2]), inner(gb[3]),
                    inner(gb[4]), inner(gb[5]), gb[5]]
            cab_interior(b, s, state, yb, [(0.12, 0.78, 0.95, 0.42, 1.52), (-0.78, -0.12, 0.95, 0.42, 1.52)], bulk)
            cb = b.mode("isolid", "char" if burned else "cardboard")
            b.box(0.20, 0.62, 0.52, 0.86, s.FLOOR + 0.30, s.FLOOR + 0.58, "interior", INTERIOR, cb, skip=("-z",))
        elif amb:
            cab_interior(b, s, state, s.BOX_F, [(0.12, 0.78, 1.32, 0.86, 1.56), (-0.78, -0.12, 1.32, 0.86, 1.56)], False)
        elif model == "suv4x4":
            cab_interior(b, s, state, s.GST[-1][0], [(0.10, 0.74, 0.38, -0.10, 1.40), (-0.74, -0.10, 0.38, -0.10, 1.40),
                                                    (-0.74, 0.74, -0.56, -1.02, 1.40)])
        else:
            cab_interior(b, s, state, s.GST[-1][0], [(-0.82, 0.82, 0.24, -0.20, 1.50)])
    # wheels
    flats = {"van": [(1, -1)], "ambulance": [(-1, -1), (1, -1)], "suv4x4": [(1, 1)], "pickup": [(-1, 1)]}[model] \
        if intact else []
    drop_flat = 0.10
    for sx in (-1, 1):
        for ay in (s.AXLE_F, s.AXLE_R):
            sy = 1 if ay > 0 else -1
            kind = "rim" if burned else ("flat" if (sx, sy) in flats else "intact")
            yy = ay - (0.08 if crashed and ay > 0 else 0.0)
            kit.wheel(b, sx * s.TRACK, yy, s.TYRE_R, s.TYRE_W, kind, rim_r=0.24, drop=drop_flat if kind == "flat" else 0.0)
    # front, rear, mirrors, extras
    if model == "suv4x4":
        front_end(b, s, model, chrome=False, guards=False)
        for ax, A in ((s.AXLE_F, s.A_F), (s.AXLE_R, s.A_R)):
            for sd in (-1, 1):
                flare(b, s, ax, A, sd)
        kit.bumper(b, s.BUMP_R, s.ZB, s.ZB + 0.20, s.HW + 0.02, 0.14, front=False, chrome=False, guards=False)
        y_in, cz, r, w = s.SPARE
        spare_wheel(b, y_in, cz, r, w, burned)
        rack(b, s, 0.55, -1.90, 0.74, s.ROOF, 4, 5, lamps=4)
        for sx in (-1, 1):
            x0, x1 = sorted((sx * 0.62, sx * 0.86))
            kit.panel_box(b, x0, x1, 0.80, 1.05, s.L_REAR, 0.015, "taillamp", front=False, flip=sx < 0)
        if lod == 0:
            kit.panel_box(b, -0.15, 0.15, s.ZB + 0.24, s.ZB + 0.39, s.L_REAR, 0.006, "plate", front=False)
        mirror(b, -1, -s.HW * 0.98, s.WS_BASE - 0.10, 1.22, 0.16, part=BODY)
        mirror(b, 1, s.HW * 0.98, s.WS_BASE - 0.10, 1.22, 0.16)
    else:
        front_end(b, s, model, chrome=model == "pickup", guards=model != "pickup")
        if model == "pickup":
            kit.bumper(b, s.BUMP_R, s.ZB + 0.04, s.ZB + 0.24, s.HW + 0.02, 0.18, front=False, chrome=True, guards=False)
            for sx in (-1, 1):
                x0, x1 = sorted((sx * 0.72, sx * 0.94))
                kit.panel_box(b, x0, x1, 0.78, 1.04, s.L_REAR, 0.015, "taillamp", front=False, flip=sx < 0)
            if lod == 0:
                kit.panel_box(b, -0.15, 0.15, s.ZB + 0.06, s.ZB + 0.20, s.BUMP_R - 0.022, 0.006, "plate", front=False)
                b.box(-0.12, 0.12, s.L_REAR - 0.03, s.L_REAR, 1.00, 1.04, "trim", BODY, b.mode("solid", "chrome"),
                      skip=("+y",))
        elif model == "van":
            kit.bumper(b, s.BUMP_R, s.ZB, s.ZB + 0.22, s.HW + 0.02, 0.14, front=False, chrome=False, guards=False)
            for sx in (-1, 1):
                x0, x1 = sorted((sx * 0.84, sx * 0.95))
                kit.panel_box(b, x0, x1, 0.64, 1.14, s.L_REAR - 0.001, 0.015, "taillamp", front=False, flip=sx < 0)
            rack(b, s, 0.70, -2.30, 0.84, s.ROOF, 3, 6)
        yz = s.WS_BASE - 0.06
        mirror(b, -1, -s.HW, yz, top_z(s, yz) + 0.02, 0.26, part=DOOR if False else BODY)
        mirror(b, 1, s.HW, yz, top_z(s, yz) + 0.02, 0.26)
    details(b, s, model, state)
    _hulls_and_anchors(b, s, model)
    b.notes.update({"flats": flats, "drop_flat": drop_flat})
    return b


def _box_body(b, s, state, lod, plain):
    """The ambulance's box: a shell from the hat over the cab roof to the tail, the rear arch, the rear doors."""
    hw = s.hw_box
    arches = [(s.AXLE_R, s.A_R)]
    W = s.BOX_TOP

    def hat(y):
        return full(half_ring(s, y, lod, [], hw, W, s.ZH0, 0.0), y)

    def boxr(y):
        return full(half_ring(s, y, lod, arches, hw, W, s.ZB, s.CREASE, end=False), y)
    body_ys = stations(s, lod, s.L_REAR, s.BOX_F, arches, [-0.60] if lod < 2 else [])
    ys = [s.OVH_F, s.BOX_F] + body_ys
    rings = [hat(s.OVH_F), hat(s.BOX_F)] + [boxr(y) for y in body_ys]
    shell(b, ys, rings, top_caps=lambda y0, y1: True, plain=plain)
    b.face(list(reversed(rings[0])), "paint", BODY, plain, out=(0, 1, 0))
    last = rings[-1]
    n = len(last)
    nh = n // 2
    hl = half_ring(s, s.L_REAR, lod, arches, hw, W, s.ZB, s.CREASE)
    ci = len(hl) - (3 if lod == 0 else 2)
    b.face(last[nh - 1 - ci: nh + ci + 1], "paint", BODY, plain, out=(0, -1, 0))
    yd = s.L_REAR - 0.001
    up = [(x, yd, z) for x, _, z in last[nh + ci:]] + [(x, yd, z) for x, _, z in last[:nh - ci]]
    b.face(up, "paint", REAR, plain, out=(0, -1, 0))
    rear_doors_detail(b, s, yd, s.CREASE, W - 0.08, hw, (1.62, 2.10))
    b.empty("rear_doors", (-0.97 * hw, s.L_REAR, s.CREASE))
    kit.bumper(b, s.BUMP_R, s.ZB, s.ZB + 0.22, hw - 0.04, 0.10, front=False, chrome=False, guards=False)
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.92, sx * 1.06))
        kit.panel_box(b, x0, x1, 0.72, 1.32, yd, 0.015, "taillamp", front=False, flip=sx < 0)
        if lod < 2:
            x0, x1 = sorted((sx * 0.80, sx * 1.00))
            kit.panel_box(b, x0, x1, W - 0.16, W - 0.08, yd, 0.015, "taillamp", front=False)
            kit.panel_box(b, x0, x1, W - 0.16, W - 0.08, s.OVH_F, 0.015, "amber")
    # front sign and light bar on the hat
    kit.panel_box(b, -0.66, 0.66, s.ZH0 + 0.16, s.ZH0 + 0.40, s.OVH_F, 0.006, "amb_front")
    blk = b.mode("solid", "black_plastic")
    bar_f = b.mode("fit", "lightbar", "+y", "black_plastic")
    bar_b = b.mode("fit", "lightbar", "-y", "black_plastic", True)
    top = b.mode("fit", "lightbar", "+z", "black_plastic")
    y1 = s.OVH_F - 0.03
    b.box(-0.70, 0.70, y1 - 0.24, y1, W, W + 0.10, "trim", BODY,
          lambda key: bar_f if key == "+y" else bar_b if key == "-y" else top if key == "+z" else blk, skip=("-z",))


def _bed(b, s, ys, lod, plain):
    """The pickup's open bed: rails, inner walls, floor, front wall, the tailgate's inside; crates and a tarp."""
    bys = [y for y in ys if y <= s.BED_F + 1e-6]
    zt = top_z(s, s.L_REAR)
    for sx in (-1, 1):
        for ya, yc in zip(bys, bys[1:]):
            oa, oc = (sx * topx(s, ya), ya, top_z(s, ya)), (sx * topx(s, yc), yc, top_z(s, yc))
            ia, ic = (sx * (topx(s, ya) - 0.07), ya, top_z(s, ya)), (sx * (topx(s, yc) - 0.07), yc, top_z(s, yc))
            quad(b, [oa, ia, ic, oc], "paint", BODY, plain, out=(0, 0, 1))
            if yc >= s.TG_IN - 1e-6:
                quad(b, [ia, ic, (ic[0], yc, s.BED_FLOOR), (ia[0], ya, s.BED_FLOOR)], "paint", BODY, plain, out=(-sx, 0, 0))
    xi_f, xi_r = topx(s, s.BED_F) - 0.07, topx(s, s.TG_IN) - 0.07
    zf = top_z(s, s.BED_F)
    floor = b.mode("solid", "black_plastic")
    b.face([(-xi_f, s.BED_F, s.BED_FLOOR), (xi_f, s.BED_F, s.BED_FLOOR), (xi_r, s.TG_IN, s.BED_FLOOR),
            (-xi_r, s.TG_IN, s.BED_FLOOR)], "trim", BODY, floor, out=(0, 0, 1))
    b.face([(-xi_f, s.BED_F, s.BED_FLOOR), (xi_f, s.BED_F, s.BED_FLOOR), (xi_f, s.BED_F, zf), (-xi_f, s.BED_F, zf)],
           "paint", BODY, plain, out=(0, -1, 0))
    zr = top_z(s, s.TG_IN)
    b.face([(-xi_r, s.TG_IN, s.BED_FLOOR), (xi_r, s.TG_IN, s.BED_FLOOR), (xi_r, s.TG_IN, zr), (-xi_r, s.TG_IN, zr)],
           "paint", BODY, plain, out=(0, 1, 0))
    xe = topx(s, s.L_REAR) - 0.07
    b.face([(-xi_r, s.TG_IN, zr), (xi_r, s.TG_IN, zr), (xe, s.L_REAR, zt), (-xe, s.L_REAR, zt)], "paint", BODY, plain,
           out=(0, 0, 1))
    if lod == 0:
        burned = b.state == "burned"
        crate = b.mode("isolid", "char" if burned else "crate")
        fl = s.BED_FLOOR
        b.box(-0.70, -0.20, -1.25, -0.75, fl, fl + 0.42, "interior", INTERIOR, crate, skip=("-z",))
        b.box(-0.65, -0.25, -1.20, -0.80, fl + 0.42, fl + 0.70, "interior", INTERIOR, crate, skip=("-z",))
        b.box(0.18, 0.70, -0.95, -0.52, fl, fl + 0.36, "interior", INTERIOR, crate, skip=("-z",))
        if not burned:
            kit.pillow(b, (0.36, -1.85, fl + 0.18), (0.80, 0.85, 0.36), "interior", INTERIOR, b.mode("isolid", "tarp"),
                       seg=2, round_=0.35)


def _hulls_and_anchors(b, s, model):
    hw = s.hw_box or s.HW
    ws, zws = s.WS_BASE, top_z(s, s.WS_BASE)
    zf = top_z(s, s.L_FRONT)
    # the nose: bumper to the windscreen's foot, flat on the hood
    b.hull([(x, y, 0.0) for x in (-s.HW, s.HW) for y in (s.BUMP_F + 0.03, ws)] +
           [(sx * topx(s, y), y, top_z(s, y)) for sx in (-1, 1) for y in (s.L_FRONT, ws)] +
           [(x, s.BUMP_F + 0.03, s.ZB + 0.24) for x in (-s.HW, s.HW)])
    if model in ("van", "suv4x4"):
        yr = s.BUMP_R - 0.03 if model == "van" else s.SPARE[0] - s.SPARE[3]
        b.hull([(x, y, 0.0) for x in (-s.HW, s.HW) for y in (ws, yr)] +
               [(x, y, zws) for x in (-s.HW, s.HW) for y in (ws, yr)] +
               [(x, y, s.ROOF) for x in (-s.ROOF_HW, s.ROOF_HW) for y in (s.ROOF_F, s.GST[-1][0] if model == "suv4x4" else s.L_REAR)])
        b.empty("walk_trunk", (0.0, s.BUMP_R + 0.06, s.ZB + 0.24) if model == "van" else (0.0, s.BUMP_R + 0.05, s.ZB + 0.20))
        b.empty("trunk", (0.0, s.L_REAR - 0.05, 1.0))
    elif model == "ambulance":
        b.hull([(x, y, 0.0) for x in (-s.HW, s.HW) for y in (ws, s.BOX_F)] +
               [(x, y, zws) for x in (-s.HW, s.HW) for y in (ws, s.BOX_F)] +
               [(x, y, s.ROOF) for x in (-s.ROOF_HW, s.ROOF_HW) for y in (s.ROOF_F, s.BOX_F)])
        b.hull([(x, y, z) for x in (-hw, hw) for y in (s.BOX_F, s.BUMP_R - 0.03) for z in (0.0, s.BOX_TOP)] +
               [(x, s.OVH_F, z) for x in (-hw, hw) for z in (s.ZH0, s.BOX_TOP)])
        b.empty("walk_trunk", (0.0, s.BUMP_R + 0.05, s.ZB + 0.22))
        b.empty("trunk", (0.0, s.L_REAR - 0.05, 1.2))
    else:
        yc = s.GST[-1][0]
        b.hull([(x, y, 0.0) for x in (-s.HW, s.HW) for y in (ws, s.BED_F)] +
               [(x, y, top_z(s, y)) for x in (-s.HW, s.HW) for y in (ws, s.BED_F)] +
               [(x, y, s.ROOF) for x in (-s.ROOF_HW, s.ROOF_HW) for y in (s.ROOF_F, s.GST[-2][0])])
        b.hull([(x, y, z) for x in (-s.HW, s.HW) for y in (s.BED_F, s.BUMP_R - 0.03) for z in (0.0, s.BED_FLOOR)])
        b.empty("walk_trunk", (0.0, -1.55, s.BED_FLOOR))
        b.empty("trunk", (0.0, s.L_REAR - 0.05, 0.95))
        del yc
    b.empty("walk_hood", (0.0, (s.L_FRONT + ws) / 2, top_z(s, (s.L_FRONT + ws) / 2)))
    if model == "ambulance":
        b.empty("walk_roof", (0.0, -1.2, s.BOX_TOP))
    else:
        b.empty("walk_roof", (0.0, s.ROOF_F - 0.6 if model != "pickup" else (s.ROOF_F + s.GST[-2][0]) / 2, s.ROOF))
    b.empty("door_driver", (-s.HW, s.DOOR[0] - 0.02, s.FLOOR + 0.20))


# ------------------------------------------------------------------ states, door, colours, proportions

def deform_for(b, state):
    s = SPECS[b.notes["model"]]
    if state == "crashed":
        start = s.AXLE_F - 0.80
        return kit.crash_field(front_y=s.BUMP_F, start_y=start, crush=0.40, lean=0.35, buckle=0.14, noise=0.06)
    if state == "burned":
        top = s.BOX_TOP if s.model == "ambulance" else s.ROOF
        mid = (s.ROOF_F + s.GST[-1][0]) / 2 if s.model != "ambulance" else -1.0
        length = 1.0 if s.model in ("pickup",) else 1.8
        return kit.burn_field(drop=s.TYRE_R - 0.24, sag=0.12, sag_y=mid, sag_len=length, roof_z0=top - 0.45)
    flats = b.notes.get("flats", [])
    if flats:
        return kit.corner_drop([(x * s.TRACK, y) for x in (-1, 1) for y in (s.AXLE_F, s.AXLE_R)],
                               {(sx, sy): b.notes["drop_flat"] for sx, sy in flats})
    return None


def door_faces(b):
    return [f for f in b.bm.faces if f[b.l_part] == DOOR]


def door_hinge(model):
    s = SPECS[model]
    return (-s.HW, s.DOOR[0])


def colour(b):
    s = SPECS[b.notes["model"]]
    arches = [(s.AXLE_F, s.A_F), (s.AXLE_R, s.A_R)]

    def fn(f, co):
        part = f[b.l_part]
        if part in (WHEEL, INTERIOR):
            return 0.0, 1.0
        x, y, z = co
        rust = 0.0
        for ay, A in arches:
            d = math.hypot(y - ay, (z - s.TYRE_R) * 1.15)
            rust = max(rust, max(0.0, 1 - abs(d - A) / 0.16))
        if z < s.ZB + 0.14 and abs(x) > 0.75:
            rust = max(rust, 0.75)
        if (y > s.L_FRONT - 0.12 or y < s.L_REAR + 0.12) and z < 0.6:
            rust = max(rust, 0.55)
        ao = 1.0
        if abs(x) < s.HW - 0.03 and z < 2 * s.TYRE_R + 0.15 and any(abs(y - ay) < A for ay, A in arches) and abs(x) > s.P0X - 0.02:
            ao = 0.35
        if f.normal.z < -0.7:
            ao = min(ao, 0.25)
        return min(rust, 1.0), ao
    return fn


def measure_model(model):
    s = SPECS[model]
    L = BODY_SIZE[model]["length"]
    W = BODY_SIZE[model]["width"]
    H = s.H
    front = s.BUMP_F
    rear = front - L
    out = {"length_over_width": L / W, "length_over_height": L / H, "wheelbase_over_length": (s.AXLE_F - s.AXLE_R) / L,
           "front_overhang_over_length": (front - s.AXLE_F) / L, "rear_overhang_over_length": (s.AXLE_R - rear) / L,
           "wheel_dia_over_length": 2 * s.TYRE_R / L,
           "glass_height_over_height": (s.ROOF - top_z(s, s.WS_BASE)) / H,
           "body_bottom_over_height": s.ZB / H, "hood_over_length": (s.L_FRONT - s.WS_BASE) / L}
    if model == "ambulance":
        out["box_over_length"] = (s.BOX_F - s.L_REAR) / L
    elif model == "pickup":
        out["roof_over_length"] = (s.ROOF_F - s.GST[-2][0]) / L
        out["bed_over_length"] = (s.BED_F - s.L_REAR) / L
    else:
        out["roof_over_length"] = (s.ROOF_F - s.GST[-1][0]) / L
    return out
