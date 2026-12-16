"""The instrument tray trolley (S107 batch 35), not lootable: `instrument_tray`. 0.62 x 0.98 x 0.48 m.

Free standing in the operating room: a shallow stainless tray with a rolled lip on a tubular frame, a slatted
lower shelf and four castors, laid with the set out on it (scalpel, forceps, scissors and a clamp, a kidney
dish and a folded drape) ready for the table."""
import math

import common as c
from common import kit

W, H, D = 0.62, 0.98, 0.48
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TRAY_Y = 0.905                      # the tray floor
TOP_Y = 0.935                       # where the instruments lie


def castor(p, x, z, swing):
    r, trail = 0.050, 0.016
    wz = z - trail
    parts = [kit.cyl(r, x - 0.015, x + 0.015, (r, wz), "x", 16, slot="plastic", bev=0.002),
             kit.cyl(0.009, x - 0.024, x + 0.024, (r, wz), "x", 10, slot="metal", bev=0),
             c.box(x - 0.024, x + 0.024, 0.062, 0.100, wz - 0.013, wz - 0.010, slot="metal", bev=0.001, seg=1),
             c.box(x - 0.024, x + 0.024, 0.062, 0.100, wz + 0.010, wz + 0.013, slot="metal", bev=0.001, seg=1)]
    for q in parts:
        q.rot("Y", swing, (x, 0.0, z))
        p.add("body", q)
    p.add("body", kit.cyl(0.014, 0.098, 0.115, (x, z), "y", 12, slot="metal", bev=0.001))


def frame(p):
    for x, z, a in ((-0.255, -0.165, 0.4), (0.255, -0.165, -0.25), (-0.255, 0.165, -0.5), (0.255, 0.165, 0.3)):
        castor(p, x, z, a)
    # four legs up to the tray, stretchers between them at shelf height, and a push handle at the right end
    for x in (-0.255, 0.255):
        for z in (-0.165, 0.165):
            p.add("body", kit.cyl(0.013, 0.110, TRAY_Y - 0.015, (x, z), "y", 12, slot="metal", bev=0.001))
    for z in (-0.165, 0.165):
        p.add("body", kit.cyl(0.011, -0.255, 0.255, (0.330, z), "x", 10, slot="metal", bev=0.001))
    for x in (-0.255, 0.255):
        p.add("body", kit.cyl(0.011, -0.165, 0.165, (x, 0.330), "z", 10, slot="metal", bev=0.001))
    for z in (-0.165, 0.165):
        p.add("body", kit.cyl(0.011, 0.255, 0.292, (0.830, z), "x", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.013, -0.165, 0.165, (0.292, 0.830), "z", 12, slot="plastic", bev=0.001))


def shelf_and_tray(p):
    # the lower slatted shelf
    for i in range(6):
        z = -0.140 + i * 0.056
        p.add("body", c.box(-0.270, 0.270, 0.330, 0.342, z, z + 0.036, slot="metal", bev=0.001, seg=1))
    # the tray: floor, dished inset, low walls and a rolled lip standing proud all round
    p.add("body", c.box(-0.300, 0.300, TRAY_Y - 0.018, TRAY_Y, BACK + 0.012, FRONT - 0.012, slot="metal", bev=0.004))
    p.add("body", c.box(-0.275, 0.275, TRAY_Y, TRAY_Y + 0.006, BACK + 0.035, FRONT - 0.035, slot="enamel",
                        bev=0.002, seg=1))
    for z0, z1 in ((BACK + 0.012, BACK + 0.030), (FRONT - 0.030, FRONT - 0.012)):
        p.add("body", c.box(-0.300, 0.300, TRAY_Y, TOP_Y + 0.010, z0, z1, slot="metal", bev=0.002, seg=1))
        p.add("body", c.box(-HW, HW, TOP_Y + 0.008, H, z0 - 0.004, z1 + 0.004, slot="metal", bev=0.004, seg=2))
    for x0, x1 in ((-0.300, -0.282), (0.282, 0.300)):
        p.add("body", c.box(x0, x1, TRAY_Y, TOP_Y + 0.010, BACK + 0.012, FRONT - 0.012, slot="metal", bev=0.002,
                            seg=1))
        p.add("body", c.box(x0 - 0.010, x1 + 0.010, TOP_Y + 0.008, H, BACK + 0.008, FRONT - 0.008, slot="metal",
                            bev=0.004, seg=2))


