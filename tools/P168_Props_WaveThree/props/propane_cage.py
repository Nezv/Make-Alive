"""The locked cylinder exchange cage outside a petrol station (P373 batch 65), not lootable: `propane_cage`.
1.24 x 1.82 x 0.66 m.

A welded angle-iron cage on feet: mesh of rods on the front, sides and back, two meshed doors with hinges, a hasp and
padlock, a sheet roof, a warning plate, and two tiers of 20 lb propane cylinders with foot rings, collars and valves."""
import common as c
from common import kit

W, H, D = 1.24, 1.82, 0.66
HW, BACK, FRONT = 0.600, -0.310, 0.290
LOW, MID, TOP = 0.090, 0.910, 1.740
BAR = 0.015


def rod(p, a, b, r=0.004):
    p.add("body", c.tube([a, b], r, 4, closed=False, slot="metal"))


def angle(p, x0, x1, y0, y1, z0, z1):
    p.add("body", c.box(x0, x1, y0, y1, z0, z1, slot="metal", bev=0.003, seg=1))


def cage(p):
    for x in (-HW, HW):
        for z in (BACK, FRONT):
            angle(p, x - BAR, x + BAR, 0.0, TOP, z - BAR, z + BAR)
            angle(p, x - 0.035, x + 0.035, 0.0, 0.012, z - 0.028, z + 0.028)
    angle(p, -BAR, BAR, LOW, TOP, FRONT - BAR, FRONT + BAR)
    for y in (LOW, MID, TOP):
        for z in (BACK, FRONT):
            angle(p, -HW, HW, y - BAR, y + BAR, z - BAR, z + BAR)
        for x in (-HW, HW):
            angle(p, x - BAR, x + BAR, y - BAR, y + BAR, BACK, FRONT)
    # the shelf rods the cylinders stand on
    for y in (LOW + 0.008, MID + 0.008):
        for i in range(9):
            z = BACK + 0.04 + 0.065 * i
            rod(p, (-HW, y, z), (HW, y, z), 0.007)
    # mesh: uprights and cross rods, back and sides
    for i in range(1, 12):
        x = -HW + 0.100 * i
        rod(p, (x, LOW, BACK), (x, TOP, BACK))
    for i in range(1, 6):
        z = BACK + 0.100 * i
        for x in (-HW, HW):
            rod(p, (x, LOW, z), (x, TOP, z))
    for y in (0.30, 0.50, 0.70, 1.12, 1.32, 1.52):
        rod(p, (-HW, y, BACK), (HW, y, BACK))
        for x in (-HW, HW):
            rod(p, (x, y, BACK), (x, y, FRONT))
    # roof sheet with a drip edge
    p.add("body", c.box(-0.620, 0.620, TOP + 0.015, TOP + 0.045, BACK - 0.020, FRONT + 0.040, slot="enamel",
                        bev=0.008))
    p.add("body", c.box(-0.615, 0.615, TOP + 0.045, 1.820, BACK, FRONT, slot="enamel", bev=0.012))


def doors(p):
    z = FRONT + 0.020
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.022, s * (HW - 0.022)))
        for y in (LOW + 0.030, MID, TOP - 0.030):
            angle(p, x0, x1, y - 0.012, y + 0.012, z - 0.008, z + 0.008)
        for x in (x0 + 0.010, x1 - 0.010):
            angle(p, x - 0.010, x + 0.010, LOW + 0.018, TOP - 0.018, z - 0.008, z + 0.008)
        for i in range(1, 6):
            x = x0 + (x1 - x0) * i / 6
            rod(p, (x, LOW + 0.03, z), (x, TOP - 0.03, z))
        for y in (0.30, 0.50, 0.70, 1.12, 1.32, 1.52):
            rod(p, (x0, y, z), (x1, y, z))
        for y in (0.30, 1.50):
            p.add("body", kit.cyl(0.012, y, y + 0.090, (s * (HW - 0.012), z + 0.006), "y", 10, slot="metal", bev=0.001))
    # hasp and padlock
    angle(p, -0.055, 0.055, 1.000, 1.035, z + 0.006, z + 0.016)
    p.add("body", c.box(-0.028, 0.028, 0.925, 0.985, z + 0.016, z + 0.040, slot="metal", bev=0.008))
    p.add("body", c.tube([(-0.018, 0.985, z + 0.028), (-0.018, 1.015, z + 0.028), (0.0, 1.028, z + 0.028),
                          (0.018, 1.015, z + 0.028), (0.018, 0.985, z + 0.028)], 0.006, 8, closed=False,
                         slot="metal"))
    # the warning plate: a flame and lines of print
    p.add("body", c.box(0.100, 0.500, 1.380, 1.600, z + 0.006, z + 0.014, slot="paper", bev=0.002, seg=1))
    flame = [(0.170, 1.575), (0.200, 1.520), (0.215, 1.535), (0.225, 1.470), (0.200, 1.420), (0.165, 1.410),
             (0.135, 1.430), (0.125, 1.475), (0.150, 1.515), (0.155, 1.495)]
    p.add("body", kit.section(flame, z + 0.013, z + 0.016, slot="plastic", bev=0))
    for y, x1 in ((1.545, 0.470), (1.505, 0.440), (1.455, 0.470), (1.425, 0.380)):
        p.add("body", c.box(0.250, x1, y, y + 0.022, z + 0.013, z + 0.016, slot="plastic", bev=0))


def cylinder(p, x, y, z, slot):
    prof = [(0.040, 0.0), (0.040, 0.100), (0.052, 0.135), (0.085, 0.152), (0.330, 0.152), (0.375, 0.132),
            (0.400, 0.090), (0.410, 0.040), (0.410, 0.0)]
    p.add("body", kit.lathe(prof, (x, y, z), "y", 20, slot=slot, bev=0))
    p.add("body", kit.lathe([(0.0, 0.105), (0.050, 0.105), (0.050, 0.113), (0.0, 0.113)], (x, y, z), "y", 20,
                            closed=True, slot="metal", bev=0))
    p.add("body", kit.cyl(0.1535, y + 0.200, y + 0.212, (x, z), "y", 20, slot="metal", bev=0))
    # collar with its two hand holes, and the valve with its knob
    for a0 in (-1, 1):
        p.add("body", c.tube([(x + a0 * 0.085, y + 0.395, z - 0.040), (x + a0 * 0.090, y + 0.480, z - 0.035),
                              (x + a0 * 0.085, y + 0.480, z + 0.035), (x + a0 * 0.085, y + 0.395, z + 0.040)],
                             0.011, 6, closed=False, slot=slot))
    p.add("body", kit.cyl(0.020, y + 0.408, y + 0.450, (x, z), "y", 8, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.032, y + 0.450, y + 0.470, (x, z), "y", 8, slot="plastic", bev=0.003))


def propane_cage():
    p = c.Prop("propane_cage", "propane_cage")
    cage(p)
    doors(p)
    for y, xs in ((LOW + 0.015, (-0.385, -0.010, 0.375)), (MID + 0.015, (-0.375, 0.385))):
        for x in xs:
            cylinder(p, x, y, -0.015, "enamel")
    p.anchors["front"] = (0.0, 0.0, 0.350 + 0.60)
    p.anchors["interact"] = (0.0, 0.98, 0.350)
    p.col = [(-0.636, 0.636, 0.0, 1.822, -0.351, 0.351)]
    return p


BUILDERS = {"propane_cage": propane_cage}
