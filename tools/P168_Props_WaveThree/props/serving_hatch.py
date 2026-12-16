"""The serving hatch (S107 batch 48), not lootable: `serving_hatch`. 1.80 x 1.00 x 0.46 m.

Hung in the wall between the school kitchen and canteen, flat backed, so the origin is at its own bottom and
the room lifts it to counter height: a deep framed reveal with a service shelf through it at counter level,
solid sliding panels pushed to either side of the open centre, a roller drum and heat lamp over the opening,
and trays waiting on the shelf inside. The open centre, deep through-shelf and solid side panels set it apart
from the glazed `service_window`."""
import common as c
from common import kit

W, H, D = 1.80, 1.00, 0.46
HW, BACK, FRONT = W / 2, -D / 2, D / 2
OX = 0.720                      # opening half width
OY0, OY1 = 0.200, 0.820         # opening bottom (shelf line) and top
SHELF = 0.205                   # shelf top face
FACE = 0.120                    # front face plane of the reveal and sliding panels


def frame(p):
    # back flange in tiles round the opening, flat at the wall plane
    for ya, yb in ((0.0, OY0), (OY1, H)):
        for i in range(4):
            x = -HW + i * W / 4
            p.add("body", c.box(x, x + W / 4 - 0.003, ya, yb, BACK, BACK + 0.020, slot="enamel", bev=0.002,
                                seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * OX, s * HW))
        for ya, yb in ((0.0, OY0), (OY1, H)):
            p.add("body", c.box(x0, x1, ya, yb, BACK, BACK + 0.020, slot="enamel", bev=0.002, seg=1))
        # deep reveal cheeks from the flange to the front face, tiled top to bottom
        for i in range(3):
            y = OY0 + i * (OY1 - OY0) / 3
            p.add("body", c.box(x0, x1, y, y + (OY1 - OY0) / 3 - 0.003, BACK + 0.020, FACE, slot="metal",
                                bev=0.002, seg=1))
        for sx in (OX - 0.020, HW - 0.045):
            for y in (0.045, H - 0.045):
                xx = s * sx
                p.add("body", kit.cyl(0.009, BACK + 0.018, BACK + 0.026, (xx, y), "z", 10, slot="plastic",
                                      bev=0))
    # header and sill rails across the front of the reveal
    p.add("body", c.box(-HW, HW, OY1, H, BACK + 0.020, FACE, slot="enamel", bev=0.003, seg=1))
    p.add("body", c.box(-OX, OX, OY0 - 0.045, OY0, BACK + 0.020, FACE, slot="metal", bev=0.003, seg=1))
    # the recessed interior back panel between the cheeks, tiled, with a blank sign plate on it
    for i in range(3):
        x = -OX + i * 2 * OX / 3
        p.add("body", c.box(x, x + 2 * OX / 3 - 0.003, OY0, OY1, BACK + 0.045, BACK + 0.060, slot="fabric",
                            bev=0.001, seg=1))
    p.add("body", c.box(-0.180, 0.180, 0.640, 0.750, BACK + 0.060, BACK + 0.066, slot="paper", bev=0.001,
                        seg=1))


