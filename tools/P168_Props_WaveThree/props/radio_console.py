"""The radio console (S107 batch 43), not lootable: `radio_console`. 1.80 x 1.62 x 0.78 m (with the aerial).

Against the wall in the military operations and radio rooms and at police dispatch, operator at the front
(+z): a desk on two pedestals with a knee recess, a flat working strip, and a raised bank sloping up to the
back carrying three radio chassis with speaker grilles, knob rows, VU meters and frequency windows. Two
gooseneck microphones and a handset in its cradle with a coiled cord sit on the strip, and a whip aerial
rises from the bank's right end. The sloped equipment bank and aerial set it apart from the imaging console."""
import math

import common as c
from common import kit

W, H, D = 1.80, 1.62, 0.78
HW, BACK, FRONT = W / 2, -D / 2, D / 2
DESK = 0.780
SLOPE = math.atan2(0.320, 0.420)       # the bank's tilt: rises 0.32 over 0.42 going back
# points on the sloped bank face: t=0 at its front-bottom edge, t=1 at its top-back edge
BZ0, BY0, BZ1, BY1 = 0.120, 0.825, -0.300, 1.145


def on_slope(t, lift=0.0):
    # lift runs along the face normal (towards the operator and up): (dy, -dz) in (z, y)
    dz, dy = BZ1 - BZ0, BY1 - BY0
    ln = math.hypot(dz, dy)
    return BZ0 + dz * t + dy / ln * lift, BY0 + dy * t - dz / ln * lift


def carcass(p):
    # pedestals, knee recess and back panel
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.380, s * 0.850))
        p.add("body", c.box(x0, x1, 0.0, 0.060, -0.360, 0.340, slot="plastic", bev=0.004))
        p.add("body", c.box(x0, x1, 0.060, DESK, -0.340, 0.300, slot="metal", bev=0.005))
        # a drawer front high on each pedestal's front, with a pull and a vent slot low
        p.add("body", c.box(x0 + 0.030, x1 - 0.030, 0.580, 0.720, 0.300, 0.322, slot="metal", bev=0.002, seg=1))
        p.add("body", c.box((x0 + x1) / 2 - 0.110, (x0 + x1) / 2 + 0.110, 0.635, 0.652, 0.322, 0.342, slot="plastic",
                            bev=0.003))
        for i in range(3):
            y = 0.140 + i * 0.045
            p.add("body", c.box(x0 + 0.150, x1 - 0.150, y, y + 0.014, 0.300, 0.308, slot="plastic", bev=0.001, seg=1))
        # a door seam on the pedestal's outer face
        p.add("body", c.box(s * 0.850, s * 0.856, 0.160, 0.540, -0.200, 0.200, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.380, 0.380, 0.060, DESK, -0.340, -0.240, slot="metal", bev=0.004))
    p.add("body", c.box(-0.380, 0.380, 0.060, 0.120, -0.240, 0.300, slot="plastic", bev=0.003, seg=1))
    # the desk top, tiled in three boards, and the flat strip in front of the bank
    for i in range(3):
        x = -HW + i * (W / 3)
        p.add("body", c.box(x, x + W / 3, DESK - 0.035, DESK, -0.380, 0.370, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-HW, HW, DESK - 0.008, DESK + 0.004, 0.120, 0.370, slot="fabric", bev=0.001, seg=1))


def bank(p):
    # the sloped housing as a closed wedge down to the desk top, with cheek plates at its ends
    prof = [(BZ0 + 0.040, BY0 - 0.050), (BZ0, BY0), (BZ1, BY1), (BZ1 - 0.060, BY1 - 0.070),
            (BZ1 - 0.060, DESK - 0.040)]
    p.add("body", kit.prism(prof, -0.850, 0.850, slot="metal", bev=0.004, seg=2))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.825, s * 0.850))
        p.add("body", kit.prism(prof, x0, x1, slot="plastic", bev=0.002, seg=1))
    # a top cap strip along the bank's upper edge, and the aerial base at its right end
    z, y = on_slope(1.0, 0.012)
    cap = c.box(-0.850, 0.850, y - 0.020, y + 0.020, z - 0.045, z + 0.045, slot="plastic", bev=0.003)
    p.add("body", cap.rot("X", SLOPE, (0.0, y, z)))


