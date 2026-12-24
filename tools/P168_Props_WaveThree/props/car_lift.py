"""The two-post car lift of a garage (P373 batch 65), not lootable: `car_lift`. 3.34 x 2.86 x 2.40 m.

It stands in the middle of a bay, lowered and empty: two tall posts on bolted base plates with their carriages, four
two-stage swing arms with screw pads, the overhead beam with its pipe, a floor cover plate between the posts, and
the pump unit with its lever on the right post. The middle is open to walk (and drive) through."""
import math

import common as c
from common import kit

PX = 1.420           # the posts' centres
H = 2.860


def post(p, s):
    x = s * PX
    p.add("body", c.box(x - 0.200, x + 0.200, 0.0, 0.022, -0.300, 0.300, slot="metal", bev=0.006))
    for dx in (-0.155, 0.155):
        for z in (-0.245, 0.245):
            p.add("body", kit.cyl(0.022, 0.022, 0.040, (x + dx, z), "y", 6, slot="metal", bev=0.002))
    # the C section: a back web and two flanges, open towards the other post
    web = sorted((x + s * 0.060, x + s * 0.110))
    p.add("body", c.box(web[0], web[1], 0.022, H - 0.120, -0.130, 0.130, slot="enamel", bev=0.006))
    for z0, z1 in ((-0.130, -0.085), (0.085, 0.130)):
        a, b = sorted((x - s * 0.100, x + s * 0.062))
        p.add("body", c.box(a, b, 0.022, H - 0.120, z0, z1, slot="enamel", bev=0.008))
    # gussets at the foot
    for z in (-0.145, 0.145):
        p.add("body", kit.section([(x - s * 0.040, 0.022), (x + s * 0.170, 0.022), (x + s * 0.100, 0.200),
                                   (x - s * 0.040, 0.200)], z - 0.008, z + 0.008, slot="enamel", bev=0.002))
    # the hydraulic ram and lifting chain inside the channel
    p.add("body", kit.cyl(0.030, 0.030, 1.200, (x + s * 0.020, 0.0), "y", 12, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.018, 1.200, 1.780, (x + s * 0.020, 0.0), "y", 10, slot="metal", bev=0.001))
    for i in range(20):
        p.add("body", c.box(x + s * 0.020 - 0.012, x + s * 0.020 + 0.012, 1.800 + 0.045 * i, 1.832 + 0.045 * i,
                            -0.008, 0.008, slot="plastic", bev=0))
    # lock ladder holes down the front flange
    for i in range(14):
        p.add("body", c.box(x - s * 0.040 - 0.014, x - s * 0.040 + 0.014, 0.450 + 0.140 * i, 0.500 + 0.140 * i, 0.129,
                            0.132, slot="plastic", bev=0))
    # the carriage riding in the channel, with its rubber door guard
    a, b = sorted((x - s * 0.150, x - s * 0.060))
    p.add("body", c.box(a, b, 0.130, 0.720, -0.150, 0.150, slot="metal", bev=0.012))
    a, b = sorted((x - s * 0.185, x - s * 0.150))
    p.add("body", c.box(a, b, 0.320, 0.680, -0.110, 0.110, slot="plastic", bev=0.016, seg=2))
    # warning bands at the foot of the front flange
    for i in range(5):
        a, b = sorted((x - s * 0.096, x + s * 0.058))
        p.add("body", c.box(a, b, 0.220 + 0.040 * i, 0.240 + 0.040 * i, 0.129, 0.132,
                            slot="paper" if i % 2 == 0 else "plastic", bev=0))


def arm(p, s, sz):
    """A swing arm from the carriage's foot inwards and to front or back: outer tube, inner tube, pad."""
    root = (s * (PX - 0.130), 0.175, sz * 0.105)
    end = (s * 0.620, 0.175, sz * 1.050)
    dx, dz = end[0] - root[0], end[2] - root[2]
    length = math.hypot(dx, dz)
    ang = math.atan2(-dz, dx)

    def beam(t0, t1, half, y0, y1, slot):
        q = c.box(root[0] + t0, root[0] + t1, y0, y1, root[2] - half, root[2] + half, slot=slot, bev=0.008)
        return q.rot("Y", ang, root)

    p.add("body", beam(0.0, length * 0.66, 0.055, 0.125, 0.215, "metal"))
    p.add("body", beam(length * 0.62, length, 0.040, 0.140, 0.200, "enamel"))
    p.add("body", kit.cyl(0.075, 0.120, 0.235, (root[0], root[2]), "y", 16, slot="metal", bev=0.006))
    p.add("body", kit.cyl(0.028, 0.235, 0.260, (root[0], root[2]), "y", 8, slot="plastic", bev=0.002))
    p.add("body", kit.cyl(0.060, 0.130, 0.215, (end[0], end[2]), "y", 16, slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.028, 0.215, 0.262, (end[0], end[2]), "y", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.065, 0.262, 0.295, (end[0], end[2]), "y", 16, slot="plastic", bev=0.006))


