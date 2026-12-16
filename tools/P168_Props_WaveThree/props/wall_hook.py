"""The wall hook (S107 batch 45), not lootable: `wall_hook`. 0.24 x 0.34 x 0.20 m.

It hangs on the wall of the military dormitory and sergeant's room: the
origin is at its own bottom, flat backed, and the room lifts it. One heavy
steel hook on a vertical backplate: a screwed plate with a central rib, a
long upper J-hook with a ball tip for a coat or webbing, a shorter lower
hook for a hat or bag, and triangular gussets tying the upper hook's root
to the plate. A single metal unit, unlike the wooden board of five double
hooks in the `coat_hooks`."""
import math

import common as c
from common import kit

W, H, D = 0.24, 0.34, 0.20
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def ball(p, y, z, r):
    prof = [(-r, 0.0), (-r * 0.55, r * 0.92), (0.0, r), (r * 0.55, r * 0.92), (r, 0.0)]
    p.add("body", kit.lathe(prof, (0.0, y, z), "y", 12, slot="metal", bev=0))


def wall_hook():
    p = c.Prop("wall_hook", "wall_hook")
    # the vertical backplate, full height so it stands on its own bottom edge
    p.add("body", c.box(-0.090, 0.090, 0.0, H, BACK, -0.055, slot="metal", bev=0.006, seg=1))
    p.add("body", c.box(-0.100, 0.100, H - 0.035, H, BACK, -0.048, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-0.100, 0.100, 0.0, 0.035, BACK, -0.048, slot="metal", bev=0.003, seg=1))
    # a central rib down the plate's face and a blank maker's plate at its head
    p.add("body", c.box(-0.026, 0.026, 0.045, 0.295, -0.055, -0.032, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.045, 0.045, 0.288, 0.320, -0.048, -0.040, slot="enamel", bev=0.001, seg=1))
    # the four fixing screws, dark heads proud of the plate
    for x, y in ((-0.062, 0.045), (0.062, 0.045), (-0.062, 0.295), (0.062, 0.295)):
        p.add("body", kit.cyl(0.009, -0.055, -0.044, (x, y), "z", 10, slot="plastic", bev=0.001))
    # triangular gussets either side of the upper hook's root
    for sx in (-1, 1):
        prof = [(-0.052, 0.145), (-0.052, 0.265), (0.010, 0.205)]
        p.add("body", kit.prism(prof, sx * 0.052 - 0.004, sx * 0.052 + 0.004, slot="metal", bev=0.001, seg=1))
    # the long upper hook: out from the rib, then curving up to its ball tip
    up = [(0.0, 0.205, -0.045), (0.0, 0.205, 0.015), (0.0, 0.222, 0.056), (0.0, 0.255, 0.074),
          (0.0, 0.292, 0.080)]
    p.add("body", c.tube(up, 0.013, 10, closed=False, slot="metal"))
    ball(p, 0.298, 0.080, 0.019)
    # the shorter lower hook for a hat or a bag
    lo = [(0.0, 0.125, -0.045), (0.0, 0.108, 0.005), (0.0, 0.112, 0.045), (0.0, 0.132, 0.062)]
    p.add("body", c.tube(lo, 0.011, 10, closed=False, slot="metal"))
    ball(p, 0.136, 0.062, 0.016)
    p.anchors["front"] = (0.0, H / 2, FRONT + 0.40)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"wall_hook": wall_hook}
