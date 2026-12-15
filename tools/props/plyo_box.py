"""The plyometric box (S107 batch 21), not lootable: `plyo_box`. 0.60 x 0.50 x 0.50 m.

A hollow plywood box (so the hand slots show an inside): two side panels with a hand slot each, front and back
panels, a bottom, a non-slip rubber top plate, metal corner guards, rubber feet and screw heads along the front."""
import common as c
from common import kit

W, H, D = 0.60, 0.50, 0.50
HW, HD = W / 2, D / 2
T = 0.018                       # plywood
G = 0.002                       # the corner guards' sheet
FOOT = 0.012
TOP = H - 0.006                 # under the rubber plate


def plyo_box():
    p = c.Prop("plyo_box", "plyo_box")
    ex, ez = HW - G, HD - G     # the plywood's outer faces
    p.add("body", c.box(-ex, ex, FOOT, FOOT + T, -ez, ez, slot="wood", bev=0.002, seg=1))
    p.add("body", c.box(-ex, ex, TOP - T, TOP, -ez, ez, slot="wood", bev=0.002, seg=1))
    p.add("body", c.box(-HW + 0.010, HW - 0.010, TOP, H, -HD + 0.010, HD - 0.010, slot="plastic", bev=0.0015, seg=1))
    y0, y1 = FOOT + T, TOP - T
    # front and back
    p.add("body", c.box(-ex, ex, y0, y1, ez - T, ez, slot="wood", bev=0.002, seg=1))
    p.add("body", c.box(-ex, ex, y0, y1, -ez, -ez + T, slot="wood", bev=0.002, seg=1))
    # the sides, built round a hand slot (0.20 wide, 0.075 tall)
    sz0, sz1, sy0, sy1 = -0.100, 0.100, 0.290, 0.365
    z0, z1 = -ez + T, ez - T
    for s in (-1, 1):
        xa, xb = sorted((s * (ex - T), s * ex))
        p.add("body", c.box(xa, xb, y0, sy0, z0, z1, slot="wood", bev=0.002, seg=1))
        p.add("body", c.box(xa, xb, sy1, y1, z0, z1, slot="wood", bev=0.002, seg=1))
        p.add("body", c.box(xa, xb, sy0, sy1, z0, sz0, slot="wood", bev=0.002, seg=1))
        p.add("body", c.box(xa, xb, sy0, sy1, sz1, z1, slot="wood", bev=0.002, seg=1))
        # a rubber lip on the slot's bottom edge: the grip
        p.add("body", c.box(xa, xb, sy0 - 0.004, sy0 + 0.001, sz0, sz1, slot="plastic", bev=0.0008, seg=1))
    # corner guards: a metal angle on each of the four vertical edges
    for sx in (-1, 1):
        for sz in (-1, 1):
            xa, xb = sorted((sx * (HW - 0.040), sx * HW))
            za, zb = sorted((sz * (HD - G), sz * HD))
            p.add("body", c.box(xa, xb, FOOT, TOP, za, zb, slot="metal", bev=0.0008, seg=1))
            xa, xb = sorted((sx * (HW - G), sx * HW))
            za, zb = sorted((sz * (HD - 0.040), sz * HD))
            p.add("body", c.box(xa, xb, FOOT, TOP, za, zb, slot="metal", bev=0.0008, seg=1))
    # screw heads along the front and back joints
    for z in (-1, 1):
        for i in range(6):
            x = -0.225 + 0.09 * i
            for y in (0.060, 0.440):
                a, b = (ez, ez + 0.0012) if z > 0 else (-ez - 0.0012, -ez)
                p.add("body", kit.cyl(0.0045, a, b, (x, y), "z", 8, slot="metal", bev=0))
    # rubber feet
    for sx in (-1, 1):
        for sz in (-1, 1):
            cx, cz = sx * (HW - 0.050), sz * (HD - 0.050)
            p.add("body", c.box(cx - 0.025, cx + 0.025, 0.0, FOOT, cz - 0.025, cz + 0.025, slot="plastic", bev=0.002, seg=1))
    p.anchors["front"] = (0.0, 0.0, HD + 0.45)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, 0.0, H, -HD, HD)]
    return p


BUILDERS = {"plyo_box": plyo_box}