def overhead(p):
    p.add("body", c.box(-PX - 0.100, PX + 0.100, H - 0.120, H, -0.070, 0.070, slot="enamel", bev=0.012))
    p.add("body", c.tube([(-PX + 0.02, H - 0.150, 0.030), (PX - 0.02, H - 0.150, 0.030)], 0.012, 8, closed=False,
                         slot="metal"))
    p.add("body", c.box(-0.600, 0.600, H - 0.175, H - 0.120, -0.045, -0.015, slot="plastic", bev=0.014))


def floor_and_pump(p):
    cover = [(-0.160, 0.0), (0.160, 0.0), (0.085, 0.032), (-0.085, 0.032)]
    p.add("body", kit.prism(cover, -PX + 0.110, PX - 0.110, slot="metal", bev=0.004, seg=1))
    for i in range(16):
        x = -1.125 + 0.150 * i
        p.add("body", c.box(x - 0.040, x + 0.040, 0.032, 0.035, -0.050, 0.050, slot="metal", bev=0.001, seg=1))
    # pump unit and tank outside the right post
    x = PX + 0.110
    p.add("body", c.box(x, x + 0.030, 0.820, 1.340, -0.090, 0.090, slot="metal", bev=0.003))
    p.add("body", c.box(x + 0.030, x + 0.200, 0.820, 1.040, -0.095, 0.095, slot="plastic", bev=0.035, seg=3))
    p.add("body", c.box(x + 0.030, x + 0.190, 1.050, 1.160, -0.080, 0.080, slot="metal", bev=0.012))
    p.add("body", kit.cyl(0.072, 1.160, 1.340, (x + 0.110, 0.0), "y", 18, slot="metal", bev=0.012))
    p.add("body", c.box(x + 0.060, x + 0.160, 1.065, 1.145, 0.080, 0.094, slot="enamel", bev=0.003))
    p.add("body", kit.cyl(0.018, 0.094, 0.110, (x + 0.085, 1.105), "z", 10, slot="wood", bev=0.002))
    p.add("body", kit.cyl(0.018, 0.094, 0.110, (x + 0.135, 1.105), "z", 10, slot="fabric", bev=0.002))
    p.add("body", c.tube([(x + 0.140, 1.110, 0.085), (x + 0.160, 1.060, 0.170), (x + 0.165, 0.940, 0.260)], 0.011, 8,
                         closed=False, slot="metal"))
    p.add("body", kit.lathe([(0.250, 0.014), (0.265, 0.028), (0.290, 0.026), (0.300, 0.012)], (x + 0.165, 0.940, 0),
                            "z", 12, slot="plastic", bev=0))
    p.add("body", c.tube([(x + 0.100, 0.830, 0.0), (x + 0.130, 0.500, 0.050), (x + 0.050, 0.120, 0.070),
                          (x - 0.050, 0.070, 0.050)], 0.014, 8, closed=False, slot="plastic"))


def car_lift():
    p = c.Prop("car_lift", "car_lift")
    for s in (-1, 1):
        post(p, s)
        for sz in (-1, 1):
            arm(p, s, sz)
    overhead(p)
    floor_and_pump(p)
    wide = 1.740
    p.anchors["front"] = (0.0, 0.0, 1.90)
    p.anchors["interact"] = (PX + 0.20, 1.10, 0.20)
    for s in (-1, 1):
        x0, x1 = sorted((s * (PX - 0.190), s * (PX + 0.200)))
        p.col.append((x0, x1, 0.0, H - 0.120, -0.300, 0.300))
        for sz in (-1, 1):
            x0, x1 = sorted((s * 0.550, s * (PX - 0.190)))
            z0, z1 = sorted((sz * 0.750, sz * 1.200))
            p.col.append((x0, x1, 0.0, 0.295, z0, z1))
    p.col.append((-PX - 0.100, PX + 0.100, H - 0.180, H, -0.072, 0.072))
    p.col.append((PX + 0.110, wide, 0.810, 1.345, -0.100, 0.310))
    p.col.append((-wide, -PX - 0.200, 0.0, 0.022, -0.300, 0.300))
    return p


BUILDERS = {"car_lift": car_lift}
