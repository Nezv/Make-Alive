"""The push broom (S107 batch 46), not lootable: `broom`. 0.42 x 1.42 x 0.36 m.

Leaning in the school janitor's store against the wall (its top resting back at z = -depth/2): a wide timber
head block with a fan of stiff bristles flat on the floor, two angled socket struts rising from the block to
the long round handle, dull metal bands where handle meets sockets. The wide flat head low down and the long
handle are the sweep broom's silhouette; no dustpan, no mop strands."""
import math

import common as c
from common import kit

W, H, D = 0.42, 1.42, 0.36
HW, BACK, FRONT = W / 2, -D / 2, D / 2
HEAD_Y = 0.235                       # top of the bristles / underside of the head block


def bristles(p):
    # the fan: stiff angled strands as thin leaning slabs across the head's width, their tips on the floor
    for i in range(13):
        x = -0.180 + i * 0.030
        strand = c.box(x - 0.011, x + 0.011, 0.0, HEAD_Y + 0.010, -0.055, 0.075, slot="wood", bev=0.001, seg=1)
        p.add("body", strand.rot("Y", (x * 1.1), (x, 0.0, 0.010)))
    # a darker binding line where the strands are lashed into the block
    p.add("body", c.box(-0.195, 0.195, HEAD_Y - 0.028, HEAD_Y - 0.008, -0.062, 0.082, slot="plastic",
                        bev=0.002, seg=1))


def head(p):
    # the timber head block, its front face sloping back a little, with end caps and two socket stubs
    prof = [(-0.070, HEAD_Y), (0.090, HEAD_Y), (0.075, HEAD_Y + 0.052), (-0.055, HEAD_Y + 0.052)]
    p.add("body", kit.prism(prof, -0.200, 0.200, slot="wood", bev=0.004, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.185, s * 0.205))
        p.add("body", c.box(x0, x1, HEAD_Y - 0.004, HEAD_Y + 0.050, -0.068, 0.088, slot="plastic",
                            bev=0.003, seg=1))
    for s in (-1, 1):
        x = s * 0.105
        p.add("body", kit.cyl(0.020, HEAD_Y + 0.030, HEAD_Y + 0.115, (x, 0.010), "y", 12, slot="metal",
                              bev=0.001))


def handle(p):
    # two socket struts converging from the head stubs to the handle foot, meeting it in a collar
    for s in (-1, 1):
        x0 = s * 0.105
        pts = [(x0, HEAD_Y + 0.080, 0.010), (s * 0.052, 0.485, -0.030), (s * 0.012, 0.580, -0.055)]
        p.add("body", c.tube(pts, 0.016, 10, closed=False, slot="wood"))
    # the long handle leaning back to the wall, top end resting at the back plane
    pts = [(0.0, 0.540, -0.050), (0.0, 0.900, -0.100), (0.0, 1.200, -0.135), (0.0, 1.395, -0.158)]
    p.add("body", c.tube(pts, 0.015, 12, closed=False, slot="wood"))
    p.add("body", kit.lathe([(1.395, 0.0155), (1.415, 0.013), (1.420, 0.0)], (0, 0, -0.158), "y", 12,
                            slot="plastic", bev=0))
    # the collar where struts meet the handle, with a hanging tab standing proud of its front
    p.add("body", kit.cyl(0.026, 0.545, 0.600, (0.0, -0.055), "y", 12, slot="metal", bev=0.002))
    hang = c.box(-0.007, 0.007, 1.328, 1.368, -0.142, -0.134, slot="plastic", bev=0.001, seg=1)
    p.add("body", hang.rot("X", 0.13, (0.0, 1.348, -0.138)))


def broom():
    p = c.Prop("broom", "broom")
    bristles(p)
    head(p)
    handle(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.70, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"broom": broom}
