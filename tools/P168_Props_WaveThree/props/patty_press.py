"""The patty press (S107 batch 58), not lootable: `patty_press`. 0.28 x 0.30 x 0.34 m.

A manual hamburger press for the burger bar's line, standing on the counter (the origin is on the counter under it):
a steel base plate with a raised lip, a rear post, a long lever arm with a plastic grip reaching over the front, and
a round pressing head on a stem above a round patty of ground beef, a sheet of paper laid under it."""
import common as c
from common import kit

W, H, D = 0.28, 0.30, 0.34
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CZ = 0.03                       # the head's and the patty's centre (z)


def press(p):
    # the base plate with its lip, and four rubber feet
    p.add("body", c.box(-HW, HW, 0.008, 0.030, BACK, FRONT, slot="metal", bev=0.004))
    for x in (-0.11, 0.11):
        for z in (-0.14, 0.14):
            p.add("body", kit.cyl(0.015, 0.0, 0.008, (x, z), "y", 8, slot="plastic", bev=0))
    # the rear post and the pivot
    p.add("body", c.box(-0.04, 0.04, 0.030, 0.205, BACK, BACK + 0.050, slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.015, -0.055, 0.055, (0.205, BACK + 0.025), "x", 10, slot="metal", bev=0.001))
    # the lever: two flat bars either side of the stem up front, joined, then a single rod to the grip
    for s in (-1, 1):
        p.add("body", c.box(s * 0.032 - 0.007, s * 0.032 + 0.007, 0.190, 0.222, BACK + 0.010, CZ + 0.020, slot="metal",
                            bev=0.002))
    p.add("body", c.box(-0.039, 0.039, 0.190, 0.222, CZ - 0.020, CZ + 0.040, slot="metal", bev=0.003))
    p.add("body", kit.cyl(0.011, CZ + 0.040, FRONT - 0.045, (0.0, 0.206), "z", 8, slot="metal", bev=0.0))
    p.add("body", kit.lathe([(FRONT - 0.130, 0.017), (FRONT - 0.040, 0.019), (FRONT - 0.004, 0.014)], (0.0, 0.206, 0.0),
                            "z", 12, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.014, FRONT - 0.004, FRONT - 0.002, (0.0, 0.206), "z", 12, slot="plastic", bev=0))
    # the stem and the pressing head
    p.add("body", kit.cyl(0.011, 0.100, 0.205, (0.0, CZ), "y", 10, slot="metal", bev=0))
    p.add("body", kit.lathe([(0.082, 0.0), (0.082, 0.088), (0.092, 0.092), (0.100, 0.082), (0.106, 0.020), (0.108, 0.0)],
                            (0.0, 0.0, CZ), "y", 24, slot="metal", bev=0))
    p.add("body", kit.cyl(0.020, 0.100, 0.112, (0.0, CZ), "y", 10, slot="metal", bev=0))


def patty(p):
    y = 0.030
    p.add("clutter", kit.cyl(0.085, y, y + 0.002, (0.0, CZ), "y", 20, slot="paper", bev=0))
    p.add("clutter", kit.lathe([(y + 0.002, 0.0), (y + 0.002, 0.078), (y + 0.012, 0.080), (y + 0.046, 0.078),
                                (y + 0.050, 0.0)], (0.0, 0.0, CZ), "y", 20, slot="fabric", bev=0))


def patty_press():
    p = c.Prop("patty_press", "patty_press")
    press(p)
    patty(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.15, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"patty_press": patty_press}
