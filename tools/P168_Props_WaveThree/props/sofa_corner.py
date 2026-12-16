"""The L-shaped corner sofa (S107), not lootable: `sofa_corner`. 2.40 x 0.95 x 1.70 m.

The armchair's family: turned legs on metal feet, a moulded wooden frame, a piped base, its rolled arms (one at the
right end of the long run, one at the front end of the return), a leaning back along the rear and the left side, piped
seat and back cushions with buttons, and a scatter pillow in the corner."""
import math

import armchair as A
import common as c
from common import kit

W, H, D = 2.40, 0.95, 1.70
HW, BACK, FRONT = W / 2, -D / 2, D / 2
XM, ZM = -0.30, 0.05                 # the inside corner of the L
V = c.Vector
TURN = kit.Matrix.Rotation(math.pi / 2, 4, "Y")      # a back-run piece onto the left side: (x, y, z) -> (z, y, -x)


def plan(u, y):
    """The L seen from above, pulled in by u."""
    return [(-HW + u, y, BACK + u), (HW - u, y, BACK + u), (HW - u, y, ZM - u), (XM - u, y, ZM - u),
            (XM - u, y, FRONT - u), (-HW + u, y, FRONT - u)]


def legs(p):
    for x, z in ((-1.14, -0.79), (0.0, -0.79), (1.14, -0.79), (1.14, -0.01), (XM - 0.06, -0.01), (XM - 0.06, 0.79),
                 (-1.14, 0.79), (-1.14, 0.0)):
        p.add("legs", kit.lathe([(0.0, 0.0145), (0.018, 0.0165), (0.020, 0.0145)], (x, 0, z), "y", 10,
                                slot="metal", bev=0))
        p.add("legs", kit.lathe([(0.020, 0.0135), (0.058, 0.0195), (0.076, 0.0260), (0.086, 0.0300), (0.098, 0.0260),
                                 (A.RAIL0, 0.0270)], (x, 0, z), "y", 10, slot="wood", bev=0))


def base(p):
    y0, y1 = A.RAIL0, A.RAIL1
    p.add("body", c.loft([plan(u, y) for u, y in ((0.018, y0), (0.012, y0 + 0.018), (0.016, y0 + 0.028),
                                                  (0.022, y0 + 0.036), (0.022, y1))], "wood", bev=0.0015))
    p.add("body", c.loft([plan(0.019, y1 - 0.004), plan(0.019, A.BASE1)], "fabric", bev=0.016, seg=3))
    # piping along the seam over the frame
    p.add("body", c.tube(plan(0.021, y1 + 0.006), 0.0055, 4))


def arms(p):
    # the armchair's own two arms: the left one turned to close the return, the right one on the long run
    right = c.Prop("tmp", "tmp")
    A.arms(right, HW - 0.421)
    for q in right.parts["body"][5:]:
        q.transform(kit.Matrix.Translation((0, 0, -0.76 + 0.335 * 1.056)) @ kit.Matrix.Scale(1.056, 4, (0, 0, 1)))
        p.add("body", q)
    left = c.Prop("tmp", "tmp")
    A.arms(left, FRONT - 0.421)
    for q in left.parts["body"][:5]:
        q.transform(TURN)
        q.transform(kit.Matrix.Translation((-0.31 - 0.432, 0, 0)))
        p.add("body", q)


def backs(p):
    prof = [(z - 0.404, y) if len(rest) == 0 else (z - 0.404, y, rest[0]) for z, y, *rest in
            ((-0.295, 0.285), (-0.352, 0.80), (-0.356, 0.905, 0.045), (-0.382, 0.944, 0.035), (-0.436, 0.936, 0.035),
             (-0.446, 0.860, 0.04), (-0.422, 0.285))]
    outline = kit.fillet(prof, closed=False)

    def piping(x):
        return c.tube([(x, q.y if q.y < 0.5 else q.y - 0.0035, q.x + (-0.789 - q.x) * 0.10) for q in outline],
                      0.0052, 4, closed=False)

    p.add("body", kit.prism(prof, -1.188, 1.131, slot="fabric", bev=0.016, seg=3))
    p.add("body", piping(1.127))
    side = [kit.prism(prof, -0.790, 0.760, slot="fabric", bev=0.016, seg=3), piping(-0.786)]
    for q in side:
        q.transform(TURN)
        q.transform(kit.Matrix.Translation((-0.350, 0, 0)))
        p.add("body", q)


