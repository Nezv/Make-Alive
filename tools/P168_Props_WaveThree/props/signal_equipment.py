"""The field signal equipment (S107 batch 44), not lootable: `signal_equipment`.
1.80 x 2.75 x 0.90 m.

Free standing in the military radio room: a lattice mast on cross feet with
guy wires to floor anchors, a directional aerial array on a boom at its top
(five elements falling in length away from the reflector), and at its foot a
signal generator cabinet whose tiled front carries two meters, a patch
socket row, a knob row and vent slots. Coaxial cables run from the cabinet
up the mast to the boom. The mast and aerial set it apart from the racked
units of the `encryption_rack` and the desk-bound `radio_console`."""
import math

import common as c
from common import kit

W, H, D = 1.80, 2.75, 0.90
HW, BACK, FRONT = W / 2, -D / 2, D / 2
MX, MZ = -0.550, -0.240             # the mast's centre line
CAB_X0, CAB_X1 = -0.150, 0.850      # the generator cabinet
CAB_F = 0.380                       # its front panel's face
BOOM_Y = 2.420


def cabinet(p):
    cab_cx = (CAB_X0 + CAB_X1) / 2
    # levelling feet and the carcass behind the tiled front panel
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = cab_cx + sx * 0.410, (0.300 if sz > 0 else -0.060)
            p.add("body", kit.cyl(0.030, 0.0, 0.022, (x, z), "y", 14, slot="plastic", bev=0.001))
            p.add("body", kit.cyl(0.012, 0.020, 0.055, (x, z), "y", 10, slot="metal", bev=0))
    p.add("body", c.box(CAB_X0, CAB_X1, 0.050, 0.800, -0.120, CAB_F - 0.030,
                        slot="metal", bev=0.005, seg=1))
    p.add("body", c.box(CAB_X0 - 0.015, CAB_X1 + 0.015, 0.800, 0.840, -0.135, CAB_F + 0.005,
                        slot="plastic", bev=0.004, seg=1))
    # the front panel in a 4 x 3 tile grid, every control centred in its tile
    xs = [CAB_X0 + i * 0.250 for i in range(5)]
    ys = (0.050, 0.300, 0.550, 0.800)
    for i in range(4):
        for j in range(3):
            p.add("body", c.box(xs[i], xs[i + 1], ys[j], ys[j + 1], CAB_F - 0.030, CAB_F,
                                slot="enamel" if j == 2 else "metal", bev=0.001, seg=1))
    # two meters in the top row's left tiles: case, pale face, needle
    for cx, ang in (((xs[0] + xs[1]) / 2, 0.5), ((xs[1] + xs[2]) / 2, -0.35)):
        p.add("body", c.box(cx - 0.085, cx + 0.085, 0.590, 0.765, CAB_F, CAB_F + 0.028,
                            slot="plastic", bev=0.003, seg=1))
        p.add("body", c.box(cx - 0.068, cx + 0.068, 0.605, 0.750, CAB_F + 0.028, CAB_F + 0.032,
                            slot="paper", bev=0.0008, seg=1))
        needle = c.box(cx - 0.003, cx + 0.003, 0.678, 0.740, CAB_F + 0.032, CAB_F + 0.035,
                       slot="plastic", bev=0, seg=1)
        p.add("body", needle.rot("Z", ang, (cx, 0.678, CAB_F + 0.032)))
        p.add("body", kit.cyl(0.009, CAB_F + 0.030, CAB_F + 0.038, (cx, 0.678), "z", 12,
                              slot="plastic", bev=0))
    # vent slots in the top row's right tiles, one centred strip per tile
    for i in (2, 3):
        for k in range(4):
            y = 0.610 + k * 0.040
            p.add("body", c.box(xs[i] + 0.045, xs[i + 1] - 0.045, y, y + 0.016, CAB_F,
                                CAB_F + 0.004, slot="plastic", bev=0, seg=1))
    # patch sockets and the knob row across the middle tiles
    for i in range(4):
        for dx in (-0.062, 0.062):
            x = (xs[i] + xs[i + 1]) / 2 + dx
            p.add("body", kit.cyl(0.015, CAB_F, CAB_F + 0.016, (x, 0.470), "z", 12,
                                  slot="plastic", bev=0.0008))
            p.add("body", kit.cyl(0.007, CAB_F + 0.014, CAB_F + 0.020, (x, 0.470), "z", 10,
                                  slot="metal", bev=0))
        x = (xs[i] + xs[i + 1]) / 2
        p.add("body", kit.lathe([(0.0, 0.024), (0.018, 0.022), (0.030, 0.012)], (x, 0.375, CAB_F), "z",
                                16, slot="plastic", bev=0))
        p.add("body", kit.cyl(0.005, CAB_F + 0.026, CAB_F + 0.032,
                              (x + 0.012, 0.388), "z", 8, slot="enamel", bev=0))
    # the bottom row: a drawer pull in the second tile, vent slots in the others
    cx = (xs[1] + xs[2]) / 2
    p.add("body", c.box(cx - 0.085, cx + 0.085, 0.150, 0.185, CAB_F, CAB_F + 0.006, slot="plastic",
                        bev=0.001, seg=1))
    p.add("body", c.box(cx - 0.070, cx + 0.070, 0.163, 0.172, CAB_F + 0.006, CAB_F + 0.016,
                        slot="metal", bev=0.001, seg=1))
    for i in (0, 2, 3):
        for k in range(3):
            y = 0.120 + k * 0.045
            p.add("body", c.box(xs[i] + 0.050, xs[i + 1] - 0.050, y, y + 0.015, CAB_F,
                                CAB_F + 0.004, slot="plastic", bev=0, seg=1))
    # side vents on the cabinet's right flank and back board lines on its left end
    for k in range(5):
        y = 0.200 + k * 0.110
        p.add("body", c.box(CAB_X1 + 0.013, CAB_X1 + 0.018, y, y + 0.018, -0.020, 0.280,
                            slot="plastic", bev=0, seg=1))
    # a bail handle on the top slab and two cable connectors at its back edge
    p.add("body", c.tube([(cab_cx - 0.220, 0.840, 0.160), (cab_cx - 0.220, 0.885, 0.160),
                          (cab_cx + 0.220, 0.885, 0.160), (cab_cx + 0.220, 0.840, 0.160)],
                         0.010, 10, closed=False, slot="metal"))
    for cx in (cab_cx - 0.120, cab_cx + 0.120):
        p.add("body", kit.cyl(0.018, 0.840, 0.875, (cx, -0.070), "y", 12, slot="metal", bev=0.001))


