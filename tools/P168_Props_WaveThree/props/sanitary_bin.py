"""The sanitary bin (S107 batch 48), not lootable: `sanitary_bin`. 0.36 x 0.54 x 0.48 m.

Floor standing against the wall in the girls' toilet cubicle area, flat backed: a tall narrow enamel cabinet
deeper than it is wide, its front sloping back at the top to a lid with a dark swing flap let into the slope, a
foot pedal bar low on the front, recessed side handles and small feet. The deep rectangular body and top flap
set it apart from the round `pedal_bin`."""
import common as c
from common import kit

W, H, D = 0.36, 0.54, 0.48
HW, BACK, FRONT = W / 2, -D / 2, D / 2
FACE = FRONT - 0.030              # the upright front face
SLOPE_Y = 0.360                   # where the front starts sloping back
TOP_Z = 0.150                     # the slope's top edge, in z
LID0 = H - 0.014                  # underside of the lid tiles
FACE_X = HW - 0.018


def body(p):
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.add("body", c.box(sx * 0.130 - 0.022, sx * 0.130 + 0.022, 0.0, 0.028,
                                sz * 0.150 - 0.022, sz * 0.150 + 0.022, slot="plastic", bev=0.003, seg=1))
    p.add("body", c.box(-FACE_X, FACE_X, 0.020, 0.065, BACK + 0.012, FACE - 0.018, slot="plastic", bev=0.003,
                        seg=1))
    p.add("body", c.box(-FACE_X, FACE_X, 0.065, LID0, BACK, BACK + 0.014, slot="enamel", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * (FACE_X - 0.014), s * FACE_X))
        for ya, yb in ((0.065, 0.290), (0.292, SLOPE_Y)):
            p.add("body", c.box(x0, x1, ya, yb, BACK, FACE, slot="enamel", bev=0.002, seg=1))
        # recessed carry handle: a dark slot standing just proud of the side
        p.add("body", c.box(min(x0, x0 + s * 0.004), max(x1, x1 + s * 0.004), 0.300, 0.330, -0.060, 0.060,
                            slot="plastic", bev=0.001, seg=1))
    # the upright front in three columns, then the sloping upper front as one prism between the lid and the slope line
    xs = (-FACE_X, -0.060, 0.060, FACE_X)
    for i in range(3):
        p.add("body", c.box(xs[i], xs[i + 1], 0.065, SLOPE_Y, FACE - 0.014, FACE, slot="enamel", bev=0.002,
                            seg=1))
    prof = [(FACE, SLOPE_Y), (TOP_Z, LID0), (BACK + 0.014, LID0), (BACK + 0.014, SLOPE_Y)]
    p.add("body", kit.prism(prof, -FACE_X, FACE_X, slot="enamel", bev=0.002, seg=1))


def lid_flap_pedal(p):
    # lid tiles over the prism top, their seams showing the prism top between them; a rolled lip at the front edge
    for i in range(3):
        x = -FACE_X + i * (2 * FACE_X) / 3
        p.add("body", c.box(x, x + 2 * FACE_X / 3 - 0.002, LID0, H, BACK + 0.014, TOP_Z + 0.004, slot="enamel",
                            bev=0.002, seg=1))
    p.add("body", kit.cyl(0.009, -FACE_X, FACE_X, (H - 0.009, TOP_Z + 0.004), "x", 10, slot="plastic",
                          bev=0.001))
    # the swing flap: a plate lying on the slope, 5 mm proud of it, from t 0.18 to 0.72 up the slope
    # slope from (FACE, SLOPE_Y) to (TOP_Z, LID0); outward normal in (z, y) is (0.947, 0.326) scaled below
    def on_slope(t, off):
        z = FACE + (TOP_Z - FACE) * t
        y = SLOPE_Y + (LID0 - SLOPE_Y) * t
        return (z + 0.947 * off, y + 0.326 * off)
    b_out, t_out = on_slope(0.18, 0.006), on_slope(0.72, 0.006)
    t_in, b_in = on_slope(0.72, -0.008), on_slope(0.18, -0.008)
    p.add("body", kit.prism([b_out, t_out, t_in, b_in], -0.105, 0.105, slot="plastic", bev=0.002, seg=1))
    # hinge knuckles along the flap's top edge, and a finger lip along its bottom edge
    zt, yt = on_slope(0.72, 0.006)
    for x in (-0.070, 0.0, 0.070):
        p.add("body", kit.cyl(0.0075, x - 0.016, x + 0.016, (yt, zt), "x", 10, slot="metal", bev=0.001))
    zb, yb = on_slope(0.18, 0.008)
    p.add("body", kit.cyl(0.006, -0.095, 0.095, (yb, zb), "x", 10, slot="plastic", bev=0.001))
    # the foot pedal: arms out of the plinth and a tread bar across the front
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.055, s * 0.075))
        p.add("body", c.box(x0, x1, 0.045, 0.075, FACE - 0.030, FRONT - 0.018, slot="metal", bev=0.003, seg=1))
    p.add("body", kit.cyl(0.012, -0.110, 0.110, (0.062, FRONT - 0.015), "x", 12, slot="plastic", bev=0.001))
    for i in range(5):
        x = -0.080 + i * 0.040
        p.add("body", c.box(x - 0.003, x + 0.003, 0.070, 0.078, FRONT - 0.022, FRONT - 0.002, slot="plastic",
                            bev=0.001, seg=1))


def sanitary_bin():
    p = c.Prop("sanitary_bin", "sanitary_bin")
    body(p)
    lid_flap_pedal(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.50)
    p.anchors["interact"] = (0.0, 0.30, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"sanitary_bin": sanitary_bin}
