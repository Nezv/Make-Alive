"""The wardrobe (S107), lootable: `wardrobe_closed` and `wardrobe_open`. 1.20 x 2.00 x 0.60 m.

The cabinet's big brother: an arched plinth, panelled flanks, a boarded back, a face frame, two frame-and-panel doors
(cabinet.door, brought forward to this depth) and a cornice. Inside, a hat shelf over a hanging rail. Full: clothes on the
hangers and folded on the shelf (`clutter`), shoe boxes below (`boxes`). Looted: the bare hangers."""
import math

import cabinet as cab
import common as c
from common import kit

W, H, D = 1.20, 2.00, 0.60
HW, BACK, FRONT = W / 2, -D / 2, D / 2

SIDE_O, SIDE_I = 0.575, 0.553
DZ = FRONT - cab.FRONT
FACE0, FACE1 = cab.FACE0 + DZ, cab.FACE1 + DZ
Y0, Y1 = 0.100, 1.930
OX, OY0, OY1 = 0.535, 0.170, 1.865
HINGE_X, HINGE_Z = OX - 0.0005, cab.HINGE_Z + DZ
HINGE_YS = (0.34, 1.02, 1.70)
SHELF_Y = 1.655
RAIL_Y, RAIL_Z = 1.580, -0.020


def carcass(p):
    plinth = c.plan_loft(HW, BACK, FRONT, [(0.010, 0.0), (0.010, 0.068), (0.013, 0.076), (0.019, 0.088),
                                           (0.020, Y0)], bev=0.0012)
    arch = [(-0.480, -0.02), (0.480, -0.02), (0.480, 0.014), (0.440, 0.042, 0.03), (-0.440, 0.042, 0.03),
            (-0.480, 0.014)]
    plinth.cut(kit.section(arch, 0.15, 0.40, slot="wood"))
    p.add("body", plinth)
    for s in (-1, 1):
        x0, x1 = sorted((s * SIDE_I, s * SIDE_O))
        p.add("body", c.box(x0, x1, Y0, Y1, BACK, FACE0))
        for ya, yb in ((0.17, 0.94), (1.02, 1.86)):
            m = c.frame_loft(-0.21, 0.23, ya, yb, [(0.0, 0.0), (0.004, 0.004), (0.014, 0.004), (0.020, 0.0)])
            m.transform(kit.Matrix.Rotation(s * math.pi / 2, 4, "Y"))
            m.move(s * SIDE_O, 0, 0)
            p.add("body", m)
        x0, x1 = sorted((s * OX, s * SIDE_O))
        p.add("body", c.box(x0, x1, Y0, Y1, FACE0, FACE1))
    p.add("body", c.box(-SIDE_I, SIDE_I, OY0 - 0.022, OY0, BACK + 0.008, FACE0))
    p.add("body", c.box(-SIDE_I, SIDE_I, Y1 - 0.022, Y1, BACK + 0.008, FACE0))
    n = 9
    bw = 2 * SIDE_I / n
    for i in range(n):
        x = -SIDE_I + i * bw
        p.add("body", c.box(x, x + bw, Y0, Y1, BACK, BACK + 0.008, bev=0.0022, seg=1))
    p.add("body", c.box(-OX, OX, OY1, Y1, FACE0, FACE1))
    p.add("body", c.box(-OX, OX, Y0, OY0, FACE0, FACE1))
    p.add("body", c.plan_loft(HW, BACK, FRONT, [(0.020, Y1), (0.020, 1.942), (0.016, 1.945), (0.013, 1.956),
                                                (0.006, 1.968), (0.001, 1.973), (0.0, 1.978), (0.0, 1.996),
                                                (0.004, H)], bev=0.0008))
    # the hat shelf on its battens, and the rail in two flanges
    p.add("body", c.box(-SIDE_I, SIDE_I, SHELF_Y, SHELF_Y + 0.022, BACK + 0.008, FACE0 - 0.012, bev=0.003, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (SIDE_I - 0.018), s * SIDE_I))
        p.add("body", c.box(x0, x1, SHELF_Y - 0.030, SHELF_Y, BACK + 0.008, FACE0 - 0.030, bev=0.002, seg=1))
        x0, x1 = sorted((s * (SIDE_I - 0.012), s * SIDE_I))
        p.add("body", kit.cyl(0.026, x0, x1, (RAIL_Y, RAIL_Z), "x", 14, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.0125, -SIDE_I, SIDE_I, (RAIL_Y, RAIL_Z), "x", 12, slot="metal", bev=0))
    p.add("body", c.box(-0.035, 0.035, Y1 - 0.040, Y1 - 0.022, 0.135 + DZ, 0.168 + DZ, slot="plastic", bev=0.002))
    for s in (-1, 1):
        for y in HINGE_YS:
            prof = [(-0.047, 0.0), (-0.043, 0.0042), (-0.036, 0.0052), (0.036, 0.0052), (0.043, 0.0042), (0.047, 0.0)]
            p.add("body", kit.lathe(prof, (s * HINGE_X, y, HINGE_Z), "y", 10, slot="metal", bev=0))


