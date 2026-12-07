"""The office chair (S107), not lootable: `office_chair`. 0.68 x 1.10 x 0.68 m.

The armchair's family as a desk swivel chair: five wooden spokes with metal shoes on twin castors, a screw column, a
tilt plate with its lever, a nailed wooden seat frame under a sagged piped cushion, bent wooden arms with pads, and a
buttoned back, curved round the sitter, on a steel spine."""
import math

import common as c
from common import kit

W, H, D = 0.68, 1.10, 0.68
HW, BACK, FRONT = W / 2, -D / 2, D / 2
V = c.Vector


def base(p):
    for i in range(5):
        a = math.radians(90 + 72 * i)
        rings = [[(r, lo, -half), (r, lo, half), (r, hi, half), (r, hi, -half)]
                 for r, half, lo, hi in ((0.030, 0.030, 0.088, 0.138), (0.110, 0.024, 0.090, 0.130),
                                         (0.200, 0.020, 0.082, 0.112), (0.292, 0.017, 0.062, 0.090))]
        got = [c.loft(rings, "wood", bev=0.006, seg=1),
               c.box(0.278, 0.318, 0.060, 0.092, -0.020, 0.020, slot="metal", bev=0.009),
               kit.cyl(0.008, 0.046, 0.064, (0.300, 0.0), "y", 10, slot="metal", bev=0),
               c.box(0.283, 0.316, 0.030, 0.052, -0.0065, 0.0065, slot="plastic", bev=0.005)]
        for s in (-1, 1):
            z0, z1 = sorted((s * 0.0075, s * 0.0205))
            got.append(kit.lathe([(z0, 0.023), (z0 + 0.0035, 0.028), (z1 - 0.0035, 0.028), (z1, 0.023)],
                                 (0.302, 0.028, 0), "z", 12, slot="plastic", bev=0))
            z = s * 0.021
            got.append(kit.lathe([(z - s * 0.001, 0.010), (z + s * 0.002, 0.0085), (z + s * 0.003, 0.0)],
                                 (0.302, 0.028, 0), "z", 10, slot="metal", bev=0))
        p.add("base", *[q.rot("Y", -a) for q in got])
    p.add("base", kit.lathe([(0.078, 0.042), (0.086, 0.055), (0.130, 0.052), (0.146, 0.036), (0.156, 0.033)],
                            (0, 0, 0), "y", 20, slot="wood", bev=0.002))
    p.add("base", kit.lathe([(0.150, 0.030), (0.168, 0.030), (0.172, 0.022), (0.255, 0.022), (0.262, 0.0155),
                             (0.385, 0.0155)], (0, 0, 0), "y", 20, slot="metal", bev=0.0008))
    turns, per = 6, 12
    p.add("base", c.tube([(0.0165 * math.cos(2 * math.pi * i / per), 0.268 + 0.095 * i / (turns * per),
                           0.0165 * math.sin(2 * math.pi * i / per)) for i in range(turns * per + 1)],
                         0.0027, 5, closed=False, slot="metal"))


def seat(p):
    # the tilt plate, its lever and the tension knob
    p.add("body", c.box(-0.095, 0.095, 0.378, 0.401, -0.110, 0.100, slot="metal", bev=0.006))
    p.add("body", c.tube([(0.080, 0.386, 0.040), (0.150, 0.384, 0.048), (0.215, 0.372, 0.062), (0.250, 0.362, 0.070)],
                         0.0065, 8, closed=False, slot="metal"))
    p.add("body", c.box(0.236, 0.292, 0.350, 0.368, 0.058, 0.084, slot="plastic", bev=0.008))
    p.add("body", kit.lathe([(0.335, 0.018), (0.340, 0.026), (0.358, 0.026), (0.362, 0.014), (0.380, 0.010)],
                            (0, 0, 0.075), "y", 12, slot="plastic", bev=0))
    frame = [(-0.260, -0.235, 0.07), (0.260, -0.235, 0.07), (0.260, 0.262, 0.07), (-0.260, 0.262, 0.07)]
    p.add("body", kit.plan(frame, 0.400, 0.446, slot="wood", bev=0.006, seg=2))

    def nail(at, axis):
        s = 1 if axis[0] == "+" else -1
        prof = [(0.0, 0.0062), (0.0021, 0.0052), (0.0034, 0.0027), (0.0038, 0.0)]
        return kit.lathe([(s * t, r) for t, r in prof], at, axis[1], 7, slot="metal", bev=0)

    for i in range(17):
        p.add("body", nail((-0.188 + 0.376 * i / 16, 0.424, 0.2618), "+z"))
    for s in (-1, 1):
        for i in range(16):
            p.add("body", nail((s * 0.2598, 0.424, -0.162 + 0.350 * i / 15), "+x" if s > 0 else "-x"))

    size = (0.498, 0.092, 0.478)
    mid = V((0.0, 0.481, 0.014))

    def shape(q):
        u, v, w = (max(-1.0, min(1.0, 2 * q[i] / size[i])) for i in range(3))
        q = q.copy()
        flat = max(0.0, 1 - u ** 4) * max(0.0, 1 - w ** 4)
        if v > 0:
            q.y += v * (0.018 * flat - 0.022 * math.exp(-(u * u / 0.30 + (w + 0.08) ** 2 / 0.30)))
        side = max(0.0, 1 - v * v)
        q.x += 0.006 * u * side * max(0.0, 1 - w ** 4)
        q.z += 0.008 * w * side * max(0.0, 1 - u ** 4)
        return q + mid

    p.add("seat_cushion", c.soft_box(size, 0.032, shape, flat=(12, 2, 12), round_=3))
    p.add("seat_cushion", c.tube(c.top_edge_loop(size, 0.032, 0.0020, 1, shape, along=10, corner=3), 0.0052, 5))


