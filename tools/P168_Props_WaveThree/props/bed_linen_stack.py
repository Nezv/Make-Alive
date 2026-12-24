"""A stack of folded bed linen (P373), not lootable: `bed_linen_stack`. 0.62 x 0.46 x 0.46 m.

Stands on a shelf, a table or the floor, origin at its own bottom: a folded blanket with a satin binding, folded
sheets with their layered edges, pillowcases with open hems, a ribbon round one set and a pillow on top."""
import math

import common as c
from common import kit

W, H, D = 0.62, 0.46, 0.46


def folded(p, y, w, d, h, slot, layers, dx=0.0, turn=0.0):
    """Leaves of cloth one on another, their folds rounded at the front."""
    t = h / layers
    for i in range(layers):
        hd = d / 2 - 0.004 * (i % 2)
        prof = [(-hd, y + i * t + 0.001, 0.004), (hd, y + i * t + 0.001, t * 0.48), (hd, y + (i + 1) * t, t * 0.48), (-hd, y + (i + 1) * t, 0.004)]
        pc = kit.prism(prof, -w / 2 + 0.005 * (i % 3), w / 2 - 0.004 * ((i + 1) % 3), slot=slot, bev=0.004, seg=1)
        p.add("body", pc.rot("Y", turn, (0, 0, 0)).move(dx, 0, 0))


def bed_linen_stack():
    p = c.Prop("bed_linen_stack", "bed_linen_stack")
    folded(p, 0.0, 0.580, 0.420, 0.110, "fabric", 2)
    for y in (0.020, 0.090):       # the blanket's binding
        p.add("body", c.box(-0.292, 0.292, y, y + 0.012, 0.200, 0.213, slot="enamel", bev=0.004))
    folded(p, 0.110, 0.540, 0.390, 0.064, "paper", 4, 0.008, 0.015)
    folded(p, 0.174, 0.540, 0.390, 0.064, "enamel", 4, -0.006, -0.012)
    for x in (-0.085, 0.055):      # ribbon round the upper set
        p.add("body", c.box(x, x + 0.028, 0.175, 0.2405, -0.196, 0.197, slot="wood", bev=0.001, seg=1))
    folded(p, 0.240, 0.420, 0.300, 0.048, "paper", 3, -0.030, 0.050)
    # pillow on top, sagging to its seams
    size = (0.500, 0.150, 0.340)

    def puff(q):
        u, v = q.x / 0.25, q.z / 0.17
        f = max(0.05, (1 - u ** 4) * (1 - v ** 4)) ** 0.5
        crease = 0.006 * math.sin(q.x * 31 + q.z * 17) * (1 - f * 0.5)
        y = q.y * f + (crease if q.y > 0 else 0)
        return c.Vector((q.x * (1 - 0.05 * v * v) + 0.030, y + 0.362, q.z * (1 - 0.07 * u * u) - 0.020))

    p.add("body", c.soft_box(size, 0.045, puff, flat=(10, 1, 8), round_=2, slot="enamel"))
    rim = [puff(c.Vector((x, 0.0, z))) for x, z in
           [(-0.25 + 0.05 * i, -0.17) for i in range(10)] + [(0.25, -0.17 + 0.0425 * i) for i in range(8)] +
           [(0.25 - 0.05 * i, 0.17) for i in range(10)] + [(-0.25, 0.17 - 0.0425 * i) for i in range(8)]]
    p.add("body", c.tube(rim, 0.004, 4, slot="paper"))
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.40)
    p.anchors["interact"] = (0.0, 0.20, D / 2)
    p.col = [(-W / 2, W / 2, 0.0, H, -D / 2, D / 2)]
    return p


BUILDERS = {"bed_linen_stack": bed_linen_stack}
