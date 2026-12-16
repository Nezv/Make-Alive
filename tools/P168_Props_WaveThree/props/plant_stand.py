"""The plant stand with a potted plant (S107 batch 25), not lootable: `plant_stand`. 0.35 x 1.10 x 0.35 m.

A round wooden stand: four tapered splayed legs, a ring stretcher, a top ring that carries a saucer, and a glazed pot
with a banded rim and a base, soil with a pebble layer, and a rubber plant on it: stem, and eighteen oval leaves
fanned out and drooping, each with a centre vein."""
import math

import common as c
from common import kit
from mathutils import Vector

W, H, D = 0.35, 1.10, 0.35
HW = W / 2
TOP = 0.440                       # top ring of the stand
POT0, POT1 = TOP + 0.018, TOP + 0.250


def leg_ring(cx, cz, half, y, n=8):
    return [(cx + half * math.cos(2 * math.pi * k / n + math.pi / 8), y, cz + half * math.sin(2 * math.pi * k / n + math.pi / 8))
            for k in range(n)]


def leaf(root, azimuth, pitch, length, width, droop, up=0.0, n=9):
    """A lofted leaf: it leaves `root` at `pitch` above the horizontal towards `azimuth`, bending down by `droop`."""
    h = Vector((math.cos(azimuth), 0.0, math.sin(azimuth)))
    side = Vector((-math.sin(azimuth), 0.0, math.cos(azimuth)))
    pos = Vector(root)
    ang = pitch
    pts = []
    for i in range(n + 1):
        pts.append(pos.copy())
        if i < n:
            d = h * math.cos(ang) + Vector((0, 1, 0)) * math.sin(ang)
            pos = pos + d * (length / n)
            ang -= droop / n
    rings = []
    for i, q in enumerate(pts):
        u = i / n
        w = width * (0.15 + 0.85 * math.sin(math.pi * min(1.0, u * 0.98 + 0.02)) ** 0.8) if 0 < i < n else 0.004
        d = (pts[min(i + 1, n)] - pts[max(i - 1, 0)]).normalized()
        nrm = side.cross(d).normalized()
        t = 0.0035 if 0 < i < n else 0.0015
        rings.append([tuple(q + side * w), tuple(q + nrm * t), tuple(q - side * w), tuple(q - nrm * t)])
    return c.loft(rings, "fabric", 0.0, 1)


def plant_stand():
    p = c.Prop("plant_stand", "plant_stand")
    # the stand: four splayed legs
    for i in range(4):
        a = math.radians(45 + 90 * i)
        top = (0.108 * math.cos(a), 0.108 * math.sin(a))
        bot = (0.135 * math.cos(a), 0.135 * math.sin(a))
        mid = (0.1225 * math.cos(a), 0.1225 * math.sin(a))
        rings = [leg_ring(*bot, 0.0105, 0.012), leg_ring(*bot, 0.0125, 0.030), leg_ring(*mid, 0.0145, 0.290),
                 leg_ring(*top, 0.0190, TOP - 0.004)]
        p.add("body", c.loft(rings, "wood", 0.0005, 1))
        p.add("body", kit.lathe([(0.0, 0.0105), (0.005, 0.0130), (0.014, 0.0118)], (bot[0], 0, bot[1]), "y", 10,
                                slot="plastic", bev=0))
    # a ring stretcher at 0.20 and the top ring
    n = 28
    rs = 0.1195
    p.add("body", c.tube([(rs * math.cos(2 * math.pi * i / n), 0.200, rs * math.sin(2 * math.pi * i / n)) for i in range(n)],
                         0.0085, 6, slot="wood"))
    p.add("body", kit.lathe([(TOP - 0.004, 0.158), (TOP - 0.004, 0.100), (TOP + 0.014, 0.100), (TOP + 0.014, 0.158),
                             (TOP + 0.010, 0.166), (TOP + 0.002, 0.168)], (0, 0, 0), "y", 36, closed=True, slot="wood", bev=0))
    # the saucer and the pot
    p.add("body", kit.lathe([(TOP + 0.014, 0.100), (TOP + 0.018, 0.128), (TOP + 0.030, 0.146), (TOP + 0.040, 0.150),
                             (TOP + 0.040, 0.142), (TOP + 0.030, 0.138), (TOP + 0.022, 0.108), (TOP + 0.020, 0.0)],
                            (0, 0, 0), "y", 36, slot="metal", bev=0))
    p.add("body", kit.lathe([(POT0 + 0.0, 0.082), (POT0 + 0.012, 0.100), (POT0 + 0.090, 0.128), (POT0 + 0.178, 0.150),
                             (POT0 + 0.206, 0.156), (POT0 + 0.226, 0.158), (POT0 + 0.232, 0.150), (POT0 + 0.232, 0.138),
                             (POT0 + 0.206, 0.136), (POT0 + 0.206, 0.0)], (0, 0, 0), "y", 36, slot="enamel", bev=0))
    # the soil is lower than the rim: a darker disc with a pebble layer
    soil_y = POT0 + 0.204
    p.add("body", kit.lathe([(soil_y - 0.0, 0.134), (soil_y + 0.004, 0.130), (soil_y + 0.014, 0.060), (soil_y + 0.020, 0.0)],
                            (0, 0, 0), "y", 24, slot="plastic", bev=0))
    # a plant: the stem and eighteen leaves in three tiers
    top = soil_y + 0.010
    p.add("body", kit.lathe([(top, 0.017), (top + 0.120, 0.014), (top + 0.230, 0.011), (top + 0.260, 0.0)], (0, 0, 0), "y", 8,
                            slot="wood", bev=0))
    tiers = ((0.050, 0.11, 8, 0.80, 0.200, 0.050, 0.55), (0.140, 0.00, 6, 1.05, 0.190, 0.046, 0.45),
             (0.230, 0.50, 4, 1.30, 0.170, 0.042, 0.35))
    for y_off, az0, count, pitch, length, width, droop in tiers:
        for i in range(count):
            az = az0 + 2 * math.pi * i / count
            p.add("body", leaf((0.0, top + y_off, 0.0), az, pitch, length, width, droop))
    p.anchors["front"] = (0.0, 0.0, HW + 0.45)
    p.anchors["interact"] = (0.0, POT1, 0.0)
    p.col = [(-0.16, 0.16, 0.0, TOP, -0.16, 0.16), (-HW, HW, TOP, H, -HW, HW)]
    return p


BUILDERS = {"plant_stand": plant_stand}
