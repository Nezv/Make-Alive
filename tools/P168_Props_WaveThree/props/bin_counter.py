"""The shop's island of four bins (S107), lootable: `bin_counter_closed` (heaped full) and `bin_counter_open` (the same
island, bare to the boards). 1.40 x 1.10 x 1.20 m.

White panels on a dark kick, the two ends cut to a low gable, wooden linings and cappings, a ridge wall and a cross
wall making four bins, and a sign card on a post over each. Nothing opens: all the goods are `clutter`."""
import math
import random

import common as c
from common import kit

W, H, D = 1.40, 1.10, 1.20
HW, BACK, FRONT = W / 2, -D / 2, D / 2
EAVE, RIDGE = 0.74, 0.92
BED = 0.52                        # the bins' false floor
T = 0.032


def gable(y0, eave, ridge, z0=BACK, z1=FRONT):
    return [(z0, y0), (z1, y0), (z1, eave), (0.0, ridge), (z0, eave)]


def capping(x0, x1, za, ya, zb, yb):
    """A flat wooden strip along a sloping top edge from (za, ya) to (zb, yb)."""
    return kit.prism([(za, ya - 0.006), (zb, yb - 0.006), (zb, yb + 0.016), (za, ya + 0.016)], x0, x1,
                     slot="wood", bev=0.003, seg=1)


def island(p):
    p.add("body", c.box(-HW + 0.05, HW - 0.05, 0.0, 0.085, BACK + 0.05, FRONT - 0.05, slot="plastic", bev=0.004))
    p.add("body", c.box(-HW + 0.006, HW - 0.006, 0.08, 0.125, BACK + 0.006, FRONT - 0.006, slot="metal", bev=0.006))
    # front and back walls
    for s in (-1, 1):
        z0, z1 = sorted((s * (FRONT - T), s * FRONT))
        p.add("body", c.box(-HW, HW, 0.12, EAVE - 0.012, z0, z1, slot="enamel", bev=0.005))
        a0, a1 = sorted((s * (FRONT - T - 0.012), s * (FRONT - T)))
        p.add("body", c.box(-HW + T, HW - T, BED, EAVE - 0.016, a0, a1, bev=0.002, seg=1))
        b0, b1 = sorted((s * (FRONT - T - 0.016), s * (FRONT + 0.0)))
        p.add("body", c.box(-HW, HW, EAVE - 0.014, EAVE + 0.008, b0, b1, bev=0.004))
        # the gabled ends, their linings and cappings
        x0, x1 = sorted((s * (HW - T), s * HW))
        p.add("body", kit.prism(gable(0.12, EAVE - 0.004, RIDGE - 0.004, BACK + T, FRONT - T), x0, x1,
                                slot="enamel", bev=0.005, seg=2))
        for z in (BACK, FRONT - T):
            p.add("body", c.box(x0, x1, 0.12, EAVE, z, z + T, slot="enamel", bev=0.005))
        i0, i1 = sorted((s * (HW - T - 0.012), s * (HW - T)))
        p.add("body", kit.prism(gable(BED, EAVE - 0.008, RIDGE - 0.008, BACK + T, FRONT - T), i0, i1,
                                slot="wood", bev=0.002, seg=1))
        k0, k1 = sorted((s * (HW - T - 0.016), s * HW))
        p.add("body", capping(k0, k1, BACK, EAVE, 0.0, RIDGE))
        p.add("body", capping(k0, k1, 0.0, RIDGE, FRONT, EAVE))
    p.add("body", c.box(-HW + T, HW - T, BED - 0.02, BED, BACK + T, FRONT - T, bev=0.001, seg=1))
    # the ridge wall and the cross wall
    p.add("body", c.box(-HW + T, HW - T, BED, RIDGE - 0.006, -0.012, 0.012, bev=0.003))
    p.add("body", c.box(-HW + T, HW - T, RIDGE - 0.008, RIDGE + 0.012, -0.022, 0.022, bev=0.004))
    p.add("body", kit.prism(gable(BED, EAVE - 0.006, RIDGE - 0.006, BACK + T, FRONT - T), -0.012, 0.012,
                            slot="wood", bev=0.003, seg=1))
    p.add("body", capping(-0.020, 0.020, BACK + T, EAVE + 0.014, 0.0, RIDGE))
    p.add("body", capping(-0.020, 0.020, 0.0, RIDGE, FRONT - T, EAVE + 0.014))
    # the sign cards
    for x in (-0.36, 0.36):
        for s in (-1, 1):
            z = s * (FRONT - 0.020)
            p.add("body", kit.cyl(0.008, EAVE, 0.98, (x, z), "y", 8, slot="metal", bev=0))
            p.add("body", c.box(x - 0.105, x + 0.105, 0.965, H, z - 0.009, z + 0.009, slot="paper", bev=0.004))
            a0, a1 = sorted((z + s * 0.008, z + s * 0.012))
            p.add("body", c.box(x - 0.080, x + 0.080, 1.045, 1.075, a0, a1, slot="plastic", bev=0.001, seg=1))
            p.add("body", c.box(x - 0.055, x + 0.055, 0.995, 1.018, a0, a1, slot="plastic", bev=0.001, seg=1))


