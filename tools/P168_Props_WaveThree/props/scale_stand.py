"""The shop scale on its stand (S107 batch 16), lootable: `scale_stand_closed` (paper and bag rolls on the shelves)
and `scale_stand_open` (the shelves bare). 0.60 x 1.30 x 0.50 m. An open-fronted painted stand with three shelves, a
label scale on top with a sloped keypad and a steel pan, and the customer's display on a post behind."""
import common as c
from common import kit

W, H, D = 0.60, 1.30, 0.50
HW, BACK, FRONT = 0.29, -D / 2, 0.23
TOP = 0.80
SHELVES = (0.080, 0.300, 0.520)    # the top face of each


def stand(p):
    p.add("body", c.box(-HW + 0.02, HW - 0.02, 0.0, 0.058, BACK + 0.02, FRONT - 0.03, slot="plastic", bev=0.004, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.025), s * HW))
        p.add("body", c.box(x0, x1, 0.055, TOP - 0.03, BACK, FRONT, slot="enamel", bev=0.004))
    p.add("body", c.box(-HW + 0.025, HW - 0.025, 0.055, TOP - 0.03, BACK, BACK + 0.012, slot="enamel", bev=0.002, seg=1))
    for y in SHELVES:
        p.add("body", c.box(-HW + 0.025, HW - 0.025, y - 0.022, y, BACK + 0.012, FRONT - 0.01, slot="enamel", bev=0.002))
        p.add("body", c.box(-HW + 0.025, HW - 0.025, y - 0.026, y + 0.006, FRONT - 0.01, FRONT - 0.001, slot="metal",
                            bev=0.002, seg=1))
    p.add("body", c.box(-0.30, 0.30, TOP - 0.03, TOP, BACK, FRONT + 0.02, slot="metal", bev=0.005))


def scale(p):
    y = TOP
    for x in (-0.17, 0.17):
        for z in (-0.12, 0.17):
            p.add("body", kit.cyl(0.018, y, y + 0.014, (x, z), "y", 10, slot="plastic", bev=0.002))
    # the housing: its front face leans back and carries the keys
    prof = [(-0.15, y + 0.012), (0.215, y + 0.012), (0.215, y + 0.040, 0.008), (0.115, y + 0.115, 0.010),
            (-0.15, y + 0.115, 0.008)]
    p.add("body", kit.prism(prof, -0.21, 0.21, slot="enamel", bev=0.004, seg=2))
    dz, dy = -0.100, 0.075
    n = (dy * dy + dz * dz) ** 0.5
    dz, dy = dz / n, dy / n                 # up the slope
    nz, ny = dy, -dz                        # out of it

    def on_face(x0, x1, a0, a1, lift, slot):
        pts = [(0.215 + dz * a + nz * h, y + 0.040 + dy * a + ny * h) for a, h in
               ((a0, -0.002), (a1, -0.002), (a1, lift), (a0, lift))]
        return kit.prism(pts, x0, x1, slot=slot, bev=0.0012, seg=1)

    p.add("body", on_face(-0.195, 0.195, 0.010, 0.114, 0.003, "plastic"))
    p.add("body", on_face(-0.175, -0.045, 0.040, 0.095, 0.006, "fabric"))     # the weight window
    for i in range(6):
        for j in range(3):
            x = -0.020 + 0.034 * i
            a = 0.022 + 0.029 * j
            p.add("body", on_face(x, x + 0.024, a, a + 0.019, 0.009, "paper"))
    # the pan
    p.add("body", kit.cyl(0.035, y + 0.112, y + 0.135, (0.0, -0.025), "y", 14, slot="plastic", bev=0.002))
    p.add("body", kit.plan(kit.rrect(0.37, 0.235, 0.025, 0.0, -0.025), y + 0.133, y + 0.150, slot="metal",
                           bev=0.003, seg=2))
    p.add("body", c.frame_loft(-0.160, 0.160, -0.093, 0.093, [(0.0, 0.0), (0.004, 0.004), (0.012, 0.004), (0.016, 0.0)],
                               slot="metal").rot("X", -1.5707963, (0, 0, 0)).move(0.0, y + 0.149, -0.025))
    # the post and the display
    p.add("body", c.box(-0.075, 0.075, y + 0.012, y + 0.075, -0.205, -0.148, slot="enamel", bev=0.006))
    p.add("body", c.box(-0.028, 0.028, y + 0.05, 1.12, -0.205, -0.165, slot="metal", bev=0.008))
    p.add("body", c.box(-0.175, 0.175, 1.085, H, -0.200, -0.145, slot="plastic", bev=0.008))
    p.add("body", c.box(-0.150, 0.150, 1.110, H - 0.025, -0.146, -0.141, slot="metal", bev=0.0015, seg=1))


def roll(x, y, z, r, length, slot):
    """A roll lying across, with its hollow core."""
    h = length / 2
    prof = [(-h, 0.020), (-h, r - 0.006), (-h + 0.006, r), (h - 0.006, r), (h, r - 0.006), (h, 0.020)]
    return [kit.lathe(prof, (x, y + r, z), "x", 18, closed=True, slot=slot, bev=0),
            kit.lathe([(-h - 0.008, 0.015), (-h - 0.008, 0.022), (h + 0.008, 0.022), (h + 0.008, 0.015)],
                      (x, y + r, z), "x", 12, closed=True, slot="wood", bev=0)]


def rolls(p):
    low, mid, top = SHELVES
    p.add("clutter", *roll(0.0, low, 0.125, 0.078, 0.46, "fabric"))
    p.add("clutter", *roll(0.0, low, -0.070, 0.085, 0.46, "paper"))
    p.add("clutter", *roll(0.0, mid, 0.130, 0.072, 0.44, "paper"))
    p.add("clutter", *roll(0.0, mid, -0.045, 0.080, 0.44, "paper"))
    p.add("clutter", *roll(-0.125, top, 0.135, 0.068, 0.21, "paper"))
    p.add("clutter", *roll(0.125, top, 0.130, 0.068, 0.21, "paper"))
    p.add("clutter", *roll(0.0, top, -0.060, 0.080, 0.44, "fabric"))


def scale_stand(state):
    other = {"closed": "open", "open": "closed"}[state]
    p = c.Prop(f"scale_stand_{state}", "scale_stand", state, f"scale_stand_{other}", lootable=True)
    stand(p)
    scale(p)
    if state == "closed":
        rolls(p)
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.55)
    p.anchors["interact"] = (0.0, 0.52, FRONT)
    p.col = [(-0.30, 0.30, 0.0, 0.95, BACK, D / 2), (-0.175, 0.175, 0.95, H, -0.21, -0.14)]
    return p


BUILDERS = {"scale_stand_closed": lambda: scale_stand("closed"), "scale_stand_open": lambda: scale_stand("open")}
