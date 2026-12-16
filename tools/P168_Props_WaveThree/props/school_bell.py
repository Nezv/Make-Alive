"""The school bell (S107 batch 48), not lootable: `school_bell`. 0.46 x 0.54 x 0.30 m.

Wall mounted in the school hall above the doors, flat backed on its plate, so the origin is at its own bottom
and the room lifts it: a wide enamel backplate, a timber yoke beam on two iron brackets, and a deep bronze bell
hanging mouth-down from the yoke with its crown staple, rim band and clapper ball showing under the mouth."""
import common as c
from common import kit

W, H, D = 0.46, 0.54, 0.48
HW, BACK, FRONT = W / 2, -D / 2, D / 2
# the depth above is for the collision box; the bell itself stands well inside it in z, see body()
CZ = 0.060                      # bell centre in z
R = 0.165                       # bell mouth radius


def plate(p):
    # backplate in tiles, flat at the wall plane, with corner screws
    for i in range(2):
        y = i * H / 2
        p.add("body", c.box(-0.190, 0.190, y, y + H / 2 - 0.002, BACK, BACK + 0.022, slot="enamel", bev=0.003,
                            seg=1))
    for sx in (-1, 1):
        for y in (0.045, H - 0.045):
            p.add("body", kit.cyl(0.011, BACK + 0.020, BACK + 0.028, (sx * 0.155, y), "z", 12, slot="metal",
                                  bev=0.001))
    # a blank plaque centred on the plate, above the bell, in a mid grey so it reads against the enamel
    p.add("body", c.box(-0.095, 0.095, 0.445, 0.505, BACK + 0.022, BACK + 0.028, slot="fabric", bev=0.001, seg=1))


def yoke(p):
    # two iron brackets out of the plate and the timber yoke beam across them, the bell hung from its middle
    yb = 0.430
    for s in (-1, 1):
        x = s * 0.145
        prof = [(BACK + 0.022, yb - 0.055), (CZ + 0.030, yb - 0.055), (CZ + 0.030, yb + 0.020),
                (BACK + 0.022, yb + 0.020)]
        p.add("body", kit.prism(prof, x - 0.014, x + 0.014, slot="metal", bev=0.002, seg=1))
        p.add("body", kit.cyl(0.009, x - 0.020, x + 0.020, (yb - 0.012, CZ + 0.015), "x", 10, slot="metal",
                              bev=0.001))
        # diagonal brace from the bracket's foot back down to the plate
        p.add("body", c.tube([(x, yb - 0.045, CZ + 0.020), (x, 0.300, BACK + 0.060)], 0.009, 8, closed=False,
                             slot="metal"))
    p.add("body", c.box(-0.185, 0.185, yb - 0.018, yb + 0.038, CZ - 0.035, CZ + 0.045, slot="wood", bev=0.004,
                        seg=1))
    # iron strap over the yoke's middle where the bell hangs
    p.add("body", c.box(-0.030, 0.030, yb + 0.030, yb + 0.044, CZ - 0.038, CZ + 0.048, slot="metal", bev=0.002,
                        seg=1))


def bell(p):
    # mouth-down bell: crown at the top, swelling to a flared mouth with a rim band, in one turning
    y_top = 0.400
    prof = [(y_top, 0.0), (y_top, 0.035), (y_top - 0.010, 0.055), (0.360, 0.085), (0.300, 0.115),
            (0.240, 0.140), (0.200, 0.158), (0.180, R), (0.168, R + 0.006), (0.160, R - 0.004),
            (0.175, R - 0.018), (0.220, 0.145), (0.300, 0.108), (0.340, 0.070)]
    # closed=False caps the profile ends; the inner return in the profile makes the mouth hollow-looking
    p.add("body", kit.lathe(prof, (0.0, 0, CZ), "y", 36, slot="metal", bev=0))
    # rim band: a torus-like tube round the mouth's outside
    import math
    ring = [(R * 0.99 * math.cos(2 * math.pi * i / 28), 0.172, CZ + R * 0.99 * math.sin(2 * math.pi * i / 28))
            for i in range(28)]
    p.add("body", c.tube(ring, 0.009, 8, closed=True, slot="metal"))
    # crown staple and hanging loop up to the yoke
    p.add("body", c.box(-0.016, 0.016, y_top - 0.004, y_top + 0.030, CZ - 0.010, CZ + 0.010, slot="metal",
                        bev=0.002, seg=1))
    p.add("body", kit.cyl(0.010, CZ - 0.028, CZ + 0.028, (0.0, y_top + 0.018), "z", 10, slot="metal", bev=0.001))
    p.add("body", c.box(-0.014, 0.014, y_top + 0.022, 0.430, CZ - 0.008, CZ + 0.008, slot="metal", bev=0.001,
                        seg=1))
    # decorative waist line round the bell's shoulder
    ring2 = [(0.122 * math.cos(2 * math.pi * i / 28), 0.292, CZ + 0.122 * math.sin(2 * math.pi * i / 28))
             for i in range(28)]
    p.add("body", c.tube(ring2, 0.005, 6, closed=True, slot="plastic"))
    # clapper: stem from the crown down through the mouth to a ball below the rim
    p.add("body", kit.cyl(0.011, 0.140, 0.320, (0.0, CZ), "y", 10, slot="metal", bev=0.001))
    p.add("body", kit.lathe([(0.140, 0.0), (0.140, 0.030), (0.118, 0.042), (0.104, 0.030), (0.108, 0.0)],
                            (0.0, 0, CZ), "y", 18, slot="plastic", bev=0))
    # pull rope hanging from the clapper ball to one side, with a tassel knot
    p.add("body", c.tube([(0.0, 0.115, CZ), (0.035, 0.075, CZ + 0.020), (0.045, 0.030, CZ + 0.025)],
                         0.006, 8, closed=False, slot="fabric"))
    p.add("body", kit.lathe([(0.006, 0.016), (0.030, 0.020), (0.038, 0.006)], (0.045, 0, CZ + 0.025), "y", 12,
                            slot="fabric", bev=0))


def school_bell():
    p = c.Prop("school_bell", "school_bell")
    plate(p)
    yoke(p)
    bell(p)
    p.anchors["front"] = (0.0, 0.27, FRONT + 0.30)
    p.anchors["interact"] = (0.0, 0.25, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"school_bell": school_bell}
