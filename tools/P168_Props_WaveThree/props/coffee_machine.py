"""The diner's pour-over coffee brewer (P373), not lootable: `coffee_machine`. 0.44 x 0.56 x 0.42 m.

Countertop, origin at its own bottom: a steel back tower and base with two front warmers, an overhanging brew head
with a funnel basket and handle, a top warmer with a second pot, switches and lamps, two glass pots with dark
handles (one brown-rimmed)."""
import common as c
from common import kit

W, H, D = 0.44, 0.560, 0.42
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def body(p):
    p.add("body", c.box(-0.215, 0.215, 0.015, 0.075, BACK, 0.200, slot="metal", bev=0.008))
    for x in (-0.190, 0.190):
        for z in (-0.180, 0.170):
            p.add("body", kit.cyl(0.018, 0.0, 0.016, (x, z), "y", 10, slot="plastic", bev=0))
    p.add("body", c.box(-0.215, 0.215, 0.075, 0.470, BACK, -0.045, slot="metal", bev=0.008))
    p.add("body", c.box(-0.215, 0.215, 0.330, 0.470, -0.045, 0.140, slot="metal", bev=0.010))
    p.add("body", c.box(-0.195, 0.195, 0.095, 0.315, -0.045, -0.040, slot="plastic", bev=0))
    # the switch face on the head
    p.add("body", c.box(-0.200, 0.200, 0.400, 0.455, 0.140, 0.146, slot="plastic", bev=0.002, seg=1))
    for x in (-0.160, -0.105, 0.105, 0.160):
        p.add("body", c.box(x - 0.018, x + 0.018, 0.412, 0.442, 0.145, 0.156, slot="enamel", bev=0.004))
    for x in (-0.050, 0.050):
        p.add("body", kit.cyl(0.008, 0.146, 0.152, (x, 0.427), "z", 10, slot="paper", bev=0.001))
    p.add("body", c.box(-0.060, 0.060, 0.346, 0.378, 0.140, 0.143, slot="paper", bev=0.001, seg=1))
    # the brew basket under the head
    p.add("body", kit.lathe([(0.255, 0.028), (0.268, 0.050), (0.318, 0.078), (0.330, 0.080)], (-0.0, 0, 0.085), "y", 24,
                            slot="metal", bev=0))
    p.add("body", c.box(-0.016, 0.016, 0.288, 0.306, 0.150, 0.208, slot="plastic", bev=0.006))
    # the top warmer and filler lid
    p.add("body", kit.cyl(0.075, 0.470, 0.478, (-0.105, -0.050), "y", 24, slot="plastic", bev=0.002))
    p.add("body", c.box(0.040, 0.180, 0.470, 0.482, -0.180, -0.040, slot="metal", bev=0.004))
    p.add("body", c.box(0.090, 0.130, 0.482, 0.492, -0.065, -0.050, slot="plastic", bev=0.002, seg=1))


def pot(p, x, y, z, rim):
    """A round glass pot of coffee with a handle towards +z."""
    at = (x, y, z)
    p.add("body", kit.lathe([(0.0, 0.050), (0.008, 0.062), (0.026, 0.070), (0.046, 0.071)], at, "y", 24, slot="plastic", bev=0))
    p.add("body", kit.lathe([(0.046, 0.0705), (0.066, 0.067), (0.092, 0.047), (0.100, 0.044)], at, "y", 24, slot="enamel", bev=0))
    p.add("body", kit.lathe([(0.097, 0.047), (0.110, 0.047), (0.114, 0.050)], at, "y", 24, slot=rim, bev=0))
    p.add("body", kit.lathe([(0.113, 0.046), (0.122, 0.030), (0.124, 0.0)], at, "y", 20, slot=rim, bev=0))
    p.add("body", c.tube([(x, y + 0.108, z + 0.044), (x, y + 0.112, z + 0.092), (x, y + 0.090, z + 0.108),
                          (x, y + 0.035, z + 0.098), (x, y + 0.030, z + 0.068)], 0.010, 8, closed=False, slot=rim))


def coffee_machine():
    p = c.Prop("coffee_machine", "coffee_machine")
    body(p)
    for x, z, rim in ((0.0, 0.080, "plastic"), ):
        p.add("body", kit.cyl(0.078, 0.075, 0.083, (x, z), "y", 24, slot="plastic", bev=0.002))
        pot(p, x, 0.083, z, rim)
    pot(p, -0.105, 0.478, -0.050, "wood")
    p.col = [(-HW, HW, 0.0, 0.605, BACK, FRONT)]
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.35)
    p.anchors["interact"] = (0.0, 0.20, FRONT)
    return p


BUILDERS = {"coffee_machine": coffee_machine}
