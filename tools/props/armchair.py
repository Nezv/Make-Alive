"""The armchair (S107), not lootable: `armchair`. 0.85 x 0.95 x 0.90 m.

Turned front legs and tapered back ones with metal feet, a moulded wooden frame showing under the upholstery, a row
of upholstery nails above it, rolled arms with a piped facing, a leaning back, a piped seat cushion that has sagged
where people sat, and a piped back cushion with three buttons.

The sofa (sofa.py) is built from the same functions: `dx` moves each side that much further out."""
import math

import common as c
from common import kit

W, H, D = 0.85, 0.95, 0.90
HW, BACK, FRONT = W / 2, -D / 2, D / 2

RAIL0, RAIL1 = 0.115, 0.158          # the wooden frame
BASE1 = 0.300                        # top of the upholstered base
V = c.Vector


def legs(p, dx=0.0):
    for s in (-1, 1):
        # front: turned, with a collar and a metal foot
        x, z = s * (0.352 + dx), 0.368
        p.add("legs", kit.lathe([(0.0, 0.0145), (0.018, 0.0165), (0.020, 0.0145)], (x, 0, z), "y", 16,
                                slot="metal", bev=0.0008))
        p.add("legs", kit.lathe([(0.020, 0.0135), (0.058, 0.0195), (0.074, 0.0260), (0.080, 0.0210), (0.086, 0.0300),
                                 (0.094, 0.0300), (0.100, 0.0245), (RAIL0, 0.0270)], (x, 0, z), "y", 16,
                                slot="wood", bev=0))
        # back: square, tapered, raked backwards
        x = s * (0.350 + dx)
        rings = []
        for y, half, zc in ((0.0, 0.015, -0.416), (0.016, 0.0165, -0.412), (RAIL0, 0.026, -0.385)):
            rings.append([(x - half, y, zc - half), (x + half, y, zc - half), (x + half, y, zc + half),
                          (x - half, y, zc + half)])
        p.add("legs", c.loft(rings, "wood", bev=0.003, seg=2))
        p.add("legs", c.box(x - 0.0165, x + 0.0165, 0.0, 0.016, -0.433, -0.399, slot="metal", bev=0.002, seg=1))


def frame(p, dx=0.0, base_flat=(8, 2, 8), nail_sides=7, nails_front=27, belly=0.008):
    rail = c.plan_loft(0.412 + dx, -0.425, 0.428, [(0.006, RAIL0), (0.001, RAIL0 + 0.006), (0.0, RAIL0 + 0.018),
                                              (0.004, RAIL0 + 0.026), (0.004, RAIL0 + 0.030), (0.010, RAIL0 + 0.036),
                                              (0.010, RAIL1)], bev=0.0015)
    p.add("body", rail)
    # the upholstered base, a little full in front
    size = (0.806 + 2 * dx, BASE1 - RAIL1 + 0.006, 0.838)
    mid = V((0.0, (RAIL1 + BASE1) / 2 - 0.003, -0.002))

    def fill(q):
        u, v, w = (2 * q[i] / size[i] for i in range(3))
        q = q.copy()
        q.z += belly * max(0.0, w) ** 6 * max(0.0, 1 - u * u) * max(0.0, 1 - v * v)
        return q + mid

    p.add("body", c.soft_box(size, 0.018, fill, flat=base_flat, round_=2))
    # piping along the seam over the frame, front and sides
    y, x, z = RAIL1 + 0.004, 0.401 + dx, 0.415
    path = [(x, y, -0.40 + 0.80 * i / 8) for i in range(8)]
    path += [(x - 0.004, y, z - 0.004)]
    path += [(x - 0.012 - (2 * x - 0.024) * i / 10, y, z + 0.001) for i in range(11)]
    path += [(-x + 0.004, y, z - 0.004)]
    path += [(-x, y, 0.40 - 0.80 * i / 8) for i in range(8)]
    p.add("body", c.tube(path, 0.0050, 5, closed=False))
    # upholstery nails above it
    def nail(at, axis):
        prof = [(0.0, 0.0068), (0.0022, 0.0058), (0.0036, 0.0030), (0.0040, 0.0)]
        s = 1 if axis[0] == "+" else -1
        return kit.lathe([(s * t, r) for t, r in prof], at, axis[1], nail_sides, slot="metal", bev=0)

    y = RAIL1 + 0.024
    for i in range(nails_front):
        p.add("body", nail((-0.377 - dx + (0.754 + 2 * dx) * i / (nails_front - 1), y, 0.416), "+z"))
    for s in (-1, 1):
        for i in range(27):
            p.add("body", nail((s * (0.4025 + dx), y, -0.39 + 0.775 * i / 26), "+x" if s > 0 else "-x"))


