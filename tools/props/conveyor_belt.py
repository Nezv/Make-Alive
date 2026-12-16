"""The checkout conveyor belt (S107 batch 52), not lootable: `conveyor_belt`. 2.00 x 0.90 x 0.65 m.

The standalone belt unit feeding a supermarket checkout lane, standing free on the shop floor (the lane's own
counter is `checkout_counter`): a dark ribbed belt on end rollers in a steel channel frame, four square legs with
feet and stretchers, a motor housing under one end, a raised end stop at the far end and a red-stop button on the
near rail. The belt runs along x, as it does in the lane."""
import common as c
from common import kit

W, H, D = 2.00, 0.90, 0.65
HW, BACK, FRONT = W / 2, -D / 2, D / 2
TOP = 0.86                           # the belt's top face


def conveyor_belt():
    p = c.Prop("conveyor_belt", "conveyor_belt")
    # legs, feet and stretchers
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 0.88, sz * 0.24
            p.add("body", c.box(x - 0.028, x + 0.028, 0.020, TOP - 0.10, z - 0.028, z + 0.028, slot="metal", bev=0.003, seg=1))
            p.add("body", c.box(x - 0.060, x + 0.060, 0.0, 0.020, z - 0.060, z + 0.060, slot="plastic", bev=0.002, seg=1))
            p.add("body", kit.cyl(0.016, 0.0, 0.022, (x, z), "y", 10, slot="plastic", bev=0.001))
        p.add("body", c.box(sx * 0.88 - 0.022, sx * 0.88 + 0.022, 0.16, 0.20, -0.24, 0.24, slot="metal", bev=0.002, seg=1))
    # the side channels the belt runs in, with their top rails
    for sz in (-1, 1):
        z0, z1 = sorted((sz * 0.245, sz * FRONT))
        p.add("body", c.box(-HW, HW, TOP - 0.14, TOP - 0.02, z0, z1, slot="metal", bev=0.004))
        p.add("body", c.box(-HW, HW, TOP - 0.02, TOP + 0.018, z0 + 0.010, z1 - 0.010, slot="enamel", bev=0.003, seg=1))
    # the belt itself: a dark slab on the bed plate, ribbed across, wrapping the end rollers
    p.add("body", c.box(-0.94, 0.94, TOP - 0.045, TOP - 0.016, -0.245, 0.245, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.93, 0.93, TOP - 0.018, TOP, -0.235, 0.235, slot="plastic", bev=0.002, seg=1))
    for i in range(13):
        x = -0.84 + i * 0.14
        p.add("body", c.box(x - 0.008, x + 0.008, TOP - 0.004, TOP + 0.003, -0.225, 0.225, slot="fabric", bev=0.001, seg=1))
    for sx in (-1, 1):
        x = sx * 0.93
        p.add("body", kit.cyl(0.030, -0.235, 0.235, (x, TOP - 0.038), "z", 16, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.011, -0.270, 0.270, (x, TOP - 0.038), "z", 10, slot="plastic", bev=0.001))
        # end plates closing the channel ends
        p.add("body", c.box(min(x - 0.012, x + 0.012), max(x - 0.012, x + 0.012), TOP - 0.14, TOP + 0.018, -FRONT, FRONT,
                            slot="metal", bev=0.003, seg=1))
    # the raised end stop at the far (right) end, where shopping piles up against it
    p.add("body", c.box(0.955, 0.985, TOP - 0.02, TOP + 0.035, -0.20, 0.20, slot="enamel", bev=0.003, seg=1))
    # the motor housing and its belt guard under the left end
    p.add("body", c.box(-0.92, -0.48, 0.42, TOP - 0.16, -0.19, 0.19, slot="plastic", bev=0.006))
    p.add("body", c.box(-0.84, -0.56, 0.47, 0.62, 0.19, 0.205, slot="metal", bev=0.002, seg=1))
    for x in (-0.80, -0.60):
        p.add("body", kit.cyl(0.012, 0.200, 0.215, (x, 0.545), "z", 10, slot="plastic", bev=0.001))
    # the stop button and its plate on the near rail, and a cable down the near leg
    p.add("body", c.box(-0.30, -0.18, TOP - 0.015, TOP + 0.022, FRONT - 0.055, FRONT - 0.048, slot="plastic",
                        bev=0.002, seg=1))
    p.add("body", kit.cyl(0.020, FRONT - 0.058, FRONT - 0.038, (-0.24, TOP + 0.004), "z", 14, slot="fabric", bev=0.001))
    p.add("body", c.tube([(-0.24, TOP - 0.02, FRONT - 0.06), (-0.62, 0.62, 0.285), (-0.86, 0.30, 0.265),
                          (-0.88, 0.05, 0.250)], 0.008, 8, closed=False, slot="plastic"))
    # height ticks on the near channel: three small slots
    for x in (-0.55, 0.0, 0.55):
        p.add("body", c.box(x - 0.030, x + 0.030, TOP - 0.090, TOP - 0.078, FRONT - 0.004, FRONT, slot="plastic",
                            bev=0.001, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.60)
    p.anchors["interact"] = (0.0, TOP, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"conveyor_belt": conveyor_belt}
