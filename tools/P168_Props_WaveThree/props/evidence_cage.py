"""The evidence cage (S107 batch 50), not lootable: `evidence_cage`. 1.20 x 1.90 x 0.55 m.

A tall mesh-front property cage against the evidence-room wall, flat backed:
angle frame posts and rails, welded mesh on the front door, both sides and
the top over a solid back, a kick plate low on the door, its hinges, pull
and padlock hasp, and a small pass hatch framed in the door's lower right.
Inside, three shelves carry tagged paper parcels and sealed bags seen
through the mesh. Narrower and taller than the walk-in `security_cage`,
with shelves of parcels instead of gun cases."""
import common as c
from common import kit

W, H, D = 1.20, 1.90, 0.55
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PX, PZ = 0.545, 0.235               # the corner posts' centres
POST = 0.045
Y0, Y1 = 0.090, 1.810               # mesh between the base and top frames
KICK = 0.320


def mesh_front(p, z, x0, x1, y0, y1, t=0.008):
    """Welded mesh on a face looking along z: vertical bars and sparser cross bars."""
    nx = max(2, round((x1 - x0) / 0.075))
    for i in range(nx + 1):
        x = x0 + (x1 - x0) * i / nx
        p.add("body", c.box(x - t / 2, x + t / 2, y0, y1, z - t / 2, z + t / 2,
                            slot="metal", bev=0, seg=1))
    ny = max(2, round((y1 - y0) / 0.150))
    for j in range(ny + 1):
        y = y0 + (y1 - y0) * j / ny
        # cross bars on their own plane, 7 mm in front of the verticals
        p.add("body", c.box(x0, x1, y - t / 2, y + t / 2, z + 0.003, z + 0.011,
                            slot="metal", bev=0.001, seg=1))


def mesh_side(p, x, z0, z1, y0, y1, t=0.008):
    """Welded mesh on a face looking along x."""
    nz = max(2, round((z1 - z0) / 0.075))
    for i in range(nz + 1):
        z = z0 + (z1 - z0) * i / nz
        p.add("body", c.box(x - t / 2, x + t / 2, y0, y1, z - t / 2, z + t / 2,
                            slot="metal", bev=0, seg=1))
    ny = max(2, round((y1 - y0) / 0.150))
    xi = x - (0.007 if x > 0 else -0.007)   # cross bars on their own plane, inside the verticals
    for j in range(ny + 1):
        y = y0 + (y1 - y0) * j / ny
        p.add("body", c.box(xi - t / 2, xi + t / 2, y - t / 2, y + t / 2, z0, z1,
                            slot="metal", bev=0.001, seg=1))


def frame(p):
    # plinth, corner posts, base and top frames, a solid top cap
    p.add("body", c.box(-HW, HW, 0.0, 0.045, BACK, FRONT, slot="plastic", bev=0.003, seg=1))
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * PX, sz * PZ
            p.add("body", c.box(x - POST / 2, x + POST / 2, 0.045, H - 0.045,
                                z - POST / 2, z + POST / 2, slot="metal", bev=0.002, seg=1))
    for sz in (-1, 1):
        z0, z1 = sorted((sz * PZ - POST / 2, sz * PZ + POST / 2))
        p.add("body", c.box(-PX, PX, 0.045, Y0, z0, z1, slot="metal", bev=0.002, seg=1))
        p.add("body", c.box(-PX, PX, Y1, H - 0.045, z0, z1, slot="metal", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * PX - POST / 2, s * PX + POST / 2))
        p.add("body", c.box(x0, x1, 0.045, Y0, -PZ, PZ, slot="metal", bev=0.002, seg=1))
        p.add("body", c.box(x0, x1, Y1, H - 0.045, -PZ, PZ, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, H - 0.045, H, BACK + 0.010, FRONT - 0.010,
                        slot="metal", bev=0.003, seg=1))
    # the solid back in tiles, its inner face darker
    xs = (-PX + POST / 2, -0.180, 0.180, PX - POST / 2)
    for i in range(3):
        p.add("body", c.box(xs[i], xs[i + 1] - 0.003, Y0, Y1, BACK + 0.012, BACK + 0.034,
                            slot="fabric", bev=0.001, seg=1))
        p.add("body", c.box(xs[i] + 0.003, xs[i + 1] - 0.006, Y0 + 0.020, Y1 - 0.020,
                            BACK + 0.034, BACK + 0.042, slot="plastic", bev=0.001, seg=1))


