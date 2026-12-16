"""The POS terminal (S107 batch 58), not lootable: `pos_terminal`. 0.46 x 0.44 x 0.30 m.

The burger counter's order terminal, standing on the counter (the origin is on the counter under it): a heavy
base with a swivel arm carrying a big tilted touch screen with its bezel, a tall narrow customer-facing display on a
pole at the right, and on the left a handheld card terminal resting in its cradle with a keypad and a small screen. No cash
drawer: that is `pos_register`."""
import math

import common as c
from common import kit

W, H, D = 0.46, 0.44, 0.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def terminal(p):
    # the base: a flat footed disc with a rubber ring, a short neck and a swivel joint
    p.add("body", kit.lathe([(0.0, 0.0), (0.0, 0.115), (0.008, 0.122), (0.024, 0.120), (0.030, 0.100), (0.034, 0.060)],
                            (0.02, 0.0, -0.02), "y", 20, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.026, 0.034, 0.115, (0.02, -0.02), "y", 12, slot="metal", bev=0.001))
    p.add("body", kit.lathe([(0.115, 0.0), (0.115, 0.034), (0.131, 0.034), (0.137, 0.0)], (0.02, 0.0, -0.02), "y", 14,
                            slot="metal", bev=0))
    # the screen: a bezel and glass tilted back, at the top of a short neck behind
    tilt = math.radians(14)
    p.add("body", c.box(-0.150, 0.150, -0.100, 0.100, -0.012, 0.014, slot="plastic", bev=0.006)
          .rot_x(-tilt).move(0.02, 0.255, -0.04))
    p.add("body", c.box(-0.135, 0.135, -0.085, 0.085, 0.014, 0.018, slot="plastic", bev=0.001, seg=1)
          .rot_x(-tilt).move(0.02, 0.255, -0.04))
    p.add("body", c.box(-0.125, 0.125, -0.050, 0.075, 0.018, 0.0195, slot="paper", bev=0, seg=1)
          .rot_x(-tilt).move(0.02, 0.255, -0.04))
    p.add("body", c.box(-0.125, 0.125, -0.080, -0.055, 0.018, 0.0195, slot="enamel", bev=0, seg=1)
          .rot_x(-tilt).move(0.02, 0.255, -0.04))
    # the arm joining the neck to the back of the screen
    p.add("body", c.box(-0.030, 0.070, 0.135, 0.195, -0.065, -0.035, slot="metal", bev=0.004))
    p.add("body", c.box(-0.022, 0.022, 0.135, 0.235, -0.060, -0.045, slot="metal", bev=0.003))


def customer_display(p):
    x, z = 0.180, -0.075
    p.add("body", kit.cyl(0.050, 0.0, 0.012, (x, z), "y", 14, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.011, 0.012, 0.320, (x, z), "y", 8, slot="metal", bev=0))
    p.add("body", c.box(x - 0.045, x + 0.045, 0.300, 0.405, z - 0.012, z + 0.012, slot="plastic", bev=0.004))
    p.add("body", c.box(x - 0.038, x + 0.038, 0.312, 0.395, z + 0.012, z + 0.0135, slot="paper", bev=0, seg=1))
    p.add("body", c.box(x - 0.030, x + 0.030, 0.335, 0.345, z + 0.0135, z + 0.0145, slot="plastic", bev=0, seg=1))


def card_terminal(p):
    x, z = -0.150, 0.05
    # the cradle, and the handheld on it with its screen, keys and the cable
    p.add("body", c.box(x - 0.045, x + 0.045, 0.0, 0.020, z - 0.055, z + 0.055, slot="plastic", bev=0.004))
    p.add("body", c.box(x - 0.040, x + 0.040, 0.020, 0.032, z - 0.050, z + 0.050, slot="metal", bev=0.003))
    tilt = math.radians(-18)
    body = c.box(x - 0.035, x + 0.035, 0.0, 0.150, -0.014, 0.014, slot="plastic", bev=0.006)
    body.rot_x(math.radians(18)).move(0.0, 0.028, z - 0.010)
    p.add("body", body)
    p.add("body", c.box(x - 0.028, x + 0.028, 0.095, 0.138, 0.014, 0.0155, slot="paper", bev=0, seg=1)
          .rot_x(math.radians(18)).move(0.0, 0.028, z - 0.010))
    for i in range(3):
        for j in range(3):
            p.add("body", c.box(x - 0.025 + i * 0.020, x - 0.025 + i * 0.020 + 0.014, 0.018 + j * 0.020,
                                0.018 + j * 0.020 + 0.014, 0.014, 0.0165, slot="metal", bev=0.0005, seg=1)
                  .rot_x(math.radians(18)).move(0.0, 0.028, z - 0.010))
    p.add("body", c.tube([(x, 0.006, z - 0.055), (x - 0.01, 0.006, z - 0.10), (x + 0.02, 0.006, z - 0.12)], 0.004, 6,
                         closed=False, slot="plastic"))


def pos_terminal():
    p = c.Prop("pos_terminal", "pos_terminal")
    terminal(p)
    customer_display(p)
    card_terminal(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.25, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pos_terminal": pos_terminal}
