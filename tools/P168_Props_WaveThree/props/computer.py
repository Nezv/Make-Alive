"""The desktop computer set (S107 batch 61), not lootable: `computer`. 0.82 x 0.48 x 0.30 m.

For an office desk: a flat 24 inch monitor on a round-footed neck stand with a blank dark screen, a full keyboard
with rows of keycaps, a mouse with its cable, a slim tower on the right with a drive bay, a power button and vents,
and the cables running back from the monitor and the keyboard. Blank screen, no logos."""
import common as c
from common import kit

W, H, D = 0.82, 0.48, 0.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2
MX = -0.110            # the monitor's middle


def monitor(p):
    p.add("body", kit.lathe([(0.0, 0.075), (0.008, 0.075), (0.014, 0.055), (0.016, 0.030)], (MX, 0.0, -0.060), "y", 24,
                            slot="plastic", bev=0.001))
    p.add("body", c.box(MX - 0.028, MX + 0.028, 0.012, 0.190, -0.075, -0.040, slot="plastic", bev=0.004, seg=2))
    # the panel: a shell, a bezel and a dark screen
    p.add("body", c.box(MX - 0.250, MX + 0.250, 0.165, 0.470, -0.085, -0.050, slot="plastic", bev=0.008, seg=2))
    p.add("body", c.box(MX - 0.238, MX + 0.238, 0.177, 0.458, -0.050, -0.046, slot="fabric", bev=0.0008, seg=1))
    p.add("body", c.box(MX - 0.232, MX + 0.232, 0.183, 0.452, -0.046, -0.0455, slot="plastic", bev=0, seg=1))
    p.add("body", c.box(MX + 0.190, MX + 0.200, 0.168, 0.171, -0.050, -0.047, slot="metal", bev=0, seg=1))


def keyboard(p):
    kz0, kz1 = 0.000, 0.150
    x0, x1 = -0.330, 0.110
    p.add("body", kit.prism([(kz0, 0.0), (kz1, 0.0), (kz1, 0.014), (kz0, 0.026)], x0, x1, slot="plastic", bev=0.003, seg=1))
    for row in range(5):
        z = kz0 + 0.010 + row * 0.026
        y = 0.017 + 0.012 * (1 - (z - kz0) / (kz1 - kz0)) - 0.003     # the board slopes down to the front: keys follow it
        for col in range(14):
            x = x0 + 0.012 + col * 0.0285
            if row == 4 and 3 <= col <= 9:
                if col == 3:        # one long space bar
                    p.add("body", c.box(x, x + 7 * 0.0285 - 0.004, y, y + 0.008, z, z + 0.022, slot="paper", bev=0.001, seg=1))
                continue
            if x + 0.0245 > x1 - 0.008:
                continue
            p.add("body", c.box(x, x + 0.0245, y, y + 0.008, z, z + 0.022, slot="paper", bev=0.001, seg=1))


def mouse(p):
    p.add("body", kit.lathe([(0.0, 0.018), (0.012, 0.027), (0.024, 0.026), (0.034, 0.018), (0.040, 0.0)], (0.168, 0.0, 0.105), "y", 16,
                            slot="plastic", bev=0.0008))
    p.add("body", c.tube([(0.168, 0.004, 0.075), (0.168, 0.004, 0.030), (0.172, 0.004, -0.050), (0.150, 0.004, -0.130)], 0.0016, 5,
                         closed=False, slot="plastic"))


def tower(p):
    x0, x1 = 0.248, 0.410
    p.add("body", c.box(x0, x1, 0.010, 0.420, -0.150, 0.141, slot="plastic", bev=0.006, seg=2))
    for z in (-0.130, 0.128):
        p.add("body", c.box(x0 + 0.010, x1 - 0.010, 0.0, 0.012, z - 0.010, z + 0.010, slot="plastic", bev=0.002, seg=1))
    # front: a drive bay, a small flap, the power button with its ring, and the vent slots
    p.add("body", c.box(x0 + 0.016, x1 - 0.016, 0.300, 0.325, 0.141, 0.144, slot="fabric", bev=0.001, seg=1))
    p.add("body", c.box(x0 + 0.030, x1 - 0.030, 0.309, 0.313, 0.144, 0.145, slot="plastic", bev=0, seg=1))
    p.add("body", c.box(x0 + 0.016, x1 - 0.016, 0.255, 0.290, 0.141, 0.143, slot="fabric", bev=0.001, seg=1))
    p.add("body", kit.cyl(0.012, 0.141, 0.149, ((x0 + x1) / 2, 0.360), "z", 16, slot="metal", bev=0.001, seg=1))
    for i in range(8):
        y = 0.040 + i * 0.020
        p.add("body", c.box(x0 + 0.020, x1 - 0.020, y, y + 0.007, 0.141, 0.144, slot="plastic", bev=0, seg=1))


def cables(p):
    p.add("body", c.tube([(MX, 0.150, -0.075), (MX, 0.060, -0.120), (-0.050, 0.004, -0.140), (0.100, 0.004, -0.147), (0.250, 0.040, -0.140)],
                         0.004, 6, closed=False, slot="plastic"))
    p.add("body", c.tube([(-0.110, 0.004, 0.010), (-0.115, 0.004, -0.040), (-0.110, 0.004, -0.100), (0.100, 0.004, -0.120), (0.250, 0.060, -0.100)],
                         0.002, 5, closed=False, slot="plastic"))


def computer():
    p = c.Prop("computer", "computer")
    monitor(p)
    keyboard(p)
    mouse(p)
    tower(p)
    cables(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"computer": computer}
