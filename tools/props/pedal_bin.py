"""The round pedal bin (S107), lootable: `pedal_bin_closed` and `pedal_bin_open`. 0.30 x 0.50 x 0.30 m.

A hollow enamelled drum on a dark foot ring with a dark rim, a pedal in front, a hinge block and push rod behind, and a
domed lid. Closed it holds rubbish under the shut lid; open, the lid stands up and the drum is empty."""
import math

import common as c
from common import kit

W, H, D = 0.30, 0.50, 0.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2
R, CZ = 0.138, -0.007
RIM = 0.462
N = 32
PIVOT = (0.0, 0.481, -0.130)


def ring(prof, slot, closed=True, n=N):
    return kit.lathe(prof, (0.0, 0.0, CZ), "y", n, closed=closed, slot=slot, bev=0)


def body(p):
    p.add("body", ring([(0.0, R - 0.006), (0.004, R + 0.002), (0.036, R + 0.002), (0.044, R - 0.003)], "plastic",
                       closed=False))
    # outside up, over the lip, inside down: the floor is the foot ring's top
    p.add("body", ring([(0.042, R - 0.004), (RIM - 0.016, R - 0.004), (RIM - 0.016, R - 0.014),
                        (0.042, R - 0.016)], "enamel"))
    p.add("body", ring([(RIM - 0.018, R - 0.002), (RIM - 0.014, R + 0.002), (RIM - 0.002, R + 0.002),
                        (RIM, R - 0.002), (RIM, R - 0.014), (RIM - 0.018, R - 0.014)], "plastic"))
    # the pedal and its neck
    p.add("body", c.box(-0.022, 0.022, 0.012, 0.028, CZ + R - 0.012, FRONT - 0.014, slot="metal", bev=0.003, seg=1))
    p.add("body", kit.plan([(-0.050, FRONT - 0.032), (0.050, FRONT - 0.032), (0.040, FRONT, 0.014),
                            (-0.040, FRONT, 0.014)], 0.014, 0.030, slot="metal", bev=0.003, seg=2))
    for i in range(3):
        z = FRONT - 0.026 + 0.009 * i
        p.add("body", c.box(-0.032, 0.032, 0.029, 0.033, z, z + 0.005, slot="plastic", bev=0.001, seg=1))
    # the hinge block at the back, with the rod that lifts the lid
    p.add("body", c.box(-0.040, 0.040, RIM - 0.040, RIM + 0.006, BACK, CZ - R + 0.014, slot="plastic", bev=0.003))
    p.add("body", kit.cyl(0.0055, 0.030, RIM - 0.030, (0.0, BACK + 0.006), "y", 8, slot="metal", bev=0))
    p.add("body", kit.cyl(0.008, -0.040, 0.040, (RIM + 0.002, BACK + 0.010), "x", 10, slot="metal", bev=0.001))


def lid(p, state):
    p.add("lid", ring([(RIM + 0.001, R - 0.004), (RIM + 0.003, R + 0.002), (RIM + 0.014, R + 0.002),
                       (RIM + 0.017, R - 0.003)], "plastic", closed=False))
    p.add("lid", ring([(RIM + 0.016, R - 0.004), (RIM + 0.026, R - 0.014), (RIM + 0.033, R - 0.045),
                       (RIM + 0.037, R - 0.090), (H, 0.0)], "enamel", closed=False))
    p.add("lid", c.box(-0.024, 0.024, RIM + 0.006, RIM + 0.022, BACK + 0.002, CZ - R + 0.020, slot="plastic",
                       bev=0.003, seg=1))
    p.hinge("lid", PIVOT, -math.radians(88) if state == "open" else 0.0, axis="x")


def rubbish(p):
    p.add("clutter", ring([(0.043, R - 0.018), (0.300, R - 0.020), (0.325, 0.0)], "plastic", closed=False, n=16))
    for i, (x, y, z, s) in enumerate(((-0.04, 0.335, 0.02, 0.085), (0.045, 0.345, -0.03, 0.070),
                                      (0.02, 0.325, 0.055, 0.060))):
        def crumple(v, i=i):
            return v * (1.0 + 0.22 * math.sin(v.x * 140 + i) * math.sin(v.y * 170 + 2 * i) * math.sin(v.z * 150 + 1))

        ball = c.soft_box((s, s * 0.8, s), s * 0.32, crumple, flat=(2, 2, 2), round_=2, slot="paper")
        ball.rot((0, 1, 0), 0.7 * i)
        ball.move(x, y, z)
        p.add("clutter", ball)


def pedal_bin(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"pedal_bin_{state}", "pedal_bin", state, f"pedal_bin_{other}", lootable=True)
    body(p)
    lid(p, state)
    if state == "closed":
        rubbish(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, RIM, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"pedal_bin_closed": lambda: pedal_bin("closed"), "pedal_bin_open": lambda: pedal_bin("open")}