# the right arm's cross-section: up the inside, over the roll, back under it and down the outside
ROLL = (0.350, 0.566, 0.075)


def arm_outline():
    cx, cy, r = ROLL
    pts = [(0.268, 0.285), (0.268, 0.535)]
    pts += kit.arc(cx - 0.004, cy, r, 180, -48, 14)
    pts += [(0.384, 0.486), (0.390, 0.440), (0.398, 0.285)]
    return pts


def arms(p, dx=0.0):
    for s in (-1, 1):
        outline = [(s * (x + dx), y) for x, y in arm_outline()]
        if s < 0:
            outline.reverse()
        p.add("body", kit.section(outline, -0.335, 0.410, slot="fabric", bev=0.012, seg=3))
        # the facing: a padded panel on the front of the arm, piped round
        centre = V((s * (0.340 + dx), 0.50))

        def inset(k):
            return [(s * (centre.x * s + (x + dx - centre.x * s) * k), centre.y + (y - centre.y) * (1 - (1 - k) * 0.55))
                    for x, y in arm_outline()]

        face = inset(0.84)
        rings = [[(x, y, 0.405) for x, y in face], [(x, y, 0.418) for x, y in face],
                 [(x, y, 0.423) for x, y in inset(0.74)]]
        p.add("body", c.loft(rings, "fabric"))
        p.add("body", c.tube([(x, y, 0.4165) for x, y in face], 0.0055, 5))
        # the roll's button end
        cx, cy, _ = ROLL
        p.add("body", kit.lathe([(0.420, 0.019), (0.427, 0.017), (0.431, 0.009), (0.432, 0.0)],
                                (s * (cx - 0.005 + dx), cy + 0.004, 0), "z", 14, slot="fabric", bev=0))
        # a seam along the top of the roll's outer shoulder
        a = math.radians(38)
        sx = s * (cx - 0.004 + 0.0765 * math.cos(a) + dx)
        sy = cy + 0.0765 * math.sin(a)
        p.add("body", c.tube([(sx, sy, -0.325 + 0.738 * i / 14) for i in range(15)], 0.0042, 5, closed=False))


def back(p, dx=0.0):
    # the back's side view (z, y): leaning, a rounded top rail
    prof = [(-0.295, 0.285), (-0.352, 0.80), (-0.356, 0.905, 0.045), (-0.382, 0.944, 0.035), (-0.436, 0.936, 0.035),
            (-0.446, 0.860, 0.04), (-0.422, 0.285)]
    half = 0.352 + dx
    p.add("body", kit.prism(prof, -half, half, slot="fabric", bev=0.016, seg=3))
    outline = kit.fillet(prof, closed=False)
    for s in (-1, 1):
        # pulled in from the very edge, onto the bevel
        pts = [(s * (half - 0.004), q.y if q.y < 0.5 else q.y - 0.0035, q.x + (-0.385 - q.x) * 0.05) for q in outline]
        p.add("body", c.tube(pts, 0.0050, 5, closed=False))
    # a seam down the outside back
    for s in (-1, 1):
        p.add("body", c.tube([(s * (0.24 + dx), 0.30 + 0.55 * i / 10, -0.4224 - 0.023 * i / 10) for i in range(11)], 0.0036, 5,
                             closed=False))


