"""The office document shredder (S107 batch 34), not lootable: `document_shredder`. 0.46 x 0.88 x 0.36 m.

Free standing in the records room: a wheeled bin with a dark level window low on its front, a shredder head on top
with the long paper slot in its upper face and a sheet feeding into it, a control knob and buttons at the slot's
end, and the pull-out bin's seam round the body."""

import common as c
from common import kit

W, H, D = 0.46, 0.88, 0.36
HW, BACK, FRONT = W / 2, -D / 2, D / 2
HEAD_Y = 0.700                      # where the bin ends and the head begins


def castors(p):
    for x in (-0.170, 0.170):
        for z in (-0.120, 0.120):
            p.add("body", kit.lathe([(-0.011, 0.0), (-0.011, 0.022), (-0.006, 0.032), (0.006, 0.032),
                                     (0.011, 0.022), (0.011, 0.0)], (x, 0.032, z), "z", 16, slot="plastic",
                                    bev=0.001))
            p.add("body", kit.cyl(0.008, 0.030, 0.062, (x, z), "y", 10, slot="metal", bev=0))


def bin(p):
    castors(p)
    # the bin: slightly tapered, with its pull-out seam and a handle recess on the front
    p.add("body", c.box(-0.205, 0.205, 0.060, HEAD_Y - 0.010, -0.155, 0.155, slot="plastic", bev=0.010, seg=2))
    p.add("body", c.box(-0.208, 0.208, HEAD_Y - 0.045, HEAD_Y - 0.018, -0.158, 0.158, slot="fabric", bev=0.004, seg=1))
    p.add("body", c.box(-0.085, 0.085, 0.585, 0.620, 0.152, 0.168, slot="fabric", bev=0.006))
    # the level window low on the front, paper showing in its lower half
    p.add("body", c.box(-0.130, 0.130, 0.150, 0.330, 0.148, 0.158, slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(-0.118, 0.118, 0.150, 0.225, 0.158, 0.160, slot="paper", bev=0.001, seg=1))
    for i in range(3):              # shredded strips heaped in the window's bottom
        p.add("body", c.box(-0.100 + 0.012 * i, 0.060 - 0.010 * i, 0.225, 0.232, 0.158, 0.160, slot="fabric",
                            bev=0))
    # a maker's plate blank on the front above the window
    p.add("body", c.box(-0.060, 0.060, 0.450, 0.490, 0.155, 0.159, slot="enamel", bev=0.001, seg=1))


def head(p):
    # the shredder head: a wider dark unit overhanging the bin, its top sloping down to the front
    prof = [(-0.170, HEAD_Y - 0.006), (0.170, HEAD_Y - 0.006), (0.175, 0.760), (0.120, 0.825), (-0.150, 0.825),
            (-0.170, 0.790)]
    p.add("body", kit.prism(prof, -0.230, 0.230, slot="plastic", bev=0.008, seg=2))
    # the paper slot across the top face, dark, with its inner lip
    p.add("body", c.box(-0.180, 0.150, 0.820, 0.830, -0.095, -0.045, slot="fabric", bev=0.002, seg=1))
    p.add("body", c.box(-0.180, 0.150, 0.825, 0.829, -0.088, -0.052, slot="plastic", bev=0))
    # the sheet feeding into the slot, leaning back out of it
    sheet = c.box(-0.105, 0.105, 0.795, 0.875, -0.080, -0.076, slot="paper", bev=0.0004, seg=1)
    p.add("body", sheet.rot("X", -0.30, (0.0, 0.795, -0.078)))
    # the control knob and two buttons at the right end of the top face
    p.add("body", kit.lathe([(0.0, 0.026), (0.016, 0.024), (0.022, 0.016)], (0.185, 0.825, -0.070), "y", 16,
                            slot="fabric", bev=0))
    for z in (-0.115, -0.028):
        p.add("body", kit.cyl(0.011, 0.825, 0.837, (0.185, z), "y", 12, slot="enamel", bev=0.001))
    # side vents and the head's seam where it lifts off the bin
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.224, s * 0.230))
        for i in range(4):
            y = 0.715 + 0.020 * i
            p.add("body", c.box(x0, x1, y, y + 0.009, -0.100, 0.090, slot="fabric", bev=0))


def document_shredder():
    p = c.Prop("document_shredder", "document_shredder")
    bin(p)
    head(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.62, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"document_shredder": document_shredder}
