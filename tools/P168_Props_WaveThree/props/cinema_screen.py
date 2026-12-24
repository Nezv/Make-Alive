"""The cinema screen (P373 batch 63), not lootable: `cinema_screen`. 5.60 x 2.80 x 0.15 m.

A wide stretched screen hung on a wall, flat backed, origin at its own bottom (hang it about 1.0 m up): a tubular
steel frame, the white sheet laced to it all round through grommets, the black masking border round the picture and
bolted wall brackets on top and bottom."""
import common as c
from common import kit

W, H, D = 5.60, 2.80, 0.15
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TUBE = 0.040
ZT = 0.020                      # the frame tubes' centre


def frame(p):
    for y in (TUBE, H - TUBE):
        p.add("body", kit.cyl(TUBE, -HW, HW, (y, ZT), "x", 12, slot="metal", bev=0.004))
    for x in (-HW + TUBE, -HW / 3, HW / 3, HW - TUBE):
        r = TUBE if abs(x) > HW / 2 else 0.022
        z = ZT if abs(x) > HW / 2 else -0.030
        p.add("body", kit.cyl(r, TUBE, H - TUBE, (x, z), "y", 12, slot="metal", bev=0.002))
    for x in (-2.2, -0.75, 0.75, 2.2):
        for y in (0.0, H - 0.090):
            p.add("body", c.box(x - 0.060, x + 0.060, y, y + 0.090, BACK, BACK + 0.030, slot="plastic", bev=0.006,
                                seg=1))
            p.add("body", kit.cyl(0.012, BACK + 0.030, BACK + 0.040, (x, y + 0.045), "z", 8, slot="metal",
                                  bev=0.001))


def sheet(p):
    x, y0, y1 = HW - 0.170, 0.170, H - 0.170
    p.add("body", c.box(-x, x, y0, y1, 0.020, 0.028, slot="enamel", bev=0.002, seg=1))
    # the masking: black velvet strips standing proud of the sheet
    m = 0.090
    for xa, xb, ya, yb in ((-x, x, y0, y0 + m), (-x, x, y1 - m, y1), (-x, -x + m, y0 + m, y1 - m),
                           (x - m, x, y0 + m, y1 - m)):
        p.add("body", c.box(xa, xb, ya, yb, 0.028, 0.036, slot="plastic", bev=0.002, seg=1))


def lacing(p):
    """The cord zig-zagging between the sheet's grommets and the frame tube, along all four sides."""
    x, y0, y1 = HW - 0.170, 0.170, H - 0.170
    z = 0.030

    def side(n, at, out):
        pts = []
        for i in range(2 * n + 1):
            t = i / (2 * n)
            pts.append(at(t) if i % 2 == 0 else out(t))
        p.add("body", c.tube(pts, 0.006, 4, closed=False, slot="fabric"))
        for q in pts[::2]:
            p.add("body", kit.cyl(0.018, 0.028, 0.034, (q[0], q[1]), "z", 8, slot="metal", bev=0.001))

    a = x - 0.050
    for yi, yo in ((y0 + 0.040, TUBE), (y1 - 0.040, H - TUBE)):
        side(16, lambda t: (-a + 2 * a * t, yi, z + 0.008), lambda t: (-a + 2 * a * t, yo, ZT + TUBE + 0.004))
    for xi, xo in ((-x + 0.040, -HW + TUBE), (x - 0.040, HW - TUBE)):
        side(8, lambda t: (xi, y0 + 0.14 + (y1 - y0 - 0.28) * t, z + 0.008),
             lambda t: (xo, y0 + 0.14 + (y1 - y0 - 0.28) * t, ZT + TUBE + 0.004))


def cinema_screen():
    p = c.Prop("cinema_screen", "cinema_screen")
    frame(p)
    sheet(p)
    lacing(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 1.5)
    p.anchors["interact"] = (0.0, H / 2, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cinema_screen": cinema_screen}
