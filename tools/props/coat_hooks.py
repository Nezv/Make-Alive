"""The wall coat hooks (S107 batch 41), not lootable: `coat_hooks`. 1.20 x 0.24 x 0.16 m.

It hangs on the wall: the origin is at its own bottom, flat backed, and the room lifts it. A wooden board with
a cap rail top and bottom, five double coat hooks on screwed plates: an upper hook curving up for coats and a
lower, shorter one for hats or bags, both with ball tips."""
import common as c
from common import kit

W, H, D = 1.20, 0.24, 0.16
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def ball(p, x, y, z, r):
    prof = [(-r, 0.0), (-r * 0.55, r * 0.92), (0.0, r), (r * 0.55, r * 0.92), (r, 0.0)]
    p.add("body", kit.lathe(prof, (x, y, z), "y", 12, slot="metal", bev=0))


def hook(p, x):
    # the screwed mounting plate on the board's face
    p.add("body", c.box(x - 0.026, x + 0.026, 0.070, 0.170, -0.045, -0.037, slot="metal", bev=0.002, seg=1))
    for y in (0.086, 0.154):
        p.add("body", kit.cyl(0.007, -0.037, -0.032, (x, y), "z", 10, slot="plastic", bev=0))
    # the upper hook for a coat: out from the plate, then curving up to its ball tip
    up = [(x, 0.130, -0.040), (x, 0.130, 0.015), (x, 0.158, 0.052), (x, 0.202, 0.062), (x, 0.228, 0.048)]
    p.add("body", c.tube(up, 0.009, 8, closed=False, slot="metal"))
    ball(p, x, 0.224, 0.048, 0.013)
    # the lower hook, shorter, for hats and bags
    lo = [(x, 0.092, -0.040), (x, 0.072, 0.008), (x, 0.076, 0.042), (x, 0.102, 0.054)]
    p.add("body", c.tube(lo, 0.0085, 8, closed=False, slot="metal"))
    ball(p, x, 0.102, 0.054, 0.0115)


def coat_hooks():
    p = c.Prop("coat_hooks", "coat_hooks")
    p.add("body", c.box(-HW, HW, 0.030, 0.210, BACK, -0.045, slot="wood", bev=0.004, seg=1))
    p.add("body", c.box(-HW, HW, 0.210, H, BACK, -0.052, slot="wood", bev=0.004, seg=1))
    p.add("body", c.box(-HW, HW, 0.0, 0.030, BACK, -0.038, slot="wood", bev=0.004, seg=1))
    for x in (-0.480, -0.240, 0.0, 0.240, 0.480):
        hook(p, x)
    p.anchors["front"] = (0.0, 0.12, FRONT + 0.40)
    p.anchors["interact"] = (0.0, 0.12, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"coat_hooks": coat_hooks}
