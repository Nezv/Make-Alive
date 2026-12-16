"""The strip curtain (S107 batch 54), not lootable: `strip_curtain`. 1.06 x 2.02 x 0.10 m.

The PVC strip curtain across the supermarket cold-storage doorway: two metal jamb posts with base plates
and a header rail, six translucent strips hanging from clamp plates under the rail to differing lengths
above the floor, each strip in stacked tiles with a dark weighted tip at its bottom. The repeated vertical
strips between the posts are the read; the frame is flat in the doorway plane, as it mounts."""
import common as c
from common import kit

W, H, D = 1.06, 2.02, 0.10
HW, BACK, FRONT = W / 2, -D / 2, D / 2
POST_X0, POST_X1 = 0.480, 0.530          # each jamb post's inner and outer faces
TOP_Y = 1.940                            # underside of the header rail, where the strips hang from
EDGES = (-0.480, -0.320, -0.160, 0.0, 0.160, 0.320, 0.480)
BOTTOMS = (0.180, 0.240, 0.140, 0.210, 0.160, 0.220)   # each strip's bottom edge height (uneven wear)


def frame(p):
    for s in (-1, 1):
        x0, x1 = sorted((s * POST_X0, s * POST_X1))
        p.add("body", c.box(x0, x1, 0.0, H, -0.030, 0.030, slot="metal", bev=0.003, seg=1))
        # base plate and top cap on each post
        p.add("body", c.box(x0, x1, 0.0, 0.060, -0.045, 0.045, slot="metal", bev=0.002, seg=1))
        p.add("body", c.box(x0, x1, H - 0.030, H, -0.038, 0.038, slot="plastic", bev=0.002, seg=1))
        # bolts up the post's outer face
        for y in (0.300, 0.900, 1.500):
            p.add("body", kit.cyl(0.009, 0.028, 0.034, (s * (POST_X0 + POST_X1) / 2, y), "z", 12, slot="plastic",
                                  bev=0))
    # the header rail spanning the posts, with a darker wear strip along its underside
    p.add("body", c.box(-HW, HW, TOP_Y, H - 0.030, -0.040, 0.040, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-POST_X1, POST_X1, TOP_Y, TOP_Y + 0.025, -0.044, 0.044, slot="plastic", bev=0.001,
                        seg=1))
    # bolts along the header's front face
    for x in (-0.400, -0.200, 0.0, 0.200, 0.400):
        p.add("body", kit.cyl(0.008, 0.044, 0.048, (x, (TOP_Y + H - 0.030) / 2 + 0.010), "z", 12,
                              slot="enamel", bev=0))


def strips(p):
    for i in range(6):
        x0, x1 = EDGES[i] + 0.003, EDGES[i + 1] - 0.003
        bottom = BOTTOMS[i]
        # alternate strips hang a touch forward or back, as worn PVC does
        zc = 0.004 if i % 2 else -0.004
        z0, z1 = zc - 0.0025, zc + 0.0025
        # stacked tiles from the rail down; the lowest tile is the dark weighted tip
        tip_y0 = bottom
        y = TOP_Y
        while y > tip_y0 + 0.100:
            y1 = max(y - 0.450, tip_y0 + 0.100)
            p.add("body", c.box(x0, x1, y1, y, z0, z1, slot="enamel", bev=0.001, seg=1))
            y = y1
        p.add("body", c.box(x0, x1, tip_y0, y, z0, z1, slot="plastic", bev=0.001, seg=1))
        # the clamp plate bolting the strip to the rail, on its front face
        p.add("body", c.box(x0 + 0.020, x1 - 0.020, TOP_Y - 0.090, TOP_Y, z1, z1 + 0.006, slot="metal",
                            bev=0.001, seg=1))
        for x in ((x0 + x1) / 2 - 0.030, (x0 + x1) / 2 + 0.030):
            p.add("body", kit.cyl(0.007, z1 + 0.005, z1 + 0.009, (x, TOP_Y - 0.045), "z", 10, slot="plastic",
                                  bev=0))


def strip_curtain():
    p = c.Prop("strip_curtain", "strip_curtain")
    frame(p)
    strips(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 1.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"strip_curtain": strip_curtain}
