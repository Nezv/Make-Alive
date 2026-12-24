"""A rubber wheel stop for a parking bay (P373 batch 65), not lootable: `wheel_stop`. 1.80 x 0.10 x 0.15 m.

It lies on the floor of a bay: a long chamfered block with sloped ends, pairs of pale reflective strips on both
sloping faces and two recessed anchor bolts."""
import common as c
from common import kit

L, H, D = 1.80, 0.100, 0.150


def block(p):
    sec = [(-0.075, 0.0), (0.075, 0.0), (0.075, 0.022, 0.008), (0.040, H, 0.014), (-0.040, H, 0.014),
           (-0.075, 0.022, 0.008)]
    body = kit.prism(sec, -L / 2, L / 2, slot="plastic", bev=0.006, seg=2)
    # the ends slope in; the bolt holes are sunk into the top
    for s in (-1, 1):
        wedge = c.box(-0.2, 0.2, -0.1, 0.1, -0.2, 0.2, slot="plastic", bev=0)
        wedge.rot("Z", s * 0.60).move(x=s * (L / 2 + 0.165), y=0.170)
        body.cut(wedge)
        body.cut(kit.cyl(0.026, H - 0.024, H + 0.05, (s * 0.550, 0.0), "y", 16, slot="plastic", bev=0))
    p.add("body", body)
    for s in (-1, 1):
        p.add("body", kit.cyl(0.019, H - 0.024, H - 0.019, (s * 0.550, 0.0), "y", 14, slot="metal", bev=0))
        p.add("body", kit.cyl(0.011, H - 0.019, H - 0.008, (s * 0.550, 0.0), "y", 6, slot="metal", bev=0.001))
    # reflective strips lying on both slopes
    for sz in (-1, 1):
        for x in (-0.760, -0.400, -0.260, 0.260, 0.400, 0.760):
            sec = [(sz * 0.0725, 0.031), (sz * 0.0455, 0.0912), (sz * 0.0485, 0.0925), (sz * 0.0755, 0.0323)]
            p.add("body", kit.prism(sec, x - 0.045, x + 0.045, slot="paper", bev=0))


def wheel_stop():
    p = c.Prop("wheel_stop", "wheel_stop")
    block(p)
    p.anchors["front"] = (0.0, 0.0, D / 2 + 0.50)
    p.anchors["interact"] = (0.0, H, D / 2)
    p.col = [(-L / 2, L / 2, 0.0, H, -0.077, 0.077)]
    return p


BUILDERS = {"wheel_stop": wheel_stop}
