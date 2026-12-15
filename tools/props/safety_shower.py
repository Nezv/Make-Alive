"""The safety shower (S107 batch 48), lootable: `safety_shower_closed` and `safety_shower_open`. 0.70 x 2.32 x 0.66 m.

A combination emergency shower and eyewash in the school science lab, against the wall flat backed at -z: a
floor drain tray, a low valve cabinet on the main riser pipe (its door hinged, `door`, swung open in `open`),
an eyewash bowl with two upturned nozzles at waist height and a foot treadle, and overhead a gooseneck arm with
a wide shower head facing down and its pull handle on a chain. Closed, the cabinet holds its valve spares under
the shut door (`clutter`); open, the door stands wide and the cabinet is empty."""
import math

import common as c
from common import kit

W, H, D = 0.70, 2.32, 0.66
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PIPE_Z = -0.170
HEAD_Y = 2.120                  # underside of the shower head's face
HEAD_R = 0.150
BOWL_Y = 0.900                  # bowl rim
BOWL_R = 0.210
CAB_X = 0.230                   # valve cabinet half width
CAB_FRONT = 0.020


def tray_and_pipe(p):
    # floor drain tray under the bowl: a low enamel square with a dark grating in tiles
    p.add("body", c.box(-0.300, 0.300, 0.0, 0.030, -0.300, 0.300, slot="enamel", bev=0.005, seg=1))
    for i in range(4):
        x = -0.240 + i * 0.480 / 4
        p.add("body", c.box(x, x + 0.480 / 4 - 0.004, 0.030, 0.038, -0.240, 0.240, slot="plastic", bev=0.001,
                            seg=1))
    for i in range(5):
        z = -0.200 + i * 0.100
        p.add("body", c.box(-0.240, 0.240, 0.038, 0.042, z - 0.018, z + 0.018, slot="metal", bev=0.001, seg=1))
    # base flange and the main riser pipe against the wall, with wall clamps
    p.add("body", kit.cyl(0.075, 0.030, 0.085, (0.0, PIPE_Z), "y", 20, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.034, 0.060, 2.210, (0.0, PIPE_Z), "y", 16, slot="enamel", bev=0.001))
    for y in (1.350, 1.950):
        p.add("body", c.box(-0.055, 0.055, y - 0.022, y + 0.022, BACK, PIPE_Z, slot="metal", bev=0.002, seg=1))
        p.add("body", kit.cyl(0.045, y - 0.018, y + 0.018, (0.0, PIPE_Z), "y", 16, slot="plastic", bev=0.001))
    # the feed pipe coming out of the wall low down into the riser
    p.add("body", c.tube([(0.0, 0.180, BACK + 0.010), (0.0, 0.180, PIPE_Z)], 0.020, 10, closed=False,
                         slot="metal"))


