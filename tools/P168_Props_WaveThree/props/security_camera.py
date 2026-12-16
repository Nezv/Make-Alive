"""The bullet security camera (S107 batch 33), not lootable: `security_camera`. 0.16 x 0.34 x 0.44 m.

It hangs on a wall high in a corner, flat backed on its wall plate, so the origin is at the plate's own bottom
and the room lifts it. A steel arm reaches out from the plate and drops to a pivot; the camera body hangs from
it tilted down towards the room, a sunshield collar at the front, the dark lens with its ring of lamps in the
front face, and its cable looped back to the plate."""
import common as c
from common import kit

W, H, D = 0.16, 0.34, 0.44
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def mount(p):
    p.add("body", c.box(-0.055, 0.055, 0.0, 0.320, BACK, BACK + 0.025, slot="metal", bev=0.003, seg=1))
    for x in (-0.035, 0.035):
        for y in (0.050, 0.285):
            p.add("body", kit.cyl(0.007, BACK + 0.022, BACK + 0.030, (x, y), "z", 10, slot="plastic", bev=0))
    # the arm out from the plate, and the drop stem at its end
    p.add("body", c.box(-0.025, 0.025, 0.265, 0.305, BACK + 0.020, 0.025, slot="metal", bev=0.004))
    p.add("body", c.box(-0.020, 0.020, 0.205, 0.275, 0.000, 0.035, slot="metal", bev=0.004))
    # the pivot the body tilts on
    p.add("body", kit.cyl(0.028, -0.038, 0.038, (0.215, 0.018), "x", 14, slot="plastic", bev=0.001))
    # the cable looped from the body's rear back to the plate
    pts = [(0.0, 0.170, -0.035), (0.0, 0.118, -0.090), (0.0, 0.098, -0.155), (0.0, 0.120, BACK + 0.028)]
    p.add("body", c.tube(pts, 0.007, 8, closed=False, slot="plastic"))


def camera(p):
    # the body in side profile, sloping down towards its front
    prof = [(-0.030, 0.248), (0.180, 0.178), (0.180, 0.118), (-0.030, 0.168)]
    p.add("body", kit.prism(prof, -0.045, 0.045, slot="enamel", bev=0.006, seg=2))
    # the sunshield collar round the front barrel
    collar = [(0.095, 0.228), (0.205, 0.190), (0.210, 0.104), (0.095, 0.138)]
    p.add("body", kit.prism(collar, -0.053, 0.053, slot="enamel", bev=0.005, seg=2))
    # the lens in the front face, its ring of lamps round it
    p.add("body", kit.cyl(0.031, 0.200, 0.214, (0.0, 0.146), "z", 18, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.017, 0.214, 0.218, (0.0, 0.146), "z", 14, slot="metal", bev=0))
    for dx, dy in ((-0.030, 0.028), (0.030, 0.028), (-0.030, -0.028), (0.030, -0.028)):
        p.add("body", kit.cyl(0.007, 0.205, 0.212, (dx, 0.146 + dy), "z", 10, slot="enamel", bev=0.0005))
    # the rear cap and its status light
    p.add("body", c.box(-0.038, 0.038, 0.178, 0.238, -0.045, -0.028, slot="plastic", bev=0.003))
    p.add("body", kit.cyl(0.005, -0.048, -0.044, (0.0, 0.208), "z", 8, slot="enamel", bev=0))


def security_camera():
    p = c.Prop("security_camera", "security_camera")
    mount(p)
    camera(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (0.0, 0.16, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"security_camera": security_camera}
