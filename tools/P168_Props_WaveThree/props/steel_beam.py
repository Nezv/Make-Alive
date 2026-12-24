"""A stack of steel I-beams on timber bearers (P373, batch 71), not lootable: `steel_beam`. 3.00 x 0.56 x 0.70 m.

Two beams below and one on top, their ends uneven, bolt holes through plates welded near the ends, stiffeners, and a
lifting sling round the middle."""
import common as c
from common import kit

W, H, D = 3.00, 0.58, 0.70
HW, BACK, FRONT = W / 2, -D / 2, D / 2
BH, BW, TF, TW = 0.21, 0.19, 0.020, 0.013


def beam(p, x0, x1, y, z):
    b, h = BW / 2, BH
    w = TW / 2
    pts = [(-b, 0), (b, 0), (b, TF), (w, TF, 0.012), (w, h - TF, 0.012), (b, h - TF), (b, h), (-b, h),
           (-b, h - TF), (-w, h - TF, 0.012), (-w, TF, 0.012), (-b, TF)]
    pts = [(q[0] + z, q[1] + y) + tuple(q[2:]) for q in pts]
    p.add("body", kit.prism(pts, x0, x1, slot="metal", bev=0.002, seg=1))
    for x in (x0 + 0.12, x1 - 0.12):
        for s in (-1, 1):
            z0, z1 = sorted((z + s * w, z + s * (b - 0.004)))
            p.add("body", c.box(x - 0.006, x + 0.006, y + TF, y + h - TF, z0, z1, slot="metal", bev=0.001, seg=1))
        for dx in (-0.045, 0.045):
            for dz in (-0.055, 0.055):
                u = x + dx + (0.05 if x < 0 else -0.05)
                p.add("body", kit.cyl(0.016, y + h, y + h + 0.010, (u, z + dz), "y", 6, slot="metal", bev=0.002))
                p.add("body", kit.cyl(0.008, y + h + 0.010, y + h + 0.018, (u, z + dz), "y", 8, slot="plastic", bev=0))


def steel_beam():
    p = c.Prop("steel_beam", "steel_beam")
    for x in (-0.95, 0.95):
        p.add("body", c.box(x - 0.055, x + 0.055, 0.0, 0.10, BACK + 0.02, FRONT - 0.02, bev=0.010, seg=1))
        p.add("body", c.box(x - 0.040, x + 0.040, 0.31, 0.35, -0.24, 0.24, bev=0.006, seg=1))
    beam(p, -HW, HW - 0.08, 0.10, -0.135)
    beam(p, -HW + 0.10, HW, 0.10, 0.135)
    beam(p, -HW + 0.05, HW - 0.14, 0.35, 0.0)
    # the sling and its eye
    for z in (-0.105, 0.105):
        p.add("body", c.box(0.18, 0.25, 0.34, 0.565 - 0.004, z - 0.003, z + 0.003, slot="fabric", bev=0.001, seg=1))
    p.add("body", c.box(0.18, 0.25, 0.558, 0.566, -0.108, 0.108, slot="fabric", bev=0.002, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, 0.45, FRONT)
    p.col = [(-HW, HW, 0.0, 0.33, BACK, FRONT), (-HW + 0.05, HW - 0.14, 0.33, H, -0.11, 0.11)]
    return p


BUILDERS = {"steel_beam": steel_beam}
