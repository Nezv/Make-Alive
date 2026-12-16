"""The body freezer cabinet (S107 batch 33), not lootable: `body_freezer`. 1.30 x 2.00 x 0.90 m.

In the hospital morgue, flat backed against the wall: a stainless cabinet on short feet with a recessed,
vented kick, six square body doors in a two-by-three grid (a raised seam frame, hinge barrels, a bar
handle and a label plate on each), a temperature display and status lamp on the top right door, and a
compressor vent on the top face towards the back. The top, vent panel, kick and doors are tiled on the
grids of the details laid on them, so no flat panel is one pair of big triangles."""
import common as c
from common import kit

W, H, D = 1.30, 2.00, 0.90
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.380                       # the carcass front; the doors lie on it
DOOR1 = 0.420                      # the front of the body doors
DOOR_XS = ((-0.600, -0.010), (0.010, 0.600))
DOOR_YS = ((0.140, 0.720), (0.760, 1.320), (1.360, 1.900))


def carcass(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.560, sz * 0.360
            p.add("body", kit.cyl(0.045, 0.0, 0.080, (x, z), "y", 14, slot="plastic", bev=0.002))
    # the kick in tiles, with its vent slots segmented on the same columns
    for x0, x1 in ((-0.580, -0.348), (-0.348, -0.116), (-0.116, 0.116), (0.116, 0.348), (0.348, 0.580)):
        p.add("body", c.box(x0, x1, 0.020, 0.105, BACK + 0.050, 0.300, slot="plastic", bev=0.002, seg=1))
        for i in range(5):
            y = 0.040 + i * 0.013
            p.add("body", c.box(x0, x1, y, y + 0.006, 0.300, 0.304, slot="metal", bev=0, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.620, s * HW))
        p.add("body", c.box(x0, x1, 0.080, 1.940, BACK, FACE, slot="metal", bev=0.004))
    p.add("body", c.box(-0.620, 0.620, 0.080, 1.940, BACK, BACK + 0.020, slot="metal", bev=0.002, seg=1))
    # the front panel behind the doors (seen in the gaps between them), and the top cap in tiles on the
    # compressor vent's slat columns
    p.add("body", c.box(-0.620, 0.620, 0.105, 1.920, 0.300, FACE, slot="metal", bev=0.002, seg=1))
    xs = (-0.650, -0.390, -0.250, -0.177, -0.037, 0.037, 0.177, 0.250, 0.390, 0.650)
    for i in range(len(xs) - 1):
        for z0, z1 in ((BACK, -0.400), (-0.400, -0.390), (-0.390, -0.130), (-0.130, -0.120), (-0.120, 0.400)):
            p.add("body", c.box(xs[i], xs[i + 1], 1.920, 1.980, z0, z1, slot="metal", bev=0.002, seg=1))
    # the compressor vent panel on the top face: tiles everywhere except the slat cells, which the
    # slat boxes themselves fill (no coplanar overlaps)
    vxs = (-0.400, -0.390, -0.250, -0.177, -0.037, 0.037, 0.177, 0.250, 0.390, 0.400)
    for i in range(len(vxs) - 1):
        for j, (z0, z1) in enumerate(((-0.400, -0.390), (-0.390, -0.130), (-0.130, -0.120))):
            if j == 1 and i in (1, 3, 5, 7):
                continue
            p.add("body", c.box(vxs[i], vxs[i + 1], 1.980, H, z0, z1, slot="plastic", bev=0.002, seg=1))
    for x in (-0.320, -0.107, 0.107, 0.320):
        p.add("body", c.box(x - 0.070, x + 0.070, 1.980, H, -0.390, -0.130, slot="metal", bev=0.001, seg=1))
    # the face frame between the doors
    for ya, yb in ((0.105, 0.140), (0.720, 0.760), (1.320, 1.360), (1.900, 1.920)):
        p.add("body", c.box(-0.620, 0.620, ya, yb, FACE, FACE + 0.018, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.010, 0.010, 0.140, 1.900, FACE, FACE + 0.018, slot="metal", bev=0.002, seg=1))


def body_door(p, x0, x1, y0, y1, display=False):
    cx = (x0 + x1) / 2
    p.add("body", c.box(x0, x1, y0, y1, FACE, DOOR1, slot="metal", bev=0.006, seg=2))
    p.add("body", c.frame_loft(x0 + 0.080, x1 - 0.080, y0 + 0.055, y1 - 0.055,
                               [(0.0, DOOR1 - 0.001), (0.004, DOOR1 + 0.002), (0.010, DOOR1 + 0.002),
                                (0.012, DOOR1 - 0.001)], slot="metal"))
    hy = y1 - 0.115
    for hx in (cx - 0.180, cx + 0.180):
        p.add("body", kit.cyl(0.008, DOOR1, DOOR1 + 0.014, (hx, hy), "z", 10, slot="metal", bev=0.0005))
    p.add("body", kit.cyl(0.011, cx - 0.205, cx + 0.205, (hy, DOOR1 + 0.014), "x", 14, slot="metal", bev=0.001))
    p.add("body", c.box(cx - 0.090, cx + 0.090, hy - 0.110, hy - 0.065, DOOR1, DOOR1 + 0.004, slot="plastic",
                        bev=0.001, seg=1))
    # hinge barrels on the opening side's opposite edge (the left edge here), two per door
    for hyy in (y0 + 0.120, y1 - 0.120):
        p.add("body", kit.lathe([(-0.045, 0.013), (0.045, 0.013)], (x0 - 0.004, hyy, FACE + 0.020), "y", 12,
                                slot="metal", bev=0))
    if display:
        # the temperature display blank at the door's upper right, and a status lamp at its upper left
        p.add("body", c.box(x1 - 0.190, x1 - 0.045, y1 - 0.115, y1 - 0.045, DOOR1, DOOR1 + 0.006, slot="plastic",
                            bev=0.001, seg=1))
        for dx in (x1 - 0.155, x1 - 0.115, x1 - 0.075):
            p.add("body", c.box(dx - 0.010, dx + 0.010, y1 - 0.095, y1 - 0.065, DOOR1 + 0.006, DOOR1 + 0.008,
                                slot="enamel", bev=0))
        p.add("body", kit.cyl(0.013, DOOR1, DOOR1 + 0.008, (x0 + 0.080, y1 - 0.080), "z", 12, slot="fabric",
                              bev=0.001))


def body_freezer():
    p = c.Prop("body_freezer", "body_freezer")
    carcass(p)
    for ri, (y0, y1) in enumerate(DOOR_YS):
        for ci, (x0, x1) in enumerate(DOOR_XS):
            body_door(p, x0, x1, y0, y1, display=(ri == 2 and ci == 1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 1.30, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"body_freezer": body_freezer}
