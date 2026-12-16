"""The desktop laser printer (S107 batch 32), not lootable: `printer`. 0.42 x 0.26 x 0.38 m.

Its origin is at its own bottom: the room lifts it onto a desk. A paper cassette low in the body, a dark output slot
with a printed sheet coming out of it, a scanner lid with a sheet on it, and a control panel at the top front corner."""
import math

import common as c
from common import kit

W, H, D = 0.42, 0.26, 0.38
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FOOT = 0.012


def body(p):
    for x in (-0.175, 0.175):
        for z in (-0.145, 0.145):
            p.add("body", kit.cyl(0.016, 0.0, FOOT + 0.004, (x, z), "y", 12, slot="plastic", bev=0.001))
    # the cassette in tiles (one tile exactly behind the pull strip), its seam segmented on the same
    # columns, and the pull strip itself
    for x0, x1 in ((-0.196, -0.090), (-0.090, 0.090), (0.090, 0.196)):
        for y0, y1 in ((FOOT, 0.052), (0.052, 0.066), (0.066, 0.082), (0.082, 0.088)):
            p.add("body", c.box(x0, x1, y0, y1, BACK + 0.010, FRONT - 0.008, slot="enamel", bev=0.002, seg=1))
        p.add("body", c.box(x0, x1, 0.082, 0.088, FRONT - 0.008, FRONT - 0.005, slot="plastic", bev=0.0006,
                            seg=1))
    p.add("body", c.box(-0.090, 0.090, 0.052, 0.066, FRONT - 0.010, FRONT - 0.004, slot="plastic", bev=0.003))
    # the main case and the narrower upper body that carries the output well, the upper body in tiles
    # with one tile exactly behind the output well (a single front face there paints across the well)
    p.add("body", c.box(-0.200, 0.200, 0.088, 0.150, BACK + 0.008, FRONT - 0.006, slot="enamel", bev=0.008))
    for x0, x1 in ((-0.190, -0.155), (-0.155, 0.070), (0.070, 0.155), (0.155, 0.188), (0.188, 0.190)):
        for y0, y1 in ((0.150, 0.168), (0.168, 0.212), (0.212, 0.225)):
            for z0, z1 in ((-0.178, -0.135), (-0.135, -0.030), (-0.030, 0.020), (0.020, 0.075), (0.075, 0.095),
                           (0.095, 0.105), (0.105, 0.168)):
                p.add("body", c.box(x0, x1, y0, y1, z0, z1, slot="enamel", bev=0.002, seg=1))
    for i in range(5):                      # cooling slots on the right flank, standing proud of it
        z = -0.120 + 0.030 * i
        p.add("body", c.box(0.198, 0.203, 0.120, 0.142, z, z + 0.014, slot="plastic", bev=0.001, seg=1))
    # the output well: a dark recess in the front of the upper body, then the sheet itself
    p.add("body", c.box(-0.155, 0.155, 0.168, 0.212, FRONT - 0.024, FRONT - 0.018, slot="plastic", bev=0.002, seg=1))
    sheet = c.box(-0.105, 0.105, 0.196, 0.199, 0.030, FRONT - 0.006, slot="paper", bev=0.0004, seg=1)
    p.add("body", sheet.rot("X", 0.16, (0.0, 0.197, 0.030)))
    for i in range(4):                      # faint lines of print on the sheet, carried round with it
        line = c.box(-0.080, 0.055 - 0.012 * i, 0.1994, 0.2002, 0.085 + 0.028 * i, 0.0885 + 0.028 * i,
                     slot="plastic", bev=0, seg=1)
        p.add("body", line.rot("X", 0.16, (0.0, 0.197, 0.030)))


def lid(p):
    # the scanner lid over the back of the top, and the sheet left on the glass: lid, raised panel and
    # sheet all on one tile grid, so each sheet tile sits on a lid tile of the same footprint (single
    # wide faces there paint black-and-white triangles across each other)
    xs = (-0.196, -0.100, 0.0, 0.100, 0.196)
    zs = (BACK + 0.014, -0.135, -0.030, 0.020, 0.075, 0.095)
    for i in range(4):
        for j in range(5):
            p.add("body", c.box(xs[i], xs[i + 1], 0.225, 0.250, zs[j], zs[j + 1], slot="plastic", bev=0, seg=1))
            if j < 3:
                p.add("body", c.box(xs[i], xs[i + 1], 0.242, 0.252, zs[j], zs[j + 1], slot="plastic", bev=0,
                                    seg=1))
    for i in (1, 2):
        for j, (y0, y1) in enumerate(((0.252, 0.258), (0.252, 0.258), (0.252, 0.258), (0.250, 0.256))):
            if j == 0:
                continue
            p.add("body", c.box(xs[i], xs[i + 1], y0, y1, zs[j], zs[j + 1], slot="paper", bev=0, seg=1))
    # the control panel, flush with the lid, at the top front-right corner
    p.add("body", c.box(0.070, 0.188, 0.225, 0.253, 0.105, FRONT - 0.024, slot="plastic", bev=0.005))
    p.add("body", c.box(0.082, 0.132, 0.252, 0.2555, 0.118, 0.142, slot="metal", bev=0.0008, seg=1))
    for x, z in ((0.088, 0.152), (0.112, 0.152), (0.148, 0.135), (0.172, 0.135), (0.148, 0.158), (0.172, 0.158)):
        p.add("body", kit.cyl(0.0085, 0.252, 0.257, (x, z), "y", 12, slot="enamel", bev=0.001))
    p.add("body", c.box(0.082, 0.186, 0.225, 0.238, FRONT - 0.026, FRONT - 0.020, slot="plastic", bev=0.001, seg=1))


def printer():
    p = c.Prop("printer", "printer")
    body(p)
    lid(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.14, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"printer": printer}