def chassis(p, cx, kind):
    """One radio chassis on the slope: speaker grille or meter, knob row and a frequency window."""
    z, y = on_slope(0.48, 0.002)
    body = c.box(cx - 0.240, cx + 0.240, y - 0.030, y + 0.030, z - 0.085, z + 0.085, slot="plastic", bev=0.004)
    p.add("body", body.rot("X", SLOPE, (cx, y, z)))
    if kind == 0:
        # speaker grille: a dark panel with a grid of holes on the upper half of the chassis face
        gz, gy = on_slope(0.56, 0.040)
        panel = c.box(cx - 0.180, cx + 0.180, gy - 0.012, gy + 0.012, gz - 0.055, gz + 0.055, slot="fabric",
                      bev=0.001, seg=1)
        p.add("body", panel.rot("X", SLOPE, (cx, gy, gz)))
        for i in range(5):
            for j in range(3):
                zz, yy = on_slope(0.50 + j * 0.06, 0.052)
                hole = kit.cyl(0.008, -0.004, 0.004, (cx - 0.128 + i * 0.064, 0.0), "z", 10, slot="plastic", bev=0)
                hole.move(0.0, yy, zz)
                p.add("body", hole.rot("X", SLOPE, (cx - 0.128 + i * 0.064, yy, zz)))
    elif kind == 1:
        # VU meter: pale face, dark needle, a red-zone strip (grey slots stand in for colours)
        mz, my = on_slope(0.56, 0.040)
        face = c.box(cx - 0.150, cx + 0.150, my - 0.012, my + 0.012, mz - 0.060, mz + 0.060, slot="paper",
                     bev=0.001, seg=1)
        p.add("body", face.rot("X", SLOPE, (cx, my, mz)))
        needle = c.box(cx - 0.004, cx + 0.004, my + 0.012, my + 0.016, mz - 0.045, mz + 0.010, slot="plastic",
                       bev=0, seg=1)
        p.add("body", needle.rot("X", SLOPE, (cx, my, mz)))
        zone = c.box(cx + 0.095, cx + 0.145, my + 0.012, my + 0.015, mz - 0.058, mz - 0.038, slot="fabric", bev=0,
                     seg=1)
        p.add("body", zone.rot("X", SLOPE, (cx, my, mz)))
    else:
        # frequency window: a long dark glass strip with pale markers
        wz, wy = on_slope(0.56, 0.040)
        win = c.box(cx - 0.190, cx + 0.190, wy - 0.012, wy + 0.012, wz - 0.050, wz + 0.050, slot="fabric",
                    bev=0.001, seg=1)
        p.add("body", win.rot("X", SLOPE, (cx, wy, wz)))
        for i in range(6):
            zz, yy = on_slope(0.52 + i * 0.016, 0.054)
            tick = c.box(cx - 0.150 + i * 0.055, cx - 0.135 + i * 0.055, yy - 0.003, yy + 0.003, zz - 0.030,
                         zz + 0.030, slot="paper", bev=0, seg=1)
            p.add("body", tick.rot("X", SLOPE, (cx - 0.142 + i * 0.055, yy, zz)))
    # the knob row along the chassis' lower half, and two toggle switches at its right
    for i in range(5):
        zz, yy = on_slope(0.38, 0.042)
        x = cx - 0.170 + i * 0.075
        knob = kit.cyl(0.016, -0.010, 0.022, (x, 0.0), "z", 14, slot="plastic" if i % 2 else "metal", bev=0.001)
        knob.move(0.0, yy, zz)
        p.add("body", knob.rot("X", SLOPE, (x, yy, zz)))
    for i in range(2):
        zz, yy = on_slope(0.38, 0.032)
        x = cx + 0.185 + i * 0.040
        tog = kit.cyl(0.007, 0.0, 0.030, (x, 0.0), "z", 10, slot="metal", bev=0.0008)
        tog.move(0.0, yy, zz)
        p.add("body", tog.rot("X", SLOPE + 0.35, (x, yy, zz)))