def mast(p):
    # cross feet: two skids under the mast posts and a cross bar, pads at their ends
    for sx in (-1, 1):
        x = MX + sx * 0.200
        p.add("body", c.box(x - 0.026, x + 0.026, 0.0, 0.040, MZ - 0.200, MZ + 0.200,
                            slot="metal", bev=0.002, seg=1))
        for z in (MZ - 0.165, MZ + 0.165):
            p.add("body", kit.cyl(0.032, 0.0, 0.018, (x, z), "y", 14, slot="plastic", bev=0.001))
    p.add("body", c.box(MX - 0.350, MX + 0.350, 0.0, 0.040, MZ - 0.026, MZ + 0.026,
                        slot="metal", bev=0.002, seg=1))
    for sx in (-1, 1):
        p.add("body", kit.cyl(0.032, 0.0, 0.018, (MX + sx * 0.300, MZ), "y", 14, slot="plastic",
                              bev=0.001))
    # the four corner posts and the rung frames between them
    levels = [0.040 + i * 0.335 for i in range(7)]     # 0.040 .. 2.050
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = MX + sx * 0.130, MZ + sz * 0.130
            p.add("body", c.box(x - 0.018, x + 0.018, 0.040, 2.050, z - 0.018, z + 0.018,
                                slot="metal", bev=0.001, seg=1))
    for y in levels[1:]:
        for sz in (-1, 1):
            z = MZ + sz * 0.130
            p.add("body", c.box(MX - 0.130, MX + 0.130, y - 0.014, y + 0.014, z - 0.014, z + 0.014,
                                slot="metal", bev=0.001, seg=1))
        for sx in (-1, 1):
            x = MX + sx * 0.130
            p.add("body", c.box(x - 0.014, x + 0.014, y - 0.014, y + 0.014, MZ - 0.130, MZ + 0.130,
                                slot="metal", bev=0.001, seg=1))
    # X braces on the front and back faces of each bay
    for i in range(len(levels) - 1):
        ym = (levels[i] + levels[i + 1]) / 2
        for sz in (-1, 1):
            z = MZ + sz * 0.130
            for ang in (math.radians(52), -math.radians(52)):
                brace = c.box(MX - 0.120, MX + 0.120, ym - 0.012, ym + 0.012, z - 0.006, z + 0.006,
                              slot="metal", bev=0.0008, seg=1)
                p.add("body", brace.rot("Z", ang, (MX, ym, z)))
    # the top platform and the post that carries the boom
    p.add("body", c.box(MX - 0.200, MX + 0.200, 2.050, 2.090, MZ - 0.200, MZ + 0.200,
                        slot="metal", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.022, 2.090, BOOM_Y, (MX, MZ), "y", 14, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.040, 2.090, 2.120, (MX, MZ), "y", 14, slot="plastic", bev=0.001))