def cushion(size, r, shape, corner=2, along=4):
    return [c.soft_box(size, r, shape, flat=(5, 1, 5), round_=2),
            c.tube(c.top_edge_loop(size, r, 0.002, 1, shape, along=along, corner=corner), 0.0060, 4)]


def seat(p, part, x0, x1, z0, z1, sag):
    size = (x1 - x0 - 0.006, 0.138, z1 - z0 - 0.006)
    mid = V(((x0 + x1) / 2, 0.362, (z0 + z1) / 2))

    def shape(q):
        u, v, w = (max(-1.0, min(1.0, 2 * q[i] / size[i])) for i in range(3))
        q = q.copy()
        if v > 0:
            puff = max(0.0, 1 - u ** 4) * max(0.0, 1 - w ** 4)
            q.y += v * (0.022 * puff - sag * math.exp(-(u * u / 0.30 + w * w / 0.34)))
        return q + mid

    p.add(part, *cushion(size, 0.036, shape))


def back_cushion(p, part, x, width, side=False):
    size = (width - 0.008, 0.140, 0.470)
    buttons = [(-width * 0.2, -0.065), (width * 0.2, -0.065)]

    def shape(q):
        u, v, w = (max(-1.0, min(1.0, 2 * q[i] / size[i])) for i in range(3))
        q = q.copy()
        if v > 0:
            puff = max(0.0, 1 - u ** 4) * max(0.0, 1 - w ** 4)
            q.y += v * 0.030 * puff
        return q

    got = cushion(size, 0.040, shape)
    for bx, bz in buttons:
        top = shape(V((bx, size[1] / 2, bz))).y
        got.append(kit.lathe([(top - 0.008, 0.022), (top + 0.005, 0.019), (top + 0.010, 0.0)], (bx, 0, bz), "y", 10,
                             slot="fabric", bev=0))
    for q in got:
        q.rot("X", math.pi / 2)
        q.rot("X", math.radians(-9.5))
        q.move(x, 0.663, -0.677)
        if side:
            q.transform(TURN)
            q.transform(kit.Matrix.Translation((-0.350, 0, 0)))
    p.add(part, *got)


def pillow(p):
    size = (0.40, 0.110, 0.40)

    def shape(q):
        u, v, w = (max(-1.0, min(1.0, 2 * q[i] / size[i])) for i in range(3))
        q = q.copy()
        q.y *= 0.35 + 0.65 * max(0.0, 1 - u * u) ** 0.5 * max(0.0, 1 - w * w) ** 0.5
        return q

    got = cushion(size, 0.030, shape)
    for q in got:
        q.rot("X", math.pi / 2)
        q.rot("X", math.radians(-16))
        q.rot("Y", math.radians(45))
        q.move(-0.78, 0.625, -0.46)
    p.add("pillow", *got)


def sofa_corner():
    p = c.Prop("sofa_corner", "sofa_corner")
    base(p)
    arms(p)
    backs(p)
    legs(p)
    seat(p, "seat_corner", -1.050, XM, -0.705, ZM + 0.012, 0.018)
    seat(p, "seat_return", -1.050, XM + 0.008, ZM + 0.012, 0.700, 0.014)
    seat(p, "seat_middle", XM, 0.375, -0.705, ZM + 0.012, 0.030)
    seat(p, "seat_right", 0.375, 1.047, -0.705, ZM + 0.012, 0.022)
    back_cushion(p, "back_corner", -0.625, 0.650)
    back_cushion(p, "back_middle", 0.037, 0.672)
    back_cushion(p, "back_right", 0.711, 0.672)
    back_cushion(p, "back_side_a", 0.250, 0.620, side=True)       # x runs towards -z once turned
    back_cushion(p, "back_side_b", -0.380, 0.636, side=True)
    pillow(p)
    p.anchors["front"] = (0.35, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.35, 0.50, -0.10)
    p.col = [(-HW, HW, 0.0, 0.43, BACK, ZM), (-HW, XM, 0.0, 0.43, ZM, FRONT),
             (-HW, HW, 0.43, H, BACK, -0.66), (-HW, -1.01, 0.43, H, -0.66, 0.70),
             (1.047, HW, 0.43, 0.64, -0.66, ZM), (-1.01, XM, 0.43, 0.64, 0.697, FRONT)]
    return p


BUILDERS = {"sofa_corner": sofa_corner}
