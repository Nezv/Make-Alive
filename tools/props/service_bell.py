"""The service bell (S107 batch 58), not lootable: `service_bell`. 0.12 x 0.09 x 0.12 m.

The counter call bell for the burger bar, standing on the counter (the origin is on the counter under it): a round
chrome dome on a low black base with a rolled rim, a plunger button on top with its stem and a tiny rubber ring,
and a small round reflecting disc on the dome's front (no lettering)."""
import common as c
from common import kit

W, H, D = 0.12, 0.09, 0.12
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def service_bell():
    p = c.Prop("service_bell", "service_bell")
    # the base: a flat disc with a rolled rim and a rubber underside
    p.add("body", kit.lathe([(0.0, 0.0), (0.0, 0.052), (0.003, 0.058), (0.010, 0.058), (0.014, 0.052), (0.014, 0.0)],
                            (0.0, 0.0, 0.0), "y", 24, slot="plastic", bev=0))
    # the dome, a low half-sphere with a thick wall
    p.add("body", kit.lathe([(0.014, 0.054), (0.020, 0.052), (0.034, 0.046), (0.048, 0.036), (0.058, 0.022),
                             (0.064, 0.0)], (0.0, 0.0, 0.0), "y", 24, slot="metal", bev=0))
    # the plunger: a stem, a ring and a domed button
    p.add("body", kit.cyl(0.006, 0.064, 0.074, (0.0, 0.0), "y", 10, slot="metal", bev=0))
    p.add("body", kit.lathe([(0.072, 0.014), (0.076, 0.018), (0.084, 0.016), (0.088, 0.010), (0.090, 0.0)],
                            (0.0, 0.0, 0.0), "y", 14, slot="metal", bev=0))
    p.add("body", kit.lathe([(0.064, 0.0), (0.064, 0.012), (0.067, 0.012), (0.069, 0.0)], (0.0, 0.0, 0.0), "y", 12,
                            slot="plastic", bev=0))
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.4)
    p.anchors["interact"] = (0.0, 0.06, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"service_bell": service_bell}
