"""The queue post (S107 batch 57), not lootable: `queue_stanchion`. 0.36 x 0.96 x 0.36 m.

A crowd-control post for the pizzeria's entry: a weighted round base, a chrome column with a ring and a cap, a belt
cassette head with its strap pulled out and clipped back to the post's side, drooping a hand's width."""
import common as c
from common import kit

W, H, D = 0.36, 0.96, 0.36
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def post(p):
    p.add("body", kit.lathe([(0.0, 0.0), (0.0, 0.170), (0.012, 0.175), (0.028, 0.170), (0.036, 0.095), (0.040, 0.050)],
                            (0.0, 0.0, 0.0), "y", 28, slot="metal", bev=0))
    p.add("body", kit.cyl(0.0275, 0.040, 0.78, (0.0, 0.0), "y", 18, slot="metal", bev=0))
    for y in (0.045, 0.74):                                  # rings round the column
        p.add("body", kit.lathe([(y, 0.036), (y + 0.014, 0.036)], (0.0, 0.0, 0.0), "y", 18, slot="metal", bev=0))
    # the cassette head the strap comes out of, a flat slot on the front
    p.add("body", kit.lathe([(0.78, 0.0), (0.78, 0.045), (0.80, 0.052), (0.88, 0.052), (0.90, 0.045), (0.93, 0.040),
                             (0.95, 0.020), (0.96, 0.0)], (0.0, 0.0, 0.0), "y", 22, slot="metal", bev=0))
    p.add("body", c.box(-0.060, 0.060, 0.835, 0.870, 0.030, 0.056, slot="plastic", bev=0.002, seg=1))


def belt(p):
    # the strap runs out of the slot, hangs in a fold and its clip hooks into the post's side receiver
    pts = [(0.0, 0.852, 0.052), (0.0, 0.852, 0.140), (0.015, 0.700, 0.150), (0.060, 0.560, 0.120), (0.095, 0.450, 0.040)]
    p.add("body", c.tube(pts, 0.016, 6, closed=False, slot="fabric"))
    p.add("body", c.box(0.060, 0.130, 0.430, 0.470, 0.000, 0.036, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(0.040, 0.062, 0.420, 0.480, -0.004, 0.044, slot="plastic", bev=0.003, seg=1))


def queue_stanchion():
    p = c.Prop("queue_stanchion", "queue_stanchion")
    post(p)
    belt(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, 0.8, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"queue_stanchion": queue_stanchion}
