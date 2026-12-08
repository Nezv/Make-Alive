"""The flat weight bench with its rack and loaded barbell (S107 batch 19): `weight_bench`. 1.60 x 1.20 x 1.30 m.

The lifter's head is at the back: two uprights with J hooks hold the bar over a padded bench that runs to the front."""
import common as c
from common import kit

W, H, D = 1.60, 1.20, 1.30
HW, BACK, FRONT = W / 2, -D / 2, D / 2
UX, UZ = 0.480, -0.440                     # the uprights
BAR_Y, BAR_Z = 1.000, UZ + 0.070
PAD = (0.290, 0.085, 1.120)                # width, height, length
PAD_AT = (0.0, 0.420, 0.089)


def pad(p):
    x, y, z = PAD_AT
    p.add("body", c.soft_box(PAD, 0.028, flat=(4, 1, 8), slot="plastic").move(x, y, z))
    for sign in (1, -1):
        loop = c.top_edge_loop(PAD, 0.028, 0.001, sign, along=6, corner=4)
        p.add("body", c.tube([(v.x + x, v.y + y, v.z + z) for v in loop], 0.006, 6, slot="fabric"))
    p.add("body", c.box(-0.095, 0.095, 0.360, 0.380, -0.420, 0.560, slot="wood", bev=0.003))


def bench_frame(p):
    p.add("body", c.box(-0.035, 0.035, 0.300, 0.362, -0.440, 0.540, slot="metal", bev=0.005))
    for z, half in ((0.470, 0.240), (-0.300, 0.200)):
        p.add("body", c.box(-0.032, 0.032, 0.040, 0.305, z - 0.032, z + 0.032, slot="metal", bev=0.005))
        p.add("body", c.box(-half, half, 0.012, 0.060, z - 0.034, z + 0.034, slot="metal", bev=0.006))
        for s in (-1, 1):
            x0, x1 = sorted((s * (half - 0.055), s * (half + 0.008)))
            p.add("body", c.box(x0, x1, 0.0, 0.066, z - 0.040, z + 0.040, slot="plastic", bev=0.008))
    p.add("body", kit.sweep([(-0.270, 0.075), (-0.070, 0.305)], 0.045, 0.035, slot="metal", bev=0.003))
    p.add("body", kit.sweep([(0.440, 0.075), (0.270, 0.305)], 0.045, 0.035, slot="metal", bev=0.003))


def rack(p):
    for s in (-1, 1):
        x = s * UX
        p.add("body", c.box(x - 0.034, x + 0.034, 0.012, 0.062, BACK, -0.080, slot="metal", bev=0.006))
        for z in (BACK + 0.035, -0.115):
            p.add("body", c.box(x - 0.042, x + 0.042, 0.0, 0.068, z - 0.035, z + 0.035, slot="plastic", bev=0.008))
        p.add("body", c.box(x - 0.030, x + 0.030, 0.060, 1.090, UZ - 0.030, UZ + 0.030, slot="metal", bev=0.005))
        p.add("body", c.box(x - 0.034, x + 0.034, 1.088, 1.108, UZ - 0.034, UZ + 0.034, slot="plastic", bev=0.006))
        p.add("body", kit.sweep([(BACK + 0.050, 0.055), (UZ - 0.020, 0.340)], 0.040, 0.035, x=x, slot="metal",
                                bev=0.003))
        p.add("body", kit.sweep([(-0.190, 0.055), (UZ + 0.020, 0.340)], 0.040, 0.035, x=x, slot="metal", bev=0.003))
        # the J hook the bar rests in
        hook = [(UZ + 0.028, 0.915), (UZ + 0.028, 0.972), (BAR_Z + 0.028, 0.972), (BAR_Z + 0.028, 1.035),
                (BAR_Z + 0.046, 1.035), (BAR_Z + 0.046, 0.950), (UZ + 0.060, 0.915)]
        p.add("body", kit.prism(hook, x - 0.028, x + 0.028, slot="plastic", bev=0.003))
        # the holes for the other hook heights
        for i in range(5):
            p.add("body", c.disc((x, 0.560 + 0.070 * i, UZ + 0.0303), "+z", 0.012, 10, slot="plastic"))
    p.add("body", c.box(-UX, UX, 0.200, 0.255, UZ - 0.022, UZ + 0.022, slot="metal", bev=0.005))


def barbell(p):
    at = (0.0, BAR_Y, BAR_Z)
    p.add("barbell", kit.cyl(0.0150, -0.575, 0.575, (BAR_Y, BAR_Z), "x", 14, slot="metal", bev=0))
    for s in (-1, 1):
        def turned(prof, n, slot, bev=0.0):
            q = sorted((s * t, r) for t, r in prof)
            p.add("barbell", kit.lathe(q, at, "x", n, slot=slot, bev=bev))
        turned([(0.560, 0.032), (0.590, 0.032)], 16, "metal", 0.002)
        turned([(0.590, 0.025), (HW, 0.025)], 14, "metal", 0.002)
        for a, b, r in ((0.592, 0.648, 0.198), (0.652, 0.694, 0.148)):
            turned([(a, r - 0.014), (a + 0.008, r), (b - 0.008, r), (b, r - 0.014)], 28, "plastic", 0.002)
            turned([(a - 0.002, 0.055), (a + 0.004, 0.050)], 20, "metal")
            turned([(b - 0.004, 0.050), (b + 0.002, 0.055)], 20, "metal")
        turned([(0.698, 0.040), (0.730, 0.040)], 12, "metal", 0.003)


def weight_bench():
    p = c.Prop("weight_bench", "weight_bench")
    pad(p)
    bench_frame(p)
    rack(p)
    barbell(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.65)
    p.anchors["interact"] = (0.0, 0.46, FRONT)
    p.col = [(-0.24, 0.24, 0.0, 0.465, -0.47, FRONT),
             (-UX - 0.045, -UX + 0.045, 0.0, 1.11, BACK, -0.08), (UX - 0.045, UX + 0.045, 0.0, 1.11, BACK, -0.08),
             (-HW, HW, BAR_Y - 0.198, H, BAR_Z - 0.198, BAR_Z + 0.198)]
    return p


BUILDERS = {"weight_bench": weight_bench}
