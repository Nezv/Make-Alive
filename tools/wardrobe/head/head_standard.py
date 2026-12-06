"""The head standard (S069): the scalp and beard surfaces every hair, beard and hat is placed and sized by.
Build a piece once on the standard head (the baseline face), then place() it on any head of the same topology:
each point is kept as nearest triangle + barycentric position + offset along the normal, scaled by head size.
Runs inside Blender. How to call it: README.md."""
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

LEVEL = 2                      # the multires level the face is drawn at
SMOOTH = 30                    # passes over the surface normals, so offsets don't follow every dent
GAP = 0.001                    # placed points that were outside the standard head stay at least this far out
SURFACES = ("scalp", "beard")


def _root():
    """The main checkout (this folder's), found from the file."""
    return os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))


def face_path(sex, wave="baseline"):
    """wave: "baseline" (the standard), 1 or 2 (tools/standard_face's own outputs)."""
    root = _root()
    return {"baseline": f"{root}/.worktrees/game/models/standard_face/baseline/{sex}_face.blend",
            1: f"{root}/models/standard_face/{sex}_face.blend",
            2: f"{root}/models/standard_face/wave2/{sex}_face.blend"}[wave]


def _unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def _middles(p, faces):
    return np.array([p[f].mean(0) for f in faces]).reshape(-1, 3)


def _bvh(v, tris):
    return BVHTree.FromPolygons(v.tolist(), tris.tolist(), all_triangles=True)


def _vertex_normals(v, tris):
    f = np.cross(v[tris[:, 1]] - v[tris[:, 0]], v[tris[:, 2]] - v[tris[:, 0]])
    n = np.zeros_like(v)
    for k in range(3):
        np.add.at(n, tris[:, k], f)
    return _unit(n)


