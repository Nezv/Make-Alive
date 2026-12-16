"""The low bathroom bench with a drawer (S107), lootable: `bath_bench_closed` and `bath_bench_open`.
0.60 x 0.50 x 0.40 m with its towels (the seat is at 0.39).

Painted white: two slab sides standing on the floor, a seat, a boarded back, a rail under the drawer with open space
below, and one deep drawer with a dark bar handle. Three folded towels on top, gone once looted."""
import math

import common as c
from common import kit

W, H, D = 0.60, 0.50, 0.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SEAT = 0.390
FACE = 0.163          # the front of the carcass; the drawer front and handle stand proud of it
IN = HW - 0.040
Y0, Y1 = 0.150, 0.352  # the drawer opening


def carcass(p):
    for s in (-1, 1):
        x0, x1 = sorted((s * IN, s * (HW - 0.008)))
        p.add("body", c.box(x0, x1, 0.0, SEAT - 0.035, BACK, FACE, slot="enamel", bev=0.004))
    p.add("body", c.box(-HW, HW, SEAT - 0.038, SEAT, BACK, FACE + 0.012, slot="enamel", bev=0.008))
    p.add("body", c.box(-IN, IN, Y0 - 0.032, Y0, BACK + 0.010, FACE, slot="enamel", bev=0.003))
    p.add("body", c.box(-IN, IN, 0.060, SEAT - 0.035, BACK, BACK + 0.012, slot="enamel", bev=0.002, seg=1))


def drawer(p, pull):
    a0, a1, b0, b1 = -IN + 0.004, IN - 0.004, Y0 + 0.003, Y1 - 0.003
    zb, zf = FACE - 0.012, FACE + 0.008
    back = BACK + 0.030
    n = "drawer_1"
    p.add(n, c.box(a0, a1, b0, b1, zb, zf, slot="enamel", bev=0.003))
    p.add(n, c.frame_loft(a0 + 0.022, a1 - 0.022, b0 + 0.022, b1 - 0.022,
                          [(0.0, zf - 0.001), (0.003, zf + 0.003), (0.012, zf + 0.003), (0.015, zf - 0.001)],
                          slot="enamel"))
    for xa in (a0 + 0.008, a1 - 0.020):
        p.add(n, c.box(xa, xa + 0.012, b0 + 0.006, b1 - 0.040, back, zb + 0.002, slot="wood", bev=0.002, seg=1))
    p.add(n, c.box(a0 + 0.018, a1 - 0.018, b0 + 0.006, b1 - 0.048, back, back + 0.012, slot="wood", bev=0.002, seg=1))
    p.add(n, c.box(a0 + 0.018, a1 - 0.018, b0 + 0.010, b0 + 0.020, back + 0.008, zb + 0.002, slot="wood", bev=0))
    y = (b0 + b1) / 2 + 0.030
    for x in (-0.070, 0.070):
        p.add(n, kit.cyl(0.0065, zf - 0.001, zf + 0.020, (x, y), "z", 10, slot="plastic", bev=0))
    p.add(n, kit.cyl(0.0075, -0.092, 0.092, (y, zf + 0.0205), "x", 12, slot="plastic", bev=0.002))
    p.slide(n, (0.0, Y0, FACE), pull)


def towel(w, h, d, x, y, z, turn, slot, phase):
    """Folded once over: a soft slab with the fold's crease along its front and sides, a little uneven."""
    def deform(v):
        side = max(abs(v.x) / (w / 2), abs(v.z) / (d / 2))
        if abs(v.y) < h * 0.12 and side > 0.9 and v.z > -d * 0.45:
            v.x *= 1.0 - 0.022 * h / 0.034
            v.z -= 0.009
        if v.y > 0:
            v.y += 0.0025 * math.sin(v.x * 31 + phase) * math.cos(v.z * 27 + phase)
        return v

    t = c.soft_box((w, h, d), h * 0.44, deform, flat=(8, 2, 6), round_=3, slot=slot)
    t.rot((0, 1, 0), turn)
    t.move(x, y + h / 2, z)
    stripes = []
    for dx in (0.30, 0.37):
        s = c.box(w * dx - 0.006, w * dx + 0.006, h / 2 - 0.004, h / 2 + 0.0032, -d / 2 + 0.018, d / 2 - 0.018,
                  slot="paper", bev=0.0015, seg=1)
        s.rot((0, 1, 0), turn)
        s.move(x, y + h / 2, z)
        stripes.append(s)
    return [t] + stripes


def towels(p):
    p.add("clutter", *towel(0.380, 0.040, 0.270, -0.030, SEAT, -0.020, 0.04, "fabric", 0.3))
    p.add("clutter", *towel(0.355, 0.036, 0.255, -0.022, SEAT + 0.038, -0.024, -0.07, "enamel", 1.7))
    p.add("clutter", *towel(0.330, 0.036, 0.240, -0.034, SEAT + 0.072, -0.018, 0.09, "fabric", 3.1))


def bench(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"bath_bench_{state}", "bath_bench", state, f"bath_bench_{other}", lootable=True)
    carcass(p)
    drawer(p, 0.230 if state == "open" else 0.0)
    if state == "closed":
        towels(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.26, FRONT)
    p.col = [(-HW, HW, 0.0, SEAT, BACK, FRONT)]
    return p


BUILDERS = {"bath_bench_closed": lambda: bench("closed"), "bath_bench_open": lambda: bench("open")}
