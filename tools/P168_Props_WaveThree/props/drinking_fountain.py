"""The drinking fountain (S107 batch 46), not lootable: `drinking_fountain`. 0.56 x 0.98 x 0.52 m.

Against the wall in the school corridor: a pedestal bubbler fountain. A tapered stainless pedestal on a
dark plinth, flat backed to the wall, carries a round basin bowl with a rolled rim and a drain grille in
its floor; at the basin's back centre a bubbler head with a chrome nozzle guard, and a push button on the
front apron of the bowl. Round basin on a narrow pedestal with a central bubbler, not a sink with taps
(`washbasin`) and not a tap bay cabinet (`water_dispenser`)."""
import math

import common as c
from common import kit

W, H, D = 0.56, 0.98, 0.52
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BASIN_Y = 0.865                      # underside of the basin bowl
RIM_Y = 0.965
BCZ = -0.005                         # basin centre; bowl and rim stay inside the wall plane behind


def basin_profile():
    """(y, r) points of the bowl lathe: underside out and up over the rim, inside down to the drain."""
    return [(BASIN_Y, 0.080), (BASIN_Y + 0.012, 0.150), (BASIN_Y + 0.035, 0.205), (0.915, 0.235),
            (0.945, 0.245), (RIM_Y, 0.242), (RIM_Y - 0.006, 0.226), (0.940, 0.215), (0.905, 0.175),
            (0.885, 0.105), (0.878, 0.045), (0.876, 0.001)]


def basin(p):
    p.add("body", kit.lathe(basin_profile(), (0.0, 0.0, BCZ), "y", 28, slot="metal", bev=0))
    # the rolled rim bead round the bowl's top edge
    ring = [(0.245 * math.cos(2 * math.pi * i / 28), RIM_Y - 0.004,
             BCZ + 0.245 * math.sin(2 * math.pi * i / 28)) for i in range(28)]
    p.add("body", c.tube(ring, 0.009, 8, closed=True, slot="metal"))
    # the drain grille in the bowl floor: a dark disc under slotted bars
    p.add("body", kit.cyl(0.046, 0.876, 0.879, (0.0, BCZ + 0.010), "y", 20, slot="plastic", bev=0.0005))
    for i in range(3):
        z = BCZ - 0.018 + i * 0.018
        p.add("body", c.box(-0.034, 0.034, 0.879, 0.882, z - 0.004, z + 0.004, slot="metal", bev=0.0005, seg=1))
    # the bubbler head at the basin's back centre: a dome on a short stem with its nozzle guard
    bz = BCZ - 0.165
    p.add("body", kit.cyl(0.034, 0.880, 0.900, (0.0, bz), "y", 16, slot="metal", bev=0.001))
    p.add("body", kit.lathe([(0.900, 0.036), (0.918, 0.034), (0.932, 0.022), (0.940, 0.012), (0.942, 0.0)],
                            (0.0, 0.0, bz), "y", 16, slot="metal", bev=0))
    p.add("body", kit.cyl(0.007, 0.936, 0.950, (0.0, bz), "y", 10, slot="plastic", bev=0))
    # guard prongs round the nozzle
    for a in (0.4, 2.5, 4.6):
        x, z = 0.020 * math.cos(a), bz + 0.020 * math.sin(a)
        p.add("body", kit.cyl(0.0035, 0.905, 0.948, (x, z), "y", 8, slot="metal", bev=0))
    # the push button on the pedestal's front face, under the bowl's front overhang
    p.add("body", kit.cyl(0.021, 0.140, 0.158, (0.0, 0.800), "z", 16, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.013, 0.156, 0.163, (0.0, 0.800), "z", 12, slot="fabric", bev=0.001))


def pedestal(p):
    # a four-sided pedestal (flat back, straight front face at z 0.145) on a dark plinth, with a service
    # panel tiled on its front face: back extent -0.150, front extent +0.145 at every height
    def ring(hw, back_ext, front_ext, y):
        pts = kit.fillet(kit.rrect(2 * hw, back_ext + front_ext, 0.020))
        return [(q.x, y, q.y + (front_ext - back_ext) / 2) for q in pts]
    rings = [ring(0.185, 0.150, 0.145, 0.065), ring(0.165, 0.150, 0.145, 0.420),
             ring(0.158, 0.150, 0.145, 0.780), ring(0.168, 0.150, 0.145, BASIN_Y)]
    p.add("body", c.loft(rings, "enamel", bev=0.001))
    p.add("body", c.box(-0.200, 0.200, 0.0, 0.065, BACK + 0.012, 0.170, slot="plastic", bev=0.004))
    # the front service panel in tiles standing proud of the front face, with two screw heads low down
    xs = (-0.120, -0.040, 0.040, 0.120)
    for i in range(3):
        for j in range(2):
            y0 = 0.200 + j * 0.3375
            p.add("body", c.box(xs[i], xs[i + 1], y0, y0 + 0.3375, 0.145, 0.151, slot="enamel", bev=0.0008,
                                seg=1))
    for x in (-0.090, 0.090):
        p.add("body", kit.cyl(0.006, 0.151, 0.157, (x, 0.240), "z", 10, slot="metal", bev=0))
    for i in range(4):
        x = -0.075 + i * 0.050
        p.add("body", c.box(x - 0.014, x + 0.014, 0.115, 0.125, 0.145, 0.150, slot="fabric", bev=0.0005, seg=1))
    # a water-stained splash guard strip where the apron meets the pedestal, front only
    p.add("body", c.box(-0.170, 0.170, BASIN_Y - 0.022, BASIN_Y, 0.105, 0.150, slot="metal", bev=0.002, seg=1))


def drinking_fountain():
    p = c.Prop("drinking_fountain", "drinking_fountain")
    pedestal(p)
    basin(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.90, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"drinking_fountain": drinking_fountain}
