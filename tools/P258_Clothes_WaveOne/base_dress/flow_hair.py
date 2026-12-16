"""Long hair that falls (inside Blender). S066's long hair hangs its locks on fixed curves in the air; this grows each
lock from the scalp, then lets it fall under gravity over the real shoulders, jacket and back: it lies on whatever it
meets and slides along it, with a wave in each lock. Built on the actual head (the standard's own cap, locks and
ribbon loft, S066's `Builder`, only with the head of the character in place of the standard one), so nothing is
placed afterwards.

    piece, points = flow_hair.build(head, obstacle, seed=3)
"""
import math
import os
import sys

import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "P155_Hair_WaveOne", "S066"))
import hair  # noqa: E402

unit = hair.unit


def smooth(x):
    return hair.smooth01(x)


# Where each lock reaches the hairline (degrees round the head, 0 the front, 90 the left, 180 the back), how long
# it is below there (metres), its width. One side; the other is the same, mirrored, with its own waves.
SIDE = [
    (52, 0.46, 0.070), (62, 0.50, 0.075), (72, 0.44, 0.072), (84, 0.48, 0.080), (98, 0.50, 0.085),
    (112, 0.46, 0.085), (126, 0.52, 0.090), (140, 0.50, 0.090), (154, 0.54, 0.090), (168, 0.50, 0.090),
    (178, 0.52, 0.090),
]


def roots(a):
    """The three scalp points a lock grows through, as (around, up, lift), by where it ends on the hairline."""
    if a <= 70:                         # from the parting's front, combed over the temple
        return [(a * 0.10, 36, 0.0035), (a * 0.55, 24, 0.0100), (a, 14, 0.0125)]
    if a <= 115:                        # from the upper side, over the ear
        return [(a * 0.45, 62, 0.0035), (a * 0.80, 38, 0.0095), (a, 16, 0.0110)]
    return [(a * 0.92, 78, 0.0030), (a * 0.96, 46, 0.0080), (a, 12, 0.0095)]


class Fall:
    """One lock's fall: a point walks down from the hairline in short steps. Each step it keeps part of its
    direction, is pulled down, pushed out of the head near the start, and swayed sideways in a wave; then it is
    kept out of the body and clothes, which makes it lie on them and slide along."""

    STEP = 0.012
    MARGIN = 0.013                      # the lock's middle line stays this far off a surface (its ribbon is 1 cm thick)

    def __init__(self, head, obstacle, builder):
        self.head, self.obstacle, self.builder = head, obstacle, builder
        self.axis = builder.pivot

    def radial(self, p):
        return unit(np.array([p[0] - self.axis[0], p[1] - self.axis[1], 0.0]))

    def near(self, p):
        co, normal, _, dist = self.obstacle.bvh.find_nearest(Vector(p))
        return np.array(co), np.array(normal), dist, (Vector(p) - co).dot(normal) >= 0

    def walk(self, start, heading, length, wave, rng, drift):
        amp, lam, phase = wave
        pts = [np.asarray(start, float)]
        d = unit(heading)
        travelled = 0.0
        while travelled < length:
            p = pts[-1]
            r = self.radial(p)
            co, n, dist, outside = self.near(p)
            surface = n if dist < 0.06 else r
            lateral = unit(np.cross(surface, d))
            away = 0.55 * max(0.0, 1 - travelled / 0.07)           # off the head and neck at the start
            sway = amp * math.sin(2 * math.pi * travelled / lam + phase) * smooth(travelled / 0.05)
            nd = unit(d * 0.50 + np.array((0, 0, -1.0)) * 0.50 + r * away + lateral * sway + drift * max(0.0, 1 - travelled / 0.22))
            q = p + nd * self.STEP
            for _ in range(4):                                       # kept out of the body and the clothes
                co, n, dist, outside = self.near(q)
                if outside and dist >= self.MARGIN:
                    break
                q = co + n * self.MARGIN
            q = self.builder.clear(q, 0.009)                          # and out of the head
            d = unit(q - p)
            pts.append(q)
            travelled += self.STEP
        return np.array(pts)


def build(head, obstacle, seed=3):
    rng = np.random.default_rng(seed)
    b = hair.Builder()
    b.std = head                       # this character's own head: its scalp, its hairline, its surface
    b.pivot = head.pivot("scalp")
    fall = Fall(head, obstacle, b)
    # the ribbon lies flat on what is under it: away from the surface when close, else away from the head's axis
    radial = b.outward

    def outward(p):
        co, n, dist, _ = fall.near(p)
        w = 0.6 * smooth(1 - dist / 0.05)
        return unit(radial(p) * (1 - w) + n * w)

    b.outward = outward
    piece = hair.Piece()
    b.cap(piece, hair.LONG["cap"])
    count = 0
    for sign in (1, -1):
        for a, length, width in SIDE:
            a_signed = a * sign
            roots_ = roots(a)
            scalp = [b.std.at("scalp", ar * sign, up, lift)[0] for ar, up, lift in roots_]
            start = scalp[-1]
            heading = unit(scalp[-1] - scalp[-2])
            heading = unit(heading + b.outward(start) * 0.4)
            length_here = length * (0.92 + 0.16 * rng.random())
            wave = (0.16 + 0.13 * rng.random(), 0.20 + 0.10 * rng.random(), rng.random() * 2 * math.pi)
            drift = np.array((0.0, -0.30 if a < 105 else 0.30, 0.0))       # hair from the sides falls to the front or the back
            tail = fall.walk(start, heading, length_here, wave, rng, drift)
            for _ in range(8):                                        # an even flow: the walk's kinks smoothed out
                tail[3:-1] = (tail[2:-2] + 2 * tail[3:-1] + tail[4:]) / 4
            path = np.vstack([np.array(scalp[:-1]), tail])
            spine = hair.resample(path, 17)
            row = dict(root=0.40, tip=0.38, full=0.20, taper=0.55, slant=0.5 * sign, curl=0.15)
            outs = np.array([outward(q) for q in spine])             # the ribbon's face: smoothed along the lock
            for _ in range(6):
                outs[1:-1] = (outs[:-2] + 2 * outs[1:-1] + outs[2:]) / 4
            outs /= np.linalg.norm(outs, axis=1)[:, None]
            b.outward = lambda q, spine=spine, outs=outs: outs[int(np.argmin(((spine - q) ** 2).sum(1)))]
            b.sweep(piece, spine, width * (0.9 + 0.2 * rng.random()), 0.0095, row, f"flow{count}")
            count += 1
    piece.pts = np.array(piece.pts)
    return piece, piece.pts
