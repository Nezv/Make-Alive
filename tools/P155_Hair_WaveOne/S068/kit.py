"""Building blocks for the male hair and beards (S068): locks lofted along curves, caps and shells grown from the
standard head. Every position comes from the head standard (S069): points on its surfaces, or metres from them on the
standard head. Runs inside Blender."""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "head"))
import head_standard as hs  # noqa: E402

OUT_LEAST = 0.0012        # on the standard head nothing comes closer to the skin than this
SHARP = 38.0              # degrees between faces from which an edge is a crease


class Style:
    """The standard male head, and points on it as the tables write them."""

    def __init__(self, sex="male"):
        self.std = hs.standard(sex)
        self.scalp_mid = self.std.pivot("scalp")
        self.beard_mid = self.std.pivot("beard") if "beard" in self.std.surfaces else None

    # -- points ("s": on the scalp, "c": about the scalp's middle, "k": on the skin, "b": on the beard surface)
    def point(self, spec):
        kind, *a = spec
        if kind == "s":                       # around, up, lift
            return self.std.at("scalp", *a)[0]
        if kind == "b":                       # around, up, lift[, drop, forward]
            p = self.std.at("beard", *a[:3])[0]
            drop, forward = (list(a[3:]) + [0, 0])[:2]
            return p + np.array([0.0, -forward, -drop])
        if kind == "c":                       # around, height from the scalp's middle, distance from its upright axis
            around, dz, r = a
            t = math.radians(around)
            return self.scalp_mid + np.array([math.sin(t) * r, -math.cos(t) * r, dz])
        if kind == "k":                       # around, height, lift: the skin seen from outside at that height
            around, dz, lift = a
            t = math.radians(around)
            d = np.array([math.sin(t), -math.cos(t), 0.0])
            c = self.scalp_mid + np.array([0, 0, dz])
            hit = self.std.bvh.ray_cast(Vector(c + d * 0.3), Vector(-d))[0]
            assert hit is not None, f"no skin at {spec}"
            return np.array(hit) + d * lift
        raise ValueError(spec)

    def outward(self, p, surface):
        """Which way a lock's outer side faces at p."""
        if surface == "scalp":
            m = self.scalp_mid
            d = p - np.array([m[0], m[1], min(p[2], m[2])])
        else:
            m = self.beard_mid
            d = p - np.array([m[0], m[1], max(min(p[2], m[2]), m[2] - 0.055)])
        return d / max(np.linalg.norm(d), 1e-9)

    # -- keeping out of the head
    def clear(self, v, faces, least=OUT_LEAST, reach=0.03, rounds=10):
        """Moves vertices (in place) until they and samples of their faces are `least` outside the standard head."""
        v = np.asarray(v, float)
        weights = []
        for f in faces:
            n = len(f)
            rows = [np.full(n, 1 / n)]
            for k in range(n):
                for t in (0.5,):
                    w = np.zeros(n)
                    w[k], w[(k + 1) % n] = 1 - t, t
                    rows.append(w)
                    rows.append((w + 1 / n) / 2)
            weights.append(np.array(rows))
        for _ in range(rounds):
            move, most = np.zeros_like(v), np.zeros(len(v))
            for i, p in enumerate(v):
                short, n = self._short(p, least, reach)
                if short > most[i]:
                    most[i], move[i] = short, n * short
            for f, w in zip(faces, weights):
                f = list(f)
                for q in w @ v[f]:
                    short, n = self._short(q, least * 0.6, reach)
                    if short > 0:
                        for i in f:
                            if short * 1.15 > most[i]:
                                most[i], move[i] = short * 1.15, n * short * 1.15
            if most.max() < 2e-5:
                break
            v += move
        return v

    def _short(self, p, least, reach):
        """How far p has to move to be `least` outside, and which way."""
        co, normal, _, dist = self.std.bvh.find_nearest(Vector(p))
        signed = dist if (Vector(p) - co).dot(normal) >= 0 else -dist
        if signed >= least or signed < -reach:
            return 0.0, None
        return least - signed, np.array(normal)


class Part:
    """One piece being put together: vertices, faces, creases, on one surface of the head."""

    def __init__(self, style, surface):
        self.style, self.surface = style, surface
        self.v, self.faces, self.sharp, self.locks = [], [], set(), 0

    def add(self, v, faces, sharp=()):
        base = len(self.v)
        self.v += [np.asarray(p, float) for p in v]
        self.faces += [tuple(base + i for i in f) for f in faces]
        self.sharp |= {tuple(sorted((base + a, base + b))) for a, b in sharp}

    @property
    def points(self):
        return np.array(self.v)

    def triangles(self):
        return sum(len(f) - 2 for f in self.faces)