def _evaluate(obj, groups=()):
    """The face's full surface as drawn (shape keys and multires applied), in the object's own space."""
    for m in obj.modifiers:
        if m.type == "MULTIRES":
            m.levels = min(LEVEL, m.total_levels)
    bpy.context.view_layer.update()
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    v = np.zeros(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    # a fan of triangles per polygon, read in bulk (the head has some 58,000)
    start, total = np.zeros(len(me.polygons), np.int32), np.zeros(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_start", start)
    me.polygons.foreach_get("loop_total", total)
    corner = np.zeros(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", corner)
    fans = total - 2
    first = np.repeat(start, fans)
    step = np.arange(fans.sum()) - np.repeat(np.cumsum(fans) - fans, fans) + 1
    tris = np.stack([corner[first], corner[first + step], corner[first + step + 1]], 1).astype(np.int64)
    # vertex groups have no bulk read: only the standard head asks for them
    wanted = {g.index: g.name for g in obj.vertex_groups if g.name in groups}
    weights = {name: np.zeros(len(me.vertices)) for name in wanted.values()}
    if wanted:
        for q in me.vertices:
            for e in q.groups:
                if e.group in wanted:
                    weights[wanted[e.group]][q.index] = e.weight
    ev.to_mesh_clear()
    return v.reshape(-1, 3).astype(float), tris, weights


class _Patch:
    """Which part of the full surface a named surface is: every vertex lies on an edge a-b of the head, at t.
    Defined once on the standard head, so it is the same patch on every other head."""

    def __init__(self, w, tris):
        index, a, b, t, out = {}, [], [], [], []

        def vert(i, j):
            if i != j and i > j:
                i, j = j, i
            if (i, j) not in index:
                index[i, j] = len(a)
                a.append(i)
                b.append(j)
                t.append(0.0 if i == j else float(np.clip((0.5 - w[i]) / (w[j] - w[i]), 0.02, 0.98)))
            return index[i, j]

        inside = w >= 0.5
        for tri in tris[inside[tris].any(1)]:
            poly = []
            for k in range(3):
                i, j = int(tri[k]), int(tri[(k + 1) % 3])
                if inside[i]:
                    poly.append(vert(i, i))
                if inside[i] != inside[j]:
                    poly.append(vert(i, j))
            out.extend((poly[0], poly[k], poly[k + 1]) for k in range(1, len(poly) - 1))
        out = np.array(out)
        # the largest connected piece only
        label = np.arange(len(a))
        while True:
            low = label[out].min(1)
            new = label.copy()
            for k in range(3):
                np.minimum.at(new, out[:, k], low)
            new = new[new]
            if (new == label).all():
                break
            label = new
        main = np.bincount(label[out[:, 0]]).argmax()
        out = out[label[out[:, 0]] == main]
        used, self.tris = np.unique(out, return_inverse=True)
        self.tris = self.tris.reshape(-1, 3)
        self.a, self.b, self.t = np.array(a)[used], np.array(b)[used], np.array(t)[used][:, None]
        # the rim, longest loop: the hairline (scalp) / the beard's outline
        directed = {(int(p[k]), int(p[(k + 1) % 3])) for p in self.tris for k in range(3)}
        nxt = {i: j for i, j in directed if (j, i) not in directed}
        loops = []
        while nxt:
            i, j = nxt.popitem()
            loop = [i, j]
            while loop[-1] in nxt:
                loop.append(nxt.pop(loop[-1]))
            loops.append(loop[:-1] if loop[-1] == loop[0] else loop)
        self.rim = np.array(max(loops, key=len))

    def mix(self, x):
        return x[self.a] * (1 - self.t) + x[self.b] * self.t


class Surface:
    """One named surface on one head, in the head's own space: v, n (smoothed), tris."""

    def __init__(self, patch, v, n):
        self.patch, self.tris = patch, patch.tris
        self.v = patch.mix(v)
        n = _unit(patch.mix(n))
        e = np.concatenate([self.tris[:, [k, (k + 1) % 3]] for k in range(3)])
        e = np.concatenate([e, e[:, ::-1]])
        count = np.maximum(np.bincount(e[:, 0], minlength=len(n)), 1)[:, None]
        for _ in range(SMOOTH):
            s = np.stack([np.bincount(e[:, 0], n[e[:, 1], k], len(n)) for k in range(3)], 1)
            n = _unit(n + s / count)
        self.n = n
        self.bvh = _bvh(self.v, self.tris)
        self.lo, self.hi = self.v.min(0), self.v.max(0)

    def point(self, tri, bary):
        """Position and normal at barycentric coordinates of triangles."""
        i = self.tris[tri]
        return (self.v[i] * bary[:, :, None]).sum(1), _unit((self.n[i] * bary[:, :, None]).sum(1))

    def nearest(self, points):
        """(triangle, barycentric) of the closest surface point to each point."""
        tri = np.array([self.bvh.find_nearest(Vector(p))[2] for p in points])
        q = np.array([self.bvh.find_nearest(Vector(p))[0] for p in points])
        c = self.v[self.tris[tri]]
        u, w, r = c[:, 1] - c[:, 0], c[:, 2] - c[:, 0], q - c[:, 0]
        uu, uw, ww = (u * u).sum(1), (u * w).sum(1), (w * w).sum(1)
        ru, rw = (r * u).sum(1), (r * w).sum(1)
        den = np.maximum(uu * ww - uw * uw, 1e-30)
        s, t = (ww * ru - uw * rw) / den, (uu * rw - uw * ru) / den
        bary = np.clip(np.stack([1 - s - t, s, t], 1), 0, 1)
        return tri, bary / bary.sum(1, keepdims=True)


class Head:
    """A head as it is now (sliders, size, place). Public methods take and give world coordinates of the head."""

    def __init__(self, sex, v, tris, matrix, patches, obj=None, eyes=()):
        self.sex, self.v, self.tris, self.obj, self.eyes = sex, v, tris, obj, list(eyes)
        self.matrix = np.array(matrix)
        n = _vertex_normals(v, tris)
        self.surfaces = {name: Surface(p, v, n) for name, p in patches.items()}
        self.bvh = _bvh(v, tris)
        scalp = self.surfaces["scalp"]
        # measured on the scalp, in the head's own space: across, front to back, hairline's lowest to crown
        self.axes = scalp.hi - scalp.lo
        self.size = float(np.prod(self.axes) ** (1 / 3))
        world = np.linalg.norm(self.matrix[:3, :3], axis=0)
        self.width, self.depth, self.height = (float(x) for x in self.axes * world)

    # -- spaces
    def to_world(self, p):
        return p @ self.matrix[:3, :3].T + self.matrix[:3, 3]

    def to_local(self, p):
        inv = np.linalg.inv(self.matrix)
        return np.asarray(p, float).reshape(-1, 3) @ inv[:3, :3].T + inv[:3, 3]

    # -- reading the surfaces
    def surface(self, name="scalp"):
        """(vertices, smoothed normals, triangles) of "scalp" or "beard"."""
        s = self.surfaces[name]
        n = _unit(s.n @ np.linalg.inv(self.matrix[:3, :3]))
        return self.to_world(s.v), n, s.tris.copy()

    def edge(self, name="scalp", count=64):
        """The rim of a surface as `count` points evenly spaced (on the standard), from the front middle, going to
        the head's left (+x) first. edge("scalp") is the hairline. -> (points, normals)"""
        std = standard(self.sex).surfaces[name]
        rim = std.patch.rim
        p = std.v[rim]
        mid = (std.lo + std.hi) / 2
        if np.sum((p[:, 0] - mid[0]) * np.roll(p[:, 1], -1) - (np.roll(p[:, 0], -1) - mid[0]) * p[:, 1]
                  + mid[1] * (np.roll(p[:, 0], -1) - p[:, 0])) < 0:
            rim, p = rim[::-1], p[::-1]                        # counter-clockwise seen from above: front -> +x
        front = np.where(np.abs(p[:, 0] - mid[0]) < 0.006)[0]
        start = front[np.argmin(p[front, 1] + 10 * np.abs(p[front, 0] - mid[0]))]
        rim, p = np.roll(rim, -start), np.roll(p, -start, 0)
        along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0, append=p[:1]), axis=1))])
        at = np.linspace(0, along[-1], count, endpoint=False)
        i = np.searchsorted(along, at, "right") - 1
        f = ((at - along[i]) / np.maximum(along[i + 1] - along[i], 1e-12))[:, None]
        here = self.surfaces[name]
        a, b = rim[i], rim[(i + 1) % len(rim)]
        v = here.v[a] * (1 - f) + here.v[b] * f
        n = _unit((here.n[a] * (1 - f) + here.n[b] * f) @ np.linalg.inv(self.matrix[:3, :3]))
        return self.to_world(v), n

    def pivot(self, name="scalp"):
        """The inner point directions are measured from: the scalp's middle; for the beard, behind it at its top."""
        s = self.surfaces[name]
        mid = (s.lo + s.hi) / 2
        return mid if name == "scalp" else np.array([mid[0], s.hi[1], s.hi[2]])

    def at(self, name, around, up, lift=0.0):
        """The surface point seen from its pivot at `around` degrees (0 front, 90 the head's left, 180 back) and
        `up` degrees, pushed out along the normal by `lift` metres of the standard head. If that direction misses
        the surface, the nearest surface point to it. -> (point, normal)"""
        a, u = math.radians(around), math.radians(up)
        d = np.array([math.sin(a) * math.cos(u), -math.cos(a) * math.cos(u), math.sin(u)])
        return self._cast(name, d, lift)

    def _cast(self, name, d, lift):
        s, c = self.surfaces[name], self.pivot(name)
        hit = s.bvh.ray_cast(Vector(c), Vector(d))[0]
        q = np.array(hit if hit is not None else s.bvh.find_nearest(Vector(c + d * 0.12))[0])
        q, n = s.point(*s.nearest(q[None]))
        p = q[0] + n[0] * lift * self.size / standard(self.sex).size
        n = _unit(n[0] @ np.linalg.inv(self.matrix[:3, :3]))
        return self.to_world(p), n

    def cap(self, around=24, rings=7, lift=0.003):
        """A clean quad cap over the scalp, its first ring on the hairline, a triangle fan at the crown.
        -> (points (around * rings + 1, 3), faces)"""
        c = self.pivot("scalp")
        edge = _unit(self.to_local(self.edge("scalp", around)[0]) - c)
        top = np.array([0.0, 0.0, 1.0])
        pts = []
        for r in range(rings):
            t = r / rings
            for e in edge:
                angle = math.acos(float(np.clip(e @ top, -1, 1)))
                d = (math.sin((1 - t) * angle) * e + math.sin(t * angle) * top) / math.sin(angle)
                pts.append(self._cast("scalp", d, lift)[0])
        pts.append(self._cast("scalp", top, lift)[0])
        faces = []
        for r in range(rings - 1):
            for k in range(around):
                i, j = r * around + k, r * around + (k + 1) % around
                faces.append((i, j, j + around, i + around))
        last = (rings - 1) * around
        faces += [(last + k, last + (k + 1) % around, len(pts) - 1) for k in range(around)]
        return np.array(pts), faces

    # -- placing
    def clearance(self, points):
        """Signed distance of world points to the whole head (negative: inside), in the head's own units."""
        return self._signed(self.to_local(points))[0]

    def _signed(self, p):
        d, q, n = np.zeros(len(p)), np.zeros_like(p), np.zeros_like(p)
        for i, x in enumerate(p):
            co, normal, _, dist = self.bvh.find_nearest(Vector(x))
            q[i], n[i] = co, normal
            d[i] = dist if (Vector(x) - co).dot(normal) >= 0 else -dist
        return d, q, n

    def bind(self, points, name="scalp", faces=None):
        """Points -> what is kept of them, relative to the named surface. With the piece's faces, their middles are
        guarded from cutting too."""
        p = self.to_local(points)
        s = self.surfaces[name]
        tri, bary = s.nearest(p)
        q, n = s.point(tri, bary)
        off = ((p - q) * n).sum(1)
        faces = [list(f) for f in faces] if faces is not None else []
        return {"sex": self.sex, "surface": name, "tri": tri, "bary": bary, "offset": off / self.size,
                "side": (p - q - n * off[:, None]) / self.axes,       # only beyond the surface's rim
                "clear": self._signed(p)[0] / self.size, "faces": faces,
                "clear_faces": self._signed(_middles(p, faces))[0] / self.size}

    def put(self, bound, gap=GAP):
        """A binding made on the standard head -> world points on this head. gap=None: no push out of the face."""
        assert bound["sex"] == self.sex, "a piece is placed on heads of its own sex"
        s = self.surfaces[bound["surface"]]
        q, n = s.point(bound["tri"], bound["bary"])
        p = q + n * (bound["offset"] * self.size)[:, None] + bound["side"] * self.axes
        if gap is not None:
            least = gap * self.size / standard(self.sex).size
            had = bound["clear"] * self.size
            self._guard_points(p, had, least)
            for _ in range(8):                                        # faces, then points again, till both are clear
                if not self._guard_faces(p, bound["faces"], bound["clear_faces"] * self.size, least):
                    break
                self._guard_points(p, had, least)
        return self.to_world(p)

    def _guard_points(self, p, had, least):
        """Points the face would swallow, or that come closer than on the standard head (up to `least`), move out."""
        want, meant = np.minimum(had, least), had > -0.01            # points buried deep on purpose stay
        for _ in range(3):
            d, co, fn = self._signed(p)
            bad = meant & (d < want - 1e-5) & (d > -0.03)
            if not bad.any():
                return
            p[bad] = co[bad] + fn[bad] * want[bad][:, None]

    def _guard_faces(self, p, faces, had, least):
        """A flat face can be cut though its corners are clear: where a middle that was outside the standard head is
        swallowed, its corners move out by what is missing. -> whether any had to"""
        if not faces:
            return False
        d, _, fn = self._signed(_middles(p, faces))
        meant = (had > 0) & (d > -0.03)
        if not (meant & (d < -0.0003)).any():                         # no middle deeper than 0.3 mm
            return False
        short = np.where(meant, np.minimum(had, least) - d, 0)
        move, most = np.zeros_like(p), np.zeros(len(p))
        for i in np.where(short > 1e-5)[0]:
            for v in faces[i]:
                if short[i] > most[v]:
                    most[v], move[v] = short[i], fn[i] * short[i]
        p += move
        return True


