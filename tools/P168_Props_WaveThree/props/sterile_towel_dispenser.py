"""The sterile towel dispenser (S107 batch 39), not lootable: `sterile_towel_dispenser`. 0.48 x 0.60 x 0.18 m.

It hangs on a wall in the scrub and operating rooms, flat backed, so the origin
is at its own bottom and the room lifts it. A wide stainless case with a sloped
top, a framed window showing stacked folded sterile packs, a dispensing slot
low down with a pack coming out of it, and a side latch: wider than the paper
`towel_dispenser`, whose single towel hangs from a narrow slot."""
import common as c
from common import kit

W, H, D = 0.48, 0.60, 0.18
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = 0.062


def case(p):
    p.add("body", c.box(-0.220, 0.220, 0.0, H, BACK, BACK + 0.012, slot="metal", bev=0.002, seg=1))
    prof = [(-0.070, 0.020), (FACE, 0.020), (FACE, 0.440), (0.032, 0.562), (-0.070, 0.562)]
    p.add("body", kit.prism(prof, -0.230, 0.230, slot="metal", bev=0.004, seg=2))
    # the door seam round the front face and screws in its corners
    p.add("body", c.frame_loft(-0.205, 0.205, 0.055, 0.520,
                               [(0.0, FACE - 0.001), (0.001, FACE + 0.0025), (0.005, FACE + 0.0025),
                                (0.006, FACE - 0.001)], slot="plastic"))
    for x in (-0.196, 0.196):
        for y in (0.068, 0.508):
            p.add("body", kit.lathe([(0.0, 0.006), (0.0025, 0.005), (0.004, 0.0)], (x, y, FACE + 0.0005), "z", 10,
                                    slot="plastic", bev=0))
    # vent slits on the sloped top's front band, laid on the slope
    for i in range(3):
        y = 0.470 + i * 0.028
        z = FACE - (y - 0.440) * 0.25
        vent = c.box(-0.140, 0.140, y, y + 0.010, z - 0.055, z + 0.002, slot="plastic", bev=0.001, seg=1)
        p.add("body", vent.rot("X", -0.245, (0.0, 0.440, FACE)))


def window_and_slot(p):
    # the window: a dark recess, a frame standing proud of it, packs stacked inside
    p.add("body", c.box(-0.168, 0.168, 0.215, 0.425, FACE - 0.004, FACE + 0.003, slot="plastic", bev=0.001, seg=1))
    for i, y in enumerate((0.232, 0.302, 0.372)):
        p.add("body", c.box(-0.150, 0.150, y, y + 0.052, FACE + 0.003, FACE + 0.011, slot="paper", bev=0.002, seg=1))
        p.add("body", c.box(-0.150, 0.150, y + 0.020, y + 0.032, FACE + 0.011, FACE + 0.013,
                            slot="enamel" if i % 2 else "fabric", bev=0.0005, seg=1))
    # frame bars round the window, their front face proud of the packs
    for a, b in ((-0.182, -0.162), (0.162, 0.182)):
        p.add("body", c.box(a, b, 0.198, 0.442, FACE - 0.002, FACE + 0.016, slot="metal", bev=0.002, seg=1))
    for a, b in ((0.198, 0.218), (0.422, 0.442)):
        p.add("body", c.box(-0.182, 0.182, a, b, FACE - 0.002, FACE + 0.016, slot="metal", bev=0.002, seg=1))
    # the dispensing slot low down, with a pack half out of it and a latch beside it
    p.add("body", c.box(-0.145, 0.145, 0.075, 0.135, FACE - 0.002, FACE + 0.008, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-0.115, 0.115, 0.082, 0.132, FACE + 0.006, FACE + 0.014, slot="paper", bev=0.002, seg=1))
    p.add("body", c.box(-0.115, 0.115, 0.098, 0.114, FACE + 0.014, FACE + 0.016, slot="fabric", bev=0.0005, seg=1))
    p.add("body", kit.cyl(0.009, FACE, FACE + 0.014, (0.185, 0.105), "z", 12, slot="plastic", bev=0.001))
    p.add("body", c.box(0.172, 0.198, 0.050, 0.068, FACE - 0.001, FACE + 0.004, slot="metal", bev=0.001, seg=1))


def sterile_towel_dispenser():
    p = c.Prop("sterile_towel_dispenser", "sterile_towel_dispenser")
    case(p)
    window_and_slot(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.30, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"sterile_towel_dispenser": sterile_towel_dispenser}
