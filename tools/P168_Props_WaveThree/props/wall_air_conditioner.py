"""The wall-hung air conditioner of a hotel room or a flat (P373), not lootable: `wall_air_conditioner`.
0.94 x 0.44 x 0.24 m.

The indoor unit of a split system, hung high (about 2 m), origin at its own bottom: a curved white housing, top intake
grille, the front panel with its seam, the outlet slot with a flap and vanes, a display window and lamps, the sleeved
refrigerant pipes and drain leaving its right end into the wall."""
import common as c
from common import kit

W, H, D = 0.94, 0.44, 0.24
BACK, FRONT = -D / 2, D / 2
Y0 = 0.120                      # the unit's underside; the pipes hang below it


def wall_air_conditioner():
    p = c.Prop("wall_air_conditioner", "wall_air_conditioner")
    prof = [(BACK, Y0 + 0.010), (-0.020, Y0, 0.030), (0.095, Y0 + 0.085, 0.040), (0.112, Y0 + 0.200, 0.080),
            (0.090, Y0 + 0.315, 0.040), (BACK, Y0 + 0.320)]
    p.add("body", kit.prism(prof, -0.430, 0.430, slot="enamel", bev=0.008, seg=2))
    for s in (-1, 1):           # end caps standing a little proud
        cap = [(z + (0.003 if z > BACK else 0.0), y, *r) for z, y, *r in prof]
        p.add("body", kit.prism(cap, *sorted((s * 0.428, s * 0.462)), slot="enamel", bev=0.012, seg=3))
    # top intake slats
    for i in range(7):
        z = BACK + 0.030 + 0.024 * i
        p.add("body", c.box(-0.410, 0.410, Y0 + 0.318, Y0 + 0.3235, z, z + 0.010, slot="plastic", bev=0))
    # front panel seam and trim
    p.add("body", c.box(-0.428, 0.428, Y0 + 0.098, Y0 + 0.103, 0.096, 0.106, slot="metal", bev=0))
    p.add("body", c.box(-0.428, 0.428, Y0 + 0.296, Y0 + 0.300, 0.094, 0.102, slot="plastic", bev=0))
    # the outlet on the sloping underside: a dark mouth, vanes and the flap a little open
    mid, lean = (0.0, Y0 + 0.038, 0.034), -0.68

    def slope(piece):
        return piece.rot_x(lean, mid)

    p.add("body", slope(c.box(-0.390, 0.390, mid[1] - 0.006, mid[1] + 0.001, -0.014, 0.082, slot="plastic", bev=0.002)))
    for i in range(13):
        x = -0.360 + 0.060 * i
        p.add("body", slope(c.box(x - 0.002, x + 0.002, mid[1] - 0.010, mid[1] - 0.005, 0.000, 0.060, slot="metal", bev=0)))
    flap = c.box(-0.385, 0.385, mid[1] - 0.022, mid[1] - 0.015, 0.012, 0.080, slot="enamel", bev=0.003)
    p.add("body", slope(flap.rot_x(0.22, (0, mid[1] - 0.018, 0.075))))
    # display, lamps, a paper label
    p.add("body", c.box(0.240, 0.340, Y0 + 0.140, Y0 + 0.182, 0.104, 0.1125, slot="plastic", bev=0.003))
    for x in (0.362, 0.384, 0.406):
        p.add("body", kit.cyl(0.0055, 0.104, 0.1145, (x, Y0 + 0.160), "z", 8, slot="metal", bev=0))
    p.add("body", c.box(-0.380, -0.270, Y0 + 0.130, Y0 + 0.180, 0.104, 0.1115, slot="paper", bev=0.001, seg=1))
    # pipes: two lagged lines and the drain, down and into the wall, a wall plate
    for dx, r, slot in ((0.0, 0.017, "fabric"), (0.042, 0.013, "fabric"), (-0.035, 0.009, "plastic")):
        x = 0.350 + dx
        p.add("body", c.tube([(x, Y0 + 0.030, -0.070), (x, 0.075, -0.072), (x, 0.030, -0.088), (x, 0.020, BACK + 0.018)], r, 8, closed=False, slot=slot))
    p.add("body", c.box(0.295, 0.420, 0.0, 0.050, BACK, BACK + 0.008, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.tube([(-0.40, Y0 + 0.02, BACK + 0.02), (-0.44, 0.060, BACK + 0.008), (-0.45, 0.004, BACK + 0.008)], 0.004, 5, closed=False, slot="plastic"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, Y0 + 0.05, FRONT)
    p.col = [(-W / 2, W / 2, 0.0, H + 0.006, BACK, FRONT)]
    return p


BUILDERS = {"wall_air_conditioner": wall_air_conditioner}