def arms(p):
    for s in (-1, 1):
        x = s * 0.286
        p.add("arms", kit.sweep([(0.112, 0.420), (0.150, 0.500), (0.128, 0.652), (-0.060, 0.664), (-0.232, 0.668)],
                                0.036, 0.024, x=x, path_r=0.055, slot="wood", bev=0.001))
        a, b = sorted((s * 0.240, s * 0.304))
        p.add("arms", c.box(a, b, 0.404, 0.440, 0.088, 0.138, bev=0.007))
        a, b = sorted((s * 0.205, s * 0.304))
        p.add("arms", c.box(a, b, 0.654, 0.682, -0.245, -0.205, bev=0.008))
        size = (0.058, 0.040, 0.245)
        mid = V((x, 0.694, -0.010))

        def shape(q, size=size, mid=mid):
            w = max(-1.0, min(1.0, 2 * q.z / size[2]))
            q = q.copy()
            if q.y > 0:
                q.y += 0.006 * max(0.0, 1 - w ** 4)
            return q + mid

        p.add("arms", c.soft_box(size, 0.017, shape, flat=(2, 1, 8), round_=2))
        for y in (-0.085, 0.0, 0.085):
            p.add("arms", kit.lathe([(0.0, 0.0050), (0.002, 0.0042), (0.0032, 0.0)], (x + s * 0.0292, 0.692, y), "x", 7,
                                    slot="metal", bev=0) if s > 0 else
                  kit.lathe([(0.0, 0.0050), (-0.002, 0.0042), (-0.0032, 0.0)], (x + s * 0.0292, 0.692, y), "x", 7,
                            slot="metal", bev=0))


def back(p):
    # made lying down (thickness along y), then stood up and leaned back; wrapped round the sitter
    def wrap(q):
        q = q.copy()
        q.y += 0.75 * q.x * q.x
        return q

    shell_size = (0.490, 0.030, 0.462)

    def shell(q):
        return wrap(q) + V((0.0, -0.038, 0.0))

    size = (0.468, 0.082, 0.440)
    buttons = [(-0.105, -0.070), (0.0, -0.070), (0.105, -0.070), (-0.0525, 0.030), (0.0525, 0.030)]

    def pad(q):
        u, v, w = (max(-1.0, min(1.0, 2 * q[i] / size[i])) for i in range(3))
        q = q.copy()
        if v > 0:
            dent = sum(math.exp(-((q.x - bx) ** 2 + (q.z - bz) ** 2) / 0.029 ** 2) for bx, bz in buttons)
            q.y += v * (0.022 * max(0.0, 1 - u ** 4) * max(0.0, 1 - w ** 4) - 0.022 * dent)
        return wrap(q)

    got = [c.soft_box(shell_size, 0.014, shell, flat=(10, 1, 8), round_=2, slot="wood"),
           c.soft_box(size, 0.034, pad, flat=(16, 1, 14), round_=3),
           c.tube(c.top_edge_loop(size, 0.034, 0.0020, 1, pad, along=10, corner=3), 0.0052, 5),
           c.tube(c.top_edge_loop(shell_size, 0.014, 0.0012, -1, shell, along=12, corner=3), 0.0036, 5, slot="wood")]
    for bx, bz in buttons:
        top = pad(V((bx, size[1] / 2, bz))).y
        got.append(kit.lathe([(top - 0.003, 0.0140), (top + 0.0035, 0.0125), (top + 0.0072, 0.0070),
                              (top + 0.0080, 0.0)], (bx, 0, bz), "y", 12, slot="fabric", bev=0))
    for q in got:
        q.rot("X", math.pi / 2)
        q.rot("X", math.radians(-9))
        q.move(0.0, 0.855, -0.227)
    p.add("back", *got)
    p.add("back", kit.sweep([(0.010, 0.390), (-0.215, 0.390), (-0.272, 0.452), (-0.280, 0.600), (-0.270, 0.735)],
                            0.072, 0.014, path_r=0.045, slot="metal", bev=0.001))
    for y in (0.668, 0.712):
        for x in (-0.020, 0.020):
            p.add("back", kit.lathe([(0.0, 0.0075), (-0.003, 0.0060), (-0.0045, 0.0)], (x, y, -0.281), "z", 8,
                                    slot="metal", bev=0))


def office_chair():
    p = c.Prop("office_chair", "office_chair")
    seat(p)
    base(p)
    arms(p)
    back(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.0, 0.55, 0.20)
    # base, seat and arms; then the back
    p.col = [(-HW, HW, 0.0, 0.72, BACK, FRONT), (-0.27, 0.27, 0.72, H, BACK, -0.14)]
    return p


BUILDERS = {"office_chair": office_chair}