def hanger(x, turn):
    """Hook and triangle, hung at x on the rail, turned a little about the vertical."""
    y, z = RAIL_Y, RAIL_Z

    def at(dz, dy):
        return (x + dz * math.sin(turn), y + dy, z + dz * math.cos(turn))

    hook = [at(0.017 * math.cos(a), 0.003 + 0.017 * math.sin(a)) for a in
            (math.radians(d) for d in (-20, 15, 50, 90, 130, 170, 200))]
    hook = list(reversed(hook))
    hook = [at(0.0, -0.052), at(0.0, -0.030), at(-0.015, -0.012)] + hook[1:]
    return [c.tube(hook, 0.0042, 5, closed=False, slot="metal"),
            c.tube([at(0.0, -0.050), at(0.095, -0.072), at(0.188, -0.108), at(0.180, -0.122), at(0.0, -0.122),
                    at(-0.180, -0.122), at(-0.188, -0.108), at(-0.095, -0.072)], 0.0065, 5, slot="wood")]


def garment(x, length, wide, thick, seed, sleeves):
    """A shirt, coat or dress on its hanger, seen edge on from the front: flattened rings down from the neck."""
    top = RAIL_Y - 0.040
    n = 10
    rows = [(0.0, 0.045, 0.012, 0.0), (0.030, 0.100, 0.019, 0.0), (0.070, 0.205, 0.024, 0.05),
            (0.130, 0.212, 0.027, 0.12), (0.240, 0.178, 0.028, 0.22), (length * 0.55, 0.182, 0.030, 0.30),
            (length * 0.80, 0.194, 0.032, 0.36), (length, 0.200, 0.030, 0.40)]
    rings = []
    for dy, hz, hx, fold in rows:
        ring = []
        for i in range(n):
            a = 2 * math.pi * i / n
            k = 1 + fold * math.sin(5 * a + seed + dy * 3)
            sway = 0.008 * math.sin(seed + dy * 5) * (dy / length)
            ring.append((x + sway + hx * thick * k * math.cos(a), top - dy,
                         RAIL_Z + hz * wide * (1 + 0.25 * fold * math.sin(3 * a + seed)) * math.sin(a)))
        rings.append(ring)
    out = [c.loft(rings, "fabric")]
    if sleeves:
        for s in (-1, 1):
            arm = []
            for dy, dz, r in ((0.075, 0.172, 0.030), (0.160, 0.208, 0.034), (0.360, 0.214, 0.028),
                              (min(0.60, length - 0.04), 0.205, 0.022)):
                arm.append([(x + r * 0.85 * math.cos(2 * math.pi * i / 8), top - dy,
                             RAIL_Z + s * dz * wide + r * math.sin(2 * math.pi * i / 8)) for i in range(8)])
            out.append(c.loft(arm, "fabric"))
    return out


