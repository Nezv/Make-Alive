"""The tray rack (S107 batch 45), not lootable: `tray_rack`. 0.70 x 1.30 x 0.50 m.

Free standing on castors in the burger corridor, the military mess hall and the
school canteen: a tall open stainless frame on four corner posts with a push
handle across one end, side guide rails at tray pitch and a nested stack of
cafeteria trays held between its long rails. No shelves and no plates, unlike
the countertop `dish_rack` and the blank `metal_shelving`."""
import common as c
from common import kit

W, H, D = 0.70, 1.30, 0.50
HW, BACK, FRONT = W / 2, -D / 2, D / 2
POST_X, POST_Z = 0.310, 0.190
TRAY_Y = 0.360                      # the bottom tray's underside
TRAY_N = 12
TRAY_PITCH = 0.052


def castor(p, x, z):
    p.add("body", kit.lathe([(-0.016, 0.044), (-0.010, 0.055), (0.010, 0.055), (0.016, 0.044)],
                            (x, 0.055, z), "x", 14, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.014, x - 0.020, x + 0.020, (0.055, z), "x", 10, slot="metal", bev=0.001))
    for s in (-1, 1):
        xa, xb = sorted((x + s * 0.019, x + s * 0.027))
        p.add("body", c.box(xa, xb, 0.050, 0.125, z - 0.015, z + 0.015, slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(x - 0.026, x + 0.026, 0.120, 0.165, z - 0.026, z + 0.026, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.013, 0.160, 0.185, (x, z), "y", 10, slot="metal", bev=0.001))


def frame(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            castor(p, sx * POST_X, sz * POST_Z)
            p.add("body", kit.cyl(0.016, 0.160, 1.220, (sx * POST_X, sz * POST_Z), "y", 12, slot="metal",
                                  bev=0.001))
            p.add("body", kit.cyl(0.022, 1.214, H, (sx * POST_X, sz * POST_Z), "y", 12, slot="plastic",
                                  bev=0.001))
    # end frames top and bottom, and the base shelf the lowest tray rests on
    for y in (0.205, 1.185):
        for sz in (-1, 1):
            p.add("body", c.box(-POST_X, POST_X, y, y + 0.030, sz * POST_Z - 0.013, sz * POST_Z + 0.013,
                                slot="metal", bev=0.002, seg=1))
        for sx in (-1, 1):
            p.add("body", c.box(sx * POST_X - 0.013, sx * POST_X + 0.013, y, y + 0.030, -POST_Z, POST_Z,
                                slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.300, 0.300, 0.335, TRAY_Y, -0.185, 0.185, slot="metal", bev=0.003, seg=1))
    # the push handle across the left end, standing out beyond the posts
    p.add("body", c.tube([(-POST_X, 1.130, -POST_Z), (-0.330, 1.185, -POST_Z), (-0.330, 1.185, POST_Z),
                          (-POST_X, 1.130, POST_Z)], 0.014, 10, closed=False, slot="metal"))
    # guide rails on both ends at tray pitch: the stack slides between them
    for i in range(12):
        y = 0.335 + TRAY_PITCH * i
        for sx in (-1, 1):
            xa, xb = sorted((sx * (POST_X - 0.030), sx * (POST_X - 0.006)))
            p.add("body", c.box(xa, xb, y, y + 0.016, -POST_Z + 0.010, POST_Z - 0.010, slot="metal",
                                bev=0.001, seg=1))
    # long guard rails framing the stack front and back, and a blank plate on the front top rail
    for sz in (-1, 1):
        for y in (0.325, 1.055):
            p.add("body", c.box(-POST_X, POST_X, y, y + 0.022, sz * (POST_Z - 0.006), sz * (POST_Z + 0.008),
                                slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-0.110, 0.110, 1.190, 1.243, POST_Z - 0.008, POST_Z + 0.004, slot="enamel",
                        bev=0.001, seg=1))


def trays(p):
    # a nested pile: each tray a thin base with a raised lip round its edge
    for i in range(TRAY_N):
        y = TRAY_Y + TRAY_PITCH * i
        slot = "plastic" if i % 2 else "fabric"
        p.add("body", c.box(-0.270, 0.270, y, y + 0.012, -0.175, 0.175, slot=slot, bev=0.003, seg=1))
        for sx in (-1, 1):
            xa, xb = sorted((sx * 0.258, sx * 0.270))
            p.add("body", c.box(xa, xb, y + 0.012, y + 0.042, -0.175, 0.175, slot=slot, bev=0.002, seg=1))
        for sz in (-1, 1):
            za, zb = sorted((sz * 0.163, sz * 0.175))
            p.add("body", c.box(-0.270, 0.270, y + 0.012, y + 0.042, za, zb, slot=slot, bev=0.002, seg=1))


def tray_rack():
    p = c.Prop("tray_rack", "tray_rack")
    frame(p)
    trays(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.75, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"tray_rack": tray_rack}
