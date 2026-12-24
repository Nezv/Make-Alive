"""The workshop pump oil can (P373 batch 65), not lootable: `oil_can`. 0.38 x 0.23 x 0.11 m, hand sized.

A pressed steel body with its rolled seams, a screwed domed top, the long bent spout with a brass-like tip and the
pistol trigger of the pump behind it. The spout points to the right."""
import common as c
from common import kit

X = -0.075      # the body's axis


def body(p):
    prof = [(0.000, 0.046), (0.004, 0.053), (0.012, 0.053), (0.016, 0.050), (0.052, 0.050), (0.056, 0.0525),
            (0.060, 0.050), (0.112, 0.050), (0.116, 0.053), (0.124, 0.052), (0.140, 0.038), (0.148, 0.022),
            (0.150, 0.022)]
    p.add("body", kit.lathe(prof, (X, 0, 0), "y", 20, slot="metal", bev=0))
    p.add("body", kit.cyl(0.0508, 0.068, 0.104, (X, 0.0), "y", 20, slot="paper", bev=0))
    p.add("body", kit.cyl(0.0512, 0.080, 0.090, (X, 0.0), "y", 20, slot="plastic", bev=0))
    # collar, pump head and cap
    p.add("body", kit.lathe([(0.148, 0.024), (0.168, 0.024), (0.172, 0.018), (0.190, 0.016), (0.196, 0.008),
                             (0.196, 0.0)], (X, 0, 0), "y", 8, slot="metal", bev=0.0012))


def spout_trigger(p):
    p.add("body", c.tube([(X + 0.012, 0.176, 0.0), (X + 0.060, 0.184, 0.0), (X + 0.105, 0.200, 0.0),
                          (X + 0.175, 0.219, 0.0), (X + 0.225, 0.222, 0.0)], 0.0055, 8, closed=False, slot="metal"))
    p.add("body", kit.lathe([(X + 0.218, 0.008), (X + 0.240, 0.006), (X + 0.262, 0.0025)], (0, 0.222, 0), "x", 10,
                            slot="wood", bev=0))
    p.add("body", kit.lathe([(X + 0.010, 0.010), (X + 0.028, 0.008)], (0, 0.177, 0), "x", 10, slot="wood", bev=0))
    # the fixed grip and the trigger behind
    p.add("body", c.tube([(X - 0.010, 0.182, 0.0), (X - 0.060, 0.180, 0.0), (X - 0.076, 0.150, 0.0),
                          (X - 0.082, 0.100, 0.0)], 0.0065, 8, closed=False, slot="plastic"))
    p.add("body", c.tube([(X - 0.012, 0.172, 0.0), (X - 0.044, 0.158, 0.0), (X - 0.056, 0.120, 0.0),
                          (X - 0.058, 0.096, 0.0)], 0.0045, 8, closed=False, slot="metal"))


def oil_can():
    p = c.Prop("oil_can", "oil_can")
    body(p)
    spout_trigger(p)
    p.anchors["front"] = (0.0, 0.0, 0.053 + 0.50)
    p.anchors["interact"] = (0.0, 0.12, 0.053)
    p.col = [(-0.190, 0.190, 0.0, 0.232, -0.054, 0.054)]
    return p


BUILDERS = {"oil_can": oil_can}
