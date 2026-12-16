"""The bathroom grab rail (S107 batch 35), not lootable: `grab_rail`. 0.60 x 0.14 x 0.10 m.

It hangs on the wall beside the pan or in the shower, flat backed, so the origin is at its own bottom and the
room lifts it. A straight stainless bar standing off the wall on two collared mounts bolted through oval wall
plates, the bar returning to each plate so there is nothing to snag a hand on."""
import common as c
from common import kit

W, H, D = 0.60, 0.14, 0.10
HW, BACK, FRONT = W / 2, -D / 2, D / 2
MOUNTS = (-0.240, 0.240)
BAR_Y, BAR_Z = 0.070, 0.030


def rail(p):
    for x in MOUNTS:
        # the oval wall plate: a vertical oval extruded off the wall face, its bottom at the origin
        plate = kit.section(kit.ellipse(0.030, 0.070, 20, x, BAR_Y), BACK, BACK + 0.018, slot="metal", bev=0.001,
                            seg=1)
        p.add("body", plate)
        # its two fixing screws, above and below the mount
        for y in (0.028, 0.112):
            p.add("body", kit.cyl(0.007, BACK + 0.017, BACK + 0.021, (x, y), "z", 10, slot="plastic", bev=0))
        # the stand-off neck and the collar where the bar returns into it
        p.add("body", kit.cyl(0.013, BACK + 0.020, BAR_Z, (x, BAR_Y), "z", 12, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.021, BAR_Z - 0.012, BAR_Z + 0.004, (x, BAR_Y), "z", 12, slot="metal", bev=0.001))
    # the bar itself, bent back into the mounts at both ends
    bar = c.tube([(MOUNTS[0], BAR_Y, BACK + 0.020), (MOUNTS[0], BAR_Y, BAR_Z),
                  (MOUNTS[1], BAR_Y, BAR_Z), (MOUNTS[1], BAR_Y, BACK + 0.020)],
                 0.016, 12, closed=False, slot="metal")
    p.add("body", bar)


def grab_rail():
    p = c.Prop("grab_rail", "grab_rail")
    rail(p)
    p.anchors["front"] = (0.0, BAR_Y, FRONT + 0.35)
    p.anchors["interact"] = (0.0, BAR_Y, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"grab_rail": grab_rail}
