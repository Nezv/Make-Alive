"""The church pew (P373 batch 62): `church_pew`. 2.40 x 0.98 x 0.64 m.

A long oak pew: two shaped end panels with a carved panel and a rounded head, a seat with a rolled front edge, a
raked back of boards under a capping rail, a middle support, and on its back the ledge for the row behind with two
hymn books in it. The sitter faces +z."""
import common as c
from common import kit

W, H, D = 2.40, 0.98, 0.64
HW, BACK, FRONT = W / 2, -D / 2, D / 2
RAKE = -0.13


def end(p, x0, x1, face):
    prof = [(-0.270, 0.0), (0.285, 0.0), (0.285, 0.090), (0.250, 0.130), (0.250, 0.520), (0.310, 0.555),
            (0.310, 0.620), (0.270, 0.655), (0.100, 0.665), (-0.050, 0.720), (-0.130, 0.850), (-0.150, 0.940),
            (-0.195, 0.975), (-0.245, 0.980), (-0.290, 0.950), (-0.300, 0.880), (-0.285, 0.600), (-0.270, 0.0)][:-1]
    p.add("body", kit.prism(prof, x0, x1, slot="wood", bev=0.008, seg=2))
    # the carved panel and the quatrefoil boss on the outer face
    px = x1 if face > 0 else x0
    a, b = sorted((px, px + face * 0.010))
    for z0, z1, y0, y1 in ((-0.215, -0.185, 0.130, 0.560), (0.165, 0.195, 0.130, 0.560),
                           (-0.185, 0.165, 0.130, 0.160), (-0.185, 0.165, 0.530, 0.560)):
        p.add("body", c.box(a, b, y0, y1, z0, z1, bev=0.003, seg=1))
    for dy, dz in ((0.045, 0), (-0.045, 0), (0, 0.045), (0, -0.045), (0, 0)):
        p.add("body", kit.cyl(0.032 if dy or dz else 0.020, a, b + (0.004 if face > 0 and not (dy or dz) else 0),
                              (0.350 + dy, -0.010 + dz), "x", 14, slot="wood", bev=0.002))


def church_pew():
    p = c.Prop("church_pew", "church_pew")
    end(p, -HW + 0.010, -HW + 0.065, -1)
    end(p, HW - 0.069, HW - 0.014, 1)
    x = HW - 0.069
    # seat board with a rolled front
    p.add("body", c.box(-x, x, 0.420, 0.462, -0.170, 0.245, bev=0.006))
    p.add("body", kit.cyl(0.025, -x, x, (0.437, 0.245), "x", 16, slot="wood", bev=0.001))
    p.add("body", c.box(-x, x, 0.350, 0.420, 0.190, 0.215, bev=0.004))
    # the back: three boards with shadow gaps, raked, and the capping rail
    for y0, y1 in ((0.500, 0.625), (0.632, 0.757), (0.764, 0.890)):
        b = c.box(-x, x, y0, y1, -0.200, -0.172, bev=0.004)
        p.add("body", b.rot("X", RAKE, (0.0, 0.46, -0.186)))
    rail = c.box(-x, x, 0.885, 0.940, -0.222, -0.165, bev=0.012, seg=3)
    p.add("body", rail.rot("X", RAKE, (0.0, 0.46, -0.186)))
    # middle support and its foot, the stretcher under the seat
    mid = [(-0.230, 0.0), (0.160, 0.0), (0.160, 0.060), (0.110, 0.100), (0.190, 0.420), (-0.170, 0.420), (-0.190, 0.100),
           (-0.230, 0.060)]
    p.add("body", kit.prism(mid, -0.022, 0.022, slot="wood", bev=0.004, seg=1))
    p.add("body", c.box(-x, x, 0.130, 0.185, -0.030, 0.000, bev=0.005))
    # the book ledge for the row behind
    p.add("body", c.box(-x, x, 0.640, 0.660, BACK, -0.210, bev=0.003))
    p.add("body", c.box(-x, x, 0.660, 0.695, BACK, BACK + 0.016, bev=0.004))
    for bx, col in ((-0.60, "fabric"), (0.42, "plastic")):
        p.add("body", c.box(bx, bx + 0.150, 0.661, 0.695, -0.300, -0.245, slot=col, bev=0.003, seg=1))
        p.add("body", c.box(bx + 0.006, bx + 0.146, 0.665, 0.691, -0.295, -0.242, slot="paper", bev=0.001, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.5)
    p.anchors["interact"] = (0.0, 0.46, FRONT)
    p.col = [(-HW, HW, 0.0, 0.47, -0.200, FRONT), (-HW, HW, 0.47, H, BACK, -0.150),
             (-HW, -HW + 0.065, 0.47, 0.665, -0.150, FRONT), (HW - 0.065, HW, 0.47, 0.665, -0.150, FRONT)]
    return p


BUILDERS = {"church_pew": church_pew}
