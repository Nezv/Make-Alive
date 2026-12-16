"""Cloth as lofted rings (S065): a mesh of shells, the fit pass, patches laid on a shell, hems with thickness."""
import numpy as np
from mathutils import Vector

from body import normals_of, tree


class Mesh:
    def __init__(self):
        self.v, self.f, self.mat, self.part = [], [], [], []
        self.sharp = set()

    def add(self, points):
        base = len(self.v)
        self.v += [np.array(p, float) for p in points]
        return list(range(base, len(self.v)))

    def face(self, ids, mat, part="detail"):
        out = []
        for i in ids:
            if i not in out:
                out.append(i)
        if len(out) >= 3:
            self.f.append(out)
            self.mat.append(mat)
            self.part.append(part)

    def edge(self, a, b):
        self.sharp.add((min(a, b), max(a, b)))

    def loop(self, ids, closed=True):
        for i in range(len(ids) - (0 if closed else 1)):
            self.edge(ids[i], ids[(i + 1) % len(ids)])

    def bridge(self, a, b, mat, part="detail", closed=True):
        n = len(a)
        mats = mat if callable(mat) else (lambda i: mat)
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            self.face((a[i], a[j], b[j], b[i]), mats(i), part)

    def arrays(self, parts=None):
        v = np.array(self.v)
        t = []
        for f, p in zip(self.f, self.part):
            if parts is None or p in parts:
                t += [(f[0], f[k], f[k + 1]) for k in range(1, len(f) - 1)]
        return v, np.array(t)

    def triangles(self):
        return sum(len(f) - 2 for f in self.f)

    def merge(self, other):
        base = len(self.v)
        self.v += other.v
        self.f += [[i + base for i in f] for f in other.f]
        self.mat += other.mat
        self.part += other.part
        self.sharp |= {(a + base, b + base) for a, b in other.sharp}

    # ---- orientation ----------------------------------------------------------------------------------------------
    def orient(self, target):
        """Every connected shell wound the same way round, its faces looking away from the body."""
        edges = {}
        for k, f in enumerate(self.f):
            for i in range(len(f)):
                a, b = f[i], f[(i + 1) % len(f)]
                edges.setdefault((min(a, b), max(a, b)), []).append(k)
        done = [False] * len(self.f)
        for first in range(len(self.f)):
            if done[first]:
                continue
            done[first] = True
            shell, stack = [first], [first]
            while stack:
                k = stack.pop()
                f = self.f[k]
                for i in range(len(f)):
                    a, b = f[i], f[(i + 1) % len(f)]
                    for other in edges[(min(a, b), max(a, b))]:
                        if done[other]:
                            continue
                        g = self.f[other]
                        if any(g[m] == a and g[(m + 1) % len(g)] == b for m in range(len(g))):
                            self.f[other] = g[::-1]
                        done[other] = True
                        shell.append(other)
                        stack.append(other)
            score = 0.0
            for k in shell:
                pts = [self.v[i] for i in self.f[k]]
                c = sum(pts) / len(pts)
                n = np.zeros(3)
                for i in range(len(pts)):
                    (ax, ay, az), (bx, by, bz) = pts[i].tolist(), pts[(i + 1) % len(pts)].tolist()
                    n += (ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx)
                hit = target.bvh.find_nearest(Vector(c))
                away = c - np.array(hit[0])
                score += float(n @ away)
            if score < 0:
                for k in shell:
                    self.f[k] = self.f[k][::-1]

    def vertex_normals(self):
        v, t = self.arrays()
        return normals_of(v, t)[0]

    # ---- fit ------------------------------------------------------------------------------------------------------
    def fit(self, pairs, clear=0.0035, rounds=14, limit=0.018, outward=False):
        """pairs: (part name, target Surface, mask(points)->bool or None). Pushes each shell part outward until no
        point of its target comes through it and none of its own vertices lies under the target."""
        used = sorted({i for f in self.f for i in f})
        middle = [i for i in used if abs(self.v[i][0]) < 1e-6]  # seams on the midline stay on it
        self.orient(pairs[0][1])
        start = {i: self.v[i].copy() for i in used}
        for _ in range(rounds):
            v = np.array(self.v)
            vn = self.vertex_normals()
            move = np.zeros(len(v))
            toward = np.zeros((len(v), 3))
            for part, target, mask in pairs:
                _, t = self.arrays((part,))
                if not len(t):
                    continue
                bvh = tree(v, t)
                keep = np.ones(len(target.p), bool) if mask is None else mask(target.p)
                for p, n in zip(target.p[keep], target.n[keep]):
                    p, n = Vector(p), Vector(n)
                    hit = bvh.ray_cast(p - n * 0.001, n, 0.05)
                    if hit[0] is not None and hit[1].dot(n) > 0:
                        need = clear - (hit[3] - 0.001)
                    else:
                        hit = bvh.ray_cast(p + n * 0.0005, -n, 0.028)
                        if hit[0] is None or hit[1].dot(n) <= 0.2:
                            continue
                        need = hit[3] + clear
                    if need > 0:
                        for i in t[hit[2]]:
                            move[i] = max(move[i], need)
                            toward[i] += need * np.array(n)
                # the cloth's own points and face middles stay outside
                probes = [((i,), v[i]) for i in np.unique(t)]
                probes += [(tuple(f), v[f].mean(axis=0)) for f in t]
                probes += [(pair, v[list(pair)].mean(axis=0)) for pair in
                           {tuple(sorted((int(f[k]), int(f[k - 1])))) for f in t for k in range(3)}]
                for ids, p in probes:
                    hit = target.bvh.find_nearest(Vector(p))
                    q, n = np.array(hit[0]), np.array(hit[1])
                    depth = float((p - q) @ n)
                    if hit[3] < 0.03 and depth < clear * 0.6 and abs(depth) > 0.5 * hit[3]:
                        for i in ids:
                            move[i] = max(move[i], (clear * 0.6 - depth) * 0.8)
                            toward[i] += (clear * 0.6 - depth) * n
            if move.max() < 2e-4:
                break
            spread = move.copy()
            for f in self.f:
                top = max(move[i] for i in f)
                for i in f:
                    spread[i] = max(spread[i], top * 0.35)
            for i in used:
                if spread[i] > 0:
                    way = vn[i]
                    if outward and np.linalg.norm(toward[i]) > 1e-9:
                        way = toward[i] / np.linalg.norm(toward[i])
                    self.v[i] = self.v[i] + way * min(spread[i] * 1.05, 0.012)
            for i in used:  # no point runs off chasing a target it cannot satisfy
                off = self.v[i] - start[i]
                d = np.linalg.norm(off)
                if d > limit:
                    self.v[i] = start[i] + off * (limit / d)
            for i in middle:
                self.v[i][0] = 0.0

    # ---- thickness ------------------------------------------------------------------------------------------------
    def rim(self, thick=0.0035, depth=0.012, only=("trunk", "legs", "arm"), mat=None):
        """Every open edge is turned in: a lip of the cloth's thickness and a short lining behind it."""
        count, owner = {}, {}
        for k, f in enumerate(self.f):
            for i in range(len(f)):
                a, b = f[i], f[(i + 1) % len(f)]
                e = (min(a, b), max(a, b))
                count[e] = count.get(e, 0) + 1
                owner[e] = (k, a, b)
        open_edges = [owner[e] for e, c in count.items() if c == 1]
        open_edges = [o for o in open_edges if self.part[o[0]] in only]
        vn = self.vertex_normals()
        around = {}
        for k, f in enumerate(self.f):
            for i in f:
                around.setdefault(i, []).append(k)
        inner, lining = {}, {}
        ends = {i for _, a, b in open_edges for i in (a, b)}
        for i in sorted(ends):
            into = []
            for k in around[i]:
                for j in self.f[k]:
                    if j not in ends:
                        into.append(self.v[j] - self.v[i])
            if not into:
                for k in around[i]:
                    into.append(sum(self.v[j] for j in self.f[k]) / len(self.f[k]) - self.v[i])
            d = sum(into) / len(into)
            d = d - vn[i] * (d @ vn[i])
            length = np.linalg.norm(d)
            d = d / max(length, 1e-9)
            inner[i] = self.add([self.v[i] - vn[i] * thick])[0]
            lining[i] = self.add([self.v[i] - vn[i] * thick + d * min(depth, length * 0.8)])[0]
        for k, a, b in open_edges:
            m = self.mat[k] if mat is None else mat
            self.face((b, a, inner[a], inner[b]), m, "rim")
            self.face((inner[b], inner[a], lining[a], lining[b]), m, "rim")
            self.edge(a, b)
            self.edge(inner[a], inner[b])

    # ---- small separate lofts ------------------------------------------------------------------------------------
    def slab(self, top, under, mat, sharp=True):
        """A patch with thickness: `top` and `under` are grids [rows][cols] of points; the top and the four side
        walls are built (the underside lies against the cloth)."""
        rows, cols = len(top), len(top[0])
        ids = [self.add(r) for r in top]
        for r in range(rows - 1):
            self.bridge(ids[r], ids[r + 1], mat, closed=False)
        ring = ids[0][:] + [ids[r][-1] for r in range(1, rows)] + ids[-1][-2::-1] + [ids[r][0] for r in
                                                                                    range(rows - 2, 0, -1)]
        low = [under[0][c] for c in range(cols)] + [under[r][-1] for r in range(1, rows)] \
            + [under[-1][c] for c in range(cols - 2, -1, -1)] + [under[r][0] for r in range(rows - 2, 0, -1)]
        base = self.add(low)
        self.bridge(ring, base, mat)
        if sharp:
            self.loop(ring)
        return ids

    def tube(self, path, radius, mat, sides=4, squash=1.0, side_hint=(1, 0, 0), cap=True):
        """A strap or cord along a path."""
        rings = []
        for i, p in enumerate(path):
            d = np.array(path[min(i + 1, len(path) - 1)]) - np.array(path[max(i - 1, 0)])
            d /= np.linalg.norm(d)
            a = np.array(side_hint, float)
            a = a - d * (a @ d)
            a /= np.linalg.norm(a)
            b = np.cross(d, a)
            r = radius[i] if hasattr(radius, "__len__") else radius
            rings.append(self.add([np.array(p) + (a * np.cos(k * 2 * np.pi / sides + np.pi / sides)
                                                  + b * squash * np.sin(k * 2 * np.pi / sides + np.pi / sides)) * r
                                   for k in range(sides)]))
        for p, q in zip(rings, rings[1:]):
            self.bridge(p, q, mat)
        if cap:
            self.face(rings[0][::-1], mat)
            self.face(rings[-1], mat)
            self.loop(rings[0])
            self.loop(rings[-1])
        return rings

    def button(self, at, normal, radius, mat, high=0.004, sides=6):
        n = normal / np.linalg.norm(normal)
        a = np.cross(n, (0, 0, 1.0))
        a /= np.linalg.norm(a)
        b = np.cross(n, a)
        ring = [np.cos(k * 2 * np.pi / sides) * a + np.sin(k * 2 * np.pi / sides) * b for k in range(sides)]
        low = self.add([at + r * radius - n * 0.002 for r in ring])
        up = self.add([at + r * radius * 0.82 + n * high for r in ring])
        self.bridge(low, up, mat)
        self.face(up, mat)
        self.loop(up)


class Skin:
    """Reading a finished shell: where a ray from inside leaves it, to lay seams, pockets and cords on it."""

    def __init__(self, mesh, parts):
        self.v, self.t = mesh.arrays(parts)
        self.bvh = tree(self.v, self.t)

    def out(self, origin, direction):
        """The outermost point of the shell along a ray, with the face's normal."""
        o, d = Vector(origin), Vector(direction).normalized()
        best, at = None, o
        for _ in range(8):
            hit = self.bvh.ray_cast(at, d, 1.0)
            if hit[0] is None:
                break
            best = hit
            at = hit[0] + d * 1e-4
        if best is None:
            q = self.bvh.find_nearest(o + d * 0.15)
            best = q
        n = np.array(best[1])
        if n @ np.array(d) < 0:
            n = -n
        return np.array(best[0]), n

    def near(self, point):
        q = self.bvh.find_nearest(Vector(point))
        return np.array(q[0]), np.array(q[1])
