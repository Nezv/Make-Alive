"""The wall charging point (S107 batch 60), not lootable: `charging_outlet`. 0.14 x 0.14 x 0.04 m.

At a shop's window bar: the origin is at its own bottom, flat backed, the room lifts it. A white plate on a surface
box with two mains sockets (earthing pin holes) one above the other, a pair of USB ports between a charge lamp and
a switch, and two cover screws."""
import common as c
from common import kit

W, H, D = 0.14, 0.14, 0.04
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PZ = BACK + 0.016


def socket(p, cy):
    p.add("body", c.box(-0.034, 0.034, cy - 0.024, cy + 0.024, PZ, PZ + 0.004, slot="plastic", bev=0.002, seg=1))
    for x in (-0.012, 0.012):
        p.add("body", c.box(x - 0.0025, x + 0.0025, cy - 0.006, cy + 0.006, PZ + 0.004, PZ + 0.0052, slot="metal", bev=0, seg=1))
    p.add("body", kit.cyl(0.003, PZ + 0.004, PZ + 0.0052, (0.0, cy - 0.014), "z", 8, slot="metal", bev=0))


def charging_outlet():
    p = c.Prop("charging_outlet", "charging_outlet")
    p.add("body", c.box(-HW + 0.010, HW - 0.010, 0.010, H - 0.010, BACK, PZ, slot="enamel", bev=0.004, seg=2))
    p.add("body", c.box(-HW, HW, 0.0, H, PZ - 0.006, PZ + 0.0, slot="enamel", bev=0.004, seg=2))
    # two sockets on the left half, USB and a switch on the right
    socket(p, 0.098)
    socket(p, 0.042)
    p.add("body", c.box(0.006, 0.020, 0.062, 0.114, PZ, PZ + 0.0035, slot="plastic", bev=0.001, seg=1))
    for y in (0.100, 0.076):
        p.add("body", c.box(0.008, 0.018, y - 0.006, y + 0.006, PZ + 0.0035, PZ + 0.0042, slot="fabric", bev=0, seg=1))
        p.add("body", c.box(0.010, 0.016, y - 0.002, y + 0.002, PZ + 0.0042, PZ + 0.0046, slot="metal", bev=0, seg=1))
    p.add("body", kit.cyl(0.003, PZ, PZ + 0.0035, (0.013, 0.050), "z", 8, slot="enamel", bev=0))
    p.add("body", c.box(0.038, 0.058, 0.040, 0.100, PZ, PZ + 0.004, slot="plastic", bev=0.002, seg=1))
    p.add("body", c.box(0.042, 0.054, 0.058, 0.082, PZ + 0.004, PZ + 0.008, slot="enamel", bev=0.002, seg=1))
    for x, y in ((-0.058, 0.130), (0.058, 0.010)):
        p.add("body", kit.cyl(0.0045, PZ, PZ + 0.0015, (x, y), "z", 8, slot="metal", bev=0))
    p.anchors["front"] = (0.0, H / 2, FRONT + 0.4)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"charging_outlet": charging_outlet}
