"""The work stool (S107 batch 45), not lootable: `work_stool`. 0.44 x 0.64 x 0.44 m.

Free standing in the military workshop: a round padded seat at bench height
on a steel stool frame, its underside disc and height lever clear, a short
centre column splaying into four round tube legs with plastic feet, and a
footrest ring joining the legs low down. Taller, round-seated and tubular,
unlike the low turned wooden `stool` and the square-legged `bar_stool`."""
import math

import common as c
from common import kit

W, H, D = 0.44, 0.64, 0.44
HW, BACK, FRONT = W / 2, -D / 2, D / 2
LEG_TOP, LEG_BOT = 0.045, 0.185       # leg centre radius at the column foot and at the floor


def leg(p, a):
    top = (LEG_TOP * math.cos(a), LEG_TOP * math.sin(a))
    bot = (LEG_BOT * math.cos(a), LEG_BOT * math.sin(a))

    def ring(centre, r, y, n=8):
        return [(centre[0] + r * math.cos(2 * math.pi * k / n), y, centre[1] + r * math.sin(2 * math.pi * k / n))
                for k in range(n)]

    mid = (bot[0] + (top[0] - bot[0]) * 0.52, bot[1] + (top[1] - bot[1]) * 0.52)
    rings = [ring(bot, 0.015, 0.018), ring(mid, 0.016, 0.105), ring(top, 0.017, 0.185)]
    p.add("body", c.loft(rings, "metal", 0.0005, 1))
    # the plastic glide foot under each leg
    p.add("body", kit.lathe([(0.0, 0.0), (0.0, 0.026), (0.007, 0.028), (0.020, 0.020)],
                            (bot[0], 0, bot[1]), "y", 12, slot="plastic", bev=0))


def work_stool():
    p = c.Prop("work_stool", "work_stool")
    # the padded round seat: domed top, rolled edge, metal underside disc below it
    p.add("body", kit.lathe([(0.565, 0.0), (0.565, 0.150), (0.578, 0.190), (0.600, 0.200),
                             (0.622, 0.188), (H - 0.004, 0.130), (H - 0.002, 0.0)], (0, 0, 0), "y", 28,
                            slot="fabric", bev=0))
    seam = [(0.196 * math.cos(2 * math.pi * i / 24), 0.600, 0.196 * math.sin(2 * math.pi * i / 24))
            for i in range(24)]
    p.add("body", c.tube(seam, 0.0045, 6, closed=True, slot="plastic"))
    p.add("body", kit.cyl(0.145, 0.525, 0.568, (0.0, 0.0), "y", 24, slot="metal", bev=0.002))
    # the height lever under the seat's right side, knob at its end
    lever = c.box(0.080, 0.205, 0.520, 0.532, -0.006, 0.006, slot="metal", bev=0.002, seg=1)
    p.add("body", lever.rot("Z", -0.16, (0.080, 0.526, 0.0)))
    p.add("body", kit.cyl(0.014, 0.185, 0.215, (0.502, 0.0), "x", 12, slot="plastic", bev=0.001))
    # the centre column down to the leg splay, with a collar ring at its foot
    p.add("body", kit.cyl(0.034, 0.180, 0.530, (0.0, 0.0), "y", 16, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.055, 0.165, 0.200, (0.0, 0.0), "y", 16, slot="plastic", bev=0.002))
    for i in range(4):
        leg(p, math.radians(45 + 90 * i))
    # the footrest ring joining the legs
    ring_pts = [(0.121 * math.cos(2 * math.pi * i / 24), 0.095, 0.121 * math.sin(2 * math.pi * i / 24))
                for i in range(24)]
    p.add("body", c.tube(ring_pts, 0.011, 8, closed=True, slot="metal"))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.45)
    p.anchors["interact"] = (0.0, H, 0.0)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"work_stool": work_stool}
