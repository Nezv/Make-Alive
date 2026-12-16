"""The wall eyewash station (S107 batch 47), not lootable: `eyewash_station`. 0.52 x 0.66 x 0.46 m.

Wall-mounted in the school science lab, flat backed on its mounting plate, so the origin is at its own bottom
and the room lifts it to about 0.85 m: a shallow enamel bowl on brackets under two upturned eye cups with dark
dust caps on bent nozzles from a riser pipe, a push bar across the front of the bowl, the supply pipe running
down the plate to a valve wheel at its side."""
import math

import common as c
from common import kit

W, H, D = 0.52, 0.66, 0.46
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CZ = 0.030                       # the bowl's centre in z
PLATE_F = -0.150                 # the front face of the mounting plate


def ring(hx, hz, r, y, n=3):
    """A rounded-rectangle ring about the bowl centre, at height y."""
    pts = []
    for cx, cz, a0 in ((hx - r, hz - r, 0), (-(hx - r), hz - r, 90), (-(hx - r), -(hz - r), 180),
                       (hx - r, -(hz - r), 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), y, CZ + cz + r * math.sin(a)))
    return pts


def plate(p):
    # the flat mounting plate on the wall, enamel, with a rolled top edge and a blank sign panel near the top
    p.add("body", c.box(-0.200, 0.200, 0.0, H, BACK, PLATE_F, slot="enamel", bev=0.004, seg=2))
    p.add("body", kit.cyl(0.012, -0.190, 0.190, (H - 0.012, BACK + 0.052), "x", 12, slot="enamel", bev=0.001))
    p.add("body", c.box(-0.140, 0.140, 0.565, 0.645, PLATE_F - 0.001, PLATE_F + 0.006, slot="paper", bev=0.001,
                        seg=1))
    # two abstract spray marks on the sign (no words, no logo): a cup and two jets, proud of the panel
    for s in (-1, 1):
        p.add("body", kit.cyl(0.013, PLATE_F + 0.003, PLATE_F + 0.011, (s * 0.055, 0.588), "z", 12,
                              slot="plastic", bev=0))
        jet = c.box(s * 0.055 - 0.004, s * 0.055 + 0.004, 0.600, 0.628, PLATE_F + 0.005, PLATE_F + 0.009,
                    slot="fabric", bev=0, seg=1)
        p.add("body", jet.rot("Z", s * 0.30, (s * 0.055, 0.588, PLATE_F)))
    # fixing screws in the plate's corners, standing proud of its face
    for x in (-0.170, 0.170):
        for y in (0.085, 0.520):
            p.add("body", kit.cyl(0.010, PLATE_F - 0.001, PLATE_F + 0.007, (x, y), "z", 12, slot="metal",
                                  bev=0.001))
    # the supply pipe down the plate from the bowl to a wall stub at the bottom, with its isolating valve
    p.add("body", c.tube([(0.0, 0.230, PLATE_F + 0.030), (0.0, 0.120, PLATE_F + 0.030),
                          (0.0, 0.060, PLATE_F + 0.060), (0.0, 0.050, BACK + 0.035)], 0.016, 10, closed=False,
                         slot="metal"))
    p.add("body", kit.cyl(0.026, BACK + 0.030, BACK + 0.055, (0.0, 0.055), "z", 14, slot="metal", bev=0.001))
    # the valve wheel on a stub out of the plate at the pipe's side
    vx, vy, vz = 0.120, 0.150, PLATE_F + 0.055
    p.add("body", kit.cyl(0.012, PLATE_F + 0.010, vz, (vx, vy), "z", 10, slot="metal", bev=0.001))
    # the wheel rim as a lathed torus (a closed tube loop twists and pinches at its far side)
    prof = [(0.009 * math.sin(2 * math.pi * i / 12), 0.052 + 0.009 * math.cos(2 * math.pi * i / 12))
            for i in range(12)]
    p.add("body", kit.lathe(prof, (vx, vy, vz), "z", 24, closed=True, slot="plastic", bev=0))
    for a in (0.0, math.pi / 2):
        p.add("body", kit.cyl(0.007, vx - 0.050 * math.cos(a), vx + 0.050 * math.cos(a), (vy, vz), "x", 8,
                              slot="plastic", bev=0.001)
              if a == 0.0 else
              kit.cyl(0.007, vy - 0.050, vy + 0.050, (vx, vz), "y", 8, slot="plastic", bev=0.001))
    p.add("body", kit.lathe([(vz - 0.004, 0.016), (vz + 0.010, 0.018)], (vx, vy, 0.0), "z", 12, slot="plastic",
                            bev=0))


