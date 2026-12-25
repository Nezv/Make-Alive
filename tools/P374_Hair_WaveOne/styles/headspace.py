"""The head as the generator sees it: centimetres about a centre inside the skull, a signed distance field to keep hair
off the skin, and directions on the scalp as two angles (az, el) that mean the same on every head.

az: 0 = the face, 90 = the head's own left (+X), 180 = the back.  el: 0 = level with the centre, 90 = the top."""
import hashlib
import pathlib
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter
from scipy.spatial import ConvexHull, cKDTree

VOX = 0.4  # cm


def unit(v, axis=-1):
    return v / np.maximum(np.linalg.norm(v, axis=axis, keepdims=True), 1e-9)


def direction(az, el):
    az, el = np.radians(az), np.radians(el)
    return np.stack([np.sin(az) * np.cos(el), -np.cos(az) * np.cos(el), np.sin(el)], -1)


def angles(p):
    d = unit(p)
    return np.degrees(np.arctan2(d[..., 0], -d[..., 1])), np.degrees(np.arcsin(np.clip(d[..., 2], -1, 1)))


def sample(v, t, n, rng, weight=None):
    """n random points on the triangles: positions, normals, triangle, barycentrics."""
    a, b, c = (v[t[:, i]] for i in range(3))
    nor = np.cross(b - a, c - a)
    area = np.linalg.norm(nor, axis=1)
    w = area if weight is None else area * weight
    k = rng.choice(len(t), n, p=w / w.sum())
    r = np.sqrt(rng.random(n))
    s = rng.random(n)
    bary = np.stack([1 - r, r * (1 - s), r * s], 1)
    return np.einsum("nij,ni->nj", v[t[k]], bary), unit(nor)[k], k, bary


POOL = ThreadPoolExecutor(6)


def parallel(fn, p, size=60000):
    """fn over a long array of points in a few threads (numpy lets go of the lock)."""
    q = p.reshape(-1, 3)
    if len(q) <= size:
        r = fn(q)
    else:
        r = np.concatenate(list(POOL.map(fn, [q[i:i + size] for i in range(0, len(q), size)])))
    return r.reshape(p.shape[:-1] + r.shape[1:])


def trilinear(grid, p, lo):
    q = ((p - lo) / VOX).astype(np.float32)
    nx, ny, nz, m = grid.shape
    q = np.clip(q, 0, np.array([nx, ny, nz], np.float32) - 1.001)
    i = q.astype(np.int32)
    f = q - i
    at = (i[:, 0] * ny + i[:, 1]) * nz + i[:, 2]
    g = grid.reshape(-1, m)
    fx, fy, fz = f[:, 0:1], f[:, 1:2], f[:, 2:3]
    r = 0
    for dx in (0, 1):
        wx = fx if dx else 1 - fx
        for dy in (0, 1):
            wy = wx * (fy if dy else 1 - fy)
            for dz in (0, 1):
                r = r + wy * (fz if dz else 1 - fz) * g[at + (dx * ny + dy) * nz + dz]
    return r