def seat(p, x=0.0, width=0.534, part="seat_cushion", flat=(18, 2, 20), round_=3, along=14, corner=4):
    size = (width, 0.138, 0.640)
    mid = V((x, 0.362, 0.112))

    def shape(q):
        u, v, w = (max(-1.0, min(1.0, 2 * q[i] / size[i])) for i in range(3))
        q = q.copy()
        puff = max(0.0, 1 - u ** 4) * max(0.0, 1 - w ** 4)
        if v > 0:
            q.y += v * (0.022 * puff - 0.031 * math.exp(-(u * u / 0.30 + (w + 0.05) ** 2 / 0.34)))
            # creases running in from the front corners
            for s in (-1, 1):
                d = (u - s * 0.72) * s * 0.7 + (w - 0.62) * 0.7
                far = math.exp(-((u - s * 0.66) ** 2 + (w - 0.60) ** 2) / 0.07)
                q.y -= v * 0.0065 * far * math.cos(d * 22)
        side = max(0.0, 1 - v * v)
        q.x += 0.009 * u * side * max(0.0, 1 - w ** 4)
        q.z += 0.013 * w * side * max(0.0, 1 - u ** 4)
        return q + mid

    p.add(part, c.soft_box(size, 0.036, shape, flat=flat, round_=round_))
    for sign in (1, -1):
        p.add(part, c.tube(c.top_edge_loop(size, 0.036, 0.0022, sign, shape, along=along, corner=corner), 0.0058, 5))


def back_cushion(p, x=0.0, width=0.530, part="back_cushion", flat=(22, 2, 18), round_=3, along=14, corner=4,
                 gap=0.135, sides=14):
    # made lying down (thickness along y), then stood up and leaned back
    size = (width, 0.140, 0.470)
    buttons = [(-gap, -0.065), (0.0, -0.065), (gap, -0.065)]

    def dent(x, z):
        return sum(math.exp(-((x - bx) ** 2 + (z - bz) ** 2) / 0.034 ** 2) for bx, bz in buttons)

    def shape(q):
        u, v, w = (max(-1.0, min(1.0, 2 * q[i] / size[i])) for i in range(3))
        q = q.copy()
        puff = max(0.0, 1 - u ** 4) * max(0.0, 1 - w ** 4)
        if v > 0:
            q.y += v * (0.030 * puff * (1 + 0.18 * w) - 0.030 * dent(q.x, q.z))
        side = max(0.0, 1 - v * v)
        q.x += 0.008 * u * side * max(0.0, 1 - w ** 4)
        q.z += 0.008 * w * side * max(0.0, 1 - u ** 4)
        return q

    got = [c.soft_box(size, 0.040, shape, flat=flat, round_=round_),
           c.tube(c.top_edge_loop(size, 0.040, 0.0022, 1, shape, along=along, corner=corner), 0.0058, 5)]
    for bx, bz in buttons:
        top = shape(V((bx, size[1] / 2, bz))).y
        got.append(kit.lathe([(top - 0.003, 0.0165), (top + 0.004, 0.0150), (top + 0.0085, 0.0085),
                              (top + 0.0095, 0.0)], (bx, 0, bz), "y", sides, slot="fabric", bev=0))
    lean = math.radians(-9.5)
    for q in got:
        q.rot("X", math.pi / 2)                # its face now looks +z, its length hangs down
        q.rot("X", lean)
        q.move(x, 0.663, -0.273)
    p.add(part, *got)


def armchair():
    p = c.Prop("armchair", "armchair")
    frame(p)
    arms(p)
    back(p)
    seat(p)
    back_cushion(p)
    legs(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.50, 0.30)
    # the seat with the arms, and the back
    p.col = [(-HW, HW, 0.0, 0.64, BACK, FRONT), (-0.355, 0.355, 0.64, H, BACK, -0.17)]
    return p


BUILDERS = {"armchair": armchair}