def bowl(p):
    # one skin: underside, up the outside, over the rim and down into the shallow bowl
    rings = [ring(0.165, 0.105, 0.045, 0.155), ring(0.210, 0.145, 0.055, 0.215),
             ring(0.238, 0.168, 0.060, 0.300), ring(0.240, 0.170, 0.060, 0.335),
             ring(0.240, 0.170, 0.060, 0.350), ring(0.215, 0.148, 0.055, 0.350),
             ring(0.192, 0.128, 0.050, 0.290), ring(0.168, 0.108, 0.045, 0.245)]
    p.add("body", c.loft(rings, "enamel"))
    # the drain in the bowl's floor, and the rolled front rim edge
    p.add("body", kit.lathe([(0.243, 0.030), (0.246, 0.027), (0.247, 0.014)], (0.0, 0, CZ), "y", 16,
                            slot="plastic", bev=0))
    p.add("body", kit.cyl(0.011, -0.180, 0.180, (0.338, CZ + 0.164), "x", 12, slot="enamel", bev=0.001))
    # brackets: two gussets from the plate up to the bowl's underside, and a cross bar under it
    for sx in (-1, 1):
        x = sx * 0.120
        prof = [(PLATE_F + 0.004, 0.075), (0.090, 0.075), (0.050, 0.190), (PLATE_F + 0.004, 0.190)]
        p.add("body", kit.prism(prof, x - 0.014, x + 0.014, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.170, 0.170, 0.148, 0.178, PLATE_F + 0.060, 0.070, slot="metal", bev=0.002, seg=1))


def heads(p):
    # the riser out of the plate behind the bowl, a crossbar over it, and two bent nozzles ending in eye cups
    p.add("body", c.tube([(0.0, 0.335, PLATE_F + 0.045), (0.0, 0.480, PLATE_F + 0.050),
                          (0.0, 0.545, -0.075)], 0.017, 10, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.020, 0.420, 0.470, (0.0, PLATE_F + 0.048), "y", 12, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.014, -0.150, 0.150, (0.548, -0.070), "x", 12, slot="metal", bev=0.001))
    for s in (-1, 1):
        x = s * 0.150
        pts = [(x, 0.548, -0.070), (x * 0.80, 0.530, -0.020), (s * 0.085, 0.495, 0.040),
               (s * 0.075, 0.462, 0.055)]
        p.add("body", c.tube(pts, 0.013, 10, closed=False, slot="metal"))
        # the upturned eye cup (a shallow lathed bowl) with its dark dust cap domed over it
        p.add("body", kit.lathe([(0.458, 0.014), (0.462, 0.034), (0.474, 0.046), (0.482, 0.047)],
                                (s * 0.075, 0, 0.055), "y", 16, slot="enamel", bev=0))
        p.add("body", kit.lathe([(0.480, 0.047), (0.490, 0.044), (0.498, 0.030), (0.500, 0.012)],
                                (s * 0.075, 0, 0.055), "y", 16, slot="plastic", bev=0))
        # the nozzle's swivel nut where it leaves the crossbar
        p.add("body", kit.cyl(0.021, x - 0.014, x + 0.014, (0.548, -0.070), "x", 6, slot="plastic", bev=0.001))
    # the push bar across the bowl's front, on two short arms out of the rim's front face: the lever that
    # opens the water (the arms stop at the rim wall, they do not poke through into the bowl)
    for s in (-1, 1):
        x = s * 0.150
        p.add("body", kit.cyl(0.010, 0.185, FRONT - 0.018, (x, 0.315), "z", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.012, -0.165, 0.165, (0.300, FRONT - 0.018), "x", 12, slot="plastic", bev=0.001))
    for s in (-1, 1):
        x = s * 0.165
        p.add("body", kit.lathe([(-0.012, 0.017), (0.012, 0.017), (0.022, 0.010)], (x, 0.300, FRONT - 0.018),
                                "y", 12, slot="plastic", bev=0))


def eyewash_station():
    p = c.Prop("eyewash_station", "eyewash_station")
    plate(p)
    bowl(p)
    heads(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, 0.35, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"eyewash_station": eyewash_station}
