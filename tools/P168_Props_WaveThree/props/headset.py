"""The radio headset (S107 batch 51), not lootable: `headset`. 0.22 x 0.29 x 0.27 m.

Its origin is at its own bottom: the room lifts it onto a desk in the radio room, resting on its stand. A heavy
base with a back post and a top peg carries the headset by its headband: padded band over the top, a closed ear
cup at each side with its inner pad, and a boom microphone curving forward from the right cup to its capsule
in front of the mouth, the cable trailing from the left cup down to the base."""
import common as c
from common import kit

W, H, D = 0.22, 0.29, 0.27
HW, BACK, FRONT = W / 2, -D / 2, D / 2
CUP_Y, CUP_R = 0.145, 0.047


def stand(p):
    p.add("body", c.box(-0.090, 0.090, 0.0, 0.018, -0.085, 0.085, slot="plastic", bev=0.004, seg=1))
    p.add("body", c.box(-0.072, 0.072, 0.018, 0.023, -0.068, 0.068, slot="fabric", bev=0.002, seg=1))
    # the back post, its collar, and the peg the headband hangs on
    p.add("body", kit.cyl(0.009, 0.018, 0.238, (0.0, -0.055), "y", 12, slot="metal", bev=0.001))
    p.add("body", kit.lathe([(0.018, 0.020), (0.030, 0.021), (0.042, 0.013)], (0.0, 0.0, -0.055), "y", 16,
                            slot="plastic", bev=0))
    peg = [(0.0, 0.230, -0.055), (0.0, 0.254, -0.028), (0.0, 0.261, 0.008)]
    p.add("body", c.tube(peg, 0.007, 8, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.011, 0.252, 0.268, (0.0, 0.012), "y", 10, slot="plastic", bev=0.001))


def cups(p):
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.062, s * 0.100))          # the closed outer cup
        p.add("body", kit.cyl(CUP_R, x0, x1, (CUP_Y, 0.0), "x", 24, slot="plastic", bev=0.002))
        xa, xb = sorted((s * 0.100, s * 0.106))          # the outer cap
        p.add("body", kit.cyl(0.029, xa, xb, (CUP_Y, 0.0), "x", 20, slot="metal", bev=0.001))
        xc, xd = sorted((s * 0.052, s * 0.064))          # the ear pad, facing inwards
        p.add("body", kit.cyl(0.039, xc, xd, (CUP_Y, 0.0), "x", 20, slot="fabric", bev=0.002))
        xe, xf = sorted((s * 0.050, s * 0.053))          # the dark speaker cloth behind the pad
        p.add("body", kit.cyl(0.021, xe, xf, (CUP_Y, 0.0), "x", 16, slot="plastic", bev=0))


def band_and_boom(p):
    arc = [(-0.078, 0.182, 0.0), (-0.073, 0.224, 0.0), (-0.052, 0.257, 0.0), (-0.022, 0.272, 0.0),
           (0.0, 0.276, 0.0), (0.022, 0.272, 0.0), (0.052, 0.257, 0.0), (0.073, 0.224, 0.0), (0.078, 0.182, 0.0)]
    p.add("body", c.tube(arc, 0.009, 8, closed=False, slot="plastic"))
    cushion = [(-0.042, 0.265, 0.0), (-0.020, 0.274, 0.0), (0.0, 0.277, 0.0), (0.020, 0.274, 0.0),
               (0.042, 0.265, 0.0)]
    p.add("body", c.tube(cushion, 0.0135, 8, closed=False, slot="fabric"))
    # the boom from the right cup, forward and in towards the mouth, with its capsule at the tip
    boom = [(0.083, 0.117, 0.028), (0.096, 0.097, 0.074), (0.078, 0.086, 0.108), (0.038, 0.089, 0.120),
            (0.008, 0.096, 0.115)]
    p.add("body", c.tube(boom, 0.005, 6, closed=False, slot="plastic"))
    p.add("body", kit.cyl(0.0105, -0.006, 0.014, (0.096, 0.115), "x", 12, slot="plastic", bev=0.001))
    p.add("body", kit.cyl(0.013, -0.020, -0.004, (0.096, 0.115), "x", 12, slot="fabric", bev=0.001))
    # the cable out of the left cup, down to the foot of the stand
    cable = [(-0.082, 0.102, -0.020), (-0.092, 0.052, -0.052), (-0.062, 0.026, -0.082), (-0.010, 0.020, -0.092)]
    p.add("body", c.tube(cable, 0.0035, 6, closed=False, slot="plastic"))


def headset():
    p = c.Prop("headset", "headset")
    stand(p)
    cups(p)
    band_and_boom(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.40)
    p.anchors["interact"] = (0.0, 0.10, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"headset": headset}
