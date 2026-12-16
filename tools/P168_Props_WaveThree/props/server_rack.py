"""The server rack (S107 batch 48), not lootable: `server_rack`. 0.62 x 2.00 x 0.95 m.

A 42U-style enclosed rack in the school computer room, against the wall flat backed: corner posts on levelling
feet with a top cap and fan tray, solid sides with vent slot rows, a mesh front door (frame and grille bars) you
can see the stacked 1U and 2U server slabs through, each with its own vent front, twin handles, drive bays and
indicator lamps, and a cable trunk down the right side inside the door. The mesh door and slab stack set it
apart from the open `encryption_rack`."""
import common as c
from common import kit

W, H, D = 0.62, 2.00, 0.95
HW, BACK, FRONT = W / 2, -D / 2, D / 2
IX = 0.262                      # inside half width between the posts
IZ = 0.400                      # inside half depth
DOOR_Z = FRONT - 0.035          # mesh door plane
UNITS = ((0.090, 0.045, 0.090, 0.045, 0.135, 0.045) * 3
         + (0.090, 0.045, 0.090, 0.045, 0.090))   # 38U of servers in 23 slabs, 0.12..1.92 m


def frame(p):
    # levelling feet, plinth rails and corner posts, top cap with a fan tray grille
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * (HW - 0.040), sz * (FRONT - 0.055) if sz > 0 else BACK + 0.055
            p.add("body", kit.cyl(0.028, 0.0, 0.022, (x, z), "y", 14, slot="plastic", bev=0.001))
            p.add("body", kit.cyl(0.013, 0.022, 0.085, (x, z), "y", 10, slot="metal", bev=0.001))
            p.add("body", c.box(x - 0.024, x + 0.024, 0.018, 1.955, z - 0.024, z + 0.024, slot="metal", bev=0.002,
                                seg=1))
    p.add("body", c.box(-HW, HW, 1.955, H, BACK, FRONT, slot="plastic", bev=0.004, seg=1))
    for i in range(3):
        x = -0.160 + i * 0.160
        p.add("body", kit.cyl(0.045, H - 0.012, H, (x, 0.120), "y", 18, slot="metal", bev=0.001))
        p.add("body", kit.cyl(0.042, H - 0.014, H - 0.008, (x, 0.120), "y", 18, slot="plastic", bev=0))
    # bottom rails front and sides
    p.add("body", c.box(-HW, HW, 0.045, 0.090, FRONT - 0.050, FRONT, slot="metal", bev=0.003, seg=1))
    p.add("body", c.box(-HW, HW, 0.045, 0.090, BACK, BACK + 0.050, slot="metal", bev=0.003, seg=1))
    # solid side panels in stacked tiles, vent slot rows on their outer faces
    for s in (-1, 1):
        x0, x1 = sorted((s * (IX + 0.012), s * (HW - 0.018)))
        for i in range(4):
            y = 0.090 + i * (1.955 - 0.090) / 4
            p.add("body", c.box(x0, x1, y, y + (1.955 - 0.090) / 4 - 0.004, BACK + 0.030, FRONT - 0.030,
                                slot="metal", bev=0.002, seg=1))
        xo = s * (HW - 0.018)
        for k in range(6):
            y = 0.350 + k * 0.240
            p.add("body", c.box(min(xo, xo + s * 0.004), max(xo, xo + s * 0.004), y, y + 0.020, -0.220, 0.220,
                                slot="plastic", bev=0, seg=1))
    # back panel in tiles, flat at the wall plane
    for i in range(4):
        y = 0.090 + i * (1.955 - 0.090) / 4
        p.add("body", c.box(-IX, IX, y, y + (1.955 - 0.090) / 4 - 0.004, BACK + 0.012, BACK + 0.030, slot="metal",
                            bev=0.002, seg=1))
    # rack rails inside the front posts
    for s in (-1, 1):
        x0, x1 = sorted((s * (IX - 0.020), s * IX))
        p.add("body", c.box(x0, x1, 0.120, 1.930, FRONT - 0.110, FRONT - 0.070, slot="metal", bev=0.001, seg=1))


