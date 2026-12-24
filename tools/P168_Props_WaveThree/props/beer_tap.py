"""The countertop beer tower (P373), not lootable: `beer_tap`. 0.56 x 0.53 x 0.26 m.

Origin at its own bottom (it stands on the bar): a slotted drip tray, a flanged steel column with a cross tube,
three faucets with tall tapped handles of different make, a blank round badge over each."""
import common as c
from common import kit

W, H, D = 0.56, 0.53, 0.26
HW, BACK, FRONT = W / 2, -D / 2, D / 2


def tray(p):
    p.add("body", c.box(-0.270, 0.270, 0.0, 0.008, -0.020, 0.128, slot="metal", bev=0.002, seg=1))
    for x0, x1, z0, z1 in ((-0.270, 0.270, 0.118, 0.128), (-0.270, 0.270, -0.020, -0.010),
                           (-0.270, -0.260, -0.010, 0.118), (0.260, 0.270, -0.010, 0.118)):
        p.add("body", c.box(x0, x1, 0.008, 0.030, z0, z1, slot="metal", bev=0.002, seg=1))
    for i in range(25):
        x = -0.250 + i * 0.0208
        p.add("body", c.box(x - 0.005, x + 0.005, 0.022, 0.027, -0.012, 0.120, slot="metal", bev=0.001, seg=1))


def tower(p):
    z = -0.060
    p.add("body", kit.lathe([(0.0, 0.068), (0.010, 0.068), (0.022, 0.050), (0.032, 0.042), (0.270, 0.042),
                             (0.285, 0.050), (0.295, 0.050)], (0, 0, z), "y", 24, slot="metal", bev=0))
    for k in range(4):
        x, dz = [(0.052, 0.0), (-0.052, 0.0), (0.0, 0.052), (0.0, -0.052)][k]
        p.add("body", kit.cyl(0.006, 0.008, 0.016, (x, z + dz), "y", 8, slot="metal", bev=0))
    p.add("body", kit.lathe([(-0.232, 0.030), (-0.226, 0.040), (0.226, 0.040), (0.232, 0.030)], (0, 0.300, z), "x",
                            24, slot="metal", bev=0))
    for s in (-1, 1):
        a, b = sorted((s * 0.230, s * 0.250))
        p.add("body", kit.cyl(0.022, a, b, (0.300, z), "x", 16, slot="plastic", bev=0.003))


def tap(p, x, grip):
    y, z = 0.300, -0.060
    p.add("body", kit.cyl(0.022, z + 0.036, z + 0.052, (x, y), "z", 16, slot="metal", bev=0.002))   # collar
    p.add("body", kit.cyl(0.014, z + 0.052, z + 0.110, (x, y), "z", 16, slot="metal", bev=0.001))   # shank
    p.add("body", kit.lathe([(y - 0.020, 0.012), (y + 0.022, 0.018), (y + 0.032, 0.010)], (x, 0, z + 0.112), "y", 14,
                            slot="metal", bev=0))
    p.add("body", c.tube([(x, y - 0.014, z + 0.112), (x, y - 0.042, z + 0.122), (x, y - 0.070, z + 0.122)], 0.0085, 10,
                         closed=False, slot="metal"))
    # the handle: a chromed ferrule and a tall grip
    hz = z + 0.112
    p.add("body", kit.lathe([(y + 0.030, 0.007), (y + 0.052, 0.009), (y + 0.056, 0.013), (y + 0.068, 0.013)],
                            (x, 0, hz), "y", 12, slot="metal", bev=0))
    shapes = {
        "wood": [(0.0, 0.012), (0.030, 0.017), (0.085, 0.012), (0.135, 0.022), (0.150, 0.020), (0.160, 0.006)],
        "enamel": [(0.0, 0.014), (0.020, 0.020), (0.140, 0.026), (0.156, 0.024), (0.160, 0.010)],
        "plastic": [(0.0, 0.012), (0.110, 0.016), (0.118, 0.028), (0.146, 0.028), (0.158, 0.014)],
    }
    p.add("body", kit.lathe([(y + 0.068 + t, r) for t, r in shapes[grip]], (x, 0, hz), "y", 14, slot=grip, bev=0))


def badges(p):
    """Two blank round badges on the tube, between the faucets."""
    y, z = 0.300, -0.060
    for x in (-0.085, 0.085):
        p.add("body", kit.cyl(0.036, z + 0.036, z + 0.048, (x, y), "z", 20, slot="enamel", bev=0.002))
        p.add("body", kit.cyl(0.023, z + 0.048, z + 0.051, (x, y), "z", 16, slot="fabric", bev=0))


def beer_tap():
    p = c.Prop("beer_tap", "beer_tap")
    tray(p)
    tower(p)
    badges(p)
    for x, grip in ((-0.170, "wood"), (0.0, "enamel"), (0.170, "plastic")):
        tap(p, x, grip)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.4)
    p.anchors["interact"] = (0.0, 0.25, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"beer_tap": beer_tap}
