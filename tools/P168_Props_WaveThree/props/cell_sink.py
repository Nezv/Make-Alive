"""The cell sink (S107 batch 50), not lootable: `cell_sink`. 0.56 x 0.70 x 0.44 m.

Wall-hung in a police cell, flat backed so the origin is at its own bottom
and the room lifts it: a bolted stainless back plate, a boxy welded trough
bowl with a folded rim and a drain grid, a swan-neck tap with a single lever
over the bowl's back, and a guarded waste box hiding the trap against the
wall. All stainless metal, not the china oval bowl of the `wall_sink`."""
import common as c
from common import kit
from toilet import rounded

W, H, D = 0.56, 0.70, 0.44
HW, BACK, FRONT = W / 2, -D / 2, D / 2
RIM = 0.430


def bowl(p):
    # welded trough: outer rings up, a folded rim, then inner rings down to the floor
    rings = [rounded(y, w, d, r, zc) for y, w, d, r, zc in (
        (RIM - 0.150, 0.440, 0.280, 0.045, -0.010),
        (RIM - 0.125, 0.470, 0.310, 0.050, -0.005),
        (RIM - 0.080, 0.500, 0.340, 0.055, 0.000),
        (RIM - 0.030, 0.520, 0.360, 0.060, 0.010),
        (RIM - 0.008, 0.540, 0.370, 0.065, 0.015),
        (RIM, 0.540, 0.370, 0.065, 0.015),
        (RIM - 0.006, 0.505, 0.335, 0.055, 0.012),
        (RIM - 0.045, 0.480, 0.310, 0.050, 0.008),
        (RIM - 0.100, 0.440, 0.270, 0.045, 0.002),
        (RIM - 0.140, 0.380, 0.220, 0.040, -0.005),
        (RIM - 0.148, 0.200, 0.120, 0.030, -0.002))]
    p.add("body", c.loft(rings, "metal"))
    # the drain grid bars across the bowl floor, proud of the inner floor
    for dx in (-0.045, 0.0, 0.045):
        p.add("body", c.box(dx - 0.008, dx + 0.008, RIM - 0.146, RIM - 0.140, -0.045, 0.040,
                            slot="plastic", bev=0.001, seg=1))
    for dz in (-0.020, 0.015):
        p.add("body", c.box(-0.075, 0.075, RIM - 0.146, RIM - 0.140, dz - 0.008, dz + 0.008,
                            slot="plastic", bev=0.001, seg=1))


def back_plate(p):
    # tiled in columns split at the tap and waste-box footprints, running to the origin
    xs = (-HW, -0.220, -0.090, 0.090, 0.220, HW)
    for i in range(5):
        p.add("body", c.box(xs[i], xs[i + 1] - 0.002, 0.0, H, BACK, BACK + 0.030,
                            slot="metal", bev=0.002, seg=1))
    # a folded top edge and six bolt heads down the plate
    p.add("body", kit.cyl(0.011, -HW, HW, (H - 0.012, BACK + 0.022), "x", 10, slot="metal", bev=0.001))
    for x in (-0.220, 0.0, 0.220):
        for y in (0.120, 0.640):
            p.add("body", kit.cyl(0.013, BACK + 0.028, BACK + 0.040, (x, y), "z", 6,
                                  slot="plastic", bev=0.0006))
    # two angled support brackets under the bowl, feet on the origin line
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.190, s * 0.230))
        prof = [(BACK + 0.032, 0.0), (BACK + 0.032, 0.265), (0.050, 0.265), (0.000, 0.215)]
        p.add("body", kit.prism(prof, x0, x1, slot="metal", bev=0.002, seg=1))
    # the guarded waste box against the wall under the drain, with vent slots and its wall flange
    p.add("body", c.box(-0.120, 0.120, 0.0, 0.275, BACK + 0.028, -0.055, slot="metal",
                        bev=0.003, seg=1))
    for yy in (0.090, 0.135, 0.180):
        p.add("body", c.box(-0.080, 0.080, yy, yy + 0.014, -0.057, -0.053, slot="plastic",
                            bev=0.001, seg=1))
    p.add("body", kit.cyl(0.030, BACK + 0.026, BACK + 0.040, (0.0, 0.240), "z", 12,
                          slot="plastic", bev=0.001))


def tap(p):
    z = BACK + 0.105
    p.add("body", kit.lathe([(0.438, 0.030), (0.452, 0.026), (0.500, 0.020), (0.530, 0.022)],
                            (0.0, 0, z), "y", 14, slot="metal", bev=0))
    pts = [(0.0, 0.505, z), (0.0, 0.545, z), (0.0, 0.568, z + 0.055), (0.0, 0.562, z + 0.120),
           (0.0, 0.532, z + 0.138)]
    p.add("body", c.tube(pts, 0.012, 10, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.016, 0.510, 0.540, (0.0, z + 0.138), "y", 12, slot="plastic", bev=0.001))
    # a single lever on the tap's side
    p.add("body", kit.cyl(0.009, 0.030, 0.085, (0.490, z), "x", 10, slot="metal", bev=0.001))
    p.add("body", c.box(0.080, 0.140, 0.482, 0.498, z - 0.011, z + 0.011, slot="enamel", bev=0.002, seg=1))
    p.add("body", kit.cyl(0.013, 0.480, 0.500, (0.122, z), "y", 10, slot="enamel", bev=0.001))


def cell_sink():
    p = c.Prop("cell_sink", "cell_sink")
    bowl(p)
    back_plate(p)
    tap(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, RIM, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"cell_sink": cell_sink}
