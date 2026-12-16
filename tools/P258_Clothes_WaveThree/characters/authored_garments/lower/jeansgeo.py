"""S127 M1: the jeans' hard parts built from numbers: belt, belt loops, frame buckle, prong, rivets (numpy only, no Blender).

Every builder returns (V, F, ...) in rig space (metres, Z up, front = -Y). `Surf` finds the cloth's outer surface along rays
from the waist axis, so the belt and its loops follow the draped waistband and never sit inside it.
"""
import math

import numpy as np


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def smooth_circ(a, sigma):
    """Gaussian smoothing of a closed (circular) series."""
    n = len(a)
    k = int(max(1, round(sigma * 3)))
    w = np.exp(-0.5 * (np.arange(-k, k + 1) / sigma) ** 2)
    w /= w.sum()
    ext = np.concatenate([a[-k:], a, a[:k]])
    return np.convolve(ext, w, mode="valid")[:n]


class Surf:
    """The cloth's outer surface around the waist axis (cx, cy): radius(theta, z), theta = 0 at the front (-Y), + toward the left (+X)."""

    def __init__(self, bvh, cx, cy, reach=0.5):
        self.bvh, self.c, self.reach = bvh, np.array([cx, cy]), reach

    def dir(self, th):
        return np.array([math.sin(th), -math.cos(th), 0.0])

    def radius(self, th, z):
        d = self.dir(th)
        o = np.array([self.c[0] + d[0] * self.reach, self.c[1] + d[1] * self.reach, z])
        from mathutils import Vector
        hit = self.bvh.ray_cast(Vector(o.tolist()), Vector((-d).tolist()), self.reach * 1.5)
        if hit[0] is None:
            return None
        return float(self.reach - hit[3])


# ---------------------------------------------------------------------------------------------------- belt
def belt_section(w, t, level):
    """Cross-section (width across z, thickness radial) as (x=radial, z) pairs, counter-clockwise seen from above the belt's length."""
    h, r = w / 2, t / 2
    if level == 0:
        c = 0.0009
        return np.array([[r, h - c], [r, -h + c], [0.0, -h - 0.0003], [-r, -h + c], [-r, h - c], [0.0, h + 0.0003]])
    return np.array([[r, h], [r, -h], [-r, -h], [-r, h]])


def ring_strip(centres, radial, up, section, ulen, closed=True, tile=0.25, base=0):
    """Sweep a section along centres (n,3). ulen (n,) = metres along the strip per station (UV0's u). Returns V, F (quads), per-corner UV."""
    n, k = len(centres), len(section)
    V = np.zeros((n, k, 3))
    for j, (x, z) in enumerate(section):
        V[:, j] = centres + radial * x + up * z
    seg = np.linalg.norm(np.roll(section, -1, axis=0) - section, axis=1)
    perim = np.concatenate([[0], np.cumsum(seg)])
    F, UV = [], []
    rng = n if closed else n - 1
    total = ulen[-1] + (ulen[-1] - ulen[-2]) if closed else ulen[-1]
    for i in range(rng):
        i2 = (i + 1) % n
        u0 = ulen[i] / tile
        u1 = (ulen[i2] if i2 != 0 else total) / tile
        for j in range(k):
            j2 = (j + 1) % k
            F.append([base + i * k + j, base + i2 * k + j, base + i2 * k + j2, base + i * k + j2])
            UV.append([(u0, perim[j] / tile), (u1, perim[j] / tile), (u1, perim[j + 1] / tile), (u0, perim[j + 1] / tile)])
    return V.reshape(-1, 3), F, UV


def cap_uv(section, tile=0.25):
    return [(x / tile, z / tile) for x, z in section]