def servers(p):
    y = 0.120
    for i, h in enumerate(UNITS):
        y1 = y + h
        yc = (y + y1) / 2
        # the slab body behind the mesh door, then its front panel tiles
        p.add("body", c.box(-IX + 0.010, IX - 0.010, y + 0.003, y1 - 0.003, -IZ + 0.050, FRONT - 0.150,
                            slot="plastic", bev=0.001, seg=1))
        slot = ("metal", "plastic", "enamel")[i % 3]
        p.add("body", c.box(-IX + 0.010, IX - 0.010, y + 0.004, y1 - 0.004, FRONT - 0.150, FRONT - 0.118,
                            slot=slot, bev=0.002, seg=1))
        # vent slots left, drive bay outline right, on the front panel face
        for k in range(2):
            yy = y + h * (0.32 + 0.36 * k)
            p.add("body", c.box(-0.210, -0.070, yy - 0.005, yy + 0.005, FRONT - 0.118, FRONT - 0.114,
                                slot="plastic", bev=0, seg=1))
        p.add("body", c.box(0.060, 0.150, y + 0.008, y1 - 0.008, FRONT - 0.118, FRONT - 0.114, slot="plastic",
                            bev=0.001, seg=1))
        # twin pull handles at the panel ends and indicator lamps at the right
        for sx in (-0.225, 0.225):
            p.add("body", kit.cyl(0.006, FRONT - 0.118, FRONT - 0.098, (sx, yc), "z", 8, slot="metal", bev=0))
            p.add("body", kit.cyl(0.006, sx - 0.018, sx + 0.018, (yc, FRONT - 0.098), "x", 8, slot="metal",
                                  bev=0))
        for k in range(3):
            x = 0.170 + k * 0.024
            p.add("body", kit.cyl(0.005, FRONT - 0.118, FRONT - 0.112, (x, yc), "z", 10,
                                  slot="enamel" if (i + k) % 3 else "plastic", bev=0))
        y = y1 + 0.004


def door(p):
    # mesh front door: frame stiles and rails, vertical and horizontal grille bars, hinges and a latch handle
    x0, x1 = -0.282, 0.282
    y0, y1 = 0.095, 1.950
    for x in (x0, x1 - 0.028):
        p.add("body", c.box(x, x + 0.028, y0, y1, DOOR_Z, DOOR_Z + 0.018, slot="metal", bev=0.002, seg=1))
    for ya, yb in ((y0, y0 + 0.032), ((y0 + y1) / 2 - 0.009, (y0 + y1) / 2 + 0.009), (y1 - 0.032, y1)):
        p.add("body", c.box(x0, x1, ya, yb, DOOR_Z, DOOR_Z + 0.018, slot="metal", bev=0.002, seg=1))
    for i in range(7):
        x = x0 + 0.028 + (x1 - x0 - 0.056) * (i + 1) / 8
        p.add("body", c.box(x - 0.0035, x + 0.0035, y0 + 0.032, y1 - 0.032, DOOR_Z + 0.006, DOOR_Z + 0.012,
                            slot="plastic", bev=0, seg=1))
    for i in range(15):
        y = y0 + 0.032 + (y1 - y0 - 0.064) * (i + 1) / 16
        # on their own z plane, 3 mm in front of the verticals and frame, so the crossings do not
        # form one coplanar layer chain for deconflict to pull apart bar by bar
        p.add("body", c.box(x0 + 0.028, x1 - 0.028, y - 0.0035, y + 0.0035, DOOR_Z + 0.015, DOOR_Z + 0.021,
                            slot="plastic", bev=0, seg=1))
    for y in (0.350, 1.020, 1.700):
        p.add("body", kit.cyl(0.011, DOOR_Z - 0.004, DOOR_Z + 0.024, (-0.288, y), "z", 10, slot="metal",
                              bev=0.001))
    # latch handle on the right stile
    p.add("body", kit.cyl(0.009, DOOR_Z + 0.018, DOOR_Z + 0.025, (0.262, 1.000), "z", 10, slot="plastic",
                          bev=0.001))
    p.add("body", kit.cyl(0.009, 0.930, 1.070, (0.262, DOOR_Z + 0.025), "y", 10, slot="plastic", bev=0.001))
    # cable trunk inside the right edge, seen through the mesh
    p.add("body", c.tube([(0.235, 0.150, FRONT - 0.170), (0.235, 1.000, FRONT - 0.170),
                          (0.235, 1.900, FRONT - 0.170)], 0.020, 10, closed=False, slot="plastic"))


def server_rack():
    p = c.Prop("server_rack", "server_rack")
    frame(p)
    servers(p)
    door(p)
    p.anchors["front"] = (0.0, 0.0, FRONT + 0.55)
    p.anchors["interact"] = (0.262, 1.00, FRONT)
    p.col = [(-HW, HW, 0.0, H, BACK, FRONT)]
    return p


BUILDERS = {"server_rack": server_rack}
