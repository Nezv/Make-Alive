"""The cold-room insulated door (S107 batch 53), not lootable: `insulated_door`. 1.08 x 2.08 x 0.22 m.

In the cold-storage rooms' panel wall, flat backed and standing on the floor about its origin: a thick
enamel door leaf (0.10 m of insulation, tiled three by three so the panel joints read) in a metal frame, a
dark rubber gasket round the leaf's face, three heavy strap hinges with barrels on the left, a small square
window in a metal frame high on the leaf, a recessed latch plate with a vertical pull handle, a kick plate
and a threshold ramp at the foot. The leaf alone, where `walk_in_cooler` is the whole cold room box."""
import common as c
from common import kit

W, H, D = 1.08, 2.08, 0.22
HW, BACK, FRONT = W / 2, -D / 2, D / 2
DOOR_X0, DOOR_X1 = -0.435, 0.435
DOOR_Y0, DOOR_Y1 = 0.060, 1.980
DOOR_FACE = 0.080                    # front face of the leaf
FRAME_FACE = 0.030                  # front face of the jambs, behind the door's face


def insulated_door():
    p = c.Prop("insulated_door", "insulated_door")
    # the frame: two jambs and a head, tiled in lengths with bolt heads down their faces
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.440, s * HW))
        for j in range(3):
            y0 = j * H / 3
            p.add("body", c.box(x0, x1, y0 + 0.004, y0 + H / 3 - 0.004, BACK, FRAME_FACE, slot="metal",
                                bev=0.002, seg=1))
        for y in (0.30, 0.80, 1.30, 1.80):
            p.add("body", kit.cyl(0.011, FRAME_FACE - 0.002, FRAME_FACE + 0.006, (s * 0.490, y), "z", 10,
                                  slot="plastic", bev=0))
    p.add("body", c.box(-0.440, 0.440, DOOR_Y1, H, BACK, FRAME_FACE, slot="metal", bev=0.002, seg=1))
    # the leaf: enamel tiles three across by three up, gaps a few millimetres
    xs = [DOOR_X0 + i * (DOOR_X1 - DOOR_X0) / 3 for i in range(4)]
    ys = [DOOR_Y0 + j * (DOOR_Y1 - DOOR_Y0) / 3 for j in range(4)]
    for i in range(3):
        for j in range(3):
            p.add("body", c.box(xs[i] + 0.003, xs[i + 1] - 0.003, ys[j] + 0.003, ys[j + 1] - 0.003, -0.020,
                                DOOR_FACE, slot="enamel", bev=0.002, seg=1))
    # the rubber gasket: dark bars round the leaf's face, just inside its edge
    gz0, gz1 = DOOR_FACE, DOOR_FACE + 0.008
    for a, b, ya, yb in ((DOOR_X0 + 0.020, DOOR_X0 + 0.045, DOOR_Y0 + 0.020, DOOR_Y1 - 0.020),
                         (DOOR_X1 - 0.045, DOOR_X1 - 0.020, DOOR_Y0 + 0.020, DOOR_Y1 - 0.020),
                         (DOOR_X0 + 0.020, DOOR_X1 - 0.020, DOOR_Y0 + 0.020, DOOR_Y0 + 0.045),
                         (DOOR_X0 + 0.020, DOOR_X1 - 0.020, DOOR_Y1 - 0.045, DOOR_Y1 - 0.020)):
        p.add("body", c.box(a, b, ya, yb, gz0, gz1, slot="plastic", bev=0.001, seg=1))
    # the window high on the leaf: metal frame, dark pane proud of it
    p.add("body", c.box(-0.280, -0.020, 1.520, 1.780, DOOR_FACE, DOOR_FACE + 0.014, slot="metal", bev=0.002,
                        seg=1))
    p.add("body", c.box(-0.252, -0.048, 1.548, 1.752, DOOR_FACE + 0.014, DOOR_FACE + 0.019, slot="plastic",
                        bev=0.001, seg=1))
    # three strap hinges down the left edge: strap on the leaf, barrel on the jamb line
    for y in (0.450, 1.050, 1.650):
        p.add("body", c.box(-0.460, -0.280, y - 0.055, y + 0.055, DOOR_FACE, DOOR_FACE + 0.016, slot="metal",
                            bev=0.002, seg=1))
        p.add("body", kit.cyl(0.024, y - 0.075, y + 0.075, (-0.455, DOOR_FACE + 0.002), "y", 14,
                              slot="plastic", bev=0.001))
    # the latch: a recessed dark plate and a vertical pull bar on two mounts at the right edge
    hx = 0.335
    p.add("body", c.box(hx - 0.055, hx + 0.055, 0.930, 1.140, DOOR_FACE, DOOR_FACE + 0.010, slot="plastic",
                        bev=0.002, seg=1))
    for y in (0.985, 1.085):
        p.add("body", kit.cyl(0.013, DOOR_FACE + 0.008, 0.098, (hx, y), "z", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.015, 0.960, 1.110, (hx, 0.092), "y", 12, slot="metal", bev=0.001))
    p.add("body", c.box(hx - 0.028, hx + 0.028, 1.015, 1.055, DOOR_FACE + 0.010, DOOR_FACE + 0.022, slot="metal",
                        bev=0.001, seg=1))
    # kick plate low on the leaf and the threshold ramp at the foot, with its dark seal
    p.add("body", c.box(DOOR_X0 + 0.030, DOOR_X1 - 0.030, 0.085, 0.270, DOOR_FACE, DOOR_FACE + 0.007,
                        slot="metal", bev=0.001, seg=1))
    p.add("body", c.box(-HW, HW, 0.0, 0.045, -0.020, FRONT, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(DOOR_X0, DOOR_X1, 0.045, 0.070, DOOR_FACE - 0.060, DOOR_FACE + 0.002, slot="plastic",
                        bev=0.001, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (hx, 1.03, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"insulated_door": insulated_door}
