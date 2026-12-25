"""Grows a groom from a style (a small dict of numbers, styles/*.json) on a head (headspace.Head). Plain numpy.

Every strand is grown by itself, root to tip, through one smooth field, so neighbours agree without a guide mesh between
them: the comb (away from the parting, bent by strokes), gravity, and the head, over which hair piles up by itself: a
strand rises a little with each centimetre it has travelled, so those from further up lie over those from here.
Then: volume pressure (hair pushes hair apart), the cut, locks, curl, wisps, frizz, and loose hairs.
Centimetres about the head's centre (headspace); save() writes metres in the head's own place."""
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

from headspace import VOX, angles, direction, sample, unit

UP = np.array([0.0, 0.0, 1.0])
SHOULDER = 4.5                                                    # y of the shoulders' ridge, cm

HAIRLINE = {
    "F": [(0, 46), (12, 47), (24, 46), (34, 42.5), (43, 36), (50, 28), (57, 19), (64, 11), (71, 4), (75, -5), (79, -10),
          (83, -8), (86, 2), (91, 8.5), (101, 9.5), (111, 6.5), (118, -2), (122, -13), (126, -25), (133, -34), (143, -39),
          (156, -42), (168, -42), (180, -41)],
    "M": [(0, 44.5), (12, 46), (22, 47.5), (31, 46), (39, 41), (46, 34), (53, 26), (60, 19), (66, 11), (71, 2), (74, -9),
          (78, -16), (84, -15), (86.5, -1), (91, 6), (101, 7), (111, 4.5), (118, -5), (122, -15), (126, -27), (133, -36),
          (143, -42), (156, -45), (168, -45), (180, -44)],
}


# ---------------------------------------------------------------- small tools

def smoothstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def spline(pts, n):
    """n points evenly along a centripetal curve through pts."""
    p = np.asarray(pts, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(p) - 2):
        t = np.linspace(0, 1, 40, endpoint=False)[:, None]
        a, b, c, d = p[i - 1:i + 3]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    q = np.vstack(out + [p[-2:-1]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    return np.stack([np.interp(np.linspace(0, s[-1], n), s, q[:, k]) for k in range(q.shape[1])], 1)


def in_polygon(az, el, x, y):
    ins = np.zeros(len(az), bool)
    j = len(x) - 1
    for i in range(len(x)):
        c = (y[i] > el) != (y[j] > el)
        if c.any():
            ins ^= c & (az < (x[j] - x[i]) * (el - y[i]) / (y[j] - y[i] if y[j] != y[i] else 1e-9) + x[i])
        j = i
    return ins


def tangents(c):
    return unit(np.gradient(c, axis=1))


def lengths(c):
    return np.linalg.norm(np.diff(c, axis=1), axis=2).sum(1)


def at_fraction(c, u):
    """Curves c [N,K,3] at fractions u [N,M] of their point index; past the end they go straight on."""
    k = c.shape[1] - 1
    x = u * k
    i = np.clip(np.floor(x).astype(int), 0, k - 1)
    f = (x - i)[..., None]
    n = np.arange(len(c))[:, None]
    return c[n, i] * (1 - f) + c[n, i + 1] * f


def resample(c, k):
    """k points evenly along each curve."""
    seg = np.linalg.norm(np.diff(c, axis=1), axis=2)
    s = np.concatenate([np.zeros((len(c), 1)), np.cumsum(seg, 1)], 1)
    s /= np.maximum(s[:, -1:], 1e-9)
    want = np.linspace(0, 1, k)
    # Fractional index for each wanted arc length, all curves at once.
    idx = (s[:, None, :] <= want[None, :, None] + 1e-9).sum(2) - 1
    idx = np.clip(idx, 0, c.shape[1] - 2)
    n = np.arange(len(c))[:, None]
    a, b = s[n, idx], s[n, idx + 1]
    f = ((want[None] - a) / np.maximum(b - a, 1e-9))[..., None]
    return c[n, idx] * (1 - f) + c[n, idx + 1] * f


def frames(c):
    """Two directions across each curve, carried along it without twist."""
    t = tangents(c)
    a = np.where(abs(t[:, 0, 2:3]) < .9, UP, np.array([1.0, 0, 0]))
    n = np.empty_like(c)
    n[:, 0] = unit(np.cross(t[:, 0], a))
    for i in range(1, c.shape[1]):
        m = n[:, i - 1]
        n[:, i] = unit(m - (m * t[:, i]).sum(1, keepdims=True) * t[:, i])
    return n, np.cross(t, n)


def wander(rng, n, k, cells):
    """n smooth random lines of k samples, about -1..1, with `cells` bends each."""
    x = np.linspace(0, cells, k)
    i = np.floor(x).astype(int)
    f = x - i
    f = f * f * (3 - 2 * f)
    g = rng.normal(0, .6, (n, int(cells) + 3))
    return g[:, i] * (1 - f) + g[:, i + 1] * f


# ---------------------------------------------------------------- where hair grows

class Scalp:
    def __init__(self, head, style, rng):
        self.head, self.st = head, style
        if "region" in style:                                      # a beard: a patch of the face, the same on both sides
            r = np.array(style["region"], float)
            e = np.vstack([np.linspace(a, b, 40, endpoint=False) for a, b in zip(r[:-1], r[1:])])
            e += np.stack([0 * e[:, 0], wander(rng, 1, len(e), len(r) * 3)[0] * style.get("hairline_wander", 1.0)], 1)
            self.patch = r
            self.line = np.vstack([e, e * [-1, 1]])
            return
        line = [tuple(p) for p in style.get("hairline", HAIRLINE[style["sex"]])]
        shift = style.get("hairline_shift", 0.0)
        half = spline([(a, e + (shift if a < 60 else 0)) for a, e in line], 160)
        # A hairline is never a drawn line: it wavers by a few millimetres, and not the same on both sides.
        poly = []
        for side in (1, -1):
            h = half.copy()
            w = wander(rng, 1, len(h), 22)[0] * style.get("hairline_wander", 1.6) + wander(rng, 1, len(h), 60)[0] * .8
            h[:, 1] += w * smoothstep(h[:, 0], 88, 40) + w * .7 * smoothstep(h[:, 0], 122, 135)
            poly.append(np.stack([side * h[:, 0], h[:, 1]], 1))
        self.line = np.vstack([poly[1][::-1], poly[0][1:]])

    def edge(self, p):
        """Centimetres inside (+) or outside (-) the hairline."""
        az, el = angles(p)
        inside = self._inside(az, el)
        d = direction(self.line[:, 0], self.line[:, 1])
        r = np.linalg.norm(p, axis=1)
        if "region" in self.st:
            inside = in_polygon(abs(az), el, self.patch[:, 0], self.patch[:, 1])
            near = np.where(inside, 1, -1) * cKDTree(d).query(unit(p))[0] * r
            for a, e, ra, re in self.st.get("holes", []):          # lips
                q = np.hypot((abs(az) - a) / ra, (el - e) / re)
                near = np.minimum(near, (q - 1) * np.radians(min(ra, re)) * r)
            return near
        near = cKDTree(d).query(unit(p))[0] * r
        return np.where(inside, near, -near)

    def _inside(self, az, el):
        # Around the ear the line runs back on itself, so it is a polygon, closed below the chin.
        x, y = np.r_[self.line[:, 0], 180, -180], np.r_[self.line[:, 1], 89.99, 89.99]
        ins = in_polygon(az, el, x, y)
        return ins | (el > 85)

    def roots(self, n, rng, density):
        """n roots, evenly spread (no two much closer than their neighbours), thinner where density(p, edge) says."""
        h = self.head
        az, el = angles(h.v[h.t].mean(1))
        ok = (el > -78)
        p, nor, k, bary = sample(h.v, h.t, n * 14, rng, np.where(ok, 1.0, 0))
        nor = unit(np.einsum("nij,ni->nj", h.vn[h.t[k]], bary))
        e = self.edge(p)
        d = density(p, e)
        keep = rng.random(len(p)) < d
        if "region" in self.st:                                    # not inside the mouth or the nose
            keep &= (h.dist(p + nor * .6) > .25) & (h.dist(p + nor * 1.2) > .6)
        p, nor, k, bary, e = p[keep], nor[keep], k[keep], bary[keep], e[keep]
        d = d[keep]
        # Drop the most crowded until n are left.
        while len(p) > n:
            q, near = cKDTree(p).query(p, k=2, workers=6)
            crowd = q[:, 1] * np.sqrt(d)
            cut = min(len(p) - n, max(1, len(p) // 6))
            victim = np.argsort(crowd)[:cut * 2]
            victim = victim[(near[victim, 1] > victim) | (rng.random(len(victim)) < .5)][:cut]
            m = np.ones(len(p), bool)
            m[victim] = False
            p, nor, k, bary, e, d = p[m], nor[m], k[m], bary[m], e[m], d[m]
        uv = np.einsum("nij,ni->nj", h.uv[k], bary)
        return p, nor, uv, e


# ---------------------------------------------------------------- the comb

class Comb:
    """Which way hair is combed at a place, and the numbers that vary over the scalp (length, lift...)."""

    def __init__(self, head, style):
        self.head = head
        part = style.get("part") or [[0, 85], [180, 80]]
        d = unit(spline(direction(*np.array(part, float).T), 40))
        self.part = self._onto(d)
        self.lead = style.get("part_pull", 1.0)
        self.back = np.array(style.get("back", [0, .25, 0]), float)     # added to "away from the parting"
        self.strokes = []
        for s in style.get("strokes", []):
            for m in ((1, -1) if s.get("mirror", True) and s["at"][0] not in (0, 180) else (1,)):
                self.strokes.append((direction(m * s["at"][0], s["at"][1]), np.radians(s.get("r", 25)),
                                     np.array(s["dir"], float) * [m, 1, 1], s.get("w", 1.0),
                                     s.get("mirror", True) and s["at"][0] not in (0, 180)))
        self.fields = {}
        for name in ("length", "lift", "volume", "hold", "rise"):
            v = style.get(name, 3.5)
            if isinstance(v, (int, float)):
                v = [[0, 90, v]]
            pts = []
            for a, e, x in v:
                pts.append((direction(a, e), x))
                if a not in (0, 180) and not style.get(name + "_one_side"):
                    pts.append((direction(-a, e), x))
            self.fields[name] = np.array([p[0] for p in pts]), np.array([p[1] for p in pts], float)

    def _onto(self, d):
        """Directions to points on the skin."""
        r = np.full(len(d), 3.0)
        for _ in range(60):
            r += np.maximum(-self.head.dist(d * r[:, None]), 0) * .8
        return d * r[:, None]

    def value(self, name, p):
        d, x = self.fields[name]
        w = np.arccos(np.clip(unit(p) @ d.T, -1, 1))
        w = np.exp(-(w / np.radians(22)) ** 2 + (w.min(1, keepdims=True) / np.radians(22)) ** 2)
        return (w * x).sum(1) / w.sum(1)

    def side(self, p):
        """Vector from the parting's nearest point."""
        d = ((p[:, None] - self.part[None]) ** 2).sum(2)
        w = np.exp(-(d - d.min(1, keepdims=True)) / 1.2)
        return p - (w[..., None] * self.part[None]).sum(1) / w.sum(1, keepdims=True)

    def at(self, p, n):
        off = self.side(p)
        c = unit(off) * self.lead + self.back
        if self.strokes:
            u = unit(p)
            tot = 1.0
            acc = c.copy()
            for d, r, v, w, paired in self.strokes:
                g = 3 * w * np.exp(-(np.arccos(np.clip(u @ d, -1, 1)) / r) ** 2)
                if paired:                                         # one of a pair keeps to its side of the parting
                    g *= np.clip(.5 + off[:, 0] * np.sign(d[0]) * 2, 0, 1)
                acc += g[:, None] * unit(v)
                tot = tot + g
            c = acc / np.reshape(tot, (-1, 1))
        c = c - (c * n).sum(1, keepdims=True) * n
        return unit(c)


# ---------------------------------------------------------------- growing

def grow(head, comb, roots, normals, L, st, rng, steps, ears, down):
    """Curves [N,steps,3] of length L each."""
    n = len(roots)
    ds = (L / (steps - 1))[:, None]
    lift = np.radians(comb.value("lift", roots) + rng.normal(0, st.get("lift_jitter", 5), n))[:, None]
    vol = comb.value("volume", roots)
    hold = comb.value("hold", roots)                              # cm over which the comb still leads
    gravity, turn = st.get("gravity", 1.0), st.get("turn", .9)
    cling = st.get("cling", 1.0)
    rise = comb.value("rise", roots)                              # cm of hair until it has its full height
    layer = rng.random(n) ** st.get("layer_power", 1.0)           # its own height within the thickness there
    # Not every hair obeys the comb: each is combed as if it stood a little to one side of its place.
    # Beside the parting more so: some lie across it, and no bare stripe shows.
    gap = np.sqrt(((roots[:, None] - comb.part[None, ::3]) ** 2).sum(2).min(1))
    stray = rng.normal(0, 1, (n, 3)) * (st.get("stray", .35) + st.get("part_mix", .45) * np.exp(-(gap / .9) ** 2)
                                         + st.get("down_stray", 1.6) * down)[:, None]
    d = normals * np.sin(lift) + comb.at(roots + stray, normals) * np.cos(lift)
    stand = rise * st.get("stand", .6)                            # cm over which the root keeps it up
    out = np.empty((n, steps, 3))
    out[:, 0] = roots
    x = roots.copy()
    s = np.zeros(n)
    for i in range(1, steps):
        nor, _, phi = head.skin(x, ears)
        lead = np.exp(-(s / hold) ** 2)
        want = (1 - np.exp(-s / rise)) * vol * (.25 + .75 * layer)
        over = np.clip((phi - want) / .8, -.6, 1.0)
        free = np.where(over > 0, cling * np.exp(-(s / (hold * st.get("cling_len", 1.6))) ** 2), 1.0)
        near = np.exp(-(np.maximum(phi, 0) / 4.0) ** 2)
        up = lift[:, 0] * np.exp(-(s / stand) ** 2)
        f = (lead[:, None] * (comb.at(x + stray, nor) * np.cos(up)[:, None] + nor * np.sin(up)[:, None])
             - UP * (gravity * (1 - lead) + st.get("gravity0", .15))[:, None]
             - nor * (over * free * near)[:, None])
        # On the shoulders it does not run out along the arm: it falls before them or behind them.
        low = smoothstep(-x[:, 2], 11, 15) * near
        f[:, 0] -= low * np.sign(x[:, 0]) * 1.1 * smoothstep(abs(x[:, 0]), 6, 11)
        f[:, 1] += low * np.where(x[:, 1] > SHOULDER, 1.0, -1.0) * 1.2 * np.exp(-((x[:, 1] - SHOULDER) / 5) ** 2)
        # Hair that rests on something slides along it.
        into = np.minimum((f * nor).sum(1), 0) * (phi < want + .15)
        f = unit(f - nor * into[:, None])
        d = unit(d + (f - d) * np.clip(ds * turn, 0, .8))
        x = x + d * ds
        nor, phi, _ = head.skin(x, ears)
        floor = np.minimum(.03 + .1 * s, .12 + .1 * layer)
        push = np.maximum(floor - phi, 0)
        x = x + nor * push[:, None]
        s = s + ds[:, 0]
        out[:, i] = x
    return out


def clear_of_head(head, c, ears=None, margin=.1, passes=3):
    """Pushes points out of the skin; the root stays."""
    k = c.shape[1]
    ramp = np.minimum(np.arange(k) / 3, 1) * margin
    for _ in range(passes):
        nor, phi, _ = head.skin(c, ears)
        push = np.maximum(ramp - phi, 0)
        push[:, 0] = 0
        c = c + nor * push[..., None]
    return c


def spread(head, c, L, st, ears):
    """Hair takes room: where more of it lies in a cell than hair can, it moves to where there is less."""
    limit, rounds = st.get("packing", 9.0), st.get("spread", 12)
    lo, shape = head.lo, head.shape
    root = c[:, :1].copy()
    k = c.shape[1]
    ramp = smoothstep(np.arange(k) / (k - 1), 0, .25)[None, :, None]
    ds = (L / (k - 1))[:, None]
    for _ in range(rounds):
        q = (c - lo) / VOX
        i = np.clip(q.round().astype(int), 0, shape - 1).reshape(-1, 3)
        flat = np.ravel_multi_index(i.T, shape)
        rho = np.bincount(flat, np.repeat(ds[:, 0], k), np.prod(shape)).reshape(shape)   # cm of hair a cell
        rho = gaussian_filter(rho.astype(np.float32), 1.0, truncate=2.5)
        press = np.maximum(rho - limit, 0) / limit
        press = press / (1 + press)
        press[head.phi < 0] = press.max()
        press = gaussian_filter(press, .7, truncate=2.5)
        step = head.look(c, np.stack(np.gradient(press), -1))
        step *= np.minimum(1, .8 / np.maximum(np.linalg.norm(step, axis=-1, keepdims=True), 1e-9))
        step = -step * ramp * .55
        face = (c[..., 1] < 0) & (abs(c[..., 0]) < -c[..., 1] * 1.2) & (c[..., 2] < 8)
        inward = face & (step[..., 0] * c[..., 0] < 0)             # there is always room before the face: not for hair
        step[inward] *= [.05, 1, 1]
        for _ in range(3):                                         # a strand moves as one, not point by point
            step[:, 1:-1] = .25 * step[:, :-2] + .5 * step[:, 1:-1] + .25 * step[:, 2:]
        c = c + step
        c = clear_of_head(head, c, ears, .08, 1)
        # Its length does not change.
        d = unit(np.diff(c, axis=1))
        c = np.concatenate([root, root + np.cumsum(d * ds[:, None], 1)], 1)
    return clear_of_head(head, c, ears, .08, 2)


def cut(c, L, st, rng):
    """Scissors: surfaces hair does not pass. Each [z at az 0, 45, 90, 135, 180] with a ragged edge."""
    s = np.linspace(0, 1, c.shape[1])
    keep = np.ones(len(c))
    for rule in st.get("cuts", []):
        az = np.degrees(np.arctan2(c[..., 0], -c[..., 1]))
        line = np.interp(abs(az), np.linspace(0, 180, len(rule["z"])), rule["z"])
        line = line + rng.normal(0, rule.get("ragged", .5), (len(c), 1))
        below = c[..., 2] < line
        if "from" in rule:                                         # only hair rooted in this range of angles
            a, e = angles(c[:, 0])
            below &= ((abs(a) >= rule["from"][0]) & (abs(a) <= rule["from"][1]) & (e >= rule["from"][2]))[:, None]
        i = np.where(below.any(1), below.argmax(1), c.shape[1] - 1)
        keep = np.minimum(keep, s[i])
    if (keep < 1).any():
        keep = np.maximum(keep, .06)
        c = at_fraction(c, keep[:, None] * s[None])
        L = L * keep
    return c, L


# ---------------------------------------------------------------- locks, curls, single hairs

def clump_ids(roots, spacing, rng, twist=None):
    """A clump for each root: the nearest of centres `spacing` cm apart."""
    pts = roots if twist is None else np.hstack([roots, twist])
    order = rng.permutation(len(roots))
    area = len(roots)
    want = max(3, int(st_area(roots) / (spacing ** 2 * .87)))
    want = min(want, area)
    # Far-apart centres: thin a random set like the roots.
    c = order[:min(len(order), want * 5)]
    while len(c) > want:
        d, near = cKDTree(pts[c]).query(pts[c], k=2)
        m = np.ones(len(c), bool)
        m[np.argsort(d[:, 1])[:max(1, min(len(c) - want, len(c) // 8))]] = False
        c = c[m]
    size = rng.uniform(0, spacing * .5, len(c))                    # some take more than their share
    d, i = cKDTree(pts[c]).query(pts, k=min(4, len(c)))
    i = i[np.arange(len(pts)), np.argmin(d - size[i], 1)]
    c = c[np.unique(i, return_inverse=True)[0]]
    i = np.unique(i, return_inverse=True)[1].ravel()
    return i, c


def st_area(roots):
    cell = np.unique((roots / 1.0).round().astype(int), axis=0)
    return len(cell) * .82


def clump(c, L, ids, centre, amount, start, power, rng, jitter=.25, tie=None):
    """Pulls strands to their clump's middle strand, more towards the tip."""
    n, k, _ = c.shape
    s = np.linspace(0, 1, k)
    mid, Lm = c[centre][ids], L[centre][ids]
    u = np.minimum(L / np.maximum(Lm, 1e-6), 1.35)[:, None] * s[None]
    if tie is not None:                                            # tied hair is level with its lock at the tie, not at the root
        u = np.clip(u + (np.where(tie > 0, tie[centre][ids] - tie, 0) / np.maximum(Lm, 1e-6))[:, None], 0, 1.2)
    k_ = k - 1
    x = np.clip(u * k_, 0, None)
    i = np.clip(np.floor(x).astype(int), 0, k_ - 1)
    f = (x - i)[..., None]
    r = np.arange(n)[:, None]
    target = mid[r, i] * (1 - f) + mid[r, i + 1] * f
    w = amount * smoothstep(s, start, 1.0)[None] ** power
    w = np.clip(w * (1 + rng.normal(0, jitter, (n, 1))), 0, .97) * smoothstep(L, .8, 5.0)[:, None]
    if tie is not None:
        w = np.where(tie[:, None] > 0, w * smoothstep(L[:, None] * s[None] - tie[:, None], -1, 3), w)
    return c + (target - c) * w[..., None]


def curl(c, L, ids, centre, st, rng, tie=None):
    """Each clump winds about its own line: `radius` cm, one turn each `pitch` cm, irregularly."""
    n, k, _ = c.shape
    m = len(centre)
    s = np.linspace(0, 1, k)
    cc, Lc = c[centre], L[centre]
    N, B = frames(cc)
    R = st["radius"] * np.exp(rng.normal(0, st.get("radius_var", .25), m))
    P = st["pitch"] * np.exp(rng.normal(0, st.get("pitch_var", .18), m))
    hand = np.where(rng.random(m) < .5, -1.0, 1.0)
    ph = rng.random(m) * 2 * np.pi
    turns = Lc / P
    phase = ph[:, None] + hand[:, None] * 2 * np.pi * (turns[:, None] * s + wander(rng, m, k, st.get("cells", 4)) * st.get("uneven", .18))
    grow_in = smoothstep(s[None] * Lc[:, None], st.get("from", .5), st.get("full", 5.0))
    amp = R[:, None] * grow_in * (1 + .35 * wander(rng, m, k, 5)) * (1 - st.get("tip_loose", 0) * s ** 3)
    flat = st.get("flat", 1.0)
    off = amp[..., None] * ((np.cos(phase) - np.cos(ph)[:, None] * (1 - grow_in))[..., None] * N
                            + flat * np.sin(phase)[..., None] * B)
    # Member strands take it at the same distance from the root, a little out of step.
    late = 0 if tie is None else (np.where(tie > 0, tie[centre][ids] - tie, 0) / np.maximum(Lc[ids], 1e-6))[:, None]
    u = np.clip((L / np.maximum(Lc[ids], 1e-6))[:, None] * s[None] + late + rng.normal(0, st.get("slip", .012), (n, 1)), 0, 1)
    x = u * (k - 1)
    i = np.clip(np.floor(x).astype(int), 0, k - 2)
    f = (x - i)[..., None]
    r = np.arange(n)[:, None]
    o = off[ids]
    o = o[r, i] * (1 - f) + o[r, i + 1] * f
    return c + (o - o[:, :1]) * np.exp(rng.normal(0, st.get("own", .12), (n, 1, 1)))


def rope(c, L, ids, centre, st, rng):
    """Locs and twists: each clump a cord of `radius` cm, its hairs winding round it."""
    n, k, _ = c.shape
    s = np.linspace(0, 1, k)
    mid = c[centre][ids]
    N, B = (f[ids] for f in frames(c[centre]))
    rad = st["radius"] * np.sqrt(rng.random(n)) * np.exp(rng.normal(0, st.get("own", .06), n))
    rad = rad * (1 + rng.normal(0, .15, len(centre)))[ids]
    ph = rng.random(n) * 2 * np.pi
    Lm = L[centre][ids]
    lumps = 1 + st.get("lumps", .12) * wander(rng, len(centre), k, 9)[ids]
    a = ph[:, None] + 2 * np.pi * Lm[:, None] * s / st.get("twist", 5.0)
    close = 1 - .55 * smoothstep(s, .93, 1.0)
    r = rad[:, None] * lumps * close
    cord = mid + r[..., None] * (np.cos(a)[..., None] * N + np.sin(a)[..., None] * B)
    w = smoothstep(s[None] * Lm[:, None], 0, st.get("from", 1.4))[..., None]
    return c * (1 - w) + cord * w, Lm


# ---------------------------------------------------------------- hair that is tied

def surface(head, d):
    """The skin in direction d: how far from the centre."""
    r = np.full(d.shape[:-1], 14.5)
    ears = np.ones(len(d), bool)
    for _ in range(18):
        r = r - np.clip(head.skin(d * r[..., None], ears)[1], -1, 3) * .8
    return r


def tied(head, roots, normals, t, rng, steps, flip=1):
    """Strands drawn over the head to one place and on from there: a tail, a braid, or a knot."""
    n = len(roots)
    F = np.array([flip, 1, 1])
    e = direction(*t["at"]) * F
    knot = e * (surface(head, e[None])[0] + t.get("out", .9))
    u0 = unit(roots)
    ang = np.arccos(np.clip(u0 @ e, -1, 1))
    k1 = steps // 3
    x = np.linspace(0, 1, k1)
    # Drawn round the head and not over the face: hair from the far side is led by way of `via`.
    va, ve, vk = t.get("via", [175, 45, 1.0])
    near, far = np.radians(t.get("via_from", [45, 115]))
    pull = vk * smoothstep(ang, near, far)
    if t.get("via_front"):                                         # only what grows before the ear goes round it
        pull = pull * (1 - smoothstep(angles(roots * F)[0], 84, 104))
    pull = pull[:, None]
    ctrl = unit(unit(u0 + e + 1e-3) + pull * 1.6 * direction(va, ve) * F)
    x_ = x[None, :, None]
    dirs = (1 - x_) ** 2 * u0[:, None] + 2 * x_ * (1 - x_) * ctrl[:, None] + x_ ** 2 * e
    r = surface(head, unit(dirs))
    layer = rng.random(n)
    # Hair from further off lies over the hair in between; slack hangs a little.
    h = t.get("lie", .15) + (t.get("volume", .8) * (.2 + .8 * layer) * np.clip(ang / 1.6, .15, 1))[:, None] * np.sin(np.pi * np.clip(x * .92 + .04, 0, 1)) ** .7
    over = unit(dirs) * (r + h * smoothstep(x, 0, .18) + .01)[..., None]
    over[:, 0] = roots
    disk = np.sqrt(rng.random(n))
    th = rng.random(n) * 2 * np.pi
    T = np.array(t["tail"], float) * F
    m = steps - k1
    kn = 240
    mid = np.vstack([knot[None], knot + T]) if len(T) else knot[None]
    cl = spline(mid, kn)
    cl[8:] = clear_of_head(head, cl[None, 8:], None, t.get("clear", .8), 4)[0]
    for _ in range(12):
        cl[1:-1] = .25 * cl[:-2] + .5 * cl[1:-1] + .25 * cl[2:]
    N, B = (f[0] for f in frames(cl[None]))
    full = np.linalg.norm(np.diff(cl, axis=0), axis=1).sum()
    part = np.exp(rng.normal(-.08, t.get("ragged", .10), n))
    part = np.clip(np.where(rng.random(n) < t.get("short", .12), part * rng.uniform(.45, .95, n), part), .15, 1.08)
    u = part[:, None] * np.linspace(0, 1, m + 1)[None, 1:]
    wide = np.interp(u, np.linspace(0, 1, len(t["wide"])), t["wide"])
    ox, oy = disk[:, None] * np.cos(th)[:, None] * wide, disk[:, None] * np.sin(th)[:, None] * wide * t.get("flat", 1.0)
    if "braid" in t:
        b = t["braid"]
        lane = rng.integers(0, 3, n)
        ph = (2 * np.pi * u * full / b["pitch"]) + (lane * 2 * np.pi / 3)[:, None]
        woven = 1 - smoothstep(u, b["until"], b["until"] + .03)
        slim = np.interp(u, [0, .1, b["until"], 1], [.8, 1, .72, .72])
        tight = 1 - .5 * np.exp(-((u - b["until"]) * full / .8) ** 2)     # the tie at the end
        ox = woven * slim * (b["swing"] * np.cos(ph) + ox / wide * b["cord"]) + (1 - woven) * ox
        oy = woven * slim * (b["swing"] * .55 * np.sin(2 * ph) + oy / wide * b["cord"] * .8) + (1 - woven) * oy
        ox, oy = ox * tight, oy * tight
    q = np.clip(u, 0, 1) * (kn - 1)
    i = np.clip(q.astype(int), 0, kn - 2)
    f = (q - i)[..., None]
    pick = lambda a: a[i] * (1 - f) + a[i + 1] * f
    after = pick(cl) + (u - np.clip(u, 0, 1))[..., None] * full * unit(cl[-1] - cl[-6])
    after = after + ox[..., None] * unit(pick(N)) + oy[..., None] * unit(pick(B))
    c = np.concatenate([over[:, :-1], after], 1)
    # The bend at the tie, without a corner.
    for _ in range(3):
        a, z = k1 - 4, k1 + 3
        c[:, a:z] = .25 * c[:, a - 1:z - 1] + .5 * c[:, a:z] + .25 * c[:, a + 1:z + 1]
    c = resample(c, steps)
    where = np.stack([30 + flip * 20 + disk * np.cos(th) * 3, disk * np.sin(th) * 3, np.full(n, 60.0)], 1)
    if "braid" in t:
        where[:, 0] += lane * 12
    return c, lengths(c), where, np.linalg.norm(np.diff(over, axis=1), axis=2).sum(1)


def frizz(c, L, amp, wave, rng, power=1.0):
    """Each hair's own wandering: amp cm at the tip, a bend each `wave` cm."""
    n, k, _ = c.shape
    N, B = frames(c)
    s = np.linspace(0, 1, k)
    cells = max(2, min(float(np.median(L)) / wave, k / 3))
    a = np.broadcast_to(np.asarray(amp, float), (n,))[:, None] * s[None] ** power
    return c + (a * wander(rng, n, k, cells))[..., None] * N + (a * wander(rng, n, k, cells))[..., None] * B


# ---------------------------------------------------------------- the whole

def make(head, st, seed=None, count=None, log=print):
    rng = np.random.default_rng(st.get("seed", 1) if seed is None else seed)
    n = count or st["count"]
    scalp, comb = Scalp(head, st, rng), Comb(head, st)
    soft = st.get("hairline_soft", .6)

    def density(p, e):
        az, _ = angles(p)
        w = soft * np.where(abs(az) > 88, .7, 1.0)
        d = np.clip(smoothstep(e, -.15, w) * .85 + .15 * (e > 0), 0, 1)
        # More roots where skin would show: along the parting, on the crown, behind the hairline.
        gap = np.sqrt(((p[:, None] - comb.part[None, ::3]) ** 2).sum(2).min(1))
        seen = np.maximum(1 - smoothstep(gap, .8, 4), .8 * (1 - smoothstep(e, .8, 3.5)))
        for t in st.get("ties", []):                               # and where tied hair leaves the rest
            if t["roots"][2] > -50:
                seen = np.maximum(seen, 1 - smoothstep(abs(angles(p)[1] - t["roots"][2]) * .17, .5, 2.0))
        d = d * (1 - st.get("favour", .5) * (1 - seen))
        # The down before the hairline: sparse, short, fine.
        if "region" not in st:
            d = np.where(e <= 0, st.get("down", .11) * np.clip(1 + e / .7, 0, 1), d)
        return d

    roots, nor, uv, edge = scalp.roots(n, rng, density)
    steps = st.get("steps", 40)
    L = comb.value("length", roots) * np.exp(rng.normal(0, st.get("length_var", .06), n))
    # The hairs of the edge are shorter and finer.
    fine = 1 - smoothstep(edge + rng.normal(0, .18, n), 0, st.get("edge_cm", .5))
    L *= 1 - fine * rng.uniform(.0, st.get("edge_short", .6), n)
    L = np.where(fine > .35, np.minimum(L, rng.uniform(1.0, st.get("edge_max", 4.5), n)), L)
    down = np.zeros(n, bool)
    if "region" not in st:
        down = (edge < .12) | ((edge < .4) & (rng.random(n) < .3))
        L = np.where(down, np.minimum(L, rng.uniform(.5, 2.4, n)), L)
    # Never all of one age: some are on their way up.
    young = rng.random(n) < st.get("young", .07)
    L = np.where(young, L * rng.uniform(.25, .85, n), L)
    az, el = angles(roots)
    ears = (el > st["over_ears"]) if "over_ears" in st else None
    c = grow(head, comb, roots, nor, L, st, rng, steps, ears, down)
    if st.get("spread", 12):
        c = spread(head, c, L, st, ears)
    c, L = cut(c, L, st, rng)
    where = roots.copy()                                          # what makes neighbours when locks form
    is_tied = np.zeros(n, bool)
    tie = np.zeros(n)                                              # cm of hair up to the tie
    for t in st.get("ties", []):
        for flip in ((1, -1) if t.get("mirror") else (1,)):
            a, e = angles(roots)
            a = a * flip
            lo, hi, low = t["roots"]
            m = (e + rng.normal(0, t.get("blend", 2), n) > low) & (a > lo) & (a < hi) & ~is_tied & ~(rng.random(n) < t.get("escape", .015))
            m &= ~((fine > .4) & (rng.random(n) < .5))
            c[m], L[m], where[m], tie[m] = tied(head, roots[m], nor[m], t, rng, steps, flip)
            is_tied |= m
            ears = m if ears is None else ears | m
    guides_from, guides_L = c.copy(), L.copy()
    if st.get("fine_steps", 0) > c.shape[1]:
        c = resample(c, st["fine_steps"])                         # curls need more points than the drape did
    side = np.sign(comb.side(roots)[:, :1]) * 3.0                 # no lock reaches over the parting
    ids = None
    for lv in st.get("clumps", []):
        ids, centre = clump_ids(where, lv["cm"], rng, side)
        if "bend" in lv:                                           # a lock goes its own way
            m = len(centre)
            bend = frizz(c[centre], L[centre], lv["bend"], lv.get("bend_wave", 7), rng, 1.3) - c[centre]
            c = c + bend[ids]
        if "rope" in lv:
            c, L = rope(c, L, ids, centre, lv["rope"], rng)
        elif "curl" in lv:
            c = clump(c, L, ids, centre, lv["pull"], lv.get("start", .05), lv.get("power", 1), rng, lv.get("jitter", .2), tie)
            c = curl(c, L, ids, centre, lv["curl"], rng, tie)
        else:
            c = clump(c, L, ids, centre, lv["pull"], lv.get("start", .05), lv.get("power", 1), rng, lv.get("jitter", .25), tie)
    amp = np.full(n, st.get("frizz", .15)) * np.exp(rng.normal(0, .5, n))
    fly = rng.random(n) < st.get("fly", .03)
    amp[fly] *= st.get("fly_times", 5)
    c = frizz(c, L, np.minimum(amp * np.clip(L / 10, .25, 1.5), 1.2), st.get("frizz_wave", 4), rng, .8)
    c = clear_of_head(head, c, ears)
    # Single hairs that would cross the face, or run round an arm, end before it; a few may stay.
    if "region" not in st:
        az, el = angles(c)
        on = (abs(c[..., 0]) > 13.5) & (c[..., 2] < -13)
        if not st.get("fringe"):
            on |= (abs(az) < st.get("face_az", 34)) & (el < st.get("face_el", 36)) & (c[..., 2] > -15) & (head.dist(c) < 1.1)
        on &= ~is_tied[:, None]
        astray = on.any(1) & (L > 1.5) & (rng.random(n) > st.get("face_keep", .004))
        s_ = np.linspace(0, 1, c.shape[1])
        end = np.clip(s_[on.argmax(1)] * rng.uniform(.55, .95, n), .8 / L, 1)
        c[astray] = at_fraction(c[astray], end[astray][:, None] * s_[None])
        L = np.where(astray, L * end, L)
        fly = fly | on.any(1)
    w = st.get("width", .0085) * np.exp(rng.normal(0, .12, n)) * (1 - .45 * fine) * np.where(fly | young, .8, 1)
    ng = st.get("guides", 220)
    gi = far_apart(roots, ng, rng)
    log(f"{st['name']}: {n} strands, length {np.median(L):.1f} cm (longest {L.max():.1f})")
    return {"curves": c, "L": L, "width": w, "uv": uv, "clump": ids if ids is not None else np.zeros(n, int), "roots": roots,
            "guides": resample(guides_from[gi], 12), "guide_uv": uv[gi], "loose": fly | young | (fine > .3)}


def far_apart(p, n, rng):
    c = rng.permutation(len(p))[:n * 8]
    while len(c) > n:
        d = cKDTree(p[c]).query(p[c], k=2)[0][:, 1]
        m = np.ones(len(c), bool)
        m[np.argsort(d)[:max(1, min(len(c) - n, len(c) // 8))]] = False
        c = c[m]
    return c


def pack(g, st, head, rng):
    """The arrays of CONTRACT.md: curves of as many points as their length and bend need, shuffled."""
    c, L = g["curves"], g["L"]
    lo, hi = st.get("points", [8, 24])
    gap = st.get("point_gap", 1.2)
    k = np.clip(np.ceil(L / gap).astype(int) + 1, lo, hi)
    k = lo + ((k - lo + 1) // 2) * 2
    pts, counts, wid, idx = [], [], [], []
    for m in np.unique(k):
        sel = np.flatnonzero(k == m)
        r = resample(c[sel], m)
        s = np.linspace(0, 1, m)
        taper = 1 - (1 - st.get("tip", .35)) * smoothstep(s, st.get("taper_from", .55), 1)
        taper = taper * (.8 + .2 * smoothstep(s, 0, .06))
        pts.append(r.reshape(-1, 3))
        counts.append(np.full(len(sel), m))
        wid.append((g["width"][sel][:, None] * taper).ravel())
        idx.append(sel)
    counts, idx = np.concatenate(counts), np.concatenate(idx)
    pts, wid = np.vstack(pts), np.concatenate(wid)
    off = np.r_[0, np.cumsum(counts)]
    # Unreal thins a groom by keeping the first strands: a random order, the loose and the finest hairs in the last part.
    order = np.argsort(rng.random(len(counts)) + .75 * g["loose"][idx])
    take = np.concatenate([np.arange(off[i], off[i + 1]) for i in order])
    G, gk = len(g["guides"]), g["guides"].shape[1]
    return {
        "points": (np.vstack([pts[take], g["guides"].reshape(-1, 3)]) + head.centre).astype(np.float32) / 100,
        "counts": np.r_[counts[order], np.full(G, gk)].astype(np.int32),
        "width": np.r_[wid[take], np.full(G * gk, st.get("width", .0085))].astype(np.float32),
        "guide": np.r_[np.zeros(len(order)), np.ones(G)].astype(np.uint8),
        "group": np.zeros(len(order) + G, np.int32),
        "root_uv": np.vstack([g["uv"][idx][order], g["guide_uv"]]).astype(np.float32),
        "clump": np.r_[g["clump"][idx][order], np.full(G, -1)].astype(np.int32),
    }


def check(a, head):
    """What the contract asks, as numbers; raises when a groom would not import or would show roots off the skin."""
    n = a["counts"]
    assert n.sum() == len(a["points"]) == len(a["width"]) and n.min() >= 2 and n.max() <= 64
    assert np.isfinite(a["points"]).all() and (a["width"] > 0).all()
    p = a["points"].astype(float) * 100 - head.centre
    first = np.r_[0, np.cumsum(n)[:-1]]
    tri = head.v[head.t]
    near = cKDTree(tri.mean(1)).query(p[first], k=60, workers=6)[1]
    off = np.min([plane_distance(p[first], tri[near[:, j]]) for j in range(60)], 0)
    drawn = a["guide"] == 0
    body = np.ones(len(p), bool)
    body[first] = False
    deep = head.dist(p[body])
    r = {"strands": int(drawn.sum()), "guides": int((~drawn).sum()), "points": int(n[drawn].sum()),
         "points_max": int(n.max()), "root_off_mm": float(off.max() * 10), "inside_pct": float((deep < -.05).mean() * 100),
         "width_um": float(np.median(a["width"][first]) * 1e4)}
    assert r["root_off_mm"] < .5, r
    return r


def plane_distance(p, t):
    """Distance to the triangle's plane where p stands over the triangle; elsewhere to its nearest corner."""
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    n = np.cross(b - a, c - a)
    aa = np.maximum((n * n).sum(1), 1e-12)
    q = [(np.cross(v - u, p - u) * n).sum(1) / aa for u, v in ((a, b), (b, c), (c, a))]
    over = np.min(q, 0) > -1e-3
    corner = np.min([np.linalg.norm(p - x, axis=1) for x in (a, b, c)], 0)
    return np.where(over, abs(((p - a) * n).sum(1)) / np.sqrt(aa), corner)
