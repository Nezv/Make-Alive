"""The box office booth (P373 batch 63), not lootable: `ticket_booth`. 1.60 x 2.55 x 1.40 m.

A free-standing kiosk the clerk can be walked into from its left side: panelled walls to counter height, glazed-bar
window frames above (no glass), a front counter with the cash tray and a round speaking disc on its bar, a counter and
stool inside, and a roof with a marquee sign ringed by bulbs."""
import common as c
from common import kit

W, H, D = 1.60, 2.55, 1.40
HW, BACK, FRONT = W / 2, -D / 2, D / 2
X, ZF, ZB = 0.700, 0.500, -0.620        # the walls' outer faces
T = 0.060
CY = 1.050                              # the counter


def panel_z(p, x0, x1, y0, y1, z, s):
    """A raised panel on a face looking along z (s = 1 front, -1 back)."""
    f = c.frame_loft(x0, x1, y0, y1, [(0.0, 0.0), (0.0, 0.012), (0.018, 0.018), (0.036, 0.004), (0.036, 0.0)],
                     slot="metal")
    if s < 0:
        f.rot("Y", 3.14159265, ((x0 + x1) / 2, 0, 0))
    p.add("body", f.move(0, 0, z))


def panel_x(p, z0, z1, y0, y1, x, s):
    w = z1 - z0
    f = c.frame_loft(-w / 2, w / 2, y0, y1, [(0.0, 0.0), (0.0, 0.012), (0.018, 0.018), (0.036, 0.004), (0.036, 0.0)],
                     slot="metal")
    f.rot("Y", 1.5707963 * s)
    p.add("body", f.move(x, 0, (z0 + z1) / 2))


