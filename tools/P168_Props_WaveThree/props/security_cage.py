"""The security cage (S107 batch 44), not lootable: `security_cage`. 1.87 x 2.05 x 0.92 m (foot plates included).

Free standing against a wall in the military weapons vault, flat backed: a
square-tube frame on foot plates, welded-wire mesh panels on the back, both
sides and the top, a solid kick panel low round three sides, and a full mesh
door at the front on three hinges with a vertical pull, hasp and padlock.
Inside, two shelves carry sealed tins and gun cases, dimly seen through the
mesh. The see-through cagework sets it apart from the solid `weapon_locker`
and the slatted `rifle_cabinet`."""
import common as c
from common import kit

W, H, D = 1.87, 2.05, 0.92
HW, BACK, FRONT = W / 2, -D / 2, D / 2
PX, PZ = 0.860, 0.385               # the corner posts' centres
POST = 0.050
Y0, Y1 = 0.080, 1.980               # the mesh between the base and top frames
KICK = 0.300                        # the solid kick panel's top, round three sides


def mesh_front(p, z, x0, x1, y0, y1, t=0.010):
    """Welded mesh on a face looking along z: vertical bars and sparser cross bars."""
    nx = max(2, round((x1 - x0) / 0.090))
    for i in range(nx + 1):
        x = x0 + (x1 - x0) * i / nx
        p.add("body", c.box(x - t / 2, x + t / 2, y0, y1, z - t / 2, z + t / 2,
                            slot="metal", bev=0, seg=1))
    ny = max(2, round((y1 - y0) / 0.180))
    for j in range(ny + 1):
        y = y0 + (y1 - y0) * j / ny
        p.add("body", c.box(x0, x1, y - t / 2, y + t / 2, z - t / 2, z + t / 2,
                            slot="metal", bev=0, seg=1))


def mesh_side(p, x, z0, z1, y0, y1, t=0.010):
    """Welded mesh on a face looking along x."""
    nz = max(2, round((z1 - z0) / 0.090))
    for i in range(nz + 1):
        z = z0 + (z1 - z0) * i / nz
        p.add("body", c.box(x - t / 2, x + t / 2, y0, y1, z - t / 2, z + t / 2,
                            slot="metal", bev=0, seg=1))
    ny = max(2, round((y1 - y0) / 0.180))
    for j in range(ny + 1):
        y = y0 + (y1 - y0) * j / ny
        p.add("body", c.box(x - t / 2, x + t / 2, y - t / 2, y + t / 2, z0, z1,
                            slot="metal", bev=0, seg=1))


def frame(p):
    # foot plates and the four corner posts
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * PX, sz * PZ
            p.add("body", c.box(x - 0.075, x + 0.075, 0.0, 0.018, z - 0.075, z + 0.075,
                                slot="metal", bev=0.002, seg=1))
            p.add("body", c.box(x - POST / 2, x + POST / 2, 0.018, H - 0.050, z - POST / 2, z + POST / 2,
                                slot="metal", bev=0.002, seg=1))
    # base and top frames: rails front, back and sides, a top cap plate over the posts
    for sz in (-1, 1):
        z0, z1 = sorted((sz * PZ - POST / 2, sz * PZ + POST / 2))
        p.add("body", c.box(-PX, PX, 0.018, Y0, z0, z1, slot="metal", bev=0.002, seg=1))
        p.add("body", c.box(-PX, PX, Y1, H - 0.050, z0, z1, slot="metal", bev=0.002, seg=1))
    for s in (-1, 1):
        x0, x1 = sorted((s * PX - POST / 2, s * PX + POST / 2))
        p.add("body", c.box(x0, x1, 0.018, Y0, -PZ, PZ, slot="metal", bev=0.002, seg=1))
        p.add("body", c.box(x0, x1, Y1, H - 0.050, -PZ, PZ, slot="metal", bev=0.002, seg=1))
    p.add("body", c.box(-HW, HW, H - 0.050, H, BACK, FRONT, slot="metal", bev=0.003, seg=1))
    # kick panels low on the back and sides, tiled so their faces shade evenly
    for i in range(4):
        x = -PX + i * (2 * PX / 4)
        p.add("body", c.box(x, x + 2 * PX / 4, Y0, KICK, BACK + POST / 2, BACK + POST / 2 + 0.014,
                            slot="fabric", bev=0.001, seg=1))
    for s in (-1, 1):
        xa, xb = sorted((s * (PX - POST / 2), s * (PX - POST / 2 - 0.014)))
        for za, zb in ((BACK + POST / 2, -0.130), (-0.130, 0.130), (0.130, PZ - POST / 2)):
            p.add("body", c.box(min(xa, xb), max(xa, xb), Y0, KICK, za, zb, slot="fabric",
                                bev=0.001, seg=1))
    # mid rails on the back and sides at head height of the kick panel
    p.add("body", c.box(-PX, PX, KICK, KICK + POST, BACK + POST / 2, BACK + POST / 2 + 0.014,
                        slot="metal", bev=0.001, seg=1))
    for s in (-1, 1):
        xa, xb = sorted((s * (PX - POST / 2), s * (PX - POST / 2 - 0.014)))
        p.add("body", c.box(xa, xb, KICK, KICK + POST, BACK + POST / 2, PZ - POST / 2,
                            slot="metal", bev=0.001, seg=1))


