"""The wall hand sanitiser (S107 batch 58), not lootable: `hand_sanitizer`. 0.12 x 0.30 x 0.13 m.

A wall-mounted gel dispenser at the burger bar's entrance and shop counters: the origin is at its own bottom, flat
backed, the room lifts it. A white back plate with two screw heads, a rounded cartridge body with a clear level strip
down the front, a push lever below it, the nozzle and a small drip tray."""
import common as c
from common import kit

W, H, D = 0.12, 0.30, 0.13
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def hand_sanitizer():
    p = c.Prop("hand_sanitizer", "hand_sanitizer")
    # the back plate, then the body on it
    p.add("body", c.box(-HW, HW, 0.0, H, BACK, BACK + 0.012, slot="enamel", bev=0.004))
    p.add("body", c.box(-0.050, 0.050, 0.075, H - 0.012, BACK + 0.012, FRONT - 0.030, slot="enamel", bev=0.012, seg=3))
    # the level window, a dark strip down the front, with the gel inside as a lighter fill
    p.add("body", c.box(-0.020, 0.020, 0.150, 0.270, FRONT - 0.030, FRONT - 0.027, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.014, 0.014, 0.152, 0.215, FRONT - 0.027, FRONT - 0.025, slot="paper", bev=0, seg=1))
    # the top cap with a lock screw
    p.add("body", c.box(-0.045, 0.045, H - 0.026, H - 0.012, BACK + 0.012, FRONT - 0.040, slot="plastic", bev=0.004,
                        seg=2))
    p.add("body", kit.cyl(0.005, FRONT - 0.040, FRONT - 0.036, (0.0, H - 0.019), "z", 8, slot="metal", bev=0))
    # the lever: a pivot at the top and a curved paddle down the front, reaching over the nozzle
    p.add("body", c.box(-0.030, 0.030, 0.085, 0.130, FRONT - 0.032, FRONT - 0.006, slot="plastic", bev=0.006))
    p.add("body", c.box(-0.026, 0.026, 0.050, 0.092, FRONT - 0.012, FRONT, slot="plastic", bev=0.006))
    # the nozzle and the drip tray
    p.add("body", kit.cyl(0.008, 0.045, 0.078, (0.0, 0.005), "y", 8, slot="plastic", bev=0))
    p.add("body", c.box(-0.040, 0.040, 0.020, 0.030, BACK + 0.012, FRONT - 0.010, slot="enamel", bev=0.003))
    p.add("body", c.box(-0.040, 0.040, 0.030, 0.040, FRONT - 0.020, FRONT - 0.010, slot="enamel", bev=0.003, seg=1))
    # two screw heads on the plate, above and below
    for y in (0.012, H - 0.012):
        p.add("body", kit.cyl(0.006, BACK + 0.012, BACK + 0.016, (0.0, y), "z", 8, slot="metal", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.8)
    p.anchors["interact"] = (0.0, 0.1, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"hand_sanitizer": hand_sanitizer}
