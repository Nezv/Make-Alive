"""The cell bench (S107 batch 49), not lootable: `cell_bench`. 1.90 x 0.47 x 0.48 m.

Fixed seating for a police cell, flat backed to the cell wall: a heavy enamel slab in tiles with a rounded
front nose, carried on steel legs with bolted foot plates, diagonal braces back to a wall rail under the
slab and triangular brackets at the ends. A bolted-down slab, not the slatted `bench` or the bunk."""
import common as c
from common import kit

W, H, D = 1.90, 0.47, 0.48
HW, BACK, FRONT = W / 2, -D / 2, D / 2
SLAB0 = 0.420                      # underside of the seat slab


def slab(p):
    for i in range(4):
        x = -HW + i * W / 4
        p.add("body", c.box(x, x + W / 4 - 0.003, SLAB0, H, BACK + 0.012, FRONT, slot="enamel", bev=0.004,
                            seg=1))
    # the rounded front nose along the slab's front top edge
    p.add("body", kit.cyl(0.013, -HW, HW, (H - 0.014, FRONT - 0.014), "x", 12, slot="enamel", bev=0.001))
    # the wall rail under the back of the slab, in tiles, with its bolt heads
    for i in range(4):
        x = -HW + i * W / 4
        p.add("body", c.box(x, x + W / 4 - 0.003, 0.335, SLAB0, BACK, BACK + 0.055, slot="metal", bev=0.002,
                            seg=1))
    for x in (-0.760, -0.255, 0.255, 0.760):
        p.add("body", kit.cyl(0.011, BACK + 0.050, BACK + 0.062, (x, 0.378), "z", 10, slot="plastic",
                              bev=0.0006))


def supports(p):
    for s in (-1, 1):
        x = s * 0.800
        # front and back legs with bolted foot plates
        for zc in (-0.155, 0.155):
            p.add("body", c.box(x - 0.026, x + 0.026, 0.024, SLAB0, zc - 0.026, zc + 0.026, slot="metal",
                                bev=0.003, seg=1))
            p.add("body", c.box(x - 0.065, x + 0.065, 0.0, 0.024, zc - 0.065, zc + 0.065, slot="metal",
                                bev=0.002, seg=1))
            for dx in (-0.040, 0.040):
                for dz in (-0.040, 0.040):
                    p.add("body", kit.cyl(0.008, 0.020, 0.028, (x + dx, zc + dz), "y", 8, slot="plastic",
                                          bev=0))
        # a stretcher between the legs of this end frame
        p.add("body", c.box(x - 0.018, x + 0.018, 0.130, 0.165, -0.155, 0.155, slot="metal", bev=0.002,
                            seg=1))
        # the triangular wall bracket under the slab at this end
        prof = [(BACK + 0.004, 0.240), (BACK + 0.004, SLAB0), (0.000, SLAB0), (-0.050, 0.285)]
        xa, xb = sorted((x - 0.022, x + 0.022))
        p.add("body", kit.prism(prof, xa, xb, slot="metal", bev=0.002, seg=1))
    # the long stretcher between the front legs, low down
    p.add("body", c.box(-0.800, 0.800, 0.130, 0.165, 0.137, 0.173, slot="metal", bev=0.002, seg=1))


def cell_bench():
    p = c.Prop("cell_bench", "cell_bench")
    slab(p)
    supports(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cell_bench": cell_bench}