def door(p):
    # the front door in the frame: mesh above a tiled kick plate, framed stiles and rails
    z = FRONT - 0.045
    x0, x1 = -PX + POST / 2, PX - POST / 2
    mesh_front(p, z, x0, x1, Y0 + POST, Y1 - POST)
    for x in (x0, x1 - 0.040):
        p.add("body", c.box(x, x + 0.040, Y0, Y1, z - 0.010, z + 0.010, slot="metal", bev=0.002, seg=1))
    for ya, yb in ((Y0, Y0 + 0.045), (Y1 - 0.045, Y1)):
        p.add("body", c.box(x0, x1, ya, yb, z - 0.010, z + 0.010, slot="metal", bev=0.002, seg=1))
    # kick plate tiles on the door's foot, below the mesh line, on their own plane
    xs = (-PX + POST / 2, -0.180, 0.180, PX - POST / 2)
    for i in range(3):
        p.add("body", c.box(xs[i] + 0.002, xs[i + 1] - 0.002, Y0, KICK, z - 0.004, z + 0.012,
                            slot="fabric", bev=0.001, seg=1))
    # the small pass hatch framed in the door's lower right, its own hinge and latch knob
    hx0, hx1, hy0, hy1 = 0.180, 0.480, 0.420, 0.720
    p.add("body", c.box(hx0, hx1, hy0, hy1, z + 0.012, z + 0.020, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(hx0 + 0.030, hx1 - 0.030, hy0 + 0.030, hy1 - 0.030, z + 0.019, z + 0.024,
                        slot="fabric", bev=0.001, seg=1))
    p.add("body", kit.cyl(0.012, z + 0.020, z + 0.045, (hx1 - 0.060, (hy0 + hy1) / 2), "z", 12,
                          slot="plastic", bev=0.001))
    # hinges on the left stile, a pull and the padlock hasp on the right
    for y in (0.500, 1.050, 1.600):
        p.add("body", kit.cyl(0.015, y - 0.060, y + 0.060, (x0 - 0.008, z), "y", 12,
                              slot="metal", bev=0.001))
    hx = x1 - 0.070
    for y in (0.980, 1.130):
        p.add("body", kit.cyl(0.008, z + 0.010, z + 0.035, (hx, y), "z", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.010, 0.970, 1.140, (hx, z + 0.033), "y", 12, slot="metal", bev=0.001))
    p.add("body", c.box(x1 - 0.080, x1 + 0.015, 1.008, 1.055, z + 0.010, z + 0.018,
                        slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(x1 - 0.035, x1 - 0.002, 0.935, 1.000, z + 0.016, z + 0.038,
                        slot="metal", bev=0.002, seg=1))


def shelves(p):
    # three enamel shelves with tagged paper parcels and sealed bags inside
    for y in (0.620, 1.180, 1.620):
        p.add("body", c.box(-PX + 0.060, PX - 0.060, y - 0.018, y, BACK + 0.050, FRONT - 0.130,
                            slot="enamel", bev=0.001, seg=1))
    parcels = ((-0.380, 0.620, "paper"), (-0.120, 0.620, "fabric"), (0.180, 0.620, "paper"),
               (-0.300, 1.180, "paper"), (0.040, 1.180, "enamel"), (0.330, 1.180, "paper"),
               (-0.340, 1.620, "fabric"), (0.060, 1.620, "paper"))
    for i, (cx, y, slot) in enumerate(parcels):
        w, h, d = 0.200 + 0.020 * (i % 3), 0.150 + 0.025 * (i % 2), 0.220
        p.add("body", c.box(cx - w / 2, cx + w / 2, y, y + h, -0.100, -0.100 + d,
                            slot=slot, bev=0.004, seg=1))
        # string cross and a blank tag on the front face
        p.add("body", c.box(cx - 0.006, cx + 0.006, y, y + h, -0.100 + d - 0.001, -0.100 + d + 0.003,
                            slot="plastic", bev=0.001, seg=1))
        p.add("body", c.box(cx - w / 2 + 0.020, cx + w / 2 - 0.020, y + h - 0.015, y + h,
                            -0.100 + d - 0.001, -0.100 + d + 0.003, slot="plastic", bev=0.001, seg=1))
        p.add("body", c.box(cx + 0.030, cx + 0.075, y + h * 0.45, y + h * 0.65,
                            -0.100 + d + 0.002, -0.100 + d + 0.005, slot="enamel", bev=0.001, seg=1))


def evidence_cage():
    p = c.Prop("evidence_cage", "evidence_cage")
    frame(p)
    # side mesh above the kick line, on planes inside the posts
    for s in (-1, 1):
        mesh_side(p, s * (PX - POST / 2 - 0.006), BACK + POST / 2, PZ - POST / 2, KICK, Y1 - POST)
    door(p)
    shelves(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (PX - 0.150, 1.05, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"evidence_cage": evidence_cage}
