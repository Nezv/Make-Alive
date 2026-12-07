"""What the pieces with drawers share (S107): a drawer (moulded front, a real empty box with dovetailed sides, drop
handles, keyhole), the board it runs on, and the raised frame on a flank."""
import math

import common as c
from common import kit

GAP = 0.0025
T = 0.012     # the drawer box's boards


def handle(cx, cy, zf):
    """A drop handle: two rose plates and the bail hanging between them."""
    half = 0.045
    out = [kit.lathe([(zf - 0.001, 0.0145), (zf + 0.0025, 0.0135), (zf + 0.004, 0.0085), (zf + 0.009, 0.0055),
                      (zf + 0.012, 0.0060), (zf + 0.014, 0.0)], (cx + s * half, cy, 0), "z", 12, slot="metal", bev=0)
           for s in (-1, 1)]
    pts = []
    for i in range(13):
        a = math.pi * i / 12
        drop = max(0.0, math.sin(a)) ** 0.6
        pts.append((cx - half * math.cos(a), cy - 0.022 * drop, zf + 0.011 + 0.008 * drop))
    out.append(c.tube(pts, 0.0042, 8, closed=False, slot="metal"))
    return out


def keyhole(cx, cy, zf):
    return [kit.lathe([(zf - 0.001, 0.013), (zf + 0.002, 0.0125), (zf + 0.0035, 0.0095)], (cx, cy, 0), "z", 16,
                      slot="metal", bev=0),
            c.disc((cx, cy + 0.0025, zf + 0.0038), "+z", 0.0032, 8, slot="plastic"),
            c.box(cx - 0.0014, cx + 0.0014, cy - 0.007, cy + 0.002, zf + 0.0030, zf + 0.0038, slot="plastic", bev=0)]


def drawer(p, name, x0, x1, y0, y1, face, depth, pull, handles=1, key=False):
    """A drawer filling the opening x0..x1, y0..y1 of a face frame whose front is at z = face."""
    a0, a1, b0, b1 = x0 + GAP, x1 - GAP, y0 + GAP, y1 - GAP
    zf = face + 0.002
    zb = zf - 0.022
    back = zb - depth
    p.add(name, c.box(a0, a1, b0, b1, zb, zf, bev=0.0022))
    p.add(name, c.frame_loft(a0 + 0.011, a1 - 0.011, b0 + 0.011, b1 - 0.011,
                             [(0.0, zf - 0.001), (0.002, zf + 0.0028), (0.006, zf + 0.0034), (0.010, zf + 0.001),
                              (0.012, zf - 0.001)]))
    s0, s1 = a0 + 0.008, a1 - 0.008
    top = b1 - 0.022
    for xa in (s0, s1 - T):
        p.add(name, c.box(xa, xa + T, b0 + 0.003, top, back, zb + 0.002, bev=0.002, seg=1))
    p.add(name, c.box(s0 + T - 0.001, s1 - T + 0.001, b0 + 0.012, top - 0.008, back + 0.002, back + 0.002 + T,
                      bev=0.0015, seg=1))
    p.add(name, c.box(s0 + T - 0.002, s1 - T + 0.002, b0 + 0.010, b0 + 0.018, back + 0.008, zb + 0.002, bev=0))
    # the dovetails that hold the front, scribed on the outsides of the box
    n = max(1, round((top - b0) / 0.062))
    step = (top - b0 - 0.003) / n
    for x in (s0 - 0.0004, s1 + 0.0004):
        for i in range(n):
            y = b0 + 0.003 + step * (i + 0.5)
            h = step * 0.30
            p.add(name, c.tube([(x, y - h * 0.55, zb), (x, y - h, zb - 0.017), (x, y + h, zb - 0.017),
                                (x, y + h * 0.55, zb)], 0.0007, 4, closed=False, slot="plastic"))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    wide = x1 - x0
    for hx in ([cx] if handles == 1 else [x0 + wide * 0.23, x1 - wide * 0.23]):
        p.add(name, *handle(hx, cy + 0.008, zf))
    if key:
        p.add(name, *keyhole(cx, cy + 0.012 if handles == 2 else y1 - 0.040, zf))   # clear of a lone handle
    p.slide(name, (cx, y0, face), pull)


def dust_board(p, x0, x1, y, back, front):
    """The board under a drawer (its top just below the opening at y), with the two strips the drawer rides on."""
    p.add("body", c.box(x0, x1, y - 0.012, y - 0.002, back, front, bev=0.001, seg=1))
    for xa in (x0, x1 - 0.014):
        p.add("body", c.box(xa, xa + 0.014, y - 0.003, y + 0.002, back + 0.01, front, bev=0.001, seg=1))


def flank(p, x, s, z0, z1, y0, y1):
    """A raised frame on an outer side at x, looking towards s (-1 left, 1 right)."""
    a, b = (-z1, -z0) if s > 0 else (z0, z1)
    m = c.frame_loft(a, b, y0, y1, [(0.0, 0.0), (0.004, 0.004), (0.014, 0.004), (0.020, 0.0)])
    m.transform(kit.Matrix.Rotation(s * math.pi / 2, 4, "Y"))
    m.move(x, 0, 0)
    p.add("body", m)
