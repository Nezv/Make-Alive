"""The conference table (S107 batch 50), not lootable: `conference_table`. 2.80 x 0.75 x 1.30 m.

Free standing in the middle of a police briefing room, a commercial meeting
room or a supermarket back office: a long boat-shaped top in five segments,
widest (1.30 m) at the middle and narrower at the ends, with a dark edge
apron under it and two cable grommets on its centre line, carried on two
panel legs joined by a long cable spine under the top. The boat top and
spine set it apart from the rectangular `briefing_table` and the domestic
`dining_table`."""
import common as c
from common import kit

W, H, D = 2.80, 0.75, 1.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP0 = 0.700                       # underside of the top slab
TOP = 0.745                        # top face
SEGS = ((-1.400, -0.840, 0.520), (-0.840, -0.280, 0.600), (-0.280, 0.280, 0.650),
        (0.280, 0.840, 0.600), (0.840, 1.400, 0.520))   # x0, x1, half-depth: the boat curve


def top(p):
    for x0, x1, hd in SEGS:
        p.add("body", c.box(x0 + 0.001, x1 - 0.001, TOP0, TOP, -hd, hd, slot="wood",
                            bev=0.003, seg=1))
        # the dark edge apron under each segment, inset from its faces
        p.add("body", c.box(x0 + 0.010, x1 - 0.010, TOP0 - 0.038, TOP0 + 0.001,
                            -(hd - 0.045), hd - 0.045, slot="plastic", bev=0.002, seg=1))
    # two cable grommets on the centre line, seated into the top
    for x in (-0.700, 0.700):
        p.add("body", kit.cyl(0.045, TOP - 0.005, TOP + 0.004, (x, 0.0), "y", 18, slot="plastic", bev=0.001))
        p.add("body", kit.cyl(0.022, TOP - 0.003, TOP + 0.005, (x, 0.0), "y", 12, slot="metal", bev=0.001))


def legs(p):
    # two panel legs near the ends, on glide feet, with a recessed modesty spine between them
    for s in (-1, 1):
        x0, x1 = sorted((s * 1.180, s * 1.090))
        p.add("body", c.box(x0, x1, 0.035, TOP0, -0.480, 0.480, slot="metal", bev=0.004, seg=1))
        p.add("body", c.box(x0 - 0.012, x1 + 0.012, 0.0, 0.038, -0.510, 0.510, slot="plastic",
                            bev=0.003, seg=1))
        for z in (-0.440, 0.440):
            p.add("body", kit.cyl(0.020, 0.0, 0.022, (s * 1.135, z), "y", 10, slot="plastic", bev=0.001))
        # a vertical groove strip on each leg's outer face
        gx0, gx1 = sorted((s * 1.180, s * 1.186))
        p.add("body", c.box(gx0, gx1, 0.140, TOP0 - 0.080, -0.020, 0.020, slot="plastic",
                            bev=0.001, seg=1))
    # the long cable spine under the top between the legs, set back from both edges
    p.add("body", c.box(-1.090, 1.090, TOP0 - 0.110, TOP0 - 0.065, -0.160, 0.160, slot="plastic",
                        bev=0.003, seg=1))
    p.add("body", c.box(-1.090, 1.090, 0.160, TOP0 - 0.110, -0.420, -0.380, slot="metal",
                        bev=0.002, seg=1))
    for x in (-0.700, 0.0, 0.700):
        p.add("body", c.box(x - 0.015, x + 0.015, TOP0 - 0.065, TOP0, -0.020, 0.020,
                            slot="metal", bev=0.001, seg=1))


def conference_table():
    p = c.Prop("conference_table", "conference_table")
    top(p)
    legs(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, TOP, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"conference_table": conference_table}
