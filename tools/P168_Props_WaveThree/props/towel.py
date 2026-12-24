"""A folded towel (batch 66), not lootable: `towel`. 0.36 x 0.10 x 0.29 m.

It lies on a bench, a shelf or the floor: a bath towel folded in three, one continuous S of thick cloth whose rounded
folds show from the sides, two woven stripes running round the folds."""
import math

import common as c
from common import kit
import gym66kit as g

W, H, D = 0.36, 0.10, 0.29
HALF = 0.0148               # half the cloth's thickness


def spine():
    """The cloth's middle line (z, y): out, fold up at the front, back, fold up at the back, out again."""
    pts = [(-0.128, 0.0158), (-0.060, 0.0158), (0.030, 0.0162), (0.108, 0.0158)]
    pts += [(0.108 + 0.0156 * math.cos(math.radians(a)), 0.0314 + 0.0156 * math.sin(math.radians(a))) for a in range(-60, 90, 30)]
    pts += [(0.108, 0.047), (0.020, 0.0482), (-0.070, 0.047), (-0.108, 0.047)]
    pts += [(-0.108 + 0.0156 * math.cos(math.radians(a)), 0.0626 + 0.0156 * math.sin(math.radians(a))) for a in range(240, 90, -30)]
    pts += [(-0.108, 0.0782), (-0.030, 0.0800), (0.060, 0.0790), (0.128, 0.0776)]
    return pts


def cloth(p, x0, x1, grow, slot):
    """The S lofted across the width: round selvedges, a little rumpled, so it reads as cloth."""
    s = spine()
    xs = [x0, x0 + 0.003, x0 + 0.010] + [x0 + (x1 - x0) * i / 12 for i in range(1, 12)] + [x1 - 0.010, x1 - 0.003, x1]
    rings = []
    for x in xs:
        edge = min(x + 0.175, 0.175 - x)
        k = 0.45 if edge < 0.001 else 0.80 if edge < 0.005 else 0.95 if edge < 0.012 else 1.0
        ring = []
        for q in kit.band(s, HALF * k + grow):
            z, y = q
            wave = math.sin(x * 29 + z * 21) * math.sin(z * 37 - x * 11)
            lift = 0.0028 * wave * max(0.0, (y - 0.02) / 0.075)
            ring.append((x, y + lift, z + 0.0030 * math.sin(x * 23 + y * 90)))
        rings.append(ring)
    p.add("body", c.loft(rings, slot))


def towel():
    p = c.Prop("towel", "towel")
    cloth(p, -0.175, 0.175, 0.0, "fabric")
    cloth(p, 0.092, 0.108, 0.0008, "paper")
    cloth(p, 0.122, 0.130, 0.0008, "paper")
    return g.finish(p, W, H, D, 0.09)


BUILDERS = {"towel": towel}