class Head:
    def __init__(self, path, cache):
        path = pathlib.Path(path)
        d = np.load(path)
        v = d["v"].astype(np.float64) * 100
        # The skin: the material with the most triangles (teeth, eyes and lashes are the others).
        t = d["t"][d["mat"] == np.bincount(d["mat"]).argmax()]
        uv = d["uv"][d["mat"] == np.bincount(d["mat"]).argmax()]
        top = v[t.ravel(), 2].max()
        s = v[t.ravel()]
        s = s[(s[:, 2] > top - 9) & (abs(s[:, 0]) < 3)]
        self.centre = np.array([0, (s[:, 1].min() + s[:, 1].max()) / 2, top - 11.0])
        self.v, self.t, self.uv, self.top = v - self.centre, t, uv, 11.0
        self.body = None
        if "body_v" in d:
            self.body = d["body_v"].astype(np.float64) * 100 - self.centre, d["body_t"]
        # Vertex normals, smooth over the seams of the UV map.
        key = np.unique(np.round(self.v, 3), axis=0, return_inverse=True)[1].ravel()
        a, b, c = (self.v[t[:, i]] for i in range(3))
        fn = np.cross(b - a, c - a)
        acc = np.zeros((key.max() + 1, 3))
        for i in range(3):
            np.add.at(acc, key[t[:, i]], fn)
        self.vn = unit(acc)[key]
        self._field(path, pathlib.Path(cache))
        # The ears, as an egg each: hair that covers them lies on the egg and not on every fold.
        az, el = angles(self.v)
        e = self.v[(az > 86) & (az < 122) & (el > -38) & (el < 6)]
        e = e[e[:, 0] > np.percentile(e[:, 0], 70)]
        lo, hi = e.min(0), e.max(0)
        self.ear = np.array([hi[0] - 2.4, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2])
        self.ear_r = np.array([2.1, (hi[1] - lo[1]) / 2 + .9, (hi[2] - lo[2]) / 2 + 1.1])

    def _field(self, path, cache):
        # Room for hair to the waist, and for what stands off the head.
        self.lo = np.array([-26.0, -24.0, -46.0])
        self.shape = np.ceil((np.array([26.0, 28.0, 19.0]) - self.lo) / VOX).astype(int)
        tag = hashlib.md5(path.read_bytes() + b"v6" + str(VOX).encode()).hexdigest()[:10]
        f = cache / f"sdf_{tag}.npy"
        if f.exists():
            self.phi = np.load(f)
        else:
            rng = np.random.default_rng(0)
            p, n, k, bary = sample(self.v, self.t, 260000, rng)
            n = unit(np.einsum("nij,ni->nj", self.vn[self.t[k]], bary))
            if self.body is not None:
                bv, bt = self.body
                keep = bv[bt].mean(1)[:, 2] > -60
                q, m, _, _ = sample(bv, bt[keep], 200000, rng)
                p, n = np.vstack([p, q + m]), np.vstack([n, m])       # a centimetre of clothes
            # Far cells take the nearest surface cell (one pass over the grid); near ones the nearest samples.
            q = np.clip(((p - self.lo) / VOX).round().astype(int), 0, self.shape - 1)
            flat = np.ravel_multi_index(q.T, self.shape)
            hit = np.bincount(flat, minlength=self.shape.prod())
            mean = np.stack([np.bincount(flat, a, len(hit)) for a in np.hstack([p, n]).T], 1) / np.maximum(hit, 1)[:, None]
            dist, near = distance_transform_edt((hit == 0).reshape(self.shape), sampling=VOX, return_indices=True)
            i = np.ravel_multi_index(near.reshape(3, -1), self.shape)
            g = np.stack(np.meshgrid(*[np.arange(s) * VOX for s in self.shape], indexing="ij"), -1).reshape(-1, 3) + self.lo
            side = np.einsum("nj,nj->n", mean[i, 3:], g - mean[i, :3])
            dist = np.linalg.norm(g - mean[i, :3], axis=1)
            close = np.flatnonzero(dist < 1.2)
            d4, i4 = cKDTree(p).query(g[close], k=4, workers=6)
            side[close] = np.einsum("nkj,nkj->nk", n[i4], g[close][:, None] - p[i4]).mean(1)
            dist[close] = d4[:, 0]
            # Thin parts (the ears) have two sides in one cell, and the sign goes wrong in a ray behind them. Beyond the
            # head's hull nothing is inside.
            up = g[:, 2] > -12
            hull = ConvexHull(self.v[self.t.ravel()][self.v[self.t.ravel()][:, 2] > -13]).equations
            out = np.zeros(len(g), bool)
            for i0 in range(0, len(hull), 64):
                w = np.flatnonzero(up & ~out & (side < 0))
                if len(w):
                    out[w] = (g[w] @ hull[i0:i0 + 64, :3].T + hull[i0:i0 + 64, 3] > .1).any(1)
            side[out] = 1
            self.phi = np.where(side < 0, -dist, dist).reshape(self.shape).astype(np.float32)
            for old in cache.glob("sdf_*.npy"):
                if old.stat().st_size and len(list(cache.glob("sdf_*.npy"))) > 4:
                    old.unlink()
                    break
            np.save(f, self.phi)
        self.soft = gaussian_filter(self.phi, 1.6)          # what hair flows over: ears and jaw rounded off
        g = np.gradient(gaussian_filter(self.phi, 1.0), VOX)
        # Normal, distance, soft distance side by side, so that one look-up brings them all.
        self.all = np.stack([*g, self.phi, self.soft], -1).astype(np.float32)

    def look(self, p, field=None):
        """[normal, distance, soft distance] at points; or any grids of the same shape, stacked last."""
        return parallel(lambda q: trilinear(self.all if field is None else field, q, self.lo), p)

    def skin(self, p, over_ears=None):
        """Outward normal, distance, soft distance; `over_ears` (a bool for each strand): these take the ears as eggs."""
        q = self.look(p)
        n, phi, soft = unit(q[..., :3]), q[..., 3], q[..., 4]
        if over_ears is not None and over_ears.any():
            m = over_ears
            x = p[m]
            side = np.where(x[..., :1] < 0, -1.0, 1.0) * [1, 0, 0] + [0, 1, 1]
            u = (x * side - self.ear) / self.ear_r
            r = np.linalg.norm(u, axis=-1)
            d = (r - 1) * 2.1
            nn = unit(u / self.ear_r) * side
            phi[m] = np.minimum(phi[m], d)
            w = np.clip(.5 + (soft[m] - d) / 2.4, 0, 1)            # the two shapes run into each other
            n[m] = unit(n[m] * (1 - w)[..., None] + nn * w[..., None])
            soft[m] = soft[m] * (1 - w) + d * w - 1.2 * w * (1 - w)
        return n, phi, soft

    def dist(self, p, soft=False):
        return self.look(p, self.all[..., 4:5] if soft else self.all[..., 3:4])[..., 0]

    def normal(self, p):
        return unit(self.look(p, self.all[..., :3]))