def panels(p):
    # back and side mesh above the kick panels, and a mesh top under the cap
    mesh_front(p, BACK + POST / 2 + 0.007, -PX + POST / 2, PX - POST / 2, KICK + POST, Y1)
    for s in (-1, 1):
        mesh_side(p, s * (PX - POST / 2 - 0.007), BACK + POST / 2, PZ - POST / 2, KICK + POST, Y1)
    # the top: bars front-to-back under the cap frame
    nz = 8
    for i in range(nz + 1):
        z = -(PZ - POST / 2) + 2 * (PZ - POST / 2) * i / nz
        p.add("body", c.box(-PX + POST / 2, PX - POST / 2, Y1 - 0.005, Y1 + 0.005, z - 0.005, z + 0.005,
                            slot="metal", bev=0, seg=1))


def door(p):
    # the front door: a framed mesh panel hinged at the left posts, standing in the frame
    z = FRONT - 0.055
    x0, x1 = -PX + POST / 2, PX - POST / 2
    mesh_front(p, z, x0, x1, Y0 + POST, Y1 - POST)
    # stiles and rails round the mesh, proud of it toward the front
    for x in (x0, x1 - 0.045):
        p.add("body", c.box(x, x + 0.045, Y0, Y1, z - 0.016, z + 0.016, slot="metal", bev=0.002, seg=1))
    for ya, yb in ((Y0, Y0 + 0.050), ((Y0 + Y1) / 2 - 0.025, (Y0 + Y1) / 2 + 0.025), (Y1 - 0.050, Y1)):
        p.add("body", c.box(x0, x1, ya, yb, z - 0.016, z + 0.016, slot="metal", bev=0.002, seg=1))
    # solid kick plate across the door's foot, below a gap in the mesh line
    p.add("body", c.box(x0, x1, Y0, KICK, z - 0.016, z + 0.016, slot="fabric", bev=0.001, seg=1))
    # hinges on the left stile: barrels on the post line and leaves onto the door
    for y in (0.450, 1.050, 1.650):
        p.add("body", kit.cyl(0.016, y - 0.070, y + 0.070, (x0 - 0.010, z), "y", 12,
                              slot="metal", bev=0.001))
        p.add("body", c.box(x0 - 0.020, x0 + 0.030, y - 0.045, y + 0.045, z - 0.014, z + 0.014,
                            slot="metal", bev=0.001, seg=1))
    # a vertical pull on the right stile, on two bosses
    hx = x1 - 0.075
    for y in (0.950, 1.120):
        p.add("body", kit.cyl(0.009, z + 0.014, z + 0.040, (hx, y), "z", 10, slot="metal", bev=0.001))
    p.add("body", kit.cyl(0.011, 0.940, 1.130, (hx, z + 0.042), "y", 12, slot="metal", bev=0.001))
    # the hasp and padlock over the meeting stile at waist height
    p.add("body", c.box(x1 - 0.090, x1 + 0.018, 1.008, 1.058, z + 0.014, z + 0.022,
                        slot="plastic", bev=0.001, seg=1))
    p.add("body", c.box(x1 - 0.040, x1 - 0.005, 0.930, 1.000, z + 0.020, z + 0.045,
                        slot="metal", bev=0.002, seg=1))
    p.add("body", c.tube([(x1 - 0.040, 0.998, z + 0.030), (x1 - 0.022, 0.998, z + 0.030),
                          (x1 - 0.022, 0.965, z + 0.030), (x1 - 0.040, 0.965, z + 0.030)],
                         0.006, 8, closed=False, slot="metal"))
    p.add("body", kit.cyl(0.007, x1 - 0.030, x1 - 0.032, (0.962, z + 0.030), "x", 10,
                          slot="plastic", bev=0))


def contents(p):
    # two inner shelves with sealed tins and long gun cases, seen through the mesh
    for y in (0.700, 1.320):
        p.add("body", c.box(-PX + 0.070, PX - 0.070, y - 0.020, y, BACK + 0.090, FRONT - 0.160,
                            slot="metal", bev=0.001, seg=1))
    for i, x in enumerate((-0.520, -0.080, 0.360)):
        slot = ("metal", "fabric", "metal")[i]
        p.add("body", c.box(x - 0.170, x + 0.170, 0.700, 0.850 - 0.020 * i, -0.150, 0.120,
                            slot=slot, bev=0.004, seg=1))
        p.add("body", c.box(x - 0.170, x + 0.170, 0.850 - 0.020 * i, 0.872 - 0.020 * i, -0.150, 0.120,
                            slot="plastic", bev=0.001, seg=1))
    for x in (-0.380, 0.280):
        p.add("body", c.box(x - 0.055, x + 0.055, 1.320, 1.920, -0.240, -0.200, slot="plastic",
                            bev=0.002, seg=1))
        p.add("body", c.box(x - 0.070, x + 0.070, 1.320, 1.560, -0.240, -0.200, slot="fabric",
                            bev=0.002, seg=1))


def security_cage():
    p = c.Prop("security_cage", "security_cage")
    frame(p)
    panels(p)
    door(p)
    contents(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (PX - 0.150, 1.05, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"security_cage": security_cage}
