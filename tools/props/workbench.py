"""The workshop workbench (S107 batch 40), not lootable: `workbench`. 1.80 x 0.95 x 0.77 m (with the rag and the drawer pulls).

Free standing in the military workshop and hospital plant room: a thick plank top overhanging chunky legs, an apron
with two shallow drawers under the front edge, stretchers between the legs and a plank shelf low down holding a crate
and a can. Plain and heavy, so it never reads as a desk or a dining table."""
import common as c
from common import kit

W, H, D = 1.80, 0.92, 0.75
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.865                       # the underside of the thick top
TL = TOP + 0.055                  # the top face


def workbench():
    p = c.Prop("workbench", "workbench")
    # the top: five planks laid side by side along z, with a darker end grain band at each end
    for i in range(5):
        z0 = BACK + 0.010 + i * 0.146
        p.add("body", c.box(-HW, HW, TOP, TL, z0, z0 + 0.142, slot="wood", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.018), s * HW))
        p.add("body", c.box(x0, x1, TOP, TL, BACK, FRONT, slot="plastic", bev=0.001, seg=1))
    # chunky legs at the corners, slightly inset, with foot pads
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.780, sz * 0.275
            p.add("body", c.box(x - 0.055, x + 0.055, 0.020, TOP, z - 0.055, z + 0.055, slot="wood", bev=0.004))
            p.add("body", c.box(x - 0.070, x + 0.070, 0.0, 0.022, z - 0.070, z + 0.070, slot="plastic", bev=0.003, seg=1))
    # aprons: a deep one under the front edge carrying the drawers, a plain one at the back, short ones at the ends
    p.add("body", c.box(-0.830, 0.830, 0.680, TOP, 0.235, 0.335, slot="wood", bev=0.002, seg=1))
    p.add("body", c.box(-0.830, 0.830, 0.700, TOP, -0.335, -0.275, slot="wood", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.780, s * 0.830))
        p.add("body", c.box(x0, x1, 0.700, TOP, -0.275, 0.235, slot="wood", bev=0.002, seg=1))
    # two shallow drawer fronts in the front apron, each with a pull handle and a keyhole plate
    for cx in (-0.440, 0.440):
        p.add("body", c.box(cx - 0.360, cx + 0.360, 0.700, 0.862, 0.335, 0.352, slot="metal", bev=0.003, seg=1))
        p.add("body", c.box(cx - 0.300, cx + 0.300, 0.712, 0.850, 0.352, 0.356, slot="plastic", bev=0.001, seg=1))
        p.add("body", kit.cyl(0.008, cx - 0.110, cx + 0.110, (0.785, 0.375), "x", 10, slot="metal", bev=0.001))
        for hx in (cx - 0.110, cx + 0.110):
            p.add("body", kit.cyl(0.009, 0.356, 0.377, (hx, 0.785), "z", 8, slot="metal", bev=0.001))
        p.add("body", c.box(cx - 0.014, cx + 0.014, 0.736, 0.764, 0.356, 0.360, slot="metal", bev=0.001, seg=1))
    # stretchers between the legs and the low plank shelf
    for sz in (-1, 1):
        p.add("body", c.box(-0.780, 0.780, 0.130, 0.200, sz * 0.275 - 0.025, sz * 0.275 + 0.025, slot="wood",
                            bev=0.002, seg=1))
    for i in range(4):
        z0 = -0.270 + i * 0.135
        p.add("body", c.box(-0.720, 0.720, 0.200, 0.226, z0, z0 + 0.128, slot="wood", bev=0.002, seg=1))
    # what lives under there: a crate, an oil can and a coiled hose end
    p.add("body", c.box(-0.620, -0.190, 0.226, 0.496, -0.210, 0.150, slot="fabric", bev=0.004))
    for y in (0.300, 0.420):
        p.add("body", c.box(-0.625, -0.185, y, y + 0.030, -0.215, 0.155, slot="wood", bev=0.001, seg=1))
    p.add("body", kit.lathe([(0.226, 0.0), (0.226, 0.075), (0.236, 0.082), (0.360, 0.082), (0.380, 0.060),
                             (0.420, 0.030), (0.500, 0.030), (0.510, 0.018)], (0.180, 0, -0.050), "y", 16,
                            slot="metal", bev=0.001))
    p.add("body", c.tube([(0.420, 0.340, 0.120), (0.500, 0.270, 0.160), (0.560, 0.240, 0.120)], 0.016, 8,
                         closed=False, slot="plastic"))
    # a bench hook and a folded rag left on the top
    p.add("body", c.box(0.480, 0.660, TL, TL + 0.018, -0.140, -0.020, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(0.490, 0.510, TL - 0.030, TL, -0.140, -0.020, slot="metal", bev=0.001, seg=1))
    rag = c.soft_box((0.240, 0.035, 0.170), 0.014, flat=(4, 1, 3), round_=2, slot="fabric")
    p.add("body", rag.move(-0.330, TL + 0.016, 0.090))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, TL, FRONT)
    p.col = [(-HW, HW, 0.0, 0.955, -0.385, 0.385)]
    return p


BUILDERS = {"workbench": workbench}