def walls(p):
    # plinth round three sides, open at the left door
    for x0, x1, z0, z1 in ((-X - 0.02, X + 0.02, ZF - T, ZF + 0.02), (-X - 0.02, X + 0.02, ZB - 0.02, ZB + T),
                           (X - T, X + 0.02, ZB + T, ZF - T)):
        p.add("body", c.box(x0, x1, 0.0, 0.120, z0, z1, slot="wood", bev=0.010))
    # lower walls
    p.add("body", c.box(-X, X, 0.120, CY, ZF - T, ZF, slot="enamel", bev=0.004))
    p.add("body", c.box(-X, X, 0.120, CY, ZB, ZB + T, slot="enamel", bev=0.004))
    p.add("body", c.box(X - T, X, 0.120, CY, ZB + T, ZF - T, slot="enamel", bev=0.004))
    for x0, x1 in ((-0.640, -0.230), (-0.190, 0.190), (0.230, 0.640)):
        panel_z(p, x0, x1, 0.200, 0.900, ZF, 1)
        panel_z(p, x0, x1, 0.200, 0.900, ZB, -1)
    for z0, z1 in ((ZB + 0.08, -0.080), (-0.040, ZF - 0.08)):
        panel_x(p, z0, z1, 0.200, 0.900, X, 1)
    # posts and the head rail
    for x in (-X + T / 2, X - T / 2):
        for z in (ZB + T / 2, ZF - T / 2):
            p.add("body", c.box(x - 0.036, x + 0.036, 0.120, 2.100, z - 0.036, z + 0.036, slot="wood", bev=0.008,
                                seg=1))
    for x0, x1, z0, z1 in ((-X, X, ZF - T, ZF), (-X, X, ZB, ZB + T), (X - T, X, ZB + T, ZF - T),
                           (-X, -X + T, ZB + T, ZF - T)):
        p.add("body", c.box(x0, x1, 2.000, 2.120, z0, z1, slot="wood", bev=0.006, seg=1))
    # window bars: front, back and right
    for z in (ZF - T / 2, ZB + T / 2):
        for x in (-0.230, 0.230):
            p.add("body", c.box(x - 0.018, x + 0.018, CY, 2.000, z - 0.018, z + 0.018, slot="metal", bev=0.004, seg=1))
        p.add("body", c.box(-X + T, X - T, 1.720, 1.750, z - 0.014, z + 0.014, slot="metal", bev=0.003, seg=1))
        p.add("body", c.box(-X + T, X - T, CY, CY + 0.030, z - 0.020, z + 0.020, slot="metal", bev=0.003, seg=1))
    x = X - T / 2
    p.add("body", c.box(x - 0.018, x + 0.018, CY, 2.000, -0.078, -0.042, slot="metal", bev=0.004, seg=1))
    p.add("body", c.box(x - 0.014, x + 0.014, 1.720, 1.750, ZB + T, ZF - T, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(x - 0.020, x + 0.020, CY, CY + 0.030, ZB + T, ZF - T, slot="metal", bev=0.003, seg=1))


def counter(p):
    # outside ledge with brackets, inside desk
    p.add("body", c.box(-0.660, 0.660, CY - 0.035, CY + 0.012, ZF - 0.050, ZF + 0.150, slot="wood", bev=0.010))
    for x in (-0.560, 0.560):
        p.add("body", kit.prism([(ZF, CY - 0.035), (ZF + 0.120, CY - 0.035), (ZF, CY - 0.210)], x - 0.015,
                                x + 0.015, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-0.640, 0.640, CY - 0.100, CY - 0.060, ZF - 0.380, ZF - T, slot="wood", bev=0.006, seg=1))
    # the ticket tray sunk in the ledge and a ticket strip
    p.add("body", c.frame_loft(-0.130, 0.130, -0.075, 0.075, [(0.0, 0.0), (0.0, 0.010), (0.012, 0.012),
                                                             (0.022, 0.002), (0.022, 0.0)], slot="metal")
          .rot_x(-1.5707963).move(0, CY + 0.012, ZF + 0.060))
    p.add("body", c.box(-0.050, 0.070, CY + 0.012, CY + 0.016, ZF + 0.040, ZF + 0.085, slot="paper", bev=0))
    # the speaking disc in the front window
    y, z = 1.430, ZF - T / 2
    p.add("body", c.box(-0.230, 0.230, y - 0.012, y + 0.012, z - 0.012, z + 0.012, slot="metal", bev=0.002, seg=1))
    p.add("body", kit.lathe([(z - 0.018, 0.090), (z - 0.018, 0.115), (z + 0.018, 0.115), (z + 0.018, 0.090)],
                            (0, y, 0), "z", 24, closed=True, slot="metal", bev=0.004))
    p.add("body", kit.cyl(0.092, z - 0.006, z + 0.006, (0, y), "z", 24, slot="metal", bev=0))
    for i in range(-2, 3):
        for j in range(-2, 3):
            if i * i + j * j <= 5:
                p.add("body", c.disc((i * 0.030, y + j * 0.030, z + 0.007), "+z", 0.009, 8, "plastic"))
    # a "prices" card hung inside the top light and the clerk's stool and till
    p.add("body", c.box(-0.170, 0.170, 1.780, 1.960, ZF - 0.040, ZF - 0.030, slot="paper", bev=0.002, seg=1))
    for k, w in enumerate((0.120, 0.090, 0.110, 0.070)):
        p.add("body", c.box(-0.130, -0.130 + w * 2, 1.930 - k * 0.038, 1.945 - k * 0.038, ZF - 0.030, ZF - 0.027,
                            slot="plastic", bev=0))
    p.add("body", c.box(-0.500, -0.160, CY - 0.060, CY + 0.020, ZF - 0.330, ZF - 0.090, slot="plastic", bev=0.012))
    p.add("body", c.box(-0.470, -0.190, CY + 0.020, CY + 0.140, ZF - 0.220, ZF - 0.110, slot="metal", bev=0.015))
    sx, sz = 0.200, -0.250
    p.add("body", kit.cyl(0.160, 0.640, 0.700, (sx, sz), "y", 18, slot="fabric", bev=0.015))
    p.add("body", kit.cyl(0.025, 0.030, 0.640, (sx, sz), "y", 10, slot="metal", bev=0.002))
    p.add("body", kit.cyl(0.170, 0.0, 0.030, (sx, sz), "y", 18, slot="metal", bev=0.006))


def roof(p):
    p.add("body", c.box(-X - 0.070, X + 0.070, 2.120, 2.170, ZB - 0.060, ZF + 0.120, slot="wood", bev=0.014))
    p.add("body", c.box(-X - 0.030, X + 0.030, 2.170, 2.230, ZB - 0.020, ZF + 0.060, slot="metal", bev=0.012))
    # the marquee: a sign box with a rounded head, a blank title of seven bars and bulbs round it
    head = [(-0.640, 2.230), (0.640, 2.230), (0.640, 2.440, 0.04), (0.300, 2.450), (0.180, 2.545, 0.08),
            (-0.180, 2.545, 0.08), (-0.300, 2.450), (-0.640, 2.440, 0.04)]
    z = ZF
    p.add("body", kit.section(head, z - 0.090, z, slot="enamel", bev=0.010, seg=1))
    p.add("body", c.box(-0.560, 0.560, 2.275, 2.400, z, z + 0.008, slot="plastic", bev=0.003, seg=1))
    for i, w in enumerate((0.085, 0.085, 0.040, 0.085, 0.085, 0.085, 0.085)):
        x = -0.420 + 0.140 * i
        p.add("body", c.box(x - w / 2, x + w / 2, 2.300, 2.375, z + 0.008, z + 0.016, slot="paper", bev=0.003, seg=1))
    bulbs = [(-0.605 + 0.110 * i, y) for i in range(12) for y in (2.252, 2.424)]
    bulbs += [(s * 0.605, 2.338) for s in (-1, 1)] + [(-0.11, 2.490), (0.0, 2.505), (0.11, 2.490)]
    for x, y in bulbs:
        p.add("body", kit.lathe([(z, 0.020), (z + 0.012, 0.018), (z + 0.026, 0.0)], (x, y, 0), "z", 8, slot="paper",
                                bev=0))


def ticket_booth():
    p = c.Prop("ticket_booth", "ticket_booth")
    walls(p)
    counter(p)
    roof(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.6)
    p.anchors["interact"] = (0.0, CY, FRONT)
    p.col = [(-X - 0.02, X + 0.02, 0.0, CY, ZF - T, ZF + 0.15), (-X - 0.02, X + 0.02, 0.0, 2.12, ZB - 0.02, ZB + T),
             (X - T, X + 0.02, 0.0, 2.12, ZB + T, ZF - T), (-X, X, CY, 2.12, ZF - T, ZF),
             (-HW, HW, 2.12, H, BACK, FRONT)]
    return p


BUILDERS = {"ticket_booth": ticket_booth}
