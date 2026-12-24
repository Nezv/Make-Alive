"""The six-axis industrial robot (P373), not lootable: `robot_arm`. 1.00 x 1.95 x 1.60 m.

A bolted floor plate and pedestal, the turning base, the shoulder with its drive motors and counterweight ram, the
upper arm, elbow, forearm and wrist reaching forward and down with a two-finger gripper holding a part, cable
conduits along the arm, joint caps with bolt rings."""
import math

import common as c
from common import kit
import kit69 as k

W, H, D = 1.00, 1.95, 1.60

SHOULDER = (0.0, 0.82, -0.37)
ELBOW = (0.0, 1.66, -0.22)
WRIST = (0.0, 1.45, 0.52)


def joint(p, at, r, half):
    x, y, z = at
    k.cyl(p, r, x - half, x + half, (y, z), "x", 28, "enamel", 0.02)
    for s in (-1, 1):
        a, b = sorted((x + s * half, x + s * (half + 0.028)))
        k.cyl(p, r * 0.68, a, b, (y, z), "x", 24, "plastic", 0.008)
        k.bolts(p, [(x + s * (half + 0.028), y + r * 0.45 * math.sin(i * math.pi / 3),
                     z + r * 0.45 * math.cos(i * math.pi / 3)) for i in range(6)], ("+x" if s > 0 else "-x"), 0.013)


def limb(p, a, b, x, wa, wb, thick):
    """A tapered arm casting from a to b (side outline) at x."""
    az, ay, bz, by = a[2], a[1], b[2], b[1]
    n = math.hypot(bz - az, by - ay)
    uz, uy = (bz - az) / n, (by - ay) / n
    pz, py = -uy, uz
    pts = [(az + pz * wa, ay + py * wa, 0.03), (bz + pz * wb, by + py * wb, 0.03),
           (bz - pz * wb, by - py * wb, 0.03), (az - pz * wa, ay - py * wa, 0.03)]
    p.add("body", kit.prism(pts, x - thick / 2, x + thick / 2, slot="enamel", bev=0.025, seg=3))


def base(p):
    z = -0.37
    p.add("body", kit.plan([(-0.40, z - 0.40, 0.04), (0.40, z - 0.40, 0.04), (0.40, z + 0.40, 0.04),
                            (-0.40, z + 0.40, 0.04)], 0.0, 0.035, slot="metal", bev=0.004))
    k.bolts(p, [(sx * 0.33, 0.035, z + sz * 0.33) for sx in (-1, 1) for sz in (-1, 1)], "+y", 0.028, 0.022)
    k.lathe(p, [(0.035, 0.31), (0.07, 0.30), (0.09, 0.25), (0.34, 0.23), (0.36, 0.26), (0.40, 0.26)], (0, 0, z), "y", 32,
            "plastic")
    k.cyl(p, 0.27, 0.40, 0.56, (0.0, z), "y", 32, "enamel", 0.025)
    k.bolts(p, [(0.235 * math.cos(i * math.pi / 6), 0.56, z + 0.235 * math.sin(i * math.pi / 6)) for i in range(12)],
            "+y", 0.012)
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.13, s * 0.23))
        p.add("body", kit.prism([(z - 0.20, 0.56), (z + 0.20, 0.56), (z + 0.13, 0.90, 0.10), (z - 0.13, 0.90, 0.10)],
                                x0, x1, slot="enamel", bev=0.02, seg=2))
    k.bx(p, -0.10, 0.10, 0.20, 0.32, z - 0.32, z - 0.22, "plastic", 0.012)


def arm(p):
    joint(p, SHOULDER, 0.16, 0.235)
    limb(p, SHOULDER, ELBOW, 0.175, 0.14, 0.10, 0.10)
    joint(p, ELBOW, 0.145, 0.19)
    # the shoulder motor and the balance ram
    k.cyl(p, 0.10, -0.41, -0.25, (SHOULDER[1], SHOULDER[2]), "x", 24, "metal", 0.015)
    k.cyl(p, 0.08, -0.45, -0.41, (SHOULDER[1], SHOULDER[2]), "x", 24, "plastic", 0.02)
    k.rod(p, (-0.19, 0.55, -0.66), (-0.19, 0.95, -0.54), 0.062, "plastic", 16)
    k.rod(p, (-0.19, 0.95, -0.54), (-0.19, 1.18, -0.32), 0.032, "metal", 12)
    k.rod(p, (-0.19, 1.18, -0.32), (0.13, 1.18, -0.32), 0.022)
    # forearm
    limb(p, (0.0, 1.66, -0.40), (0.0, 1.58, 0.06), 0.0, 0.13, 0.11, 0.22)
    k.rod(p, (0.0, 1.585, 0.03), WRIST, 0.075, "enamel", 20)
    k.rod(p, (0.0, 1.585, 0.03), (0.0, 1.57, 0.085), 0.096, "plastic", 24)
    for x in (-0.07, 0.07):
        k.cyl(p, 0.055, -0.48, -0.36, (x, 1.68), "z", 16, "metal", 0.01)
    joint(p, WRIST, 0.082, 0.082)
    # wrist flange, tool changer and gripper, pointing forward and down
    k.rod(p, WRIST, (0.0, 1.34, 0.64), 0.062, "enamel", 20)
    k.rod(p, (0.0, 1.34, 0.64), (0.0, 1.30, 0.685), 0.075, "metal", 24)
    k.rod(p, (0.0, 1.30, 0.685), (0.0, 1.28, 0.71), 0.052, "plastic", 20)
    k.bx(p, -0.13, 0.13, 1.20, 1.28, 0.66, 0.77, "metal", 0.012)
    for s in (-1, 1):
        k.bx(p, s * 0.075 - 0.022, s * 0.075 + 0.022, 1.07, 1.20, 0.685, 0.745, "metal", 0.006)
        k.bx(p, s * 0.060 - 0.012, s * 0.060 + 0.012, 1.045, 1.12, 0.69, 0.74, "plastic", 0.004)
    k.bx(p, -0.048, 0.048, 1.04, 1.11, 0.67, 0.76, "wood", 0.008)
    # conduits
    for dx, slot in ((0.245, "plastic"), (0.285, "fabric")):
        k.hose(p, [(dx - 0.05, 0.45, -0.66), (dx, 0.80, -0.62), (dx, 1.25, -0.50), (dx - 0.03, 1.72, -0.42),
                   (dx - 0.11, 1.82, -0.10), (dx - 0.15, 1.72, 0.22), (dx - 0.16, 1.55, 0.44), (0.08, 1.33, 0.60)], 0.020,
               slot, 7)
    for y, z in ((1.03, -0.53), (1.48, -0.43)):
        k.bx(p, 0.21, 0.32, y - 0.02, y + 0.02, z - 0.03, z + 0.05, "metal", 0.004)
    # a plate and an axis label on the upper arm
    k.bx(p, 0.225, 0.229, 1.14, 1.34, -0.34, -0.27, "paper", 0)


def robot_arm():
    p = k.prop("robot_arm")
    base(p)
    arm(p)
    hw, hd = W / 2, D / 2
    col = [(-0.42, 0.42, 0.0, 0.60, -hd, 0.05), (-hw, hw, 0.60, H, -hd, -0.05), (-0.16, 0.16, 1.02, 1.80, -0.05, hd)]
    return k.done(p, W, H, D, col, 1.1)


BUILDERS = {"robot_arm": robot_arm}
