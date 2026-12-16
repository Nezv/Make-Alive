"""The bakery cooling rack (S107 batch 52), not lootable: `cooling_rack`. 0.66 x 1.78 x 0.50 m.

The wheeled sheet-pan rack buns and trays cool on in the bakery's back room, standing free: four corner posts on
castors, end frames top and bottom, a push handle across the top of one end, and a pair of runner rails down each
side at pan pitch for the rack's whole height, with sheet pans (thin trays with rolled lips) resting on alternate
runners, some holding a row of rolls. The full-height runner ladder tells it from `tray_rack`'s nested stack."""
import common as c
from common import kit

W, H, D = 0.66, 1.78, 0.50
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PX, PZ = 0.285, 0.205                  # the posts' centres
RUNNERS = tuple(0.24 + i * 0.112 for i in range(13))   # runner heights, bottom to top
PANS = (1, 3, 4, 6, 8, 10, 12)         # runner indexes holding a sheet pan


def castor(p, x, z):
    wheel = kit.cyl(0.045, -0.016, 0.016, (0.045, 0.0), "x", 10, slot="plastic", bev=0.001)
    p.add("body", wheel.move(x, 0.0, z))
    for s in (-1, 1):
        p.add("body", c.box(x + s * 0.018, x + s * 0.026, 0.040, 0.105, z - 0.014, z + 0.014, slot="metal",
                            bev=0.001, seg=1))
    p.add("body", c.box(x - 0.026, x + 0.026, 0.100, 0.135, z - 0.026, z + 0.026, slot="metal", bev=0.002, seg=1))


def pan(p, y, with_rolls):
    """A sheet pan resting on its runners: a thin base with a rolled lip all round."""
    p.add("body", c.box(-0.255, 0.255, y, y + 0.008, -0.185, 0.185, slot="metal", bev=0.002, seg=1))
    for xa, xb in ((-0.255, -0.240), (0.240, 0.255)):
        p.add("body", c.box(xa, xb, y + 0.008, y + 0.030, -0.185, 0.185, slot="metal", bev=0.002, seg=1))
    for za, zb in ((-0.185, -0.170), (0.170, 0.185)):
        p.add("body", c.box(-0.255, 0.255, y + 0.008, y + 0.030, za, zb, slot="metal", bev=0.002, seg=1))
    if with_rolls:
        for i in range(4):
            x = -0.135 + i * 0.09
            roll = c.soft_box((0.068, 0.045, 0.110), 0.022, flat=(2, 1, 3), round_=2, slot="wood")
            p.add("body", roll.move(x, y + 0.030, 0.0))


def cooling_rack():
    p = c.Prop("cooling_rack", "cooling_rack")
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * PX, sz * PZ
            castor(p, x, z)
            p.add("body", kit.cyl(0.017, 0.125, H - 0.020, (x, z), "y", 8, slot="metal", bev=0.001))
            p.add("body", kit.cyl(0.023, H - 0.035, H, (x, z), "y", 8, slot="plastic", bev=0.001))
    # end frames at top and bottom, on both ends
    for y in (0.155, H - 0.075):
        for sz in (-1, 1):
            p.add("body", c.box(-PX, PX, y, y + 0.028, sz * PZ - 0.013, sz * PZ + 0.013, slot="metal", bev=0.002, seg=1))
        for sx in (-1, 1):
            p.add("body", c.box(sx * PX - 0.013, sx * PX + 0.013, y, y + 0.028, -PZ, PZ, slot="metal", bev=0.002, seg=1))
    # the push handle across the front end, standing out beyond the posts
    p.add("body", c.tube([(-PX, H - 0.16, PZ), (-PX - 0.018, H - 0.10, PZ), (PX + 0.018, H - 0.10, PZ), (PX, H - 0.16, PZ)],
                         0.014, 12, closed=False, slot="metal"))
    # runner rails down both sides at pan pitch, the full height of the rack
    for y in RUNNERS:
        for sx in (-1, 1):
            xa, xb = sorted((sx * (PX - 0.032), sx * (PX - 0.004)))
            p.add("body", c.box(xa, xb, y, y + 0.018, -PZ + 0.012, PZ - 0.012, slot="metal", bev=0.001, seg=1))
    # a guard rail framing each long side's top and bottom
    for sz in (-1, 1):
        for y in (0.205, H - 0.115):
            p.add("body", c.box(-PX, PX, y, y + 0.024, sz * (PZ - 0.007), sz * (PZ + 0.007), slot="metal", bev=0.001,
                                seg=1))
    # the sheet pans on their runners, rolls on the lower ones
    for i in PANS:
        pan(p, RUNNERS[i] + 0.018, with_rolls=i in (1, 6))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 1.00, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cooling_rack": cooling_rack}
