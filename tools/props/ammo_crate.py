"""The ammunition crate (S107 batch 40), not lootable: `ammo_crate`. 0.92 x 0.38 x 0.49 m (with the end ropes and clasps).

Free standing in the military ammo store and police rooms: a planked wooden crate with corner posts, a lid of
planks held down by two battens and steel strap bands, rope handles in slots on the ends and stencilled-plain
side battens, no markings. The plank gaps, straps and low wide proportions keep it from reading as a plastic tote
or a cardboard box."""
import common as c
from common import kit

W, H, D = 0.90, 0.38, 0.48
HW, BACK, FRONT = W / 2, -D / 2, D / 2
WALL = 0.022
RIM = 0.330                     # the top of the walls, under the lid


def plank_wall(p, fixed, sign):
    # three horizontal planks with shadow gaps, between y 0.030 and RIM, on a long face at z = fixed
    for i in range(3):
        y0 = 0.034 + i * 0.100
        z0, z1 = (fixed - WALL, fixed) if sign > 0 else (fixed, fixed + WALL)
        p.add("body", c.box(-HW + 0.030, HW - 0.030, y0, y0 + 0.092, z0, z1, slot="wood", bev=0.002, seg=1))


def ammo_crate():
    p = c.Prop("ammo_crate", "ammo_crate")
    # skids under the floor boards
    for z in (-0.160, 0.160):
        p.add("body", c.box(-HW, HW, 0.0, 0.028, z - 0.045, z + 0.045, slot="wood", bev=0.002, seg=1))
    for i in range(3):
        z0 = BACK + 0.012 + i * 0.155
        p.add("body", c.box(-HW + 0.030, HW - 0.030, 0.028, 0.042, z0, z0 + 0.145, slot="wood", bev=0.001, seg=1))
    # planked walls: front and back along x, ends along z
    plank_wall(p, FRONT, 1)
    plank_wall(p, BACK, -1)
    for s in (-1, 1):
        fixed = s * HW
        for i in range(3):
            y0 = 0.034 + i * 0.100
            x0, x1 = sorted((fixed - WALL, fixed)) if s > 0 else sorted((fixed, fixed + WALL))
            p.add("body", c.box(x0, x1, y0, y0 + 0.092, BACK + 0.030, FRONT - 0.030, slot="wood", bev=0.002, seg=1))
    # corner posts, proud of the planks, and a rim batten round the top of the walls
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * (HW - 0.024), sz * (FRONT - 0.024)
            p.add("body", c.box(x - 0.026, x + 0.026, 0.028, RIM, z - 0.026, z + 0.026, slot="wood", bev=0.003, seg=1))
            p.add("body", c.box(x - 0.030, x + 0.030, RIM - 0.010, RIM + 0.014, z - 0.030, z + 0.030, slot="metal",
                                bev=0.001, seg=1))
    p.add("body", c.box(-HW, HW, RIM - 0.028, RIM, FRONT - WALL, FRONT, slot="wood", bev=0.001, seg=1))
    p.add("body", c.box(-HW, HW, RIM - 0.028, RIM, BACK, BACK + WALL, slot="wood", bev=0.001, seg=1))
    # mid battens on the long faces, and the end handles: a slot bar with a rope loop in it
    for sz in (-1, 1):
        z0, z1 = sorted((sz * FRONT - WALL - 0.012, sz * FRONT)) if sz > 0 else sorted((sz * FRONT, sz * FRONT + WALL + 0.012))
        p.add("body", c.box(-0.300, 0.300, 0.170, 0.205, z0, z1, slot="wood", bev=0.002, seg=1))
    for s in (-1, 1):
        x = s * HW
        x0, x1 = sorted((x, x + 0.014)) if s < 0 else sorted((x - 0.014, x))
        p.add("body", c.box(x0, x1, 0.190, 0.215, -0.090, 0.090, slot="plastic", bev=0.001, seg=1))
        p.add("body", c.tube([(x, 0.190, -0.070), (x - s * 0.004, 0.145, 0.0), (x, 0.190, 0.070)], 0.009, 8,
                             closed=False, slot="fabric"))
    # the lid: planks along z, two battens across, steel straps down the ends and over the top
    for i in range(4):
        x0 = -HW + 0.010 + i * 0.222
        p.add("body", c.box(x0, x0 + 0.214, RIM, H - 0.028, BACK, FRONT, slot="wood", bev=0.002, seg=1))
    for x in (-0.300, 0.300):
        p.add("body", c.box(x - 0.045, x + 0.045, H - 0.028, H, BACK + 0.010, FRONT - 0.010, slot="wood",
                            bev=0.002, seg=1))
    for x in (-0.420, 0.420):
        p.add("body", c.box(x - 0.018, x + 0.018, RIM, H, BACK + 0.006, FRONT - 0.006, slot="metal", bev=0.001, seg=1))
        p.add("body", c.box(x - 0.018, x + 0.018, H - 0.004, H, BACK, FRONT, slot="metal", bev=0.001, seg=1))
    # a blank stencilled plate on the front and two latch clasps under the lid rim
    p.add("body", c.box(-0.170, 0.170, 0.150, 0.230, FRONT, FRONT + 0.003, slot="enamel", bev=0.001, seg=1))
    for x in (-0.220, 0.220):
        p.add("body", c.box(x - 0.028, x + 0.028, RIM - 0.040, RIM + 0.012, FRONT, FRONT + 0.006, slot="metal",
                            bev=0.001, seg=1))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.24, FRONT)
    p.col = [(-0.462, 0.462, 0.0, H, -0.248, 0.248)]
    return p


BUILDERS = {"ammo_crate": ammo_crate}