def spline(points, count):
    """A smooth curve through the points, as `count` stations evenly spaced along it."""
    p = np.array(points)
    p = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    fine = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1:i + 3]
        for t in np.linspace(0, 1, 24, endpoint=False):
            fine.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                               + (3 * b - 3 * c + d - a) * t ** 3))
    fine.append(p[-2])
    fine = np.array(fine)
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))])
    at = np.linspace(0, along[-1], count)
    return np.stack([np.interp(at, along, fine[:, k]) for k in range(3)], 1)


def lock(part, specs, width, thick, stations=7, widths=(0.55, 1.0, 0.95, 0.7, 0.0), curl=0.10, skew=0.12, twist=0.0, hand=1):
    """A thick pointed lock along a curve through `specs`. Five corners round: two sharp edges, a sharp ridge and a
    second plane outside, one inside; it ends in a point. widths: along the lock, as parts of `width`.
    hand: -1 builds the cross-section the other way round, for the mirrored twin of a lock."""
    st = part.style
    spine = spline([st.point(s) for s in specs], stations)
    t = np.linspace(0, 1, stations)
    w = np.interp(t, np.linspace(0, 1, len(widths)), widths) * width
    h = np.interp(t, [0, 0.15, 0.55, 1], [0.6, 1.0, 0.9, 0.2]) * thick
    rings = []
    for i, c in enumerate(spine):
        tangent = spine[min(i + 1, stations - 1)] - spine[max(i - 1, 0)]
        tangent /= np.linalg.norm(tangent)
        o = st.outward(c, part.surface)
        side = np.cross(tangent, o)
        side /= max(np.linalg.norm(side), 1e-9)
        o = np.cross(side, tangent)
        side = side * hand
        if twist:
            a = twist * t[i]
            side, o = side * math.cos(a) + o * math.sin(a), o * math.cos(a) - side * math.sin(a)
        if i == stations - 1:
            rings.append([c])
            break
        drop = o * curl * w[i]
        rings.append([c + side * w[i] / 2 - drop,
                      c + side * w[i] * skew + o * h[i] * 0.62,
                      c - side * w[i] * 0.24 + o * h[i] * 0.42,
                      c - side * w[i] / 2 - drop,
                      c - o * h[i] * 0.38])
    v = [p for r in rings for p in r]
    faces, sharp = [], []
    n = 5
    for i in range(stations - 2):
        for k in range(n):
            a, b = i * n + k, i * n + (k + 1) % n
            faces.append((a, b, b + n, a + n))
        for k in (0, 1, 3):
            sharp.append((i * n + k, (i + 1) * n + k))
    last, tip = (stations - 2) * n, len(v) - 1
    faces += [(last + k, last + (k + 1) % n, tip) for k in range(n)]
    sharp += [(last + k, tip) for k in (0, 1, 3)]
    faces.append((4, 3, 2, 1, 0))
    sharp += [(k, (k + 1) % n) for k in range(n)]
    if hand < 0:
        faces = [tuple(reversed(f)) for f in faces]
    v = st.clear(v, faces)
    part.add(v, faces, sharp)
    part.locks += 1


def table(rows, x):
    """Linear interpolation of columns: rows of (x, value, ...) sorted by x."""
    r = np.array(rows, float)
    return [float(np.interp(x, r[:, 0], r[:, k])) for k in range(1, r.shape[1])]


def cap(part, lifts, around=24, rings=6, hairline=None):
    """The tight cap over the scalp, its rim turned in to the skin at the hairline. lifts: rows of
    (degrees from the front, lift at the hairline, lift halfway up), and the crown's lift last in `crown`.
    hairline: (degrees from the front, point number) -> how far below the standard hairline the rim comes there."""
    rows, crown = lifts
    std = part.style.std
    low, faces = std.cap(around=around, rings=rings, lift=0.0)
    high = std.cap(around=around, rings=rings, lift=0.02)[0]
    skin = low.copy()
    edge = std.edge("scalp", around)[0]
    mid = part.style.scalp_mid
    deg = [abs(math.degrees(math.atan2(p[0] - mid[0], -(p[1] - mid[1])))) for p in edge]
    v = []
    for r in range(rings):
        t = r / rings
        for k in range(around):
            rim, half = table(rows, deg[k])
            lift = np.interp(t, [0, 0.5, 1], [rim, half, crown])
            i = r * around + k
            v.append(low[i] + (high[i] - low[i]) * lift / 0.02)
    v.append(low[-1] + (high[-1] - low[-1]) * crown / 0.02)
    count = len(v)
    # the turned-in edge: a ring on the skin under the first
    for k in range(around):
        v.append(skin[k] + (high[k] - skin[k]) * 0.0014 / 0.02)
    if hairline:
        for k in range(around):
            down = hairline(deg[k], k)
            if down:
                a = math.degrees(math.atan2(edge[k][0] - mid[0], -(edge[k][1] - mid[1])))
                dz = edge[k][2] - mid[2] - down
                v[k] = part.style.point(("k", a, dz, table(rows, deg[k])[0]))
                v[count + k] = part.style.point(("k", a, dz, 0.0014))
    faces = list(faces) + [(count + k, count + (k + 1) % around, (k + 1) % around, k) for k in range(around)]
    sharp = [(k, (k + 1) % around) for k in range(around)]
    part.add(part.style.clear(v, faces), faces, sharp)


