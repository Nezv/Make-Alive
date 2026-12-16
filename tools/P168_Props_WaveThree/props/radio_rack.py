"""The radio rack (S107 batch 51), not lootable: `radio_rack`. 0.62 x 1.82 x 0.56 m.

Against the wall in a police radio room, flat backed: an open steel rack on castors with solid sides, a top
cap and a boarded back, its bay filled with stacked radio chassis of different heights, each front panel
carrying its own speaker grille, meter or frequency window, a row of knobs and toggle switches and pull
handles at its ends, and a cable conduit down the right flank. The open bay of knobbed chassis sets it apart
from the mesh-doored `server_rack`."""
import common as c
from common import kit

W, H, D = 0.62, 1.82, 0.56
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.235                                   # the front panels' face
UNITS = ((0.180, 0), (0.090, 1), (0.270, 2), (0.090, 3), (0.180, 3), (0.090, 0), (0.180, 1), (0.270, 2),
         (0.090, 3), (0.090, 1))


def frame(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.250, sz * 0.200
            p.add("body", kit.cyl(0.036, x - 0.020, x + 0.020, (0.036, z), "x", 16, slot="plastic", bev=0))
            p.add("body", kit.cyl(0.012, x - 0.024, x + 0.024, (0.036, z), "x", 10, slot="metal", bev=0))
            p.add("body", c.box(x - 0.010, x + 0.010, 0.060, 0.090, z - 0.022, z + 0.022, slot="metal",
                                bev=0.001, seg=1))
    p.add("body", c.box(-0.290, 0.290, 0.075, 0.125, -0.260, 0.260, slot="metal", bev=0.003, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.280, sx * 0.300))
        p.add("body", c.box(x0, x1, 0.125, 1.760, -0.260, 0.260, slot="metal", bev=0.002, seg=1))
        xa, xb = sorted((sx * 0.255, sx * 0.280))
        p.add("body", c.box(xa, xb, 0.125, 1.760, 0.220, 0.265, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.280, 0.280, 0.125, 1.760, -0.270, -0.235, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.300, 0.300, 1.760, H, -0.270, 0.270, slot="plastic", bev=0.004, seg=1))
    for i in range(6):
        x = -0.150 + i * 0.060
        p.add("body", c.box(x - 0.018, x + 0.018, 1.782, 1.798, 0.270, 0.275, slot="fabric", bev=0, seg=1))
    # the cable conduit down the outside of the right flank
    p.add("body", c.tube([(0.295, 0.150, 0.140), (0.298, 0.950, 0.170), (0.295, 1.720, 0.140)], 0.011, 8,
                         closed=False, slot="plastic"))


def unit_front(p, y0, hh, kind, slot):
    yc = y0 + hh / 2
    p.add("body", c.box(-0.255, 0.255, y0 + 0.003, y0 + hh - 0.003, -0.180, FACE, slot=slot, bev=0.002, seg=1))
    if kind == 0:                              # speaker grille, upper left
        gy0, gy1 = y0 + hh * 0.48, y0 + hh * 0.88
        p.add("body", c.box(-0.225, -0.015, max(gy0, y0 + 0.030), gy1, FACE, FACE + 0.007, slot="fabric",
                            bev=0.001, seg=1))
        for i in range(5):
            for j in range(2):
                x = -0.195 + i * 0.042
                y = max(gy0, y0 + 0.030) + (gy1 - max(gy0, y0 + 0.030)) * (0.28 + 0.44 * j)
                p.add("body", kit.cyl(0.006, FACE + 0.007, FACE + 0.010, (x, y), "z", 8, slot="enamel", bev=0))
    elif kind == 1:                            # VU meter with its needle
        my0, my1 = y0 + hh * 0.50, y0 + hh * 0.90
        p.add("body", c.box(-0.215, -0.025, max(my0, y0 + 0.028), my1, FACE, FACE + 0.007, slot="enamel",
                            bev=0.001, seg=1))
        p.add("body", c.box(-0.098, -0.094, max(my0, y0 + 0.028) + 0.008, my1 - 0.010, FACE + 0.007,
                            FACE + 0.010, slot="plastic", bev=0, seg=1))
        p.add("body", c.box(-0.055, -0.030, my1 - 0.018, my1 - 0.006, FACE + 0.007, FACE + 0.010, slot="fabric",
                            bev=0, seg=1))
    elif kind == 2:                            # long frequency window with pale ticks
        wy0, wy1 = y0 + hh * 0.56, y0 + hh * 0.82
        p.add("body", c.box(-0.230, 0.170, wy0, wy1, FACE, FACE + 0.007, slot="fabric", bev=0.001, seg=1))
        for i in range(7):
            x = -0.200 + i * 0.055
            p.add("body", c.box(x, x + 0.008, wy0 + 0.010, wy1 - 0.010, FACE + 0.007, FACE + 0.010,
                                slot="enamel", bev=0, seg=1))
    else:                                      # vent slots, upper left
        for i in range(3):
            y = y0 + hh * (0.58 + 0.13 * i)
            p.add("body", c.box(-0.220, -0.030, y, y + 0.012, FACE, FACE + 0.006, slot="fabric", bev=0, seg=1))
    # the knob row low on the panel, taller knobs on the taller chassis
    kr = 0.019 if hh > 0.120 else 0.013
    for i in range(4):
        x = 0.030 + i * 0.058
        p.add("body", kit.cyl(kr, FACE, FACE + 0.026, (x, y0 + hh * 0.26), "z", 14,
                              slot="plastic" if i % 2 else "metal", bev=0.001))
    for i in range(2):
        p.add("body", kit.cyl(0.006, FACE, FACE + 0.020, (-0.225 + i * 0.045, y0 + hh * 0.26), "z", 8,
                              slot="metal", bev=0.0008))
    # short pull handles at both ends of the panel: a stub out and a grip bar across it
    for sx in (-0.238, 0.238):
        p.add("body", kit.cyl(0.006, FACE, FACE + 0.022, (sx, yc), "z", 8, slot="metal", bev=0))
        p.add("body", kit.cyl(0.006, sx - 0.018, sx + 0.018, (yc, FACE + 0.022), "x", 8, slot="metal", bev=0))


def chassis(p):
    y = 0.140
    for i, (hh, kind) in enumerate(UNITS):
        unit_front(p, y, hh, kind, ("plastic", "metal", "enamel", "metal")[i % 4])
        y += hh + 0.008


def radio_rack():
    p = c.Prop("radio_rack", "radio_rack")
    frame(p)
    chassis(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.95, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"radio_rack": radio_rack}
