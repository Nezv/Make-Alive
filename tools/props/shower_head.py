"""The shower head fitting (S107 batch 44), not lootable: `shower_head`. 0.20 x 0.96 x 0.36 m.

Hung on the shower-room wall in military and police washrooms: the origin is
at the fitting's own bottom, flat backed, and the room lifts it. A riser pipe
standing off the wall on two collared brackets screwed through oval plates,
a gooseneck arm curving forward at the top into a ball joint, a wide bell
head with its dark face turned down, and a cross-handle valve low on the
riser where the feed comes up from the wall. A single fitting, not the
whole `shower_stall` it may stand in."""
import math

import common as c
from common import kit

W, H, D = 0.20, 0.96, 0.36
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PIPE_Z = -0.090                     # the riser pipe's line, off the wall
HEAD_Z = 0.082                     # the head's centre, over the bay
HEAD_Y = 0.820


def shower_head():
    p = c.Prop("shower_head", "shower_head")
    # oval wall plates at the two bracket heights, screws above and below each
    for cy in (0.280, 0.720):
        p.add("body", kit.section(kit.ellipse(0.032, 0.072, 20, 0.0, cy), BACK, BACK + 0.018,
                                  slot="metal", bev=0.001, seg=1))
        for y in (cy - 0.048, cy + 0.048):
            p.add("body", kit.cyl(0.007, BACK + 0.016, BACK + 0.021, (0.0, y), "z", 10,
                                  slot="plastic", bev=0))
        # the stand-off neck and its collar where the pipe meets it
        p.add("body", kit.cyl(0.013, BACK + 0.018, PIPE_Z, (0.0, cy), "z", 12, slot="metal",
                              bev=0.001))
        p.add("body", kit.cyl(0.021, PIPE_Z - 0.010, PIPE_Z + 0.006, (0.0, cy), "z", 12,
                              slot="metal", bev=0.001))
    # the riser pipe itself, from the low feed elbow up past the brackets
    p.add("body", kit.cyl(0.014, 0.060, 0.880, (0.0, PIPE_Z), "y", 14, slot="metal", bev=0.001))
    # the feed elbow at the foot: down the pipe, curving back into the wall plate
    p.add("body", c.tube([(0.0, 0.150, PIPE_Z), (0.0, 0.070, PIPE_Z), (0.0, 0.030, PIPE_Z + 0.020),
                          (0.0, 0.025, BACK + 0.030), (0.0, 0.035, BACK + 0.012)],
                         0.013, 12, closed=False, slot="metal"))
    p.add("body", c.box(-0.028, 0.028, 0.0, 0.065, BACK, BACK + 0.016, slot="metal",
                        bev=0.002, seg=1))
    # the gooseneck: up from the riser, forward over the bay, down to the head
    p.add("body", c.tube([(0.0, 0.845, PIPE_Z), (0.0, 0.905, PIPE_Z + 0.010), (0.0, 0.935, PIPE_Z + 0.070),
                          (0.0, 0.930, HEAD_Z - 0.040), (0.0, 0.895, HEAD_Z)],
                         0.013, 12, closed=False, slot="metal"))
    # the ball joint and the bell head hanging from it, face turned down: wide rim low, neck at the top
    p.add("body", kit.lathe([(0.0, 0.014), (0.016, 0.020), (0.028, 0.012)], (0.0, HEAD_Y + 0.042, HEAD_Z), "y",
                            16, slot="metal", bev=0))
    p.add("body", kit.lathe([(HEAD_Y, 0.094), (HEAD_Y + 0.006, 0.088), (HEAD_Y + 0.022, 0.060),
                             (HEAD_Y + 0.038, 0.030), (HEAD_Y + 0.046, 0.017)],
                            (0.0, 0, HEAD_Z), "y", 24, slot="metal", bev=0))
    p.add("body", kit.cyl(0.088, HEAD_Y - 0.003, HEAD_Y + 0.006, (0.0, HEAD_Z), "y", 24,
                          slot="plastic", bev=0.001))
    # nozzle bumps round the dark face
    for k in range(8):
        a = 2 * math.pi * k / 8
        p.add("body", kit.cyl(0.008, HEAD_Y - 0.009, HEAD_Y - 0.002,
                              (0.055 * math.cos(a), HEAD_Z + 0.055 * math.sin(a)), "y", 8,
                              slot="enamel", bev=0))
    # the cross-handle valve low on the riser: body across the pipe, spindle forward, cross grip
    p.add("body", kit.cyl(0.022, PIPE_Z - 0.030, PIPE_Z + 0.030, (0.0, 0.115), "z", 14,
                          slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.010, PIPE_Z + 0.025, PIPE_Z + 0.075, (0.0, 0.115), "z", 12,
                          slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.007, -0.055, 0.055, (0.115, PIPE_Z + 0.078), "x", 10, slot="enamel",
                          bev=0.001))
    p.add("body", kit.cyl(0.007, 0.060, 0.170, (0.0, PIPE_Z + 0.078), "y", 10, slot="enamel",
                          bev=0.001))
    for xa, xb in ((-0.065, -0.052), (0.052, 0.065)):
        p.add("body", kit.cyl(0.0105, xa, xb, (0.115, PIPE_Z + 0.078), "x", 12, slot="enamel", bev=0))
    for ya, yb in ((0.050, 0.063), (0.167, 0.180)):
        p.add("body", kit.cyl(0.0105, ya, yb, (0.0, PIPE_Z + 0.078), "y", 12, slot="enamel", bev=0))
    p.anchors["front"] = (0.0, HEAD_Y, FRONT + 0.35)
    p.anchors["interact"] = (0.0, 0.115, PIPE_Z + 0.08)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"shower_head": shower_head}
