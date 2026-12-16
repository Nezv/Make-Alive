"""Female hair (S066), inside Blender: three variants, each a table. A tight cap grown from the head standard's hairline
(S069) plus thick tapered locks lofted along curves that start on it, all built on the standard head and placed on a
head only through the standard. Below the head, where long hair meets shoulders or clothes, `Obstacle` lays a whole
lock ring outward so nothing cuts; it moves nothing that is already clear.

Control points of a lock, in order from the root:
  ("s", around, up, lift)      on the scalp (Head.at)
  ("f", azimuth, radius, dz)   free: round the upright axis through the scalp's pivot, dz metres from the pivot's height
Azimuth and around: 0 front, 90 the head's left (+x), 180 back. Metres are the standard head's: placing scales them.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "head"))
import head_standard as hs  # noqa: E402

SEX = "female"
MARGIN = 0.0012                 # lock vertices keep this far off the standard head
DRAPE = 0.004                   # and this far off the body and clothes

# a lock's cross section: (across -1..1, outward in thicknesses). Corners 0 and 3 are the side edges, 2 the crest.
SECTION = [(-1.0, 0.0), (-0.52, 0.72), (0.22, 1.0), (1.0, 0.12), (0.46, -0.28), (-0.5, -0.3)]
SECTION_SHARP = (0, 2, 3)


def lock(path, width, thick, **how):
    """One lock's row. root/tip: width there as a share; slant: how much longer the front side edge is at the tip,
    in half widths; curl: how far the sides bend back to the head; stations: rings along it."""
    row = dict(path=path, width=width, thick=thick, root=0.45, tip=0.42, full=0.22, taper=0.74, slant=0.9,
               curl=0.22, stations=12, twin=True)
    row.update(how)
    return row


def s(around, up, lift=0.008):
    return ("s", around, up, lift)


def f(azimuth, radius, dz):
    return ("f", azimuth, radius, dz)


# ------------------------------------------------------------------------------------------------ the variants
# long: the reference's. Middle parting, two curtains straight past the shoulders, ears covered.
LONG = dict(
    cap=dict(around=28, rings=7, lift=0.0042, front=0.0016, crown=0.0080, part=0, groove=0.0070, ridge=0.0012,
             peak=((0, 15.0), (1, 6.5), (2, 1.5))),                # the hairline opens into the parting
    locks=[
        # face frame: from the front of the parting down over the brow's corner, straight down onto the chest
        lock([s(2, 28, 0.0035), s(23, 22, 0.0115), s(45, 14, 0.0125), f(55, 0.104, -0.025), f(56, 0.103, -0.095),
              f(50, 0.102, -0.175), f(41, 0.116, -0.255), f(35, 0.130, -0.325)],
             0.046, 0.0095, root=0.36, tip=0.66, slant=0.9, stations=13),
        # over the temple and the front of the ear
        lock([s(6, 48, 0.004), s(46, 42, 0.012), s(72, 21, 0.012), f(76, 0.112, -0.035), f(76, 0.114, -0.100),
              f(70, 0.108, -0.185), f(60, 0.120, -0.265), f(51, 0.132, -0.330)],
             0.068, 0.0100, tip=0.64, slant=0.6, stations=13),
        # over the ear
        lock([s(30, 73, 0.003), s(90, 50, 0.009), s(100, 18, 0.009), f(102, 0.116, -0.045), f(102, 0.1175, -0.105),
              f(97, 0.110, -0.180), f(88, 0.136, -0.260), f(79, 0.148, -0.322)],
             0.074, 0.0105, tip=0.62, slant=0.5, stations=13),
        # side back, down the back of the shoulder
        lock([s(130, 80, 0.003), s(122, 48, 0.008), s(128, 14, 0.009), f(128, 0.108, -0.060), f(135, 0.110, -0.140),
              f(142, 0.124, -0.230), f(147, 0.138, -0.330)],
             0.078, 0.0105, tip=0.78, slant=0.4),
        # back
        lock([s(168, 80, 0.003), s(152, 48, 0.007), s(155, 12, 0.008), f(157, 0.100, -0.065), f(159, 0.097, -0.145),
              f(161, 0.104, -0.240), f(162, 0.118, -0.348)],
             0.072, 0.0100, tip=0.82, slant=0.3),
        # under layer behind the ear: closes the side
        lock([s(100, 30, 0.0036), s(122, 4, 0.0052), f(121, 0.0945, -0.060), f(132, 0.0925, -0.125),
              f(143, 0.102, -0.195), f(150, 0.118, -0.275)],
             0.062, 0.0070, tip=0.65, stations=10),
        # middle of the back
        lock([s(180, 76, 0.003), s(180, 42, 0.008), s(180, 8, 0.010), f(180, 0.097, -0.068), f(180, 0.092, -0.150),
              f(180, 0.099, -0.250), f(180, 0.116, -0.362)],
             0.070, 0.0100, tip=0.85, slant=0.0, twin=False),
    ])

# ponytail: swept back tight to a tie high on the back of the head, the tail falling free, two wisps by the face
TIE = (180, 24)
PONY = dict(
    cap=dict(around=28, rings=7, lift=0.0035, front=0.0016, crown=0.0058, part=None, groove=0.0, ridge=0.0032,
             pole=TIE, peak=((2, 1.0), (3, 3.0), (4, 4.5), (5, 3.0))),
    tie=dict(at=TIE, out=0.0128, radius=0.0210, length=0.017, sides=8),
    tail=dict(
        path=[(0.004, 0.000), (0.040, 0.010), (0.068, -0.014), (0.078, -0.064), (0.070, -0.132), (0.060, -0.200),
              (0.068, -0.265)],          # (out behind the tie, height from the tie): the tail's middle line
        # locks round that line: (across, outward) at the full part, width, thickness, length share
        locks=[((0.000, 0.017), 0.034, 0.016, 1.00), ((0.027, 0.004), 0.029, 0.014, 0.90),
               ((-0.027, 0.004), 0.029, 0.014, 0.93), ((0.014, -0.012), 0.028, 0.013, 0.78),
               ((-0.014, -0.012), 0.028, 0.013, 0.83), ((0.034, 0.016), 0.019, 0.010, 0.66),
               ((-0.030, 0.020), 0.019, 0.010, 0.71)],
        stations=11),
    locks=[
        # wisps: from the front hairline, past the temples to the jaw
        lock([s(14, 22, 0.0042), s(40, 27, 0.0075), s(58, 10, 0.0085), f(61, 0.098, -0.040), f(61, 0.096, -0.095),
              f(55, 0.090, -0.140)],
             0.017, 0.0052, tip=0.12, root=0.4, slant=0.8, stations=10),
        # side hair: from the temple, over the ear's top, down behind it and back up to the tie
        lock([s(38, 22, 0.0030), s(66, 15, 0.0060), f(89, 0.0951, -0.012), f(114, 0.0977, -0.027),
              f(138, 0.0915, -0.033), s(158, 7, 0.0120), s(174, 18, 0.0120)],
             0.056, 0.0055, root=0.35, tip=0.4, slant=0.2, curl=0.18, stations=10),
        # two broad sweeps from the brow back to the tie: the crown's volume
        lock([s(7, 9, 0.0030), s(17, 33, 0.0085), s(32, 52, 0.0085), s(110, 66, 0.0085), s(163, 42, 0.0095), s(178, 27, 0.0105)],
             0.034, 0.0062, root=0.35, tip=0.4, slant=0.2, stations=10),
        lock([s(0, 9, 0.0030), s(0, 36, 0.0095), s(180, 74, 0.0095), s(180, 46, 0.0100), s(180, 28, 0.0110)],
             0.030, 0.0060, root=0.4, tip=0.45, slant=0.0, stations=9, twin=False),
        lock([s(44, 25, 0.0030), s(74, 31, 0.0072), s(118, 32, 0.0090), s(158, 27, 0.0100), s(177, 22, 0.0110)],
             0.032, 0.0056, root=0.3, tip=0.4, slant=0.2, stations=9),
    ])

# bob: parted on the head's left, a fringe swept across the brow, chin length, longer in front, ends turned in
BOB = dict(
    cap=dict(around=28, rings=7, lift=0.0042, crown=0.0080, part=24, groove=0.0055, ridge=0.0016),
    locks=[
        # right of the parting (the long way over): fringe, face, side, back. Not mirrored.
        lock([s(25, 21, 0.0040), f(5, 0.0975, 0.019), f(-22, 0.0975, 0.015), f(-46, 0.1000, -0.006), f(-62, 0.106, -0.040),
              f(-60, 0.106, -0.095), f(-50, 0.099, -0.140)],
             0.046, 0.0064, root=0.4, tip=0.55, slant=-0.6, twin=False, stations=12),
        lock([s(27, 35, 0.003), s(-5, 40, 0.012), s(-45, 33, 0.015), s(-66, 14, 0.015), f(-72, 0.110, -0.040),
              f(-69, 0.110, -0.095), f(-57, 0.105, -0.143)],
             0.046, 0.0095, root=0.35, tip=0.7, slant=-0.3, twin=False),
        lock([s(30, 56, 0.003), s(-34, 55, 0.012), s(-70, 30, 0.014), f(-78, 0.114, -0.030), f(-76, 0.116, -0.095),
              f(-66, 0.105, -0.148)],
             0.063, 0.0105, tip=0.80, slant=0.5, twin=False, stations=12),
        lock([s(52, 74, 0.002), s(-82, 58, 0.012), s(-103, 22, 0.013), f(-105, 0.119, -0.040),
              f(-105, 0.117, -0.095), f(-101, 0.104, -0.140)],
             0.066, 0.0105, tip=0.84, slant=0.25, twin=False),
        lock([s(150, 82, 0.003), s(-130, 55, 0.011), s(-132, 18, 0.012), f(-133, 0.110, -0.040),
              f(-133, 0.106, -0.088), f(-133, 0.091, -0.125)],
             0.068, 0.0105, tip=0.84, slant=0.2, twin=False),
        # left of the parting: face, side, back
        lock([s(24, 23, 0.0040), f(35, 0.0985, 0.016), f(51, 0.1000, -0.001), f(67, 0.106, -0.035), f(65, 0.107, -0.095),
              f(54, 0.099, -0.145)],
             0.042, 0.0072, root=0.35, tip=0.5, slant=0.7, twin=False, stations=12),
        lock([s(36, 56, 0.003), s(72, 45, 0.012), s(91, 18, 0.013), f(93, 0.117, -0.035), f(93, 0.118, -0.095),
              f(86, 0.105, -0.147)],
             0.063, 0.0105, tip=0.82, slant=0.35, twin=False),
        lock([s(75, 77, 0.003), s(112, 52, 0.012), s(119, 16, 0.012), f(119, 0.115, -0.040), f(119, 0.113, -0.092),
              f(117, 0.099, -0.135)],
             0.066, 0.0105, tip=0.84, slant=0.2, twin=False),
        lock([s(140, 78, 0.003), s(146, 50, 0.011), s(147, 14, 0.012), f(147, 0.108, -0.040),
              f(147, 0.103, -0.082), f(147, 0.085, -0.115)],
             0.066, 0.0100, tip=0.86, slant=0.15, twin=False),
        # back, both sides of the middle
        lock([s(-172, 78, 0.003), s(-158, 46, 0.010), s(-159, 12, 0.011), f(-160, 0.102, -0.040),
              f(-160, 0.095, -0.078), f(-160, 0.079, -0.106)],
             0.061, 0.0095, tip=0.88, slant=0.1, twin=False, stations=11),
        lock([s(180, 74, 0.004), s(178, 44, 0.012), s(177, 12, 0.012), f(176, 0.101, -0.040),
              f(176, 0.094, -0.076), f(176, 0.077, -0.103)],
             0.061, 0.0095, tip=0.88, slant=0.0, twin=False, stations=11),
    ])

for row in BOB["locks"]:
    row["root"] = max(row["root"], 0.66)

VARIANTS = {"long": LONG, "ponytail": PONY, "bob": BOB}


# ------------------------------------------------------------------------------------------------ building
def unit(a):
    return a / max(np.linalg.norm(a), 1e-12)


def smooth01(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


class Piece:
    """Points, faces, sharp edges, and the rings of every lock (for the drape and the check)."""

    def __init__(self):
        self.pts, self.faces, self.mats, self.sharp, self.parts = [], [], [], set(), []

    def ring(self, points):
        start = len(self.pts)
        self.pts += [np.asarray(p, float) for p in points]
        return list(range(start, len(self.pts)))

    def face(self, ids, mat=0):
        self.faces.append(tuple(ids))
        self.mats.append(mat)

    def edge(self, a, b):
        self.sharp.add((min(a, b), max(a, b)))

    def loft(self, rings, name, mat=0, sharp=(), flip=False):
        """Closed tube through rings of equal count, capped at both ends."""
        n = len(rings[0])
        ids = [self.ring(r) for r in rings]
        first = len(self.faces)
        turn = (lambda q: q[::-1]) if flip else (lambda q: q)
        for a, b in zip(ids, ids[1:]):
            for k in range(n):
                self.face(turn([a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]]), mat)
            for k in sharp:
                self.edge(a[k], b[k])
        for end, order in ((ids[0], ids[0][::-1]), (ids[-1], ids[-1])):
            self.face(turn(list(order)), mat)
            for k in range(n):
                self.edge(end[k], end[(k + 1) % n])
        self.parts.append(dict(name=name, rings=ids, faces=(first, len(self.faces))))

    @property
    def triangles(self):
        return sum(len(q) - 2 for q in self.faces)


def catmull(points, per=24):
    p = [2 * points[0] - points[1], *points, 2 * points[-1] - points[-2]]
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1], p[i], p[i + 1], p[i + 2]
        for k in range(per):
            t = k / per
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                              + (3 * b - a - 3 * c + d) * t ** 3))
    out.append(points[-1])
    return np.array(out)


def resample(curve, count):
    """`count` points along a dense curve, closer where it bends."""
    step = np.diff(curve, axis=0)
    length = np.linalg.norm(step, axis=1)
    t = step / np.maximum(length, 1e-12)[:, None]
    bend = np.concatenate([[0], np.arccos(np.clip((t[1:] * t[:-1]).sum(1), -1, 1))])
    along = np.concatenate([[0], np.cumsum(length + 0.028 * bend)])
    at = np.linspace(0, along[-1], count)
    return np.stack([np.interp(at, along, curve[:, k]) for k in range(3)], 1)


class Builder:
    def __init__(self):
        self.std = hs.standard(SEX)
        self.pivot = self.std.pivot("scalp")

    def point(self, c):
        if c[0] == "s":
            return self.std.at("scalp", c[1], c[2], c[3])[0]
        a, r, dz = math.radians(c[1]), c[2], c[3]
        return self.pivot + np.array([r * math.sin(a), -r * math.cos(a), dz])

    def outward(self, p):
        """Away from the head: from the pivot above its height, straight out from the upright axis below."""
        centre = np.array([self.pivot[0], self.pivot[1], min(p[2], self.pivot[2])])
        return unit(p - centre)

    def clear(self, p, margin=MARGIN):
        """The point, moved out of the standard head if it is nearer than `margin`."""
        for _ in range(4):
            co, normal, _, dist = self.std.bvh.find_nearest(Vector(p))
            d = dist if (Vector(p) - co).dot(normal) >= 0 else -dist
            if d >= margin or d < -0.03:
                break
            p = np.array(co + normal * margin)
        return p

    # -- cap
    def cap(self, piece, how):
        """The tight cap: rings from the hairline to a pole (the crown, or a ponytail's tie), alternate meridians
        raised into flat planes, the parting a sharp groove. The rim turns in to the skin to give it an edge."""
        n, rings = how["around"], how["rings"]
        edge, normal = self.std.edge("scalp", n)
        edge, normal = edge.copy(), normal.copy()
        for step, rise in how.get("peak", ()):                      # the hairline as data: front points moved up
            for k in {step % n, -step % n}:
                d = unit(edge[k] - self.pivot)
                around = math.degrees(math.atan2(d[0], -d[1]))
                up = math.degrees(math.asin(float(np.clip(d[2], -1, 1))))
                edge[k], normal[k] = self.std.at("scalp", around, up + rise)
        pole = how.get("pole")
        if pole:
            end = unit(self.std.at("scalp", *pole)[0] - self.pivot)
        else:
            end = np.array([0.0, 0.0, 1.0])
        part = None
        if how["part"] is not None:
            azimuth = np.degrees(np.arctan2(edge[:, 0] - self.pivot[0], self.pivot[1] - edge[:, 1]))
            part = int(np.argmin(np.abs((azimuth - how["part"] + 180) % 360 - 180)))

        def lift(r, k):
            t = r / rings
            h = how["lift"] + (how["crown"] - how["lift"]) * math.sin(t * math.pi / 2)
            h += how["ridge"] * (k % 2) * (1.0 if pole is None else math.sin(min(t * 1.25 + 0.12, 1) * math.pi))
            if part is not None:
                gap = min(abs(k - part), n - abs(k - part))
                if gap == 0:
                    h = how["lift"] - 0.0022
                elif gap == 1:
                    h = how["lift"] + how["groove"] * (0.75 + 0.25 * math.sin(t * math.pi))
            return h

        low = [how.get("front", how["lift"]) if edge[k][1] < self.pivot[1] - 0.04 else how["lift"] for k in range(n)]
        comb = how["ridge"] * 0.9 if pole else 0.0                 # swept hair: the planes reach the hairline
        levels = [[edge[k] + normal[k] * 0.0006 for k in range(n)],
                  [edge[k] + normal[k] * (min(low[k], lift(0, k)) + comb * (k % 2)) for k in range(n)]]
        for r in range(1, rings):
            t = r / rings
            row = []
            for k in range(n):
                e = unit(edge[k] - self.pivot)
                angle = math.acos(float(np.clip(e @ end, -1, 1)))
                d = (math.sin((1 - t) * angle) * e + math.sin(t * angle) * end) / math.sin(angle)
                around = math.degrees(math.atan2(d[0], -d[1]))
                up = math.degrees(math.asin(float(np.clip(d[2], -1, 1))))
                row.append(self.std.at("scalp", around, up, lift(r, k))[0])
            levels.append(row)
        ids = [piece.ring(row) for row in levels]
        top = piece.ring([self.std._cast("scalp", end, how["crown"] if part is None else how["lift"])[0]])[0]
        first = len(piece.faces)
        for a, b in zip(ids, ids[1:]):
            for k in range(n):
                piece.face([a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]])
        for k in range(n):
            piece.face([ids[-1][k], ids[-1][(k + 1) % n], top])
            piece.edge(ids[1][k], ids[1][(k + 1) % n])
        for k in range(n):
            if (part is not None and k == part) or (pole and k % 2):
                for a, b in zip(ids[1:], ids[2:]):           # from the hairline up
                    piece.edge(a[k], b[k])
                piece.edge(ids[-1][k], top)
        piece.parts.append(dict(name="cap", rings=None, faces=(first, len(piece.faces))))

    # -- locks
    def sweep(self, piece, spine, width, thick, row, name, mirrored=False):
        count = len(spine)
        rings = []
        side_was = None
        for i, p in enumerate(spine):
            along = unit(spine[min(i + 1, count - 1)] - spine[max(i - 1, 0)])
            out = self.outward(p)
            out = unit(out - along * (out @ along))
            side = unit(np.cross(along, out))
            if side_was is not None and side @ side_was < 0:
                side = -side
            side_was = side
            t = i / (count - 1)
            if t < row["full"]:
                share = row["root"] + (1 - row["root"]) * smooth01(t / row["full"])
            else:
                share = 1 - (1 - row["tip"]) * smooth01((t - row["taper"]) / (1 - row["taper"]))
            w = width * share
            h = thick * (0.45 + 0.55 * smooth01(t / row["full"])) * (1 - 0.55 * smooth01((t - 0.7) / 0.3))
            front = 1.0 if side[1] < 0 else -1.0                    # which side edge is toward the face
            ring = []
            for u, v in SECTION:
                q = p + side * u * w / 2 + out * (v * h - row["curl"] * u * u * w * 0.22)
                if i == count - 1:
                    q = q + along * row["slant"] * (u * front) * w / 2
                ring.append(self.clear(q))
            rings.append(ring)
        if mirrored:
            rings = [[np.array([2 * self.pivot[0] - q[0], q[1], q[2]]) for q in r] for r in rings]
            rings = [[self.clear(q) for q in r] for r in rings]
        # wind outward whichever way `side` came out
        a, b = np.array(rings[1]), np.array(rings[2])
        quad = np.cross(a[2] - a[1], b[1] - a[1])
        flip = quad @ (a[1:3].mean(0) - a.mean(0)) < 0
        piece.loft(rings, name, 0, SECTION_SHARP, flip)

    def locks(self, piece, rows):
        for i, row in enumerate(rows):
            spine = resample(catmull([self.point(c) for c in row["path"]]), row["stations"])
            self.sweep(piece, spine, row["width"], row["thick"], row, f"lock{i}")
            if row["twin"]:
                self.sweep(piece, spine, row["width"], row["thick"], row, f"lock{i}m", mirrored=True)

    def tail(self, piece, how, tie):
        p, normal = self.std.at("scalp", *tie["at"], tie["out"])
        back = unit(np.array([0.0, normal[1], 0.0]))
        up = np.array([0.0, 0.0, 1.0])
        across = np.array([1.0, 0.0, 0.0])
        middle = catmull([p + back * o + up * z for o, z in how["path"]])
        # the tie: a short faceted band round the tail's first stretch
        along = unit(middle[10] - middle[0])
        v = unit(np.cross(along, across))
        rings = []
        for d, grow in ((-0.45, 0.86), (-0.25, 1.0), (0.35, 1.0), (0.55, 0.86)):
            c = p + along * (d * tie["length"] + 0.006)
            rings.append([c + (across * math.cos(a) + v * math.sin(a)) * tie["radius"] * grow
                          for a in np.linspace(0, 2 * math.pi, tie["sides"], endpoint=False)])
        piece.loft(rings, "tie", 1, range(tie["sides"]),
                   np.cross(rings[1][1] - rings[1][0], rings[2][0] - rings[1][0]) @ (rings[1][0] - p) < 0)
        for i, ((x, y), width, thick, share) in enumerate(how["locks"]):
            line = resample(middle[:max(int(len(middle) * share), 8)], how["stations"])
            spine = []
            for k, q in enumerate(line):
                t = k / (len(line) - 1)
                t_along = unit(line[min(k + 1, len(line) - 1)] - line[max(k - 1, 0)])
                v = unit(np.cross(t_along, across))                 # outward from the head, on the tail's curve
                if v @ back < 0 and abs(v[1]) > 0.3:
                    v = -v
                if v[2] < -0.7:
                    v = -v
                spread = 0.25 + 0.75 * smooth01(t / 0.35) - 0.35 * smooth01((t - 0.7) / 0.3)
                spine.append(q + (across * x + v * y) * spread)
            row = dict(root=0.35, tip=0.18, full=0.28, taper=0.55, slant=0.5 if x >= 0 else -0.5, curl=0.45)
            self.sweep_tail(piece, np.array(spine), width * 2, thick, row, back, f"tail{i}")

    def sweep_tail(self, piece, spine, width, thick, row, back, name):
        """A lock of the tail: its flat side faces away from the tail's own axis."""
        kept = self.outward
        pivot = self.pivot
        self.outward = lambda q: unit(back * 1.0 + np.array([0, 0, max(q[2] - pivot[2] + 0.02, 0) * 14])
                                      + np.array([(q[0] - pivot[0]) * 22, 0, 0]))
        try:
            self.sweep(piece, spine, width, thick, row, name)
        finally:
            self.outward = kept

    def build(self, name):
        how = VARIANTS[name]
        piece = Piece()
        self.cap(piece, how["cap"])
        if "tie" in how:
            self.tail(piece, how["tail"], how["tie"])
        self.locks(piece, how["locks"])
        piece.pts = np.array(piece.pts)
        piece.bound = self.std.bind(piece.pts, "scalp", piece.faces)
        return piece


# ------------------------------------------------------------------------------------------------ the drape
class Obstacle:
    """What hair lies on below the head: closed body meshes, and the outer faces of clothes."""

    def __init__(self, meshes):
        """meshes: [(world vertices, triangles, is_garment)]"""
        v, t, base = [], [], 0
        self.axis = 0.015                                     # the body's upright axis: its depth
        for verts, tris, garment in meshes:
            if garment:                                       # keep only faces looking away from the upright axis
                c = verts[tris].mean(1)
                n = np.cross(verts[tris[:, 1]] - verts[tris[:, 0]], verts[tris[:, 2]] - verts[tris[:, 0]])
                away = c - np.array([0, self.axis, 0])
                away[:, 2] = 0
                tris = tris[(n * away).sum(1) + 0.5 * np.maximum(n[:, 2], 0) * np.linalg.norm(away, axis=1) > 0]
            v.append(verts)
            t.append(tris + base)
            base += len(verts)
        self.v, self.t = np.vstack(v), np.vstack(t)
        self.bvh = BVHTree.FromPolygons(self.v.tolist(), self.t.tolist(), all_triangles=True)

    def depth(self, p):
        """If p is under a surface: the shortest way out (a vector), else None. A point is under when a ray from it
        straight away from the upright axis leaves through a surface; the way out may also lie upward (on top of a
        shoulder). Never sideways along a fold, so a draped lock stays straight."""
        away = unit(np.array([p[0], p[1] - self.axis, 0.0]))
        best = None
        for k, up in enumerate((0.0, 1.0, 2.5)):
            way = unit(away + np.array([0.0, 0.0, up]))
            co, normal, _, dist = self.bvh.ray_cast(Vector(p), Vector(way), 0.09)
            if co is None or np.array(normal) @ way <= 0:
                if k == 0:
                    return None
                continue
            if best is None or dist < np.linalg.norm(best):
                best = way * dist
        return best

    def push(self, p, margin):
        """How far p must move to be `margin` outside."""
        out = self.depth(p)
        if out is not None:
            return out + unit(out) * margin
        co, _, _, dist = self.bvh.find_nearest(Vector(p))
        if co is None or dist >= margin:
            return np.zeros(3)
        away = np.array(Vector(p) - co)
        return unit(away) * (margin - dist)

    def crossing(self, p, faces):
        """Which of these faces cross a surface."""
        tris = [(f[0], f[k], f[k + 1]) for f in faces for k in range(1, len(f) - 1)]
        of = [i for i, f in enumerate(faces) for _ in range(len(f) - 2)]
        tree = BVHTree.FromPolygons(p.tolist(), tris, all_triangles=True)
        return sorted({of[a] for a, _ in tree.overlap(self.bvh)})

    def drape(self, piece, points, margin=DRAPE, rounds=40):
        """Moves whole lock rings so a lock keeps its section, eased along the lock. -> new points"""
        p = points.copy()
        for part in piece.parts:
            if part["rings"] is None or part["name"] == "tie":
                continue
            rings = np.array(part["rings"])
            faces = piece.faces[part["faces"][0]:part["faces"][1]]
            row_of = {int(i): r for r, ring in enumerate(rings) for i in ring}
            for _ in range(rounds):
                need = np.zeros((len(rings), 3))
                for r, ring in enumerate(rings):
                    for i in ring:
                        d = self.push(p[i], margin)
                        if np.linalg.norm(d) > np.linalg.norm(need[r]):
                            need[r] = d
                for q in faces:                               # face middles and edge middles too
                    spots = [p[list(q)].mean(0)] + [(p[q[k]] + p[q[k - 1]]) / 2 for k in range(len(q))]
                    for x in spots:
                        d = self.push(x, margin * 0.6)
                        for i in q:
                            r = row_of[i]
                            if np.linalg.norm(d) > np.linalg.norm(need[r]):
                                need[r] = d
                size = np.linalg.norm(need, axis=1)
                if size.max() < 1e-4:
                    # every sample is clear; what still crosses between samples is lifted a step at a time
                    for i in self.crossing(p, faces):
                        for k in faces[i]:
                            away = np.array([p[k][0], p[k][1] - self.axis, 0.0])
                            need[row_of[k]] = unit(unit(away) + np.array([0, 0, 1.0])) * 0.0035
                    size = np.linalg.norm(need, axis=1)
                    if size.max() < 1e-4:
                        break
                eased = need.copy()
                for r in range(len(rings)):
                    for other in range(len(rings)):
                        share = (0.9 if r > other else 0.64) ** abs(r - other)   # hair hangs on below a bulge
                        share *= min(r / 4.0, 1.0)            # the roots stay on the head
                        if size[other] * share > np.linalg.norm(eased[r]):
                            eased[r] = need[other] * share
                for r, ring in enumerate(rings):
                    p[ring] += eased[r]
        return p


# ------------------------------------------------------------------------------------------------ to a scene
def material(name, rgb, rough):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        shader = m.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = (*rgb, 1)
        shader.inputs["Roughness"].default_value = rough
        m.diffuse_color = (*rgb, 1)
    return m


def make_object(name, piece, points):
    me = bpy.data.meshes.new(name)
    me.from_pydata(points.tolist(), [], [list(q) for q in piece.faces])
    me.materials.append(material("hair", (0.50, 0.38, 0.22), 0.55))
    me.materials.append(material("hair_tie", (0.035, 0.035, 0.04), 0.7))
    me.polygons.foreach_set("material_index", np.array(piece.mats, np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    flags = [tuple(sorted(e.vertices)) in piece.sharp for e in me.edges]
    attr = me.attributes.get("sharp_edge") or me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
    attr.data.foreach_set("value", flags)
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o