def deskgear(p):
    # two gooseneck microphones on weighted bases, left and centre of the strip
    for bx, bend in ((-0.620, 0.16), (-0.180, 0.22)):
        p.add("body", kit.cyl(0.045, DESK, DESK + 0.022, (bx, 0.230), "y", 16, slot="plastic", bev=0.002))
        pts = [(bx, DESK + 0.020, 0.230), (bx, DESK + 0.150, 0.225), (bx + bend * 0.4, DESK + 0.240, 0.250),
               (bx + bend, DESK + 0.280, 0.295)]
        p.add("body", c.tube(pts, 0.007, 8, closed=False, slot="plastic"))
        mic = kit.lathe([(DESK + 0.255, 0.0), (DESK + 0.265, 0.020), (DESK + 0.310, 0.025), (DESK + 0.322, 0.014),
                         (DESK + 0.322, 0.0)], (bx + bend, 0, 0.300), "y", 14, slot="fabric", bev=0)
        p.add("body", mic.rot("X", 0.75, (bx + bend, DESK + 0.285, 0.300)))
    # the handset in its cradle at the right end of the strip, cord coiling down to the bank
    p.add("body", c.box(0.560, 0.760, DESK, DESK + 0.030, 0.150, 0.300, slot="plastic", bev=0.004))
    for x0, x1 in ((0.575, 0.605), (0.715, 0.745)):
        p.add("body", c.box(x0, x1, DESK + 0.030, DESK + 0.062, 0.210, 0.240, slot="plastic", bev=0.003, seg=1))
    # the handset lying in the cradle: grip bar along x, an ear and mouth piece at each end
    p.add("body", c.box(0.600, 0.720, DESK + 0.058, DESK + 0.082, 0.215, 0.235, slot="fabric", bev=0.004, seg=1))
    for x0, x1 in ((0.585, 0.625), (0.695, 0.735)):
        p.add("body", c.box(x0, x1, DESK + 0.050, DESK + 0.092, 0.202, 0.248, slot="fabric", bev=0.005, seg=1))
    coil = []
    for i in range(25):
        t = i / 24
        a = t * 12 * math.pi
        coil.append((0.640 + 0.018 * math.cos(a), DESK + 0.040 - 0.030 * t - 0.012 * math.sin(a * 0.5),
                     0.300 - 0.070 * t + 0.012 * math.sin(a)))
    p.add("body", c.tube(coil, 0.0045, 6, closed=False, slot="plastic"))
    # a desk clock and a log book on the strip
    p.add("body", c.box(0.300, 0.460, DESK, DESK + 0.030, 0.230, 0.320, slot="plastic", bev=0.004))
    p.add("body", kit.cyl(0.045, 0.320, 0.365, (0.355, DESK + 0.052), "z", 20, slot="paper", bev=0.001))
    p.add("body", kit.cyl(0.050, 0.305, 0.322, (0.355, DESK + 0.052), "z", 20, slot="plastic", bev=0.001))
    p.add("body", c.box(-0.780, -0.500, DESK, DESK + 0.028, 0.060, 0.210, slot="fabric", bev=0.003, seg=1))
    p.add("body", c.box(-0.765, -0.515, DESK + 0.028, DESK + 0.032, 0.075, 0.195, slot="paper", bev=0.001, seg=1))


def aerial(p):
    # the whip aerial at the bank's top right corner, two tapering sections
    p.add("body", kit.cyl(0.028, 1.120, 1.170, (0.800, -0.300), "y", 14, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.008, 1.160, 1.450, (0.800, -0.300), "y", 10, slot="metal", bev=0.0008))
    p.add("body", kit.cyl(0.016, 1.435, 1.460, (0.800, -0.300), "y", 10, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.0045, 1.455, H, (0.800, -0.300), "y", 8, slot="metal", bev=0))
    p.add("body", kit.lathe([(H - 0.012, 0.009), (H, 0.0)], (0.800, 0, -0.300), "y", 10, slot="plastic", bev=0))


def radio_console():
    p = c.Prop("radio_console", "radio_console")
    carcass(p)
    bank(p)
    for i, cx in enumerate((-0.560, 0.0, 0.560)):
        chassis(p, cx, i)
    deskgear(p)
    aerial(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, DESK, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"radio_console": radio_console}