_standards = {}


def _append(path, sex):
    names = [f"face_{sex}_standard", f"face_{sex}_eye.L", f"face_{sex}_eye.R"]
    with bpy.data.libraries.load(path) as (src, dst):
        assert set(names) <= set(src.objects), f"no {sex} face in {path}"
        dst.objects = list(names)
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
    return list(dst.objects)


def _remove(objects):
    for o in objects:
        data = o.data
        bpy.data.objects.remove(o)
        if data.users == 0:
            bpy.data.meshes.remove(data)


def _lips(sex):
    """The lips as wave two outlines them, on the same topology (wave one's male "lips" are the mouth's inside)."""
    objects = _append(face_path(sex, 2), sex)
    w = _evaluate(objects[0], ("lips",))[2].get("lips")
    _remove(objects)
    return w


def standard(sex):
    """The standard head of a sex: the baseline face at rest. Pieces are built on it, in its coordinates."""
    if sex not in _standards:
        objects = _append(face_path(sex), sex)
        head = objects[0]
        if head.data.shape_keys:
            for k in head.data.shape_keys.key_blocks[1:]:
                k.value = 0.0
        v, tris, weights = _evaluate(head, SURFACES + ("lips", "nose"))
        _remove(objects)
        assert "scalp" in weights, "the standard face has no scalp group"
        if "beard" in weights:                                     # no beard on the lips or the nose
            bare = np.maximum.reduce([weights.get("lips", 0), weights.get("nose", 0), _lips(sex)])
            weights["beard"] = weights["beard"] * (1 - np.clip(bare, 0, 1))
        patches = {name: _Patch(weights[name], tris) for name in SURFACES if name in weights}
        _standards[sex] = Head(sex, v, tris, np.eye(4), patches)
    return _standards[sex]


