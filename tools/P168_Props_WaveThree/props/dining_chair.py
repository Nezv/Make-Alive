"""The dining chair (S107), one model: 0.45 x 0.92 x 0.50 m.

Raked back posts that are the back legs, turned front legs, a seat frame wider in front with a piped upholstered pad,
a curved top rail, three slats on a lower rail, and low stretchers."""
import common as c
from common import kit
from mathutils import Vector

W, H, D = 0.45, 0.92, 0.50
HW, BACK, FRONT = W / 2, -D / 2, D / 2

SEAT0, SEAT1 = 0.395, 0.450           # the seat frame
BX, FX = 0.185, 0.192                 # back and front leg centres
BZ, FZ = -0.195, 0.205


def post_z(y):
    """The middle of a back post above the seat."""
    return -0.195 - 0.033 * max(0.0, y - SEAT1) / (H - SEAT1)


def legs(p):
    for s in (-1, 1):
        path = [(-0.226, 0.0), (BZ, 0.420, 0.12), (post_z(0.62), 0.620), (post_z(H - 0.004), H - 0.004)]
        p.add("body", kit.sweep(path, 0.036, 0.040, x=s * BX, slot="wood", bev=0.002, seg=1))
        p.add("body", kit.lathe([(0.0, 0.0145), (0.006, 0.017), (0.030, 0.018), (0.042, 0.0135), (0.054, 0.019),
                                 (0.250, 0.0215), (0.325, 0.0235), (0.340, 0.017), (0.352, 0.024),
                                 (0.364, 0.021)], (s * FX, 0, FZ), "y", 14, slot="wood", bev=0))
        p.add("body", c.box(s * FX - 0.023, s * FX + 0.023, 0.360, SEAT1, FZ - 0.023, FZ + 0.023, bev=0.004))


def seat(p):
    # rails
    p.add("body", c.box(-FX, FX, SEAT0, SEAT1, FZ - 0.008, FZ + 0.016, bev=0.004))
    p.add("body", c.box(-BX, BX, SEAT0, SEAT1, BZ - 0.012, BZ + 0.012, bev=0.003))
    for s in (-1, 1):
        pts = [(s * (BX - 0.014), BZ), (s * (BX + 0.014), BZ), (s * (FX + 0.016), FZ), (s * (FX - 0.012), FZ)]
        if s < 0:
            pts.reverse()
        p.add("body", kit.plan(pts, SEAT0 + 0.002, SEAT1 - 0.002, slot="wood", bev=0.003, seg=1))
    # the pad, narrower towards the back, a little domed
    size, r = (0.385, 0.042, 0.385), 0.017

    def shape(v):
        t = (v.z / size[2]) + 0.5
        x = v.x * (0.88 + 0.12 * t)
        dome = max(0.0, 1 - (2 * v.x / size[0]) ** 2) * max(0.0, 1 - (2 * v.z / size[2]) ** 2)
        return Vector((x, v.y + (0.014 * dome if v.y > 0 else 0.0), v.z))

    y, z = SEAT1 + 0.016, 0.022
    p.add("body", c.soft_box(size, r, shape, flat=(8, 1, 8), round_=3).move(0, y, z))
    loop = c.top_edge_loop(size, r, 0.0005, 1, shape, along=8, corner=4)
    p.add("body", c.tube([q + Vector((0, y, z)) for q in loop], 0.0042, 6))


def back(p):
    # the top rail, bowed backwards, its upper edge arched
    n = 10
    for y0, y1, bow, rise in ((0.815, 0.895, 0.012, 0.022), (0.545, 0.580, 0.008, 0.0)):
        rings = []
        for i in range(n + 1):
            u = -1 + 2 * i / n
            x = u * (BX - 0.012)
            z = post_z((y0 + y1) / 2) - bow * (1 - u * u)
            top = y1 + rise * (1 - u * u)
            rings.append([(x, y0, z - 0.009), (x, y0, z + 0.009), (x, top, z + 0.009), (x, top, z - 0.009)])
        p.add("body", c.loft(rings, "wood", bev=0.003))
    for x, w in ((-0.082, 0.032), (0.0, 0.062), (0.082, 0.032)):
        u = x / (BX - 0.012)
        z0 = post_z(0.562) - 0.008 * (1 - u * u)
        z1 = post_z(0.855) - 0.012 * (1 - u * u)
        prof = [(z0 - 0.006, 0.572), (z0 + 0.006, 0.572), (z1 + 0.006, 0.825), (z1 - 0.006, 0.825)]
        p.add("body", kit.prism(prof, x - w / 2, x + w / 2, slot="wood", bev=0.0025, seg=1))


def stretchers(p):
    for s in (-1, 1):
        a, b = Vector((s * BX, 0.165, -0.214)), Vector((s * FX, 0.165, FZ))
        p.add("body", c.tube([a, (a + b) / 2, b], 0.0115, 10, closed=False, slot="wood"))
    p.add("body", c.tube([(-0.189, 0.165, 0.0), (0.0, 0.165, 0.0), (0.189, 0.165, 0.0)], 0.0105, 10, closed=False,
                         slot="wood"))
    p.add("body", c.tube([(-BX, 0.250, -0.206), (0.0, 0.250, -0.206), (BX, 0.250, -0.206)], 0.0105, 10, closed=False,
                         slot="wood"))


def dining_chair():
    p = c.Prop("dining_chair", "dining_chair")
    legs(p)
    seat(p)
    back(p)
    stretchers(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, SEAT1 + 0.05, FRONT)
    # the boxes' bounds are the footprint the room reserves: the full 0.45 x 0.50
    p.col = [(-HW, HW, 0.0, 0.49, BACK, FRONT),(-HW + 0.02, HW - 0.02, 0.49, H, BACK, -0.17)]
    return p


BUILDERS = {"dining_chair": dining_chair}
