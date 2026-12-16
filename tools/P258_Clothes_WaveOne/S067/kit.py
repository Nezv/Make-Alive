"""The garment mesh (S067): shells lofted ring to ring, fitted over what is under them, given thickness at every
opening, with the hard edges marked by hand; and the small separate pieces laid on them."""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

# flat greys by slot (linear)
GREYS = {"jacket": 0.045, "shirt": 0.62, "tie": 0.012, "trousers": 0.030, "belt": 0.012, "metal": 0.35,
         "tee": 0.22, "hoodie": 0.13, "flannel": 0.10, "flannel_trim": 0.065, "field": 0.085, "field_trim": 0.05,
         "denim": 0.075, "cargo": 0.15, "cargo_trim": 0.10, "shorts": 0.27, "sweat": 0.17, "rib": 0.11,
         "skin": 0.34}
# which body labels a shell part may be tested against (kit parts: torso, arm +x, arm -x, leg +x, leg -x, any)
PARTS = {"torso": (0, 3, 4), "arm1": (1,), "arm2": (2,), "leg1": (3, 0), "leg2": (4, 0), "any": (0, 1, 2, 3, 4)}


def material(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    g = GREYS[name]
    bsdf.inputs["Base Color"].default_value = (g, g, g * 1.04, 1)
    bsdf.inputs["Roughness"].default_value = 0.35 if name == "metal" else 0.62
    m.diffuse_color = (g, g, g, 1)
    return m


class Shell:
    """One layer of cloth: the part that is fitted and tested."""

    def __init__(self, name):
        self.name = name
        self.v, self.f, self.mat, self.part = [], [], [], []
        self.sharp = set()
        self.locked = set()          # vertices the fit pass leaves where they are

    def add(self, p):
        self.v.append(Vector(p))
        return len(self.v) - 1

    def face(self, ids, mat, part):
        self.f.append(list(ids))
        self.mat.append(mat)
        self.part.append(part)

    def crease(self, ids, closed=False):
        for a, b in zip(ids, ids[1:] + ids[:1] if closed else ids[1:]):
            self.sharp.add(frozenset((a, b)))

    def bridge(self, lower, upper, mat, part, closed, flip=False):
        n = len(lower)
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            q = [lower[i], lower[j], upper[j], upper[i]]
            self.face(q[::-1] if flip else q, mat, part)

    def normals(self):
        out = [Vector() for _ in self.v]
        for ids in self.f:
            pts = [self.v[i] for i in ids]
            n = Vector()
            for a, b in zip(pts, pts[1:] + pts[:1]):
                n += Vector(((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x), (a.x - b.x) * (a.y + b.y)))
            for i in ids:
                out[i] += n
        return [n.normalized() for n in out]

    def triangles(self):
        tris, owner = [], []
        for k, ids in enumerate(self.f):
            for a in range(1, len(ids) - 1):
                tris.append((ids[0], ids[a], ids[a + 1]))
                owner.append(k)
        return tris, owner

    def bvh(self):
        tris, owner = self.triangles()
        return BVHTree.FromPolygons(self.v, tris), tris, owner

    def lips(self, thick=0.005, mat=None):
        """Thickness at every opening: each open edge turned in toward the body."""
        normals = self.normals()
        used = {}
        for k, ids in enumerate(self.f):
            for a, b in zip(ids, ids[1:] + ids[:1]):
                key = frozenset((a, b))
                used[key] = None if key in used else (a, b, k)
        inner = {}

        def turned(i):
            if i not in inner:
                inner[i] = self.add(self.v[i] - normals[i] * thick)
            return inner[i]

        self.rim = set()                        # the only edges a piece may leave open lie on these
        for key, use in list(used.items()):
            if use is None:
                continue
            a, b, k = use
            ia, ib = turned(a), turned(b)
            self.rim.update((ia, ib))
            self.face((b, a, ia, ib), mat or self.mat[k], "lip")
            self.sharp.add(key)

    def triangle_count(self):
        return sum(len(f) - 2 for f in self.f)


def fit(shells, body_pts, body_nrm, labels, region, clear=0.004, rounds=30, label="fit"):
    """Pushes shell vertices out until no body vertex in the region is outside every shell. Returns what is left."""
    everything = np.nonzero(region)[0]
    idx = everything[::5]                    # coarse rounds first, then every point
    left = 0
    for turn in range(rounds):
        if turn == rounds // 2:
            idx = everything
        trees = [s.bvh() for s in shells]
        pushes = [np.zeros(len(s.v)) for s in shells]
        ways = [np.zeros((len(s.v), 3)) for s in shells]
        left = 0
        near = _near(shells, body_pts[idx])
        for i in idx[near]:
            p, n, lab = Vector(body_pts[i]), Vector(body_nrm[i]), labels[i]
            if covered(shells, trees, p, n, lab, clear * 0.4):
                continue
            hit = inward(shells, trees, p, n, lab, 0.032)
            if hit is None:
                continue
            left += 1
            k, face, d = hit
            for v in shells[k].f[face]:
                if v in shells[k].locked:
                    continue
                pushes[k][v] = max(pushes[k][v], d + clear)
                ways[k][v] += n * (d + clear)
        if not left:
            if len(idx) == len(everything):
                break
            idx = everything
            continue
        for s, push, way in zip(shells, pushes, ways):
            if not push.any():
                continue
            around = np.zeros(len(s.v))
            side = np.zeros((len(s.v), 3))
            for ids in s.f:
                top = max(ids, key=lambda i: push[i])
                for i in ids:
                    if push[top] * 0.3 > around[i]:
                        around[i], side[i] = push[top] * 0.3, way[top]
            for i in range(len(s.v)):
                if i in s.locked:
                    continue
                amount, d = (push[i], way[i]) if push[i] >= around[i] else (around[i], side[i])
                length = np.linalg.norm(d)
                if amount > 0 and length > 1e-9:
                    d = Vector(d / length)
                    if abs(s.v[i].x) < 1e-5:
                        d.x = 0.0
                    s.v[i] += d * float(amount) * 0.85
    return left


def _near(shells, pts, reach=0.05):
    verts = [v for s in shells for v in s.v]
    lo = np.min(np.array(verts), 0) - reach
    hi = np.max(np.array(verts), 0) + reach
    return np.all((pts > lo) & (pts < hi), 1)


def covered(shells, trees, p, n, lab, margin):
    """Is there cloth outside this body point, along its normal (with a little room)?"""
    for s, (tree, _, owner) in zip(shells, trees):
        start = p + n * margin
        for _ in range(4):
            loc, _, tri, dist = tree.ray_cast(start, n, 0.16)
            if loc is None:
                break
            part = s.part[owner[tri]]
            if part != "lip" and lab in PARTS[part]:
                return True
            start = loc + n * 1e-4
    return False


def inward(shells, trees, p, n, lab, reach):
    """Cloth just under this body point (the body has come through it): (shell, face, depth)."""
    best = None
    for k, (s, (tree, tris, owner)) in enumerate(zip(shells, trees)):
        start = p + n * 0.0015
        gone = -0.0015
        for _ in range(4):
            loc, _, tri, dist = tree.ray_cast(start, -n, reach - gone)
            if loc is None:
                break
            gone += dist
            part = s.part[owner[tri]]
            if part != "lip" and lab in PARTS[part]:
                a, b, c = (s.v[i] for i in tris[tri])
                if (b - a).cross(c - a).normalized().dot(n) < 0.25:
                    break                       # the cloth's other side, not this one
                if best is None or gone < best[2]:
                    best = (k, owner[tri], max(gone, 0.0))
                break
            start = loc - n * 1e-4
            gone += 1e-4
    return best


class Piece:
    """A garment: its shells plus its details, made into one Blender object."""

    def __init__(self, name):
        self.name = name
        self.shells = []
        self.details = []

    def shell(self, name):
        s = Shell(name)
        self.shells.append(s)
        return s

    def detail(self, name="d"):
        s = Shell(name)
        self.details.append(s)
        return s

    def object(self, collection=None):
        verts, faces, mats, sharp = [], [], [], []
        names = []
        for s in self.shells + self.details:
            base = len(verts)
            verts += s.v
            for ids, mat in zip(s.f, s.mat):
                faces.append([i + base for i in ids])
                if mat not in names:
                    names.append(mat)
                mats.append(names.index(mat))
            sharp += [tuple(i + base for i in key) for key in s.sharp]
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(verts, [], faces)
        for n in names:
            me.materials.append(material(n))
        me.polygons.foreach_set("material_index", mats)
        me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
        me.update()
        me.set_sharp_from_angle(angle=math.radians(34))
        wanted = {frozenset(e) for e in sharp}
        for e in me.edges:
            if frozenset(e.vertices) in wanted:
                e.use_edge_sharp = True
        me.update()
        obj = bpy.data.objects.new(self.name, me)
        (collection or bpy.context.scene.collection).objects.link(obj)
        return obj


# ---- details laid on a shell ------------------------------------------------------------------------------------
class Surface:
    """Finds the cloth's surface from outside, for placing pockets, plackets, lapels."""
    DIRS = {"front": Vector((0, 1, 0)), "back": Vector((0, -1, 0)), "side": Vector((-1, 0, 0))}

    def __init__(self, *shells):
        verts, tris = [], []
        for s in shells:
            t, owner = s.triangles()
            base = len(verts)
            verts += s.v
            tris += [tuple(i + base for i in tri) for tri, k in zip(t, owner) if s.part[k] != "lip"]
        self.tree = BVHTree.FromPolygons(verts, tris)
        self.kd = KDTree(len(verts))
        for i, v in enumerate(verts):
            self.kd.insert(v, i)
        self.kd.balance()

    def at(self, view, a, z):
        """view front/back: a is x. view side: a is y (the +x side)."""
        d = self.DIRS[view]
        origin = Vector((a, 0, z)) - d if view != "side" else Vector((1.0, a, z))
        loc = self.tree.ray_cast(origin, d, 2.0)[0]
        if loc is None:                      # off the edge: the nearest cloth
            probe = Vector((a, -0.2 if view == "front" else 0.2, z)) if view != "side" else Vector((0.4, a, z))
            loc = self.tree.find_nearest(probe)[0]
        return loc, -d


def slab(shell, grid, mat, lift=0.006, sink=0.001, mirror=False, edge=True):
    """A closed flat piece from a grid of (point, outward direction): rows bottom to top, columns left to right as
    seen from outside."""
    for sign in ((1, -1) if mirror else (1,)):
        outer, inner = [], []
        for row in grid:
            o, i = [], []
            for p, d in row:
                p, d = Vector((p.x * sign, p.y, p.z)), Vector((d.x * sign, d.y, d.z))
                o.append(shell.add(p + d * lift))
                i.append(shell.add(p - d * sink))
            outer.append(o)
            inner.append(i)
        flip = sign < 0
        for a, b in zip(outer, outer[1:]):
            shell.bridge(a, b, mat, "lip", False, flip)
        for a, b in zip(inner, inner[1:]):
            shell.bridge(a, b, mat, "lip", False, not flip)

        def rim(g):
            return g[0] + [r[-1] for r in g[1:]] + g[-1][::-1][1:] + [r[0] for r in g[::-1][1:-1]]

        ro, ri = rim(outer), rim(inner)
        shell.bridge(ri, ro, mat, "lip", True, flip)
        if edge:
            shell.crease(ro, True)


def patch(piece, surface, view, corners, mat, lift=0.007, nu=3, nv=3, mirror=False):
    """A pocket or flap: four (a, z) corners (bottom left, bottom right, top right, top left, seen from outside)
    laid on the surface."""
    bl, br, tr, tl = [np.array(c, float) for c in corners]
    grid = []
    for r in range(nv):
        t = r / (nv - 1)
        row = []
        for c in range(nu):
            u = c / (nu - 1)
            a, z = (bl * (1 - u) + br * u) * (1 - t) + (tl * (1 - u) + tr * u) * t
            row.append(surface.at(view, float(a), float(z)))
        grid.append(row)
    d = piece.detail()
    slab(d, grid, mat, lift, 0.002, mirror)
    return d


def tube(shell, points, radius, mat, sides=4, taper=1.0):
    """A closed rod along points (cords, seams, straps)."""
    rings = []
    for i, p in enumerate(points):
        a = points[max(i - 1, 0)]
        b = points[min(i + 1, len(points) - 1)]
        d = (b - a).normalized()
        u = d.orthogonal().normalized()
        v = d.cross(u)
        r = radius * (1 - (1 - taper) * i / max(len(points) - 1, 1))
        rings.append([shell.add(p + (u * math.cos(t) + v * math.sin(t)) * r)
                      for t in (2 * math.pi * k / sides + math.pi / sides for k in range(sides))])
    for a, b in zip(rings, rings[1:]):
        shell.bridge(a, b, mat, "lip", True)
    shell.face(rings[0][::-1], mat, "lip")
    shell.face(rings[-1], mat, "lip")


def box(shell, centre, ax, ay, az, mat):
    """A small closed block: centre and three half-axes (right handed)."""
    ids = [shell.add(centre + ax * i + ay * j + az * k) for k in (-1, 1) for j in (-1, 1) for i in (-1, 1)]
    for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        shell.face([ids[i] for i in f], mat, "lip")
        shell.crease([ids[i] for i in f], True)