def read(obj, sex, eyes=()):
    """Any face object of the standard topology, as it is now (shape keys, mesh, object transform)."""
    std = standard(sex)
    v, tris, _ = _evaluate(obj)
    assert len(v) == len(std.v) and np.array_equal(tris, std.tris), \
        f"{obj.name} does not have the standard {sex} head's topology"
    patches = {name: s.patch for name, s in std.surfaces.items()}
    return Head(sex, v, tris, obj.matrix_world, patches, obj, eyes)


def load(sex, wave="baseline", keys=None, scale=1.0, at=(0, 0, 0), path=None):
    """A face file's head and eyes appended into the open scene, with sliders {name: value}, size and place."""
    std = standard(sex)                                             # before anything else lands in the scene
    head, *eyes = _append(path or face_path(sex, wave), sex)
    bpy.context.view_layer.update()
    # the files keep their eyes beside a body that is not there: bring the pair back between the lids
    middle = sum((e.matrix_world.translation for e in eyes), Vector()) / 2
    for e in eyes:
        world = e.matrix_world.copy()
        e.parent = None
        e.matrix_world = Matrix.Translation((-middle.x, 0, 0)) @ world
    if head.data.shape_keys:
        for k in head.data.shape_keys.key_blocks[1:]:
            k.value = 0.0
        for name, value in (keys or {}).items():
            head.data.shape_keys.key_blocks[name].value = value
    for e in eyes:                                                  # wave two's eyeballs have sliders of their own
        if e.data.shape_keys:
            for k in e.data.shape_keys.key_blocks[1:]:
                k.value = (keys or {}).get(k.name, 0.0)
    move = Matrix.Translation(Vector(at)) @ Matrix.Scale(scale, 4)
    for o in (head, *eyes):
        o.matrix_world = move @ o.matrix_world
    bpy.context.view_layer.update()
    assert std.sex == sex
    return read(head, sex, eyes)


def place(points, target, name="scalp", gap=GAP, faces=None):
    """THE call: points of a piece made on the standard head -> the same points on `target` (a Head). Give the
    piece's faces (lists of point indices) to keep their middles out of the face too."""
    return target.put(standard(target.sex).bind(points, name, faces), gap)


def place_object(obj, target, name="scalp", gap=GAP):
    """place() for a mesh object built on the standard head: its vertices are rewritten to fit `target`."""
    me = obj.data
    assert not me.shape_keys, "place_object works on plain meshes"
    m = np.array(obj.matrix_world)
    v = np.zeros(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    p = place(v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3], target, name, gap, [p.vertices for p in me.polygons])
    inv = np.linalg.inv(m)
    me.vertices.foreach_set("co", (p @ inv[:3, :3].T + inv[:3, 3]).astype(np.float32).ravel())
    me.update()
