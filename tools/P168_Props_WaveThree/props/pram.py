"""The pram (P373 batch 62): `pram`. 1.06 x 1.10 x 0.62 m.

A baby carriage seen side on: a deep rounded bassinet with a quilted cover, a folding hood with ribs, crossed
chassis tubes, four spoked wheels, a wire basket underneath and a push handle with a padded grip. It runs along
x, the handle on the left."""
import math

import common as c
from common import kit

W, H, D = 1.06, 1.10, 0.62
SHIFT = 0.052                    # the handle reaches further than the wheels: centre the whole
RW_, WR = 0.335, 0.140
ZS = 0.265


def tube(p, pts, r=0.012, slot="metal", closed=False):
    p.add("body", c.tube(pts, r, 8, closed=closed, slot=slot))


def wheel(p, x, z):
    ring = [(x + (WR - 0.020) * math.cos(math.tau * i / 28), WR + (WR - 0.020) * math.sin(math.tau * i / 28), z)
            for i in range(28)]
    tube(p, ring, 0.020, "plastic", True)
    rim = [(x + (WR - 0.044) * math.cos(math.tau * i / 24), WR + (WR - 0.044) * math.sin(math.tau * i / 24), z)
           for i in range(24)]
    tube(p, rim, 0.008, "metal", True)
    p.add("body", kit.cyl(0.026, z - 0.022, z + 0.022, (x, WR), "z", 14, slot="enamel", bev=0.004))
    for i in range(8):
        a = math.tau * i / 8
        tube(p, [(x, WR, z), (x + (WR - 0.046) * math.cos(a), WR + (WR - 0.046) * math.sin(a), z)], 0.005)


def section(x, hw, bottom, top, n=12):
    """A U cross-section of the bassinet at x: from the near rim down and up to the far rim."""
    out = []
    for i in range(n + 1):
        a = math.pi * i / n
        ca, sa = math.cos(a), math.sin(a)
        out.append((x, top - (top - bottom) * sa ** 0.6, hw * math.copysign(abs(ca) ** 0.45, ca)))
    return out


def pram():
    p = c.Prop("pram", "pram")
    for x in (-RW_, RW_):
        for s in (-1, 1):
            wheel(p, x, s * ZS)
        tube(p, [(x, WR, -ZS), (x, WR, ZS)], 0.010)
    for s in (-1, 1):
        z = s * 0.225
        tube(p, [(-RW_, WR, z), (0.240, 0.545, z)])
        tube(p, [(RW_, WR, z), (-0.250, 0.545, z), (-0.400, 0.760, z), (-0.545, 1.020, z)])
        tube(p, [(-0.250, 0.545, z), (0.260, 0.545, z)])
        p.add("body", kit.cyl(0.022, z - 0.018, z + 0.018, (0.0, 0.350), "z", 12, slot="plastic", bev=0.004))
    tube(p, [(-0.545, 1.020, -0.225), (-0.555, 1.045, -0.180), (-0.555, 1.045, 0.180), (-0.545, 1.020, 0.225)], 0.012)
    tube(p, [(-0.555, 1.045, -0.160), (-0.555, 1.045, 0.160)], 0.024, "plastic")
    # the basket underneath
    for y, hx, hz in ((0.165, 0.190, 0.165), (0.280, 0.225, 0.195)):
        tube(p, [(-hx, y, -hz), (hx, y, -hz), (hx, y, hz), (-hx, y, hz)], 0.008, "metal", True)
    for i in range(7):
        t = -1 + i / 3
        for s in (-1, 1):
            tube(p, [(t * 0.190, 0.165, s * 0.165), (t * 0.225, 0.280, s * 0.195)], 0.004)
        tube(p, [(t * 0.190, 0.165, -0.165), (t * 0.190, 0.165, 0.165)], 0.004)
    # the bassinet: an outer shell and an inner one, joined along the rim
    stations = ((-0.400, 0.150, 0.700, 0.830), (-0.370, 0.205, 0.640, 0.840), (-0.260, 0.240, 0.575, 0.840),
                (0.0, 0.250, 0.555, 0.825), (0.240, 0.235, 0.580, 0.825), (0.350, 0.200, 0.640, 0.825),
                (0.385, 0.140, 0.710, 0.815))
    rows = []
    for x, hw, bottom, top in stations:
        inner = section(x * 0.94, hw - 0.022, bottom + 0.030, top)
        rows.append(section(x, hw, bottom, top) + inner[::-1])
    p.add("body", c.loft(rows, "fabric"))
    for s in (-1, 1):
        tube(p, [(x, top + 0.004, s * (hw - 0.010)) for x, hw, _, top in stations], 0.015, "plastic")
    for x, hw, _, top in (stations[0], stations[-1]):
        tube(p, [(x, top + 0.004, -hw + 0.010), (x, top + 0.004, hw - 0.010)], 0.015, "plastic")
    # quilt over the foot end, mattress and pillow
    p.add("body", c.box(-0.330, 0.330, 0.700, 0.730, -0.195, 0.195, slot="paper", bev=0.010))
    quilt = c.soft_box((0.480, 0.085, 0.400), 0.038, flat=(7, 1, 5), round_=2,
                       deform=lambda v: v + c.Vector((0.0, 0.008 * math.cos(v.x * 50) * math.cos(v.z * 50)
                                                      if v.y > 0 else 0.0, 0.0)))
    p.add("body", quilt.move(0.110, 0.785, 0.0))
    p.add("body", c.soft_box((0.160, 0.065, 0.300), 0.030, flat=(2, 1, 4), round_=2, slot="paper")
          .move(-0.260, 0.765, 0.0))
    # the hood over the head end: an arched shell fanned about the hinge, with its ribs
    hinge = (-0.150, 0.820)
    rows, ribs = [], []
    for ang, rad in ((1.55, 0.270), (1.95, 0.278), (2.35, 0.272), (2.75, 0.268), (3.10, 0.255)):
        outer, inner, rib = [], [], []
        for i in range(17):
            b = math.pi * i / 16
            z, lift = 0.255 * math.cos(b), math.sin(b) ** 0.55
            for d, lst in ((0.0, outer), (0.012, inner), (-0.004, rib)):
                lst.append((hinge[0] + (rad - d) * math.cos(ang) * lift, hinge[1] + (rad - d) * math.sin(ang) * lift,
                            z * (1 - d)))
        rows.append(outer + inner[::-1])
        ribs.append(rib)
    p.add("body", c.loft(rows, "fabric"))
    for rib in ribs[::2]:
        tube(p, rib, 0.007, "plastic")
    for s in (-1, 1):
        p.add("body", kit.cyl(0.028, *sorted((s * 0.245, s * 0.275)), hinge, "z", 14, slot="metal", bev=0.004))
    for piece in p.parts["body"]:
        piece.move(SHIFT, 0.0, 0.0)
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.45)
    p.anchors["interact"] = (0.0, 0.83, 0.25)
    p.col = [(-W / 2, W / 2, 0.0, H, -D / 2, D / 2)]
    return p


BUILDERS = {"pram": pram}
