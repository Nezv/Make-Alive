"""The wall soap dispenser (S107 batch 33), not lootable: `soap_dispenser`. 0.19 x 0.31 x 0.14 m.

It hangs on a bathroom wall, flat backed, so the origin is at its own bottom and the room lifts it. An enamel
tank with sloped shoulders on a steel back plate, a dark level window down one side of the front showing the soap
low in it, a push paddle and a nozzle at the bottom with one drop hanging from it."""
import common as c
from common import kit

W, H, D = 0.19, 0.31, 0.14
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def tank(p):
    # back plate and tank in segments across the width (the middle right segment is exactly the level
    # window's footprint), so no flat face is one wide quad with a detail laid across it: a wide quad
    # shades as two big triangles and the detail can be painted over by a whole triangle
    segs = ((-0.082, -0.027), (-0.027, 0.027), (0.027, 0.048), (0.048, 0.070), (0.070, 0.082))
    for x0, x1 in ((-0.085, -0.027), (-0.027, 0.027), (0.027, 0.048), (0.048, 0.070), (0.070, 0.085)):
        p.add("body", c.box(x0, x1, 0.0, 0.300, BACK, BACK + 0.012, slot="metal", bev=0.002, seg=1))
    prof = [(-0.058, 0.050), (0.045, 0.050, 0.010), (0.062, 0.090), (0.062, 0.205), (0.062, 0.260, 0.010),
            (0.040, 0.295), (-0.058, 0.295)]
    for x0, x1 in segs:
        # the window segment keeps sharp edges: its flat front face is the tile's backing, with no bevel
        # strip of its own to poke through the tile; the narrow right segment gets a smaller bevel
        bev = 0 if (x0, x1) == (0.048, 0.070) else (0.002 if x1 - x0 < 0.020 else 0.005)
        p.add("body", kit.prism(prof, x0, x1, slot="enamel", bev=bev, seg=2))
    # the lid seam: a thin strip lying on the shoulder slope, one piece per tank segment
    for x0, x1 in segs:
        strip = c.box(x0, x1, 0.280, 0.283, 0.044, 0.056, slot="plastic", bev=0, seg=1)
        p.add("body", strip.rot("X", 0.936, ((x0 + x1) / 2, 0.2815, 0.050)))
    # the level window: a dark strip with the soap showing in its lower two thirds, one tile per part of
    # the segment face behind it (the tank profile is split at the soap's top level for the same reason);
    # the tiles are prisms like the tank, so their front faces triangulate the same way as the face behind
    p.add("body", kit.prism([(0.058, 0.205), (0.068, 0.205), (0.068, 0.260), (0.058, 0.260)], 0.048, 0.070,
                            slot="plastic", bev=0.005, seg=2))
    p.add("body", kit.prism([(0.058, 0.090), (0.070, 0.090), (0.070, 0.205), (0.058, 0.205)], 0.048, 0.070,
                            slot="fabric", bev=0.005, seg=2))
    # screws in the front corners
    for x in (-0.068, 0.068):
        for y in (0.075, 0.270):
            p.add("body", kit.lathe([(0.0, 0.006), (0.0025, 0.005), (0.004, 0.0)], (x, y, 0.060), "z", 10,
                                    slot="metal", bev=0))
    # the push paddle and the nozzle under it
    p.add("body", c.box(-0.050, 0.050, 0.083, 0.100, 0.040, 0.069, slot="metal", bev=0.003))
    p.add("body", c.box(-0.038, 0.038, 0.040, 0.085, 0.028, 0.060, slot="plastic", bev=0.003))
    p.add("body", kit.cyl(0.011, 0.045, 0.068, (0.0, 0.066), "z", 12, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.009, 0.038, 0.066, (0.0, 0.060), "y", 10, slot="plastic", bev=0))
    # one drop about to fall
    p.add("body", kit.lathe([(0.020, 0.0), (0.026, 0.0055), (0.034, 0.0035), (0.038, 0.0)], (0.0, 0, 0.060), "y",
                            10, slot="paper", bev=0))


def soap_dispenser():
    p = c.Prop("soap_dispenser", "soap_dispenser")
    tank(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.08, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"soap_dispenser": soap_dispenser}