def aerial(p):
    # boom along x, five vertical elements falling in length away from the reflector
    p.add("body", kit.cyl(0.017, -0.870, 0.570, (BOOM_Y, MZ), "x", 12, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.026, MX - 0.035, MX + 0.035, (BOOM_Y, MZ), "x", 12, slot="plastic",
                          bev=0.001))
    for x, ln in ((-0.750, 0.620), (-0.450, 0.500), (-0.150, 0.400), (0.150, 0.320), (0.450, 0.260)):
        p.add("body", kit.cyl(0.009, BOOM_Y - ln / 2, BOOM_Y + ln / 2, (x, MZ), "y", 10,
                              slot="metal", bev=0.0008))
        p.add("body", kit.cyl(0.016, BOOM_Y - 0.014, BOOM_Y + 0.014, (x, MZ), "y", 10,
                              slot="plastic", bev=0.0008))
    # element end caps
    for x, ln in ((-0.750, 0.620), (0.450, 0.260)):
        for s in (-1, 1):
            p.add("body", kit.lathe([(BOOM_Y + s * ln / 2, 0.0), (BOOM_Y + s * (ln / 2 - 0.018), 0.011)],
                                    (x, 0, MZ), "y", 10, slot="plastic", bev=0))


def guys_and_cables(p):
    # guy wires from the mast's top front and back corners down to floor anchors
    anchors = ((-0.840, 0.300), (-0.840, -0.400))
    tops = ((-0.680, 2.000, MZ + 0.130), (-0.680, 2.000, MZ - 0.130))
    for (ax, az), top in zip(anchors, tops):
        p.add("body", c.box(ax - 0.040, ax + 0.040, 0.0, 0.035, az - 0.040, az + 0.040,
                            slot="metal", bev=0.001, seg=1))
        p.add("body", c.tube([top, (ax, 0.060, az)], 0.0045, 6, closed=False, slot="metal"))
    # the coax from the cabinet's top connectors drooping to the mast foot and up its back leg
    cab_cx = (CAB_X0 + CAB_X1) / 2
    p.add("body", c.tube([(cab_cx - 0.120, 0.870, -0.070), (0.050, 0.520, -0.180),
                          (-0.300, 0.300, -0.260), (MX + 0.130, 0.320, MZ - 0.050)],
                         0.011, 8, closed=False, slot="plastic"))
    p.add("body", c.tube([(MX + 0.130, 0.320, MZ - 0.050), (MX + 0.105, 1.200, MZ - 0.150),
                          (MX + 0.130, 2.040, MZ - 0.100), (MX + 0.060, BOOM_Y - 0.020, MZ)],
                         0.008, 8, closed=False, slot="plastic"))
    # a coiled spare cable hanging on the cabinet's left end
    coil = []
    for i in range(21):
        a = 2 * math.pi * i / 20
        coil.append((CAB_X0 - 0.012, 0.480 + 0.115 * math.sin(a), 0.100 + 0.115 * math.cos(a)))
    p.add("body", c.tube(coil, 0.009, 8, closed=True, slot="plastic"))


def signal_equipment():
    p = c.Prop("signal_equipment", "signal_equipment")
    cabinet(p)
    mast(p)
    aerial(p)
    guys_and_cables(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = ((CAB_X0 + CAB_X1) / 2, 0.55, CAB_F)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"signal_equipment": signal_equipment}