def folded(x, y, z, w, d, layers, turn):
    out = []
    for i in range(layers):
        def shape(q, i=i):
            q = q.copy()
            q.y += 0.006 * math.sin(9 * q.x + 7 * q.z + i)
            return q

        q = c.soft_box((w - 0.012 * (i % 2), 0.042, d - 0.016 * i), 0.018, shape, flat=(3, 1, 3), round_=1)
        q.rot("Y", turn + 0.05 * (i - 1))
        q.move(x, y + 0.021 + i * 0.043, z)
        out.append(q)
    return out


def rail_row(p, full):
    """The hangers, there in both states; what hangs on them and lies around goes with the looting."""
    #        x      length wide  thick  sleeves
    row = [(-0.468, 0.78, 0.98, 1.00, True), (-0.388, 0.74, 0.94, 0.90, True), (-0.305, 1.10, 1.02, 1.35, True),
           (-0.205, 0.76, 0.96, 0.95, True), (-0.122, 0.72, 0.92, 0.85, True), (-0.035, 1.18, 0.88, 1.05, False),
           (0.052, 0.80, 1.00, 1.10, True), (0.150, 1.04, 1.05, 1.45, True), (0.262, 0.70, 0.93, 0.90, True),
           (0.345, 0.94, 0.84, 0.90, False), (0.448, 0.77, 0.97, 1.05, True)]
    for i, (x, length, wide, thick, sleeves) in enumerate(row):
        p.add("hangers", *hanger(x, 0.05 * math.sin(2.3 * i)))
        if full:
            p.add("clutter", *garment(x, length, wide, thick, 1.9 * i, sleeves))
    if not full:
        return
    y = SHELF_Y + 0.022
    p.add("clutter", *folded(-0.34, y, 0.00, 0.34, 0.36, 3, 0.04))
    p.add("clutter", *folded(0.06, y, -0.02, 0.30, 0.34, 2, -0.07))
    p.add("boxes", c.box(0.27, 0.50, y, y + 0.15, -0.22, 0.12, slot="paper", bev=0.004, seg=1))
    p.add("boxes", c.box(0.262, 0.508, y + 0.15, y + 0.185, -0.228, 0.128, slot="paper", bev=0.004, seg=1))
    for x, y0, w, h in ((-0.40, OY0, 0.22, 0.12), (-0.395, OY0 + 0.12, 0.20, 0.11), (-0.12, OY0, 0.23, 0.12),
                        (0.36, OY0, 0.30, 0.17)):
        p.add("boxes", c.box(x - w / 2, x + w / 2, y0, y0 + h - 0.028, -0.20, 0.13, slot="paper", bev=0.003, seg=1))
        p.add("boxes", c.box(x - w / 2 - 0.005, x + w / 2 + 0.005, y0 + h - 0.028, y0 + h, -0.205, 0.135,
                             slot="paper", bev=0.003, seg=1))


def wardrobe(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"wardrobe_{state}", "wardrobe", state, f"wardrobe_{other}", lootable=True)
    carcass(p)
    for name, s, swing in (("door_l", -1, -cab.OPEN[0]), ("door_r", 1, cab.OPEN[1])):
        cab.door(p, name, s, OX, OY0, OY1, HINGE_YS, mid=0.93, handle=(1.045, 1.175), key=0.985)
        for q in p.parts[name]:
            q.move(0.0, 0.0, DZ)
        p.hinge(name, (s * HINGE_X, 0.0, HINGE_Z), swing if state == "open" else 0.0)
    rail_row(p, state == "closed")
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.75)
    p.anchors["interact"] = (0.0, 1.05, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"wardrobe_closed": lambda: wardrobe("closed"), "wardrobe_open": lambda: wardrobe("open")}