def ball(at, r, ry, slot):
    return kit.lathe([(-ry, 0.0), (-ry * 0.68, r * 0.74), (0.0, r), (ry * 0.68, r * 0.74), (ry, 0.0)], at, "y", 8,
                     slot=slot, bev=0)


def can(x, y, z, r=0.038, h=0.10):
    return [kit.lathe([(0.0, r * 0.9), (0.006, r), (h - 0.006, r), (h, r * 0.9)], (x, y, z), "y", 10,
                      slot="metal", bev=0),
            kit.cyl(r + 0.0015, y + 0.022, y + h - 0.022, (x, z), "y", 10, slot="paper", bev=0)]


def goods(p):
    rnd = random.Random(151)
    # (side x, side z, kind, slot, columns, rows)
    for sx, sz, kind, slot, cols, rows in ((-1, 1, "round", "enamel", 6, 5), (1, 1, "box", "paper", 4, 4),
                                           (-1, -1, "can", "metal", 6, 5), (1, -1, "long", "wood", 5, 5)):
        x0, x1 = sorted((sx * 0.016, sx * (HW - T - 0.014)))
        z0, z1 = sorted((sz * 0.016, sz * (FRONT - T - 0.014)))
        mid = {"box": "fabric", "can": "paper"}.get(kind, slot)
        p.add("clutter", c.box(x0 + 0.004, x1 - 0.004, BED, 0.645, z0 + 0.004, z1 - 0.004, slot=mid, bev=0.02, seg=1))
        dx, dz = (x1 - x0) / cols, (z1 - z0) / rows
        for i in range(cols):
            for j in range(rows):
                x = x0 + dx * (i + 0.5) + rnd.uniform(-0.007, 0.007)
                z = z0 + dz * (j + 0.5) + rnd.uniform(-0.007, 0.007)
                # heaped towards the ridge, as the gable runs
                y = 0.665 + (RIDGE - EAVE) * (1 - abs(z) / FRONT) * 0.9 + rnd.uniform(-0.008, 0.012)
                if y > 0.70:
                    p.add("clutter", c.box(x - dx * 0.42, x + dx * 0.42, 0.63, y - 0.02, z - dz * 0.42, z + dz * 0.42,
                                           slot=mid, bev=0, seg=1))
                r = min(dx, dz) * 0.53
                if kind == "round":
                    p.add("clutter", ball((x, y, z), r, r * 0.9, slot))
                elif kind == "long":
                    m = ball((x, y, z), r * 0.8, r * 1.15, slot)
                    m.rot("Z", math.pi / 2, (x, y, z)).rot("Y", rnd.uniform(-1.4, 1.4), (x, y, z))
                    p.add("clutter", m)
                elif kind == "can":
                    p.add("clutter", *can(x, y - 0.06, z))
                else:
                    m = c.box(x - dx * 0.45, x + dx * 0.45, y - 0.05, y + 0.025, z - dz * 0.36, z + dz * 0.36,
                              slot="paper" if (i + j) % 3 else "enamel", bev=0.005, seg=1)
                    m.rot("Y", rnd.uniform(-0.28, 0.28), (x, y, z)).rot("X", rnd.uniform(-0.12, 0.12), (x, y, z))
                    p.add("clutter", m)


def bin_counter(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"bin_counter_{state}", "bin_counter", state, f"bin_counter_{other}", lootable=True)
    island(p)
    if state == "closed":
        goods(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.70, FRONT)
    p.col = [(-HW, HW, 0.0, EAVE, BACK, FRONT), (-HW, HW, EAVE, RIDGE, -0.30, 0.30)]
    p.col += [(x - 0.105, x + 0.105, EAVE, H, z - 0.012, z + 0.012) for x in (-0.36, 0.36) for z in (BACK + 0.020, FRONT - 0.020)
              if abs(z) <= FRONT - 0.012]
    return p


BUILDERS = {"bin_counter_closed": lambda: bin_counter("closed"), "bin_counter_open": lambda: bin_counter("open")}