def ring(p, cx, cz, r, y=TOP_Y + 0.004):
    pts = [(cx + r * math.cos(2 * math.pi * i / 10), y, cz + r * math.sin(2 * math.pi * i / 10)) for i in range(10)]
    p.add("body", c.tube(pts, 0.0035, 6, closed=True, slot="metal"))


def instruments(p):
    y = TOP_Y + 0.002
    lay = lambda q, cx, cz, turn: p.add("body", q.rot("Y", turn, (cx, 0.0, cz)))
    # scalpel: a flat handle and a triangular blade, angled across the back of the tray
    lay(c.box(-0.235, -0.055, y, y + 0.008, -0.150, -0.134, slot="metal", bev=0.001, seg=1), -0.145, -0.142, 0.30)
    blade = kit.plan([(-0.055, -0.150), (0.015, -0.142), (-0.055, -0.128)], y, y + 0.003, slot="enamel", bev=0)
    lay(blade, -0.020, -0.142, 0.30)
    # forceps: two slim blades meeting at a joined heel, down the middle of the tray
    for s, turn in ((-1, 0.10), (1, -0.10)):
        lay(c.box(-0.110, 0.075, y, y + 0.006, s * 0.010 - 0.006, s * 0.010 + 0.006, slot="metal", bev=0.001,
                  seg=1), -0.018, 0.0, turn)
    p.add("body", c.box(-0.118, -0.096, y, y + 0.010, -0.013, 0.013, slot="metal", bev=0.001, seg=1))
    # scissors: two crossed blades to finger rings at the near-right corner
    for turn in (0.45, 0.85):
        lay(c.box(0.020, 0.190, y, y + 0.005, -0.004, 0.004, slot="metal", bev=0.001, seg=1), 0.105, 0.0, turn)
    ring(p, 0.075, 0.105, 0.020)
    ring(p, 0.115, 0.145, 0.020)
    # a haemostat clamp below the scissors: slim jaws, a hinge box and one finger ring showing
    lay(c.box(0.030, 0.185, y, y + 0.006, -0.13, -0.123, slot="metal", bev=0.001, seg=1), 0.108, -0.126, -0.18)
    lay(c.box(0.030, 0.130, y, y + 0.006, -0.113, -0.106, slot="metal", bev=0.001, seg=1), 0.080, -0.109, -0.18)
    p.add("body", c.box(0.108, 0.128, y, y + 0.012, -0.124, -0.104, slot="metal", bev=0.001, seg=1))
    ring(p, 0.055, -0.085, 0.017)
    # the kidney dish, a shallow turned bowl at the back-right
    p.add("body", kit.lathe([(y, 0.0), (y, 0.058), (y + 0.010, 0.072), (y + 0.026, 0.080)], (0.185, 0, -0.125), "y",
                            20, slot="metal", bev=0))
    p.add("body", kit.lathe([(y + 0.020, 0.0), (y + 0.024, 0.052), (y + 0.026, 0.068)], (0.185, 0, -0.125), "y", 20,
                            slot="plastic", bev=0))
    # a folded drape at the back-left of the tray
    drape = c.soft_box((0.200, 0.030, 0.135), 0.012, flat=(6, 1, 4), round_=2, slot="fabric")
    p.add("body", drape.rot("Y", 0.12, (-0.185, 0.0, -0.115)).move(-0.185, y + 0.015, -0.115))


def instrument_tray():
    p = c.Prop("instrument_tray", "instrument_tray")
    frame(p)
    shelf_and_tray(p)
    instruments(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, TRAY_Y, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"instrument_tray": instrument_tray}
