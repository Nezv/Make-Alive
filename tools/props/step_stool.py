"""The two-step stool (S107 batch 38), not lootable: `step_stool`. 0.48 x 0.48 x 0.38 m.

Free standing in the operating and scrub rooms and the school library, front
to the front (+z): two broad treads with dark anti-slip strips and pale nosings
between solid steel side cheeks in a stepped profile, rubber feet under the
cheeks and a carry handle across the top step. Low and solid, unlike the hinged
`stepladder` and the round `stool`."""
import math

import common as c
from common import kit

W, H, D = 0.48, 0.48, 0.38
HW, BACK, FRONT = W / 2, -D / 2, D / 2
LOW = 0.215                     # the lower tread's top face
HIGH = 0.420                    # the upper tread's top face
STEP_Z = -0.020                 # the riser between the treads


def cheeks(p):
    # the stepped side profile, extruded across each cheek's thickness
    prof = [(FRONT - 0.010, 0.025), (FRONT - 0.010, LOW), (STEP_Z, LOW), (STEP_Z, HIGH),
            (BACK + 0.010, HIGH), (BACK + 0.010, 0.025)]
    for x0, x1 in ((-HW, -0.215), (0.215, HW)):
        p.add("body", kit.prism(prof, x0, x1, slot="metal", bev=0.003, seg=1))
    # rubber feet under each cheek, front and back
    for x0, x1 in ((-HW, -0.215), (0.215, HW)):
        for za, zb in ((0.115, 0.185), (-0.185, -0.115)):
            p.add("body", c.box(x0, x1, 0.0, 0.028, za, zb, slot="plastic", bev=0.004, seg=1))


def treads(p):
    # the solid stepped body between the cheeks, so no view looks through the stool
    p.add("body", c.box(-0.215, 0.215, 0.025, LOW - 0.028, STEP_Z, FRONT - 0.010, slot="metal",
                        bev=0.003, seg=1))
    p.add("body", c.box(-0.215, 0.215, 0.025, HIGH - 0.028, BACK + 0.010, STEP_Z, slot="metal",
                        bev=0.003, seg=1))
    # the lower tread between the cheeks, its nosing strip pale against the dark tread
    p.add("body", c.box(-0.215, 0.215, LOW - 0.028, LOW, STEP_Z, FRONT - 0.010, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-0.200, 0.200, LOW, LOW + 0.005, STEP_Z + 0.020, FRONT - 0.030, slot="plastic",
                        bev=0.001, seg=1))
    p.add("body", c.box(-0.200, 0.200, LOW - 0.006, LOW + 0.001, FRONT - 0.032, FRONT - 0.010, slot="enamel",
                        bev=0.002, seg=1))
    for i in range(3):
        z = STEP_Z + 0.055 + i * 0.048
        p.add("body", c.box(-0.190, 0.190, LOW + 0.005, LOW + 0.009, z, z + 0.010, slot="fabric",
                            bev=0.0008, seg=1))
    # the upper tread, same treatment, its back edge against the riser panel
    p.add("body", c.box(-0.215, 0.215, HIGH - 0.028, HIGH, BACK + 0.010, STEP_Z, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(-0.200, 0.200, HIGH, HIGH + 0.005, BACK + 0.030, STEP_Z - 0.020, slot="plastic",
                        bev=0.001, seg=1))
    p.add("body", c.box(-0.200, 0.200, HIGH - 0.006, HIGH + 0.001, STEP_Z - 0.022, STEP_Z, slot="enamel",
                        bev=0.002, seg=1))
    for i in range(3):
        z = BACK + 0.055 + i * 0.048
        p.add("body", c.box(-0.190, 0.190, HIGH + 0.005, HIGH + 0.009, z, z + 0.010, slot="fabric",
                            bev=0.0008, seg=1))
    # the riser face between the treads, enamel with a dark kick strip at its foot
    p.add("body", c.box(-0.215, 0.215, LOW, HIGH, STEP_Z - 0.012, STEP_Z + 0.006, slot="enamel",
                        bev=0.002, seg=1))
    p.add("body", c.box(-0.215, 0.215, LOW, LOW + 0.030, STEP_Z + 0.006, STEP_Z + 0.010, slot="plastic",
                        bev=0.001, seg=1))


def bracing(p):
    # a cross brace low between the cheeks at the back, and the carry handle
    p.add("body", c.box(-0.215, 0.215, 0.090, 0.140, BACK + 0.020, BACK + 0.045, slot="metal", bev=0.003, seg=1))
    for x in (-0.170, 0.170):
        p.add("body", c.box(x - 0.014, x + 0.014, HIGH, H - 0.030, BACK + 0.045, BACK + 0.075, slot="metal",
                            bev=0.002, seg=1))
    p.add("body", kit.cyl(0.013, -0.170, 0.170, (H - 0.013, BACK + 0.060), "x", 12, slot="plastic", bev=0.001))
    # bolt heads on the cheeks' inner faces, where the treads meet them
    for s in (-1, 1):
        xa, xb = sorted((s * 0.215, s * 0.203))
        for yy, zz in ((LOW - 0.020, 0.100), (HIGH - 0.020, -0.100)):
            p.add("body", kit.cyl(0.011, xa, xb, (yy, zz), "x", 12, slot="plastic", bev=0.001))


def step_stool():
    p = c.Prop("step_stool", "step_stool")
    cheeks(p)
    treads(p)
    bracing(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, HIGH, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"step_stool": step_stool}
