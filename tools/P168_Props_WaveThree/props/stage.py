"""The school stage (S107 batch 48), not lootable: `stage`. 3.60 x 0.60 x 2.40 m.

A low platform stage at the end of the assembly hall, flat backed against the hall wall, facing +z: a boarded
deck on a panelled skirt with a dark nosing strip round its front and sides, two centre steps up the front, and
skirt feet under the panels. The raised deck and steps set it apart from the `podium` that stands on it."""
import common as c
from common import kit

W, H, D = 3.60, 0.60, 2.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2
DECK_Z1 = 0.400                   # the deck's front edge; the steps stand in front of it
DECK0 = 0.560                     # deck underside
STEP_W = 0.900


def deck(p):
    # deck boards run along x in strips front to back, breadboard ends across them
    n = 9
    bw = (DECK_Z1 - BACK) / n
    for i in range(n):
        z = BACK + i * bw
        p.add("body", c.box(-HW + 0.090, HW - 0.090, DECK0, H - (0.0008 if i % 2 else 0.0), z,
                            z + bw - (0.002 if i < n - 1 else 0.0), slot="wood", bev=0.003, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.090), s * HW))
        p.add("body", c.box(x0, x1, DECK0, H, BACK, DECK_Z1, slot="wood", bev=0.004, seg=1))
    # dark nosing strips along the front and both sides of the deck edge, in tiles
    for i in range(8):
        x = -HW + i * W / 8
        p.add("body", c.box(x, x + W / 8 - 0.004, DECK0 + 0.004, DECK0 + 0.030, DECK_Z1, DECK_Z1 + 0.012,
                            slot="plastic", bev=0.002, seg=1))
    for s in (-1, 1):
        for i in range(4):
            z = BACK + i * (DECK_Z1 - BACK) / 4
            x0, x1 = sorted((s * (HW - 0.012), s * HW))
            p.add("body", c.box(x0, x1, DECK0 + 0.004, DECK0 + 0.030,
                                z, z + (DECK_Z1 - BACK) / 4 - 0.004, slot="plastic", bev=0.002, seg=1))


def skirt(p):
    # front skirt panels in columns between the steps, and side skirts, standing back from the deck edge
    face = DECK_Z1 - 0.030
    xs = [(-HW + 0.060, -STEP_W / 2 - 0.040), (STEP_W / 2 + 0.040, HW - 0.060)]
    for xa, xb in xs:
        n = max(1, int((xb - xa) / 0.420))
        for i in range(n):
            x = xa + i * (xb - xa) / n
            p.add("body", c.box(x, x + (xb - xa) / n - 0.004, 0.030, DECK0, face - 0.018, face, slot="fabric",
                                bev=0.002, seg=1))
            # vertical groove strip between panels, standing just proud of the face
            if i > 0:
                p.add("body", c.box(x - 0.006, x + 0.002, 0.050, DECK0 - 0.020, face, face + 0.004,
                                    slot="plastic", bev=0.001, seg=1))
    # the panel across the front behind the steps
    p.add("body", c.box(-STEP_W / 2 - 0.040, STEP_W / 2 + 0.040, 0.030, DECK0, face - 0.018, face,
                        slot="fabric", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HW - 0.078), s * (HW - 0.060)))
        for i in range(5):
            z = BACK + 0.060 + i * (DECK_Z1 - BACK - 0.120) / 5
            p.add("body", c.box(x0, x1, 0.030, DECK0, z, z + (DECK_Z1 - BACK - 0.120) / 5 - 0.004,
                                slot="fabric", bev=0.002, seg=1))
    # back board against the wall, flat at the back plane
    for i in range(8):
        x = -HW + 0.060 + i * (W - 0.120) / 8
        p.add("body", c.box(x, x + (W - 0.120) / 8 - 0.004, 0.030, DECK0, BACK, BACK + 0.018, slot="wood",
                            bev=0.002, seg=1))
    # feet under the skirt corners and panel joins
    for sx in (-1, 1):
        for sz in (face - 0.030, BACK + 0.150):
            p.add("body", c.box(sx * (HW - 0.140) - 0.045, sx * (HW - 0.140) + 0.045, 0.0, 0.032,
                                sz - 0.045, sz + 0.045, slot="plastic", bev=0.003, seg=1))
    # a bottom rail along the front skirt
    for xa, xb in xs:
        p.add("body", c.box(xa, xb, 0.030, 0.062, face - 0.004, face + 0.004, slot="plastic", bev=0.002, seg=1))


def steps(p):
    # two centre treads up the front, the lower wider, with cheek boards at their ends
    z_face = DECK_Z1
    # upper tread: deck height down one step
    p.add("body", c.box(-STEP_W / 2, STEP_W / 2, 0.360, 0.400, z_face - 0.220, z_face + 0.170, slot="wood",
                        bev=0.004, seg=1))
    for i in range(2):
        x = -STEP_W / 2 + i * STEP_W / 2
        p.add("body", c.box(x, x + STEP_W / 2 - 0.003, 0.400, 0.412, z_face - 0.220, z_face + 0.170, slot="wood",
                            bev=0.002, seg=1))
    # lower tread
    p.add("body", c.box(-STEP_W / 2 - 0.060, STEP_W / 2 + 0.060, 0.150, 0.190, z_face + 0.170, FRONT - 0.060,
                        slot="wood", bev=0.004, seg=1))
    for i in range(2):
        x = -STEP_W / 2 - 0.060 + i * (STEP_W + 0.120) / 2
        p.add("body", c.box(x, x + (STEP_W + 0.120) / 2 - 0.003, 0.190, 0.202, z_face + 0.170, FRONT - 0.060,
                            slot="wood", bev=0.002, seg=1))
    # risers under the tread nosings, in tiles, and cheek boards down the sides of the steps
    for i in range(3):
        x = -STEP_W / 2 + i * STEP_W / 3
        p.add("body", c.box(x, x + STEP_W / 3 - 0.003, 0.200, 0.360, z_face + 0.146, z_face + 0.170,
                            slot="wood", bev=0.002, seg=1))
    for i in range(3):
        x = -STEP_W / 2 - 0.060 + i * (STEP_W + 0.120) / 3
        p.add("body", c.box(x, x + (STEP_W + 0.120) / 3 - 0.003, 0.030, 0.150, FRONT - 0.084, FRONT - 0.060,
                            slot="wood", bev=0.002, seg=1))
    for s in (-1, 1):
        prof = [(z_face - 0.220, 0.412), (FRONT - 0.060, 0.202), (FRONT - 0.060, 0.0), (z_face - 0.220, 0.0)]
        x0, x1 = sorted((s * (STEP_W / 2 + 0.040), s * (STEP_W / 2 + 0.060)))
        # cheek only where the lower tread is wider than the upper: a simple slab at the lower tread's ends
        p.add("body", c.box(x0, x1, 0.0, 0.202, z_face + 0.170, FRONT - 0.060, slot="wood", bev=0.003, seg=1))


def stage():
    p = c.Prop("stage", "stage")
    deck(p)
    skirt(p)
    steps(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, H, DECK_Z1)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"stage": stage}