def sheet(part, columns, thick=0.007, rows=6):
    """A thick hanging mass: each column is a list of point specs from its root down to its end; two layers joined at
    the sides and the ragged lower edge, so the hair has a body between its locks."""
    st = part.style
    outer = np.array([spline([st.point(s) for s in col], rows) for col in columns])
    inner = np.array([[p - st.outward(p, part.surface) * thick * (0.35 if j == rows - 1 else 1.0)
                       for j, p in enumerate(col)] for col in outer])
    n = len(columns)
    v = list(outer.reshape(-1, 3)) + list(inner.reshape(-1, 3))
    base = n * rows

    def i(c, r, layer=0):
        return layer * base + c * rows + r

    faces, sharp = [], []
    for c in range(n - 1):
        for r in range(rows - 1):
            faces.append((i(c, r), i(c, r + 1), i(c + 1, r + 1), i(c + 1, r)))
            faces.append((i(c, r, 1), i(c + 1, r, 1), i(c + 1, r + 1, 1), i(c, r + 1, 1)))
        for r in (0, rows - 1):
            q = (i(c, r), i(c + 1, r), i(c + 1, r, 1), i(c, r, 1))
            faces.append(q if r == 0 else q[::-1])
            sharp += [(q[0], q[1]), (q[2], q[3])]
    for c in (0, n - 1):
        for r in range(rows - 1):
            q = (i(c, r), i(c, r, 1), i(c, r + 1, 1), i(c, r + 1))
            faces.append(q if c == 0 else q[::-1])
            sharp += [(q[0], q[3]), (q[1], q[2])]
    part.add(st.clear(v, faces), faces, sharp)


def band(part, shape, columns=21, rows=6):
    """A thick shell over the jaw, grown from the beard surface. shape: rows of (degrees from the front, lower line,
    upper line (degrees up from the beard's pivot), lift at the lower line, in the middle, at the upper line, drop of
    the lower line below the skin), one side; the other is its mirror. Its whole rim is turned in to the skin."""
    st = part.style
    end = shape[-1][0]
    # columns closer together at the front, where the chin turns
    s = np.linspace(-1, 1, columns)
    angles = np.sign(s) * np.abs(s) ** 1.12 * end
    v, skin = [], []
    for a in angles:
        low, high, l0, l1, l2, drop = table(shape, abs(a))
        for r in range(rows):
            t = r / (rows - 1)
            up = low + (high - low) * t
            lift = float(np.interp(t, [0, 0.12, 0.55, 0.86, 1], [l0 * 0.75, l0, l1, (l1 + l2) / 2, l2]))
            p = st.std.at("beard", a, up, lift)[0]
            p = p + np.array([0, 0, -drop * max(0.0, 1 - t / 0.5)])
            v.append(p)
            skin.append(st.std.at("beard", a, up, 0.0006)[0])

    def i(c, r):
        return c * rows + r

    faces, sharp = [], []
    for c in range(columns - 1):
        for r in range(rows - 1):
            faces.append((i(c, r), i(c + 1, r), i(c + 1, r + 1), i(c, r + 1)))
    loop = [i(c, 0) for c in range(columns)] + [i(columns - 1, r) for r in range(1, rows)] \
        + [i(c, rows - 1) for c in range(columns - 2, -1, -1)] + [i(0, r) for r in range(rows - 2, 0, -1)]
    first = len(v)
    v += [skin[j] for j in loop]
    n = len(loop)
    for k in range(n):
        faces.append((loop[(k + 1) % n], loop[k], first + k, first + (k + 1) % n))
        sharp.append((loop[k], loop[(k + 1) % n]))
    sharp += [(i(c, 1), i(c + 1, 1)) for c in range(columns - 1)]
    part.add(st.clear(v, faces, least=0.0008), faces, sharp)


def mirrored(specs):
    """The same lock on the other side of the head."""
    return [(s[0], -s[1], *s[2:]) for s in specs]


def mesh_object(name, v, faces, sharp, colour=(0.035, 0.028, 0.025, 1)):
    """A Blender object: smooth shaded, creases sharp, normals out, one flat material."""
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(v).tolist(), [], [list(f) for f in faces])
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    marked = {tuple(sorted(p)) for p in sharp}
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    for e in bm.edges:
        key = tuple(sorted((e.verts[0].index, e.verts[1].index)))
        crease = len(e.link_faces) == 2 and math.degrees(e.calc_face_angle(0.0)) > SHARP
        e.smooth = not (key in marked or crease)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    mat = bpy.data.materials.get("hair") or bpy.data.materials.new("hair")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = colour
    bsdf.inputs["Roughness"].default_value = 0.65
    mat.diffuse_color = colour
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    o.color = colour
    bpy.context.scene.collection.objects.link(o)
    return o
