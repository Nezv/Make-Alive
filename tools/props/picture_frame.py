"""The picture frame (S107 batch 61), not lootable: `picture_frame`. 0.52 x 0.42 x 0.035 m.

A landscape wall picture, flat backed, origin at its own bottom: a wooden frame with a stepped moulding, a pale
card mat, and a neutral printed landscape with no text: sky, a round sun, two far hills and a nearer dark hill, a
path across. Not a family photo, nothing to read."""
import common as c
from common import kit

W, H, D = 0.52, 0.42, 0.035
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def frame(p):
    z0, z1 = BACK, FRONT
    p.add("body", c.box(-HW + 0.004, HW - 0.004, 0.004, H - 0.004, z0, z0 + 0.008, slot="wood", bev=0.001, seg=1))
    # the moulding
    p.add("body", c.frame_loft(-HW, HW, 0.0, H, [(0.0, z0), (0.0, z1 - 0.006), (0.004, z1 - 0.002), (0.008, z1),
                                                     (0.026, z1), (0.032, z1 - 0.010), (0.038, z1 - 0.010), (0.038, z0)],
                               slot="wood"))
    # the card mat and the print, stepping back
    p.add("body", c.box(-HW + 0.036, HW - 0.036, 0.036, H - 0.036, z0 + 0.008, z1 - 0.014, slot="paper", bev=0.0005, seg=1))
    x0, x1, y0, y1 = -HW + 0.070, HW - 0.070, 0.070, H - 0.070
    zp = z1 - 0.014
    p.add("body", c.box(x0, x1, y0, y1, zp, zp + 0.001, slot="enamel", bev=0, seg=1))
    # the sun
    p.add("body", kit.cyl(0.036, zp + 0.001, zp + 0.0025, (0.090, y0 + 0.215), "z", 20, slot="paper", bev=0, seg=1))
    # far hills (fabric) and a near dark hill (plastic), as flat shapes layered on the print
    def hill(pts, z, slot):
        p.add("body", kit.section(pts, z, z + 0.0012, slot=slot, bev=0, seg=1))
    hill([(x0, y0), (x1, y0), (x1, y0 + 0.105), (0.150, y0 + 0.120), (0.040, y0 + 0.090), (-0.060, y0 + 0.130),
          (-0.160, y0 + 0.095), (x0, y0 + 0.115)], zp + 0.0010, "fabric")
    hill([(x0, y0), (x1, y0), (x1, y0 + 0.060), (0.120, y0 + 0.075), (0.000, y0 + 0.050), (-0.100, y0 + 0.078),
          (x0, y0 + 0.060)], zp + 0.0022, "plastic")
    # a pale path from the foot to the middle
    hill([(-0.030, y0), (0.030, y0), (0.008, y0 + 0.055), (-0.008, y0 + 0.055)], zp + 0.0034, "paper")


def picture_frame():
    p = c.Prop("picture_frame", "picture_frame")
    frame(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.21, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"picture_frame": picture_frame}
