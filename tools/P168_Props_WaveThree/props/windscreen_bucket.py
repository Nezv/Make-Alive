"""The forecourt windscreen station (P373 batch 65), not lootable: `windscreen_bucket`. 0.37 x 1.30 x 0.46 m.

A post on a weighted base with a ring holding the water bucket, the squeegee standing in it (sponge and rubber
blade), a paper towel dispenser at hand height with a towel hanging out, and a little sign on top."""
import common as c
from common import kit

BZ = 0.070      # the bucket's axis, in front of the post
BY = 0.480      # its bottom


def stand(p):
    p.add("body", c.box(-0.180, 0.180, 0.0, 0.035, -0.210, 0.210, slot="metal", bev=0.012))
    p.add("body", c.box(-0.022, 0.022, 0.035, 1.150, -0.140, -0.096, slot="metal", bev=0.006))
    for y in (BY - 0.006, BY + 0.190):
        p.add("body", c.tube([(x, y, z) for x, z in kit.ellipse(0.150 if y > BY else 0.128,
                                                                 0.150 if y > BY else 0.128, 24, 0.0, BZ)],
                             0.008, 6, slot="metal"))
        p.add("body", c.box(-0.020, 0.020, y - 0.008, y + 0.008, -0.100, BZ - (0.142 if y > BY else 0.120),
                            slot="metal", bev=0.002, seg=1))
    for x in (-0.085, 0.085):
        p.add("body", c.tube([(x, BY - 0.010, BZ - 0.095), (x, BY - 0.010, BZ + 0.095)], 0.006, 6, closed=False,
                             slot="metal"))


def bucket(p):
    prof = [(0.000, 0.108), (0.008, 0.115), (0.215, 0.142), (0.232, 0.150), (0.240, 0.143), (0.232, 0.136),
            (0.015, 0.108), (0.015, 0.0)]
    p.add("body", kit.lathe([(0.0, 0.0)] + prof, (0, BY, BZ), "y", 24, slot="plastic", bev=0))
    p.add("body", kit.cyl(0.130, BY + 0.165, BY + 0.168, (0.0, BZ), "y", 24, slot="enamel", bev=0))
    p.add("body", c.tube([(-0.150, BY + 0.215, BZ), (-0.165, BY + 0.150, BZ + 0.060), (-0.085, BY + 0.085, BZ + 0.142),
                          (0.085, BY + 0.085, BZ + 0.142), (0.165, BY + 0.150, BZ + 0.060), (0.150, BY + 0.215, BZ)],
                         0.0045, 6, closed=False, slot="metal"))


def squeegee(p):
    bot, top = (-0.030, BY + 0.150, BZ + 0.010), (0.130, BY + 0.580, BZ + 0.050)
    p.add("body", c.tube([bot, top], 0.012, 10, closed=False, slot="wood"))
    grip = [tuple(a + (b - a) * t for a, b in zip(bot, top)) for t in (0.82, 1.02)]
    p.add("body", c.tube(grip, 0.017, 10, closed=False, slot="fabric"))
    head = [c.box(-0.110, 0.050, BY + 0.150, BY + 0.190, BZ - 0.022, BZ + 0.042, slot="fabric", bev=0.012),
            c.box(-0.110, 0.050, BY + 0.190, BY + 0.212, BZ - 0.004, BZ + 0.024, slot="metal", bev=0.003, seg=1),
            c.box(-0.115, 0.055, BY + 0.212, BY + 0.234, BZ + 0.007, BZ + 0.013, slot="plastic", bev=0)]
    for q in head:
        q.rot("Z", -0.34, (-0.030, BY + 0.175, BZ + 0.010))
    p.add("body", *head)


def dispenser(p):
    p.add("body", c.box(-0.140, 0.140, 0.860, 1.110, -0.096, 0.020, slot="enamel", bev=0.016))
    p.add("body", c.box(-0.100, 0.100, 0.884, 0.900, 0.018, 0.023, slot="plastic", bev=0))
    p.add("body", c.box(-0.085, 0.085, 0.960, 1.070, 0.019, 0.023, slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(-0.070, 0.070, 1.015, 1.050, 0.022, 0.025, slot="paper", bev=0))
    p.add("body", c.box(-0.070, 0.030, 0.978, 0.992, 0.022, 0.025, slot="paper", bev=0))
    # the next towel hanging out
    p.add("body", kit.prism([(0.022, 0.892), (0.030, 0.892), (0.046, 0.820), (0.040, 0.770), (0.036, 0.771),
                             (0.041, 0.820)], -0.080, 0.080, slot="paper", bev=0))
    # sign on top
    p.add("body", c.box(-0.016, 0.016, 1.110, 1.170, -0.130, -0.104, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-0.150, 0.150, 1.160, 1.300, -0.132, -0.112, slot="plastic", bev=0.006))
    p.add("body", c.box(-0.120, 0.120, 1.235, 1.272, -0.113, -0.109, slot="paper", bev=0))
    p.add("body", c.box(-0.120, 0.050, 1.190, 1.212, -0.113, -0.109, slot="paper", bev=0))


def windscreen_bucket():
    p = c.Prop("windscreen_bucket", "windscreen_bucket")
    stand(p)
    bucket(p)
    squeegee(p)
    dispenser(p)
    p.anchors["front"] = (0.0, 0.0, 0.230 + 0.55)
    p.anchors["interact"] = (0.0, 0.85, 0.230)
    p.col = [(-0.185, 0.185, 0.0, 0.720, -0.230, 0.230), (-0.155, 0.155, 0.720, 1.300, -0.140, 0.060)]
    return p


BUILDERS = {"windscreen_bucket": windscreen_bucket}
