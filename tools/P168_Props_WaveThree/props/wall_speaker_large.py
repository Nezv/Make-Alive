"""The cinema surround speaker (P373 batch 63), not lootable: `wall_speaker_large`. 0.48 x 0.73 x 0.38 m.

It hangs high on a side wall, origin at its own bottom: a wall plate and tilt yoke, a tapered cabinet tipped down
towards the seats, a framed baffle with a woofer (surround, cone, dust cap), a flared horn above, bass ports,
screws and the cable running down from the wall."""
import math

import common as c
from common import kit

W, H, D = 0.48, 0.73, 0.38
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TILT = 0.17
PIVOT = (0.0, 0.40, -0.02)
ZF = 0.105                      # the baffle before tipping
Y0, Y1 = 0.040, 0.750


def cabinet():
    def ring(z, hx, y0, y1):
        return [(-hx, y0, z), (hx, y0, z), (hx, y1, z), (-hx, y1, z)]
    out = [c.loft([ring(-0.110, 0.150, Y0 + 0.070, Y1 - 0.040), ring(ZF - 0.020, 0.222, Y0, Y1),
                   ring(ZF, 0.222, Y0, Y1)], "plastic", 0.010, 2)]
    out.append(c.frame_loft(-0.222, 0.222, Y0, Y1, [(0.004, ZF), (0.004, ZF + 0.014), (0.012, ZF + 0.020),
                                                    (0.024, ZF + 0.014), (0.024, ZF)], slot="wood"))
    # the woofer
    y = 0.270
    out.append(kit.lathe([(ZF, 0.172), (ZF + 0.012, 0.170), (ZF + 0.012, 0.150), (ZF, 0.148)], (0, y, 0), "z", 32,
                         closed=True, slot="metal", bev=0.002))
    out.append(kit.lathe([(ZF + 0.002, 0.150), (ZF + 0.014, 0.135), (ZF + 0.004, 0.120), (ZF + 0.002, 0.118)],
                         (0, y, 0), "z", 32, slot="fabric", bev=0))
    out.append(kit.lathe([(ZF + 0.006, 0.118), (ZF + 0.002, 0.045)], (0, y, 0), "z", 32, slot="paper", bev=0))
    out.append(kit.lathe([(ZF + 0.001, 0.047), (ZF + 0.016, 0.038), (ZF + 0.026, 0.020), (ZF + 0.029, 0.0)],
                         (0, y, 0), "z", 24, slot="metal", bev=0))
    for k in range(8):
        a = math.pi * (k + 0.5) / 4
        out.append(kit.cyl(0.007, ZF + 0.011, ZF + 0.018, (0.161 * math.cos(a), y + 0.161 * math.sin(a)), "z", 8,
                           slot="plastic", bev=0))
    # the horn: a flange with a square flare sinking to the driver
    y = 0.590
    out.append(c.frame_loft(-0.160, 0.160, y - 0.105, y + 0.105, [(0.0, ZF), (0.0, ZF + 0.026), (0.010, ZF + 0.030),
                                                                  (0.024, ZF + 0.026), (0.075, ZF + 0.002),
                                                                  (0.075, ZF)], slot="metal"))
    out.append(kit.cyl(0.026, ZF, ZF + 0.008, (0, y), "z", 16, slot="metal", bev=0.001))
    for x in (-0.180, 0.180):
        out.append(kit.lathe([(ZF, 0.024), (ZF + 0.006, 0.022), (ZF + 0.006, 0.016), (ZF + 0.001, 0.014)],
                             (x, 0.455, 0), "z", 16, slot="metal", bev=0))
    for x in (-0.195, 0.195):
        for y in (Y0 + 0.030, 0.430, Y1 - 0.030):
            out.append(kit.cyl(0.008, ZF + 0.014, ZF + 0.022, (x, y), "z", 8, slot="metal", bev=0.001))
    out.append(c.box(-0.050, 0.050, Y0 + 0.020, Y0 + 0.048, ZF + 0.014, ZF + 0.022, slot="paper", bev=0.002, seg=1))
    for s in (-1, 1):                   # yoke pivot knobs on the sides
        xa, xb = sorted((s * 0.190, s * 0.238))
        out.append(kit.cyl(0.030, xa, xb, (PIVOT[1], PIVOT[2]), "x", 14, slot="metal", bev=0.004))
    for q in out:
        q.rot_x(TILT, PIVOT)
    return out


def mount(p):
    p.add("body", c.box(-0.110, 0.110, 0.250, 0.550, BACK, BACK + 0.016, slot="metal", bev=0.004, seg=1))
    for x in (-0.080, 0.080):
        for y in (0.280, 0.520):
            p.add("body", kit.cyl(0.010, BACK + 0.016, BACK + 0.024, (x, y), "z", 8, slot="plastic", bev=0))
    for s in (-1, 1):
        xa, xb = sorted((s * 0.222, s * 0.234))
        p.add("body", c.box(xa, xb, 0.380, 0.420, BACK + 0.020, 0.000, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-0.234, 0.234, 0.380, 0.420, BACK + 0.016, BACK + 0.032, slot="metal", bev=0.003, seg=1))
    p.add("body", c.tube([(0.060, 0.000, BACK + 0.007), (0.060, 0.150, BACK + 0.008), (0.040, 0.210, -0.140),
                          (0.030, 0.230, -0.105)], 0.006, 8, closed=False, slot="plastic"))


def wall_speaker_large():
    p = c.Prop("wall_speaker_large", "wall_speaker_large")
    p.add("body", *cabinet())
    mount(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.5)
    p.anchors["interact"] = (0.0, 0.40, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"wall_speaker_large": wall_speaker_large}
