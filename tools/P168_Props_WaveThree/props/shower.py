"""The glass shower cubicle (S107 batch 38), not lootable: `shower`. 0.95 x 2.10 x 0.95 m.

For hospital and residential bathrooms, against the wall at its back (-z): a low
tray with a raised rim and waste, frosted glass panels in metal frames on both
sides, a fixed front panel and a sliding front door with a pull handle, and
inside a riser rail at the back corner carrying the shower head on its hose,
with the mixer controls on the back wall plate. The open top lets the fittings
read from above; the institutional open-front `shower_stall` is the other model."""
import math

import common as c
from common import kit

W, H, D = 0.95, 2.10, 0.95
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TRAY = 0.110                      # the tray floor's top face


def tray(p):
    # the low tray: a plinth under a dished floor with a rim lip all round
    p.add("body", c.box(-0.465, 0.465, 0.0, 0.055, BACK + 0.010, FRONT - 0.010, slot="enamel", bev=0.008, seg=2))
    p.add("body", c.box(-0.475, 0.475, 0.055, TRAY, BACK, FRONT, slot="enamel", bev=0.006, seg=2))
    # raised rim lips: higher at the back and sides, a low threshold at the front
    p.add("body", c.box(-0.475, 0.475, TRAY, TRAY + 0.055, BACK, BACK + 0.035, slot="enamel", bev=0.005, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.440, sx * 0.475))
        p.add("body", c.box(x0, x1, TRAY, TRAY + 0.055, BACK, FRONT, slot="enamel", bev=0.005, seg=1))
    p.add("body", c.box(-0.475, 0.475, TRAY, TRAY + 0.018, FRONT - 0.035, FRONT, slot="enamel", bev=0.004, seg=1))
    # the waste: a dark strainer disc set into the tray floor
    p.add("body", kit.lathe([(TRAY - 0.004, 0.030), (TRAY + 0.001, 0.028), (TRAY + 0.002, 0.012)],
                            (-0.280, 0, -0.280), "y", 18, slot="plastic", bev=0))
    # the tray floor's gentle falls, drawn as two shallow enamel sheets
    p.add("body", c.box(-0.440, 0.440, TRAY, TRAY + 0.004, BACK + 0.035, 0.150, slot="enamel", bev=0.001, seg=1))
    p.add("body", c.box(-0.440, 0.440, TRAY + 0.004, TRAY + 0.008, 0.150, FRONT - 0.035, slot="enamel",
                        bev=0.001, seg=1))


def glass_panels(p):
    y0, y1 = TRAY + 0.040, 2.020
    # side panels, frosted enamel slabs in four tiles each
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.445, s * 0.463))
        zs = (BACK + 0.020, -0.150, 0.150, FRONT - 0.025)
        for j in range(3):
            for ya, yb in ((y0, (y0 + y1) / 2), ((y0 + y1) / 2, y1)):
                p.add("body", c.box(x0, x1, ya, yb, zs[j], zs[j + 1], slot="enamel", bev=0.0008, seg=1))
    # fixed front panel (left) and the sliding door (right, standing proud of it)
    zs0, zs1 = FRONT - 0.018, FRONT
    xs = (-0.445, -0.050)
    for ya, yb in ((y0, (y0 + y1) / 2), ((y0 + y1) / 2, y1)):
        p.add("body", c.box(xs[0], xs[1], ya, yb, zs0, zs1, slot="enamel", bev=0.0008, seg=1))
    dz0, dz1 = FRONT - 0.038, FRONT - 0.020
    for ya, yb in ((y0, (y0 + y1) / 2), ((y0 + y1) / 2, y1)):
        p.add("body", c.box(-0.080, 0.445, ya, yb, dz0, dz1, slot="enamel", bev=0.0008, seg=1))