def build_belt(surf, z_mid, width, thick, level, n_st, front_gap, tail_len, off=0.0008):
    """The belt: a closed ring following the waistband plus an overlapping tail (the strap's end behind the buckle, tip pointed).
    Returns V, F (ngons), UV0 per corner, info."""
    ths = np.linspace(0, 2 * math.pi, n_st, endpoint=False) + front_gap
    rad = np.array([surf.radius(t, z_mid) or np.nan for t in ths])
    if np.isnan(rad).any():
        rad = np.where(np.isnan(rad), np.nanmean(rad), rad)
    rad = smooth_circ(rad, 1.5 if n_st > 40 else 0.8) + off + thick / 2
    dirs = np.array([surf.dir(t) for t in ths])
    centres = np.column_stack([surf.c[0] + dirs[:, 0] * rad, surf.c[1] + dirs[:, 1] * rad, np.full(n_st, z_mid)])
    up = np.tile([0.0, 0.0, 1.0], (n_st, 1))
    sec = belt_section(width, thick, level)
    k = len(sec)
    ulen = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(centres, axis=0), axis=1))])
    V, F, UV = ring_strip(centres, dirs, up, sec, ulen, True)
    # the tail: a second layer outside the first, from the buckle toward the left, ending in a point
    tail_st = max(3, int(round(tail_len / (2 * math.pi * rad.mean() / n_st))))
    idx = np.arange(0, tail_st + 1) % n_st
    c2 = centres[idx] + dirs[idx] * (thick + 0.0004)
    w_t = np.ones(len(idx))
    tip = max(2, len(idx) // 4)
    w_t[-tip:] = np.linspace(1.0, 0.35, tip)
    V2 = np.zeros((len(idx), k, 3))
    for j, (x, z) in enumerate(sec):
        V2[:, j] = c2 + dirs[idx] * x + up[idx] * (z * w_t)[:, None]
    base = len(V)
    seg = np.linalg.norm(np.roll(sec, -1, axis=0) - sec, axis=1)
    perim = np.concatenate([[0], np.cumsum(seg)])
    for i in range(len(idx) - 1):
        for j in range(k):
            j2 = (j + 1) % k
            F.append([base + i * k + j, base + (i + 1) * k + j, base + (i + 1) * k + j2, base + i * k + j2])
            u0, u1 = ulen[idx[i]] / 0.25, ulen[idx[i + 1]] / 0.25
            UV.append([(u0, perim[j] / 0.25 + 1), (u1, perim[j] / 0.25 + 1), (u1, perim[j + 1] / 0.25 + 1), (u0, perim[j + 1] / 0.25 + 1)])
    for ids, ring in ((range(k), 0), (range(k), len(idx) - 1)):
        f = [base + ring * k + j for j in ids]
        F.append(f[::-1] if ring == 0 else f)
        UV.append(cap_uv(sec)[::-1] if ring == 0 else cap_uv(sec))
    V = np.vstack([V, V2.reshape(-1, 3)])
    return V, F, UV, {"centres": centres, "dirs": dirs, "ths": ths, "rad": rad, "tail_idx": idx}


# ---------------------------------------------------------------------------------------------------- loops
def build_loop(surf, th, z0, z1, width, thick, peak, level, off=0.0004):
    """A belt loop: a denim strip standing off the band, flush at both ends, passed by the belt. Closed shell."""
    rows = 6 if level == 0 else 4
    ts = np.linspace(0, 1, rows)
    dth = (width / 2) / max(surf.radius(th, 0.5 * (z0 + z1)) or 0.14, 0.05)
    sides = (-dth, dth)
    pts = {}
    for s_i, d in enumerate(sides):
        for r_i, t in enumerate(ts):
            z = z0 + (z1 - z0) * t
            rr = surf.radius(th + d, z)
            if rr is None:
                rr = surf.radius(th, z) or 0.14
            lift = off + peak * math.sin(math.pi * t) ** 0.55
            for layer, e in enumerate((0.0, thick)):
                dd = surf.dir(th + d)
                pts[(s_i, r_i, layer)] = np.array([surf.c[0] + dd[0] * (rr + lift + e), surf.c[1] + dd[1] * (rr + lift + e), z])
    keys = [(s, r, l) for s in range(2) for r in range(rows) for l in range(2)]
    index = {k: i for i, k in enumerate(keys)}
    V = np.array([pts[k] for k in keys])
    F = []
    for r in range(rows - 1):
        F.append([index[(0, r, 1)], index[(0, r + 1, 1)], index[(1, r + 1, 1)], index[(1, r, 1)]])  # outside
        F.append([index[(0, r, 0)], index[(1, r, 0)], index[(1, r + 1, 0)], index[(0, r + 1, 0)]])  # inside
        F.append([index[(0, r, 0)], index[(0, r + 1, 0)], index[(0, r + 1, 1)], index[(0, r, 1)]])  # side 0
        F.append([index[(1, r, 0)], index[(1, r, 1)], index[(1, r + 1, 1)], index[(1, r + 1, 0)]])  # side 1
    for r in (0, rows - 1):
        q = [index[(0, r, 0)], index[(1, r, 0)], index[(1, r, 1)], index[(0, r, 1)]]
        F.append(q if r == rows - 1 else q[::-1])
    return V, F


# ---------------------------------------------------------------------------------------------------- hardware
def bar(p0, p1, r, sides, caps=True, base=0):
    """A round bar between two points. Returns V, F (quads/ngons)."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    ax = unit(p1 - p0)
    ref = np.array([0, 0, 1.0]) if abs(ax[2]) < 0.9 else np.array([1.0, 0, 0])
    u = unit(np.cross(ax, ref))
    v = np.cross(ax, u)
    ang = 2 * np.pi * np.arange(sides) / sides + np.pi / sides
    ring = [r * (math.cos(a) * u + math.sin(a) * v) for a in ang]
    V = np.array([p0 + q for q in ring] + [p1 + q for q in ring])
    F = [[base + i, base + (i + 1) % sides, base + sides + (i + 1) % sides, base + sides + i] for i in range(sides)]
    if caps:
        F.append([base + i for i in range(sides)][::-1])
        F.append([base + sides + i for i in range(sides)])
    return V, F


def build_buckle(centre, radial, lat, level, outer_w=0.056, outer_h=0.046, bar_r=0.0030):
    """Frame buckle on the belt's outside: four bars forming the frame (the left one carries the prong's pivot), a prong across the
    opening, and a small keeper. `radial` points out of the body, `lat` along the belt (toward the wearer's left, +X at the front)."""
    sides = 8 if level == 0 else 4
    up = np.array([0, 0, 1.0])
    Vs, Fs = [], []

    def add(p0, p1, r, caps=True):
        V, F = bar(p0, p1, r, sides, caps, base=sum(len(v) for v in Vs))
        Vs.append(V)
        Fs.extend(F)

    hw, hh = outer_w / 2 - bar_r, outer_h / 2 - bar_r
    c = np.asarray(centre, float)
    corners = {k: c + lat * x + up * z for k, (x, z) in {"tl": (-hw, hh), "tr": (hw, hh), "bl": (-hw, -hh), "br": (hw, -hh)}.items()}
    add(corners["tl"], corners["tr"], bar_r)
    add(corners["bl"], corners["br"], bar_r)
    add(corners["tl"], corners["bl"], bar_r * 1.15)
    add(corners["tr"], corners["br"], bar_r)
    # the prong: from the left bar across the opening, resting on the right
    pz = hh * 0.0
    add(c + lat * (-hw) + up * pz + radial * (bar_r * 0.2), c + lat * (hw * 0.62) + up * pz + radial * (bar_r * 0.7), bar_r * 0.62)
    return Vs, Fs


def build_rivet(point, normal, sides, level):
    """A flat-headed rivet: a low dome. Returns V, F (quads + tri fan)."""
    n = unit(normal)
    ref = np.array([0, 0, 1.0]) if abs(n[2]) < 0.9 else np.array([1.0, 0, 0])
    u = unit(np.cross(n, ref))
    v = np.cross(n, u)
    prof = [(0.0046, 0.0), (0.0046, 0.0009), (0.0030, 0.0020), (0.0, 0.0024)] if level == 0 else [(0.0046, 0.0), (0.0040, 0.0016), (0.0, 0.0022)]
    Vs, F = [], []
    rings = []
    for r, h in prof:
        if r == 0:
            rings.append([len(Vs)])
            Vs.append(point + n * h)
        else:
            ids = []
            for k in range(sides):
                a = 2 * np.pi * k / sides
                ids.append(len(Vs))
                Vs.append(point + n * h + r * (math.cos(a) * u + math.sin(a) * v))
            rings.append(ids)
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(sides):
            k2 = (k + 1) % sides
            if len(b) == 1:
                F.append([a[k], a[k2], b[0]])
            else:
                F.append([a[k], a[k2], b[k2], b[k]])
    return np.array(Vs), F