def cabinet(p, state):
    # low valve cabinet straddling the riser: back, sides, top and bottom, open at the front behind its door
    p.add("body", c.box(-CAB_X, CAB_X, 0.085, 0.640, BACK + 0.015, BACK + 0.030, slot="enamel", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (CAB_X - 0.016), s * CAB_X))
        p.add("body", c.box(x0, x1, 0.085, 0.640, BACK + 0.015, CAB_FRONT, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(-CAB_X, CAB_X, 0.624, 0.640, BACK + 0.015, CAB_FRONT, slot="enamel", bev=0.002, seg=1))
    p.add("body", c.box(-CAB_X, CAB_X, 0.085, 0.101, BACK + 0.015, CAB_FRONT, slot="plastic", bev=0.002, seg=1))
    # a shelf inside and the valve manifold on the riser, visible when the door is open
    p.add("body", c.box(-CAB_X + 0.018, CAB_X - 0.018, 0.330, 0.344, BACK + 0.030, CAB_FRONT - 0.010,
                        slot="metal", bev=0.001, seg=1))
    p.add("body", kit.cyl(0.040, 0.200, 0.280, (0.0, PIPE_Z), "y", 16, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.028, 0.280, 0.330, (0.0, PIPE_Z), "y", 12, slot="plastic", bev=0.001))
    p.add("body", kit.lathe([(0.0, 0.030), (0.020, 0.034), (0.040, 0.020)], (0.120, 0.430, -0.120), "y", 14,
                            slot="plastic", bev=0))
    # the door, drawn shut with its front at CAB_FRONT + 0.014, hinged on its left edge
    p.add("door", c.box(-CAB_X + 0.018, CAB_X - 0.018, 0.115, 0.610, CAB_FRONT, CAB_FRONT + 0.014, slot="enamel",
                        bev=0.003, seg=1))
    # a recessed pull and a blank label plate on the door's right side, tiles standing proud
    p.add("door", c.box(0.120, 0.170, 0.340, 0.400, CAB_FRONT + 0.014, CAB_FRONT + 0.020, slot="plastic", bev=0.001,
                        seg=1))
    p.add("door", c.box(0.148, 0.182, 0.240, 0.275, CAB_FRONT + 0.014, CAB_FRONT + 0.028, slot="metal", bev=0.002,
                        seg=1))
    p.add("door", kit.cyl(0.011, 0.430, 0.470, (-CAB_X + 0.020, CAB_FRONT + 0.007), "y", 10,
                          slot="metal", bev=0.001))
    p.hinge("door", (-CAB_X + 0.020, 0.0, CAB_FRONT + 0.007), -math.radians(112) if state == "open" else 0.0,
            axis="y")
    if state == "closed":
        # valve spares and a small parts box inside, hidden by the shut door
        p.add("clutter", c.box(-0.170, -0.050, 0.101, 0.210, -0.220, -0.060, slot="plastic", bev=0.003, seg=1))
        p.add("clutter", kit.cyl(0.032, 0.344, 0.470, (0.120, -0.120), "y", 14, slot="metal", bev=0.001))
        p.add("clutter", kit.cyl(0.024, 0.344, 0.430, (-0.110, -0.100), "y", 12, slot="plastic", bev=0.001))
        p.add("clutter", c.box(0.055, 0.185, 0.344, 0.405, -0.190, -0.070, slot="fabric", bev=0.002, seg=1))


def bowl(p):
    # eyewash bowl on a bracket arm from the riser: one lathed skin, underside up over the rim and down inside
    cz = 0.040
    prof = [(0.760, 0.0), (0.765, 0.150), (0.800, 0.200), (0.860, BOWL_R), (BOWL_Y, BOWL_R), (BOWL_Y, BOWL_R - 0.014),
            (0.860, BOWL_R - 0.020), (0.810, 0.170), (0.790, 0.0)]
    p.add("body", kit.lathe(prof, (0.0, 0, cz), "y", 32, slot="enamel", bev=0))
    # bracket arm and its diagonal brace back to the riser
    p.add("body", c.box(-0.045, 0.045, 0.720, 0.765, PIPE_Z, cz, slot="metal", bev=0.002, seg=1))
    p.add("body", c.tube([(0.0, 0.600, PIPE_Z + 0.030), (0.0, 0.735, cz - 0.050)], 0.014, 10, closed=False,
                         slot="metal"))
    p.add("body", kit.cyl(0.048, 0.580, 0.640, (0.0, PIPE_Z), "y", 16, slot="plastic", bev=0.001))
    # the crossbar over the bowl carrying two upturned nozzles with dark caps
    p.add("body", kit.cyl(0.013, -0.110, 0.110, (0.975, cz - 0.030), "x", 12, slot="metal", bev=0.001))
    p.add("body", c.tube([(0.0, 0.800, PIPE_Z + 0.020), (0.0, 0.900, cz - 0.060), (0.0, 0.975, cz - 0.030)],
                         0.015, 10, closed=False, slot="metal"))
    for s in (-1, 1):
        x = s * 0.075
        p.add("body", c.tube([(x, 0.975, cz - 0.030), (x * 0.85, 0.985, cz + 0.005), (x * 0.80, 1.000, cz + 0.030)],
                             0.011, 10, closed=False, slot="metal"))
        p.add("body", kit.lathe([(0.995, 0.030), (1.010, 0.034), (1.020, 0.020)], (x * 0.80, 0, cz + 0.030), "y",
                                16, slot="enamel", bev=0))
        p.add("body", kit.lathe([(1.018, 0.022), (1.026, 0.010)], (x * 0.80, 0, cz + 0.030), "y", 14,
                                slot="plastic", bev=0))
    # push plate across the bowl's front rim on two arms: the lever that starts the eyewash
    for s in (-1, 1):
        p.add("body", kit.cyl(0.009, cz + 0.120, FRONT - 0.060, (s * 0.130, 0.880), "z", 10, slot="metal",
                              bev=0.001))
    p.add("body", kit.cyl(0.011, -0.145, 0.145, (0.870, FRONT - 0.048), "x", 12, slot="plastic", bev=0.001))
    # foot treadle on the floor in front of the cabinet, its rod up to the cabinet side
    p.add("body", c.box(-0.110, 0.110, 0.030, 0.052, 0.150, 0.270, slot="metal", bev=0.004, seg=1))
    for i in range(4):
        x = -0.080 + i * 0.053
        p.add("body", c.box(x - 0.003, x + 0.003, 0.052, 0.058, 0.165, 0.255, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.tube([(0.060, 0.045, 0.170), (0.150, 0.060, 0.060), (0.190, 0.200, CAB_FRONT - 0.010)],
                         0.009, 8, closed=False, slot="metal"))


def head(p):
    # gooseneck arm at the top of the riser, curving forward over the bowl to centre
    p.add("body", c.tube([(0.0, 2.120, PIPE_Z), (0.0, 2.240, PIPE_Z), (0.0, 2.285, -0.060),
                          (0.0, 2.270, 0.040)], 0.026, 12, closed=False, slot="enamel"))
    p.add("body", kit.cyl(0.042, 2.140, 2.200, (0.0, PIPE_Z), "y", 16, slot="plastic", bev=0.001))
    # shower head: a wide shallow dome facing down, dark face disc with outlet bumps, central stem to the arm
    cz = 0.040
    prof = [(HEAD_Y + 0.060, 0.0), (HEAD_Y + 0.055, 0.050), (HEAD_Y + 0.035, 0.100), (HEAD_Y + 0.015, HEAD_R),
            (HEAD_Y + 0.005, HEAD_R + 0.004), (HEAD_Y, HEAD_R - 0.006)]
    p.add("body", kit.lathe(prof, (0.0, 0, cz), "y", 36, slot="enamel", bev=0))
    p.add("body", kit.cyl(HEAD_R - 0.018, HEAD_Y - 0.004, HEAD_Y + 0.004, (0.0, cz), "y", 36, slot="plastic",
                          bev=0))
    for k in range(8):
        a = 2 * math.pi * k / 8
        x, z = 0.085 * math.cos(a), cz + 0.085 * math.sin(a)
        p.add("body", kit.cyl(0.010, HEAD_Y - 0.010, HEAD_Y - 0.002, (x, z), "y", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.020, HEAD_Y + 0.050, 2.270, (0.0, cz), "y", 12, slot="metal", bev=0.001))
    # pull handle: chain from the head's side, forward of the pipe, down to a triangular pull at chest height
    hx, hz = HEAD_R - 0.020, cz + 0.055
    p.add("body", c.tube([(hx, HEAD_Y + 0.010, hz), (hx + 0.040, 1.850, hz), (hx + 0.035, 1.570, hz)],
                         0.0055, 6, closed=False, slot="metal"))
    tri = [(hx + 0.005, 1.565, hz), (hx + 0.065, 1.565, hz), (hx + 0.035, 1.425, hz)]
    p.add("body", c.tube(tri, 0.011, 8, closed=True, slot="plastic"))
    p.add("body", kit.cyl(0.012, 1.552, 1.578, (hx + 0.035, hz), "y", 10, slot="metal", bev=0.001))


def safety_shower(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"safety_shower_{state}", "safety_shower", state, f"safety_shower_{other}", lootable=True)
    tray_and_pipe(p)
    cabinet(p, state)
    bowl(p)
    head(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.95, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"safety_shower_closed": lambda: safety_shower("closed"),
            "safety_shower_open": lambda: safety_shower("open")}
