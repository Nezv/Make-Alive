"""The service cart (S107 batch 57), not lootable: `service_cart`. 0.88 x 0.97 x 0.52 m.

A three-shelf utility cart for the pizzeria's floor: four round steel posts, three moulded plastic trays with a lip,
a loop push handle on one end (left) and four swivel casters. A grey bus tub with a few plates sits on the middle
shelf, a stack of cups on the top one."""
import common as c
from common import kit

W, H, D = 0.88, 0.97, 0.52
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PX, PZ = 0.405, 0.215                  # the posts
SHELVES = (0.14, 0.50, 0.84)


def frame(p):
    for x in (-PX, PX):
        for z in (-PZ, PZ):
            top = 0.95 if x < 0 else 0.90
            p.add("body", kit.cyl(0.0155, 0.10, top, (x, z), "y", 10, slot="metal", bev=0))
    # the loop handle on the left end, a round bar across the two taller posts
    p.add("body", kit.cyl(0.016, -PZ, PZ, (-PX, 0.95), "z", 10, slot="metal", bev=0))
    for z in (-PZ, PZ):
        p.add("body", kit.lathe([(0.935, 0.0), (0.935, 0.0155), (0.950, 0.0155)], (-PX, 0.0, z), "y", 10,
                                slot="metal", bev=0))
    # the casters: a stem, a plate, a fork and the wheel
    for x in (-0.38, 0.38):
        for z in (-0.19, 0.19):
            p.add("body", c.box(x - 0.025, x + 0.025, 0.088, 0.100, z - 0.025, z + 0.025, slot="metal", bev=0.001, seg=1))
            p.add("body", c.box(x - 0.020, x + 0.020, 0.058, 0.088, z - 0.004, z + 0.004, slot="metal", bev=0.001,
                                seg=1))
            p.add("body", kit.cyl(0.048, x - 0.011, x + 0.011, (0.048, z), "x", 14, slot="plastic", bev=0.001))
            p.add("body", kit.cyl(0.010, x - 0.014, x + 0.014, (0.048, z), "x", 8, slot="metal", bev=0))


def trays(p):
    for y in SHELVES:
        p.add("body", c.box(-HW, HW, y, y + 0.020, BACK, FRONT, slot="plastic", bev=0.004))
        # the raised lip round the tray
        p.add("body", c.box(-HW, HW, y + 0.020, y + 0.046, BACK, BACK + 0.016, slot="plastic", bev=0.004, seg=1))
        p.add("body", c.box(-HW, HW, y + 0.020, y + 0.046, FRONT - 0.016, FRONT, slot="plastic", bev=0.004, seg=1))
        for x0, x1 in ((-HW, -HW + 0.016), (HW - 0.016, HW)):
            p.add("body", c.box(x0, x1, y + 0.020, y + 0.046, BACK + 0.016, FRONT - 0.016, slot="plastic", bev=0.004,
                                seg=1))
        for z in (-PZ, PZ):                                   # the clamps that hold the posts
            for x in (-PX, PX):
                p.add("body", kit.cyl(0.024, y - 0.012, y, (x, z), "y", 10, slot="metal", bev=0))


def load(p):
    # a bus tub on the middle shelf
    y = SHELVES[1] + 0.020
    p.add("clutter", c.box(-0.30, 0.10, y, y + 0.17, -0.19, 0.19, slot="enamel", bev=0.010))
    p.add("clutter", c.box(-0.285, 0.085, y + 0.03, y + 0.171, -0.175, 0.175, slot="plastic", bev=0.004, seg=1))
    for i in range(5):                                         # plates standing in it
        p.add("clutter", kit.cyl(0.085, -0.25 + i * 0.012, -0.24 + i * 0.012, (y + 0.12, 0.0), "x", 16, slot="enamel",
                                 bev=0))
    # cups on the top shelf, a stack of three and two on their own
    y = SHELVES[2] + 0.020
    for k in range(3):
        p.add("clutter", kit.lathe([(y + k * 0.045, 0.034), (y + k * 0.045 + 0.060, 0.043)], (-0.10, 0.0, 0.0), "y", 12,
                                   slot="paper", bev=0))
    for x, z in ((0.12, 0.10), (0.22, -0.06)):
        p.add("clutter", kit.lathe([(y, 0.030), (y + 0.092, 0.038)], (x, 0.0, z), "y", 12, slot="paper", bev=0))


def service_cart():
    p = c.Prop("service_cart", "service_cart")
    frame(p)
    trays(p)
    load(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.7, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"service_cart": service_cart}
