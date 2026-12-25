"""The bank's canvas cash bag (S107 batch 68): `coin_bag`. 0.30 x 0.07 x 0.22 m, hand sized.

A flat zipped canvas bag lying on its side: a filled, soft-edged body, the stiff mouth along the back with its zip,
slider and pull, and a stitched line round the top face."""
import common as c
from common import kit

W, H, D = 0.30, 0.07, 0.22
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def coin_bag():
    p = c.Prop("coin_bag", "coin_bag")
    add = lambda *q: p.add("body", *q)

    def fill(q):
        u, w = q.x / 0.145, (q.z - 0.0) / 0.09
        k = max(0.0, 1 - u * u) * max(0.0, 1 - w * w)
        y = q.y + (0.026 * k if q.y > 0 else 0.0)
        pinch = 1.0 - 0.45 * max(0.0, -w) ** 3          # thinner towards the mouth
        return c.Vector((q.x * (1.0 - 0.05 * k), 0.018 + y * pinch, q.z + 0.012))
    add(c.soft_box((0.290, 0.036, 0.180), 0.016, fill, flat=(12, 1, 10), round_=3, slot="fabric"))
    # the mouth: a flat band with the zip along it
    add(c.box(-0.146, 0.146, 0.004, 0.026, -0.104, -0.072, "fabric", 0.006))
    add(c.box(-0.130, 0.130, 0.025, 0.029, -0.093, -0.083, "plastic", 0.001))
    add(c.box(0.108, 0.126, 0.028, 0.035, -0.097, -0.079, "metal", 0.002))
    add(c.tube([(0.124, 0.032, -0.088), (0.140, 0.030, -0.080), (0.144, 0.020, -0.064)], 0.0022, 5, closed=False,
               slot="metal"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.4)
    p.anchors["interact"] = (0.0, 0.05, 0.08)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"coin_bag": coin_bag}
