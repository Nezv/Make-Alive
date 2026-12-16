"""The partition screen (S107 batch 43), not lootable: `partition_screen`. 1.88 x 1.80 x 0.78 m (feet included).

Free standing in the military dormitory and office, dividing bunks or desks: two rigid panels hinged at the
centre in a shallow V, each a metal frame with a solid lower field (tiled fabric panels) and louvred slats
above, uprights at the joints with hinge knuckles, and flat T feet under every upright so it stands alone.
Stiffer and taller than the hospital privacy screen's three fabric leaves."""
import math

import common as c
from common import kit

W, H, D = 1.88, 1.80, 0.78
HW, BACK, FRONT = W / 2, -D / 2, D / 2
JOINTS = [(-0.840, 0.200), (0.0, -0.160), (0.840, 0.200)]   # left end, centre hinge, right end


def panel_pieces(seg):
    """One panel centred on its own origin, width seg along local x, before it is swung into place."""
    fw = seg / 2 - 0.035
    out = []
    # solid lower field: two columns by two rows of fabric panels in a metal frame
    for cx in (-fw / 2, fw / 2):
        for ya, yb in ((0.220, 0.740), (0.760, 1.080)):
            out.append(c.box(cx - fw / 2 + 0.004, cx + fw / 2 - 0.004, ya, yb, -0.016, 0.016, slot="fabric",
                             bev=0.002, seg=1))
    # the frame rails and stiles
    for ya, yb in ((1.760, 1.800), (1.080, 1.120), (0.180, 0.220)):
        out.append(c.box(-fw - 0.020, fw + 0.020, ya, yb, -0.020, 0.020, slot="metal", bev=0.002, seg=1))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * fw - 0.020 if sx < 0 else sx * fw, sx * fw + 0.020 if sx > 0 else sx * fw))
        out.append(c.box(x0, x1, 0.180, 1.800, -0.020, 0.020, slot="metal", bev=0.002, seg=1))
    # louvred slats above the solid field, each tilted on its long axis
    for i in range(5):
        y = 1.200 + i * 0.112
        slat = c.box(-fw, fw, y - 0.038, y + 0.038, -0.006, 0.006, slot="fabric", bev=0.001, seg=1)
        out.append(slat.rot("X", 0.65, (0.0, y, 0.0)))
    # a mid stile down the centre of the lower field
    out.append(c.box(-0.018, 0.018, 0.180, 1.120, -0.021, 0.021, slot="metal", bev=0.001, seg=1))
    return out


def place(p, pieces, theta, cx, cz):
    for q in pieces:
        q.rot("Y", theta, (0.0, 0.0, 0.0)).move(cx, 0.0, cz)
        p.add("body", q)


def upright(p, x, z, theta):
    p.add("body", kit.cyl(0.022, 0.050, 1.760, (x, z), "y", 14, slot="metal", bev=0.001))
    p.add("body", kit.lathe([(1.760, 0.024), (1.790, 0.020), (1.800, 0.0)], (x, 0, z), "y", 14, slot="plastic",
                            bev=0))
    p.add("body", kit.cyl(0.028, 0.045, 0.090, (x, z), "y", 12, slot="plastic", bev=0.001))
    # the T foot across the upright's base, square to its panel
    for q in (c.box(-0.025, 0.025, 0.020, 0.055, -0.180, 0.180, slot="metal", bev=0.003, seg=1),
              c.box(-0.028, 0.028, 0.0, 0.022, -0.190, -0.140, slot="plastic", bev=0.002, seg=1),
              c.box(-0.028, 0.028, 0.0, 0.022, 0.140, 0.190, slot="plastic", bev=0.002, seg=1)):
        q.rot("Y", theta, (0.0, 0.0, 0.0)).move(x, 0.0, z)
        p.add("body", q)


def partition_screen():
    p = c.Prop("partition_screen", "partition_screen")
    thetas = []
    for (x0, z0), (x1, z1) in zip(JOINTS, JOINTS[1:]):
        seg = math.hypot(x1 - x0, z1 - z0)
        theta = math.atan2(-(z1 - z0), x1 - x0)
        thetas.append(theta)
        place(p, panel_pieces(seg), theta, (x0 + x1) / 2, (z0 + z1) / 2)
    for i, (x, z) in enumerate(JOINTS):
        upright(p, x, z, thetas[0] if i == 0 else thetas[-1] if i == len(JOINTS) - 1 else 0.0)
    # hinge knuckles at the centre joint, and the top caps' finials sit on the rails too
    cx, cz = JOINTS[1]
    for y in (0.450, 1.100, 1.620):
        p.add("body", kit.cyl(0.018, y - 0.045, y + 0.045, (cx, cz), "y", 12, slot="plastic", bev=0.001))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 1.00, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"partition_screen": partition_screen}