def frames(p):
    y0, y1 = TRAY + 0.040, 2.020
    # corner posts and the top frame rails, metal all round the glass
    for sx in (-1, 1):
        for sz in (-1, 1):
            cx, cz = sx * 0.454, sz * (FRONT - 0.021) if sz > 0 else BACK + 0.021
            p.add("body", c.box(cx - 0.016, cx + 0.016, y0, y1 + 0.030, cz - 0.016, cz + 0.016, slot="metal",
                                bev=0.003, seg=1))
    # top rails front and sides, and a bottom rail on the fixed front panel
    p.add("body", c.box(-HW, HW, y1 + 0.030, H, FRONT - 0.040, FRONT, slot="metal", bev=0.004, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.438, s * HW))
        p.add("body", c.box(x0, x1, y1 + 0.030, H, BACK, FRONT, slot="metal", bev=0.004, seg=1))
        p.add("body", c.box(x0, x1, y0, y0 + 0.035, BACK, FRONT, slot="metal", bev=0.003, seg=1))
    # the door's frame: stiles and rails standing proud of its glass, plus its handle
    dz = FRONT - 0.038
    for x in (-0.080, 0.429):
        p.add("body", c.box(x, x + 0.016, y0, y1, dz, FRONT - 0.020, slot="metal", bev=0.002, seg=1))
    for ya, yb in ((y0, y0 + 0.035), ((y0 + y1) / 2 - 0.008, (y0 + y1) / 2 + 0.008), (y1 - 0.035, y1)):
        p.add("body", c.box(-0.080, 0.445, ya, yb, dz, FRONT - 0.020, slot="metal", bev=0.002, seg=1))
    hx = -0.025
    for yy in (0.950, 1.150):
        p.add("body", kit.cyl(0.009, FRONT - 0.038, FRONT - 0.012, (hx, yy), "z", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.011, 0.940, 1.160, (hx, FRONT - 0.016), "y", 12, slot="metal", bev=0.001))


def fittings(p):
    # riser rail up the back-left corner inside the cubicle
    x, z = -0.360, BACK + 0.075
    p.add("body", kit.cyl(0.011, 0.900, 2.000, (x, z), "y", 14, slot="metal", bev=0.001))
    for yy in (0.950, 1.950):
        p.add("body", kit.cyl(0.016, yy - 0.016, yy + 0.016, (x, z), "y", 14, slot="plastic", bev=0.001))
        p.add("body", kit.cyl(0.008, BACK + 0.020, z, (x, yy), "z", 10, slot="metal", bev=0.001))
    p.add("body", c.box(x - 0.055, x + 0.055, 0.925, 1.975, BACK + 0.012, BACK + 0.020, slot="metal",
                        bev=0.002, seg=1))
    # the handheld head clipped on the rail, angled down into the cubicle
    head = kit.lathe([(0.0, 0.012), (0.030, 0.015), (0.070, 0.032), (0.085, 0.042), (0.088, 0.038)],
                     (x + 0.030, 1.780, z + 0.010), "z", 18, slot="enamel", bev=0)
    p.add("body", head.rot("X", 0.55, (x + 0.030, 1.780, z + 0.010)))
    face = kit.cyl(0.036, z + 0.070, z + 0.078, (x + 0.030, 1.815), "z", 18, slot="plastic", bev=0.001)
    p.add("body", face.rot("X", 0.55, (x + 0.030, 1.800, z + 0.060)))
    # its hose looping from the head down to the mixer
    p.add("body", c.tube([(x + 0.030, 1.740, z + 0.015), (x - 0.060, 1.480, z + 0.060), (x + 0.010, 1.250,
                          z + 0.045), (x, 1.100, z + 0.025), (-0.200, 1.050, BACK + 0.070), (-0.200, 1.050,
                          BACK + 0.030)], 0.008, 8, closed=False, slot="metal"))
    # the mixer on the back wall: body, lever and temperature dial
    mx = -0.200
    p.add("body", c.box(mx - 0.085, mx + 0.085, 0.995, 1.145, BACK + 0.015, BACK + 0.055, slot="metal",
                        bev=0.004, seg=1))
    p.add("body", kit.cyl(0.026, BACK + 0.055, BACK + 0.085, (mx + 0.045, 1.070), "z", 16, slot="plastic", bev=0.001))
    lever = c.box(mx + 0.030, mx + 0.060, 1.070, 1.240, BACK + 0.075, BACK + 0.095, slot="metal", bev=0.003, seg=1)
    p.add("body", lever.rot("Z", -0.45, (mx + 0.045, 1.070, BACK + 0.085)))
    p.add("body", kit.cyl(0.020, BACK + 0.055, BACK + 0.075, (mx - 0.050, 1.070), "z", 16, slot="enamel", bev=0.001))
    # a small corner shelf inside at head height, with two bottles on it
    p.add("body", c.box(-0.440, -0.180, 1.430, 1.448, BACK + 0.020, -0.160, slot="enamel", bev=0.002, seg=1))
    for bx, bh, slot in ((-0.360, 0.170, "fabric"), (-0.260, 0.140, "plastic")):
        p.add("body", kit.cyl(0.030, 1.448, 1.448 + bh - 0.020, (bx, -0.260), "y", 14, slot=slot, bev=0.002))
        p.add("body", kit.cyl(0.018, 1.448 + bh - 0.020, 1.448 + bh, (bx, -0.260), "y", 12, slot="enamel",
                              bev=0.001))


def shower():
    p = c.Prop("shower", "shower")
    tray(p)
    glass_panels(p)
    frames(p)
    fittings(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (-0.025, 1.05, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"shower": shower}