def shelf(p):
    # stainless through-shelf, tiled along x, standing proud of the front face with a downstand lip
    for i in range(4):
        x = -OX - 0.060 + i * (2 * OX + 0.120) / 4
        p.add("body", c.box(x, x + (2 * OX + 0.120) / 4 - 0.003, SHELF - 0.022, SHELF, BACK + 0.055, FRONT,
                            slot="metal", bev=0.002, seg=1))
    for i in range(4):
        x = -OX - 0.060 + i * (2 * OX + 0.120) / 4
        p.add("body", c.box(x, x + (2 * OX + 0.120) / 4 - 0.003, SHELF - 0.055, SHELF - 0.022, FRONT - 0.014,
                            FRONT, slot="metal", bev=0.002, seg=1))
    # under-shelf brackets at the ends, out of the sill rail
    for s in (-1, 1):
        x = s * 0.600
        prof = [(FACE - 0.020, SHELF - 0.055), (FRONT - 0.020, SHELF - 0.055), (FRONT - 0.020, 0.055),
                (FACE - 0.020, 0.055)]
        # a triangular gusset would poke below the sill; a square bracket block is used instead, set wider
        p.add("body", c.box(x - 0.035, x + 0.035, OY0 - 0.050, SHELF - 0.022, FACE - 0.010, FRONT - 0.030,
                            slot="metal", bev=0.002, seg=1))
    # trays and a covered pan waiting on the shelf inside the opening
    for cx, cz in ((-0.380, -0.020), (0.340, 0.010)):
        p.add("body", c.box(cx - 0.170, cx + 0.170, SHELF, SHELF + 0.012, cz - 0.110, cz + 0.110, slot="metal",
                            bev=0.003, seg=1))
        for sx, sz in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            p.add("body", c.box(cx + sx * 0.155 - 0.008, cx + sx * 0.155 + 0.008, SHELF + 0.012,
                                SHELF + 0.045, cz + sz * 0.095 - 0.008, cz + sz * 0.095 + 0.008, slot="metal",
                                bev=0.001, seg=1))
    p.add("body", c.box(0.190, 0.490, SHELF + 0.012, SHELF + 0.075, -0.060, 0.080, slot="enamel", bev=0.005,
                        seg=1))
    p.add("body", kit.cyl(0.013, SHELF + 0.075, SHELF + 0.098, (0.340, 0.010), "y", 10, slot="plastic",
                          bev=0.001))


def panels(p):
    # solid sliding panels pushed out to both sides over the reveal cheeks, with inner pull handles
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.470, s * 0.800))
        z0, z1 = FACE + 0.006, FACE + 0.026
        for i in range(2):
            y = OY0 + 0.015 + i * (OY1 - OY0 - 0.030) / 2
            p.add("body", c.box(x0, x1, y, y + (OY1 - OY0 - 0.030) / 2 - 0.003, z0, z1, slot="enamel", bev=0.003,
                                seg=1))
        # panel edge frame standing proud, and a vertical pull at the panel's inner edge
        xi = s * 0.495
        p.add("body", c.box(min(xi, xi + s * 0.030), max(xi, xi + s * 0.030), OY0 + 0.015, OY1 - 0.015, z1,
                            z1 + 0.006, slot="metal", bev=0.002, seg=1))
        hx = s * 0.545
        p.add("body", kit.cyl(0.009, z1, z1 + 0.030, (hx, 0.510), "z", 10, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.010, 0.445, 0.575, (hx, z1 + 0.032), "y", 10, slot="plastic", bev=0.001))


def drum_and_lamp(p):
    # roller drum across the top of the opening on end brackets, and a heat lamp under the header inside
    p.add("body", kit.cyl(0.038, -OX + 0.040, OX - 0.040, (OY1 - 0.035, FACE - 0.045), "x", 16, slot="metal",
                          bev=0.001))
    for s in (-1, 1):
        p.add("body", c.box(s * (OX - 0.050) - 0.015, s * (OX - 0.050) + 0.015, OY1 - 0.090, OY1 + 0.010,
                            FACE - 0.060, FACE - 0.015, slot="metal", bev=0.002, seg=1))
    for cx in (-0.280, 0.280):
        p.add("body", kit.lathe([(0.700, 0.035), (0.725, 0.075), (0.745, 0.080)], (cx, 0, -0.060), "y", 18,
                                slot="enamel", bev=0))
        p.add("body", kit.cyl(0.045, 0.698, 0.708, (cx, -0.060), "y", 16, slot="plastic", bev=0.001))
        p.add("body", kit.cyl(0.008, 0.745, OY1 - 0.015, (cx, -0.060), "y", 8, slot="metal", bev=0))


def serving_hatch():
    p = c.Prop("serving_hatch", "serving_hatch")
    frame(p)
    shelf(p)
    panels(p)
    drum_and_lamp(p)
    p.anchors["front"] = (0.0, 0.50, FRONT + 0.45)
    p.anchors["interact"] = (0.0, SHELF, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"serving_hatch": serving_hatch}
