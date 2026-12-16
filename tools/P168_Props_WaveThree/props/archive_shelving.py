"""The archive shelving (S107 batch 33), lootable: `archive_shelving_closed` and `archive_shelving_open`.
1.00 x 2.00 x 0.40 m.

Flat backed against the records-room wall: four steel posts with foot plates, four shelves with turned-up
front lips and an X brace across the back. Full (`boxes` holds it), archive boxes with lids, hand-holes and
label plates stand two to a shelf; searched, the shelves are bare."""
import math

import common as c
from common import kit

W, H, D = 1.00, 2.00, 0.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2
LEVELS = (0.120, 0.620, 1.120, 1.620)      # the tops of the shelves
PX, PZ = 0.465, 0.165                      # the posts' centres


def frame(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * PX, sz * PZ
            p.add("body", c.box(x - 0.023, x + 0.023, 0.0, H, z - 0.023, z + 0.023, slot="metal", bev=0.002, seg=1))
            p.add("body", c.box(x - 0.032, x + 0.032, 0.0, 0.010, z - 0.032, z + 0.032, slot="plastic", bev=0.002,
                                seg=1))
    for y in LEVELS:
        p.add("body", c.box(-PX, PX, y - 0.025, y, BACK + 0.020, FRONT - 0.020, slot="metal", bev=0.003, seg=1))
        p.add("body", c.box(-PX, PX, y, y + 0.030, FRONT - 0.035, FRONT - 0.020, slot="metal", bev=0.002, seg=1))
    # the top board closing the frame
    p.add("body", c.box(-PX, PX, H - 0.025, H, BACK + 0.020, FRONT - 0.020, slot="metal", bev=0.003, seg=1))
    # the X brace across the back, in the plane of the back posts
    ang = math.atan2(LEVELS[3] - LEVELS[0] - 0.060, 2 * PX - 0.060)
    cy = (LEVELS[0] + LEVELS[3]) / 2
    for s in (-1, 1):
        brace = c.box(-0.800, 0.800, cy - 0.015, cy + 0.015, BACK + 0.026, BACK + 0.040, slot="metal",
                      bev=0.001, seg=1)
        p.add("body", brace.rot("Z", s * ang, (0.0, cy, BACK + 0.033)))
    # shelf clips in the front posts
    for y in LEVELS:
        for sx in (-1, 1):
            p.add("body", c.box(sx * PX - 0.028, sx * PX + 0.028, y - 0.050, y - 0.022, PZ - 0.028, PZ + 0.028,
                                slot="plastic", bev=0.001, seg=1))


def archive_box(p, x, y, z, w, h, d, turn=0.0, slot="paper"):
    got = [c.box(x - w / 2, x + w / 2, y, y + h, z - d / 2, z + d / 2, slot=slot, bev=0.004, seg=1),
           # the lid, standing a touch proud at the top of the front face
           c.box(x - w / 2 - 0.003, x + w / 2 + 0.003, y + h - 0.045, y + h, z + d / 2 - 0.048, z + d / 2 + 0.003,
                 slot="wood", bev=0.001, seg=1),
           # the hand-hole slot and the label plate on the front
           c.box(x - 0.070, x + 0.070, y + h * 0.62, y + h * 0.62 + 0.028, z + d / 2 - 0.001, z + d / 2 + 0.0025,
                 slot="plastic", bev=0.001, seg=1),
           c.box(x - 0.065, x + 0.065, y + h * 0.28, y + h * 0.48, z + d / 2 - 0.001, z + d / 2 + 0.0025,
                 slot="enamel", bev=0.001, seg=1)]
    for q in got:
        q.rot("Y", turn, (x, y, z))
    p.add("boxes", *got)


def contents(p):
    for y in LEVELS[:3]:
        archive_box(p, -0.235, y, -0.020, 0.440, 0.320, 0.300, 0.015 if y > 1.0 else 0.0)
        archive_box(p, 0.235, y, -0.020, 0.440, 0.320, 0.300, -0.020 if y > 1.0 else 0.0,
                    "wood" if y == LEVELS[1] else "paper")
    for x, turn in ((-0.235, 0.0), (0.235, 0.05)):
        archive_box(p, x, LEVELS[3], -0.020, 0.400, 0.270, 0.300, turn)


def archive_shelving(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"archive_shelving_{state}", "archive_shelving", state, f"archive_shelving_{other}",
               lootable=True)
    frame(p)
    if state == "closed":
        contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 1.00, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"archive_shelving_closed": lambda: archive_shelving("closed"),
            "archive_shelving_open": lambda: archive_shelving("open")}
