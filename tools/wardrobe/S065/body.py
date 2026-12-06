"""The standard female body as the garments measure it (S065), inside Blender.

Nothing here is a number of one body: heights come from the joints (`rig.py`'s JOINTS, read, never changed) and from
slices of the mesh, so a changed body is followed by rebuilding. `Body(stretch=(wide, tall))` is the resize test.
"""
import ast
import os
import re

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
BODY_GLB = os.path.join(ROOT, "library", "gated", "S029", "standard_pair", "female_smooth.glb")


def first_there(*paths):
    for p in paths:
        full = os.path.join(ROOT, p)
        if os.path.exists(full):
            return full
    raise SystemExit("S065: none of these is there: " + ", ".join(paths))


def rig_numbers(sex="female"):
    path = first_there("tools/unreal/survivors/rig.py", ".worktrees/game/tools/unreal/survivors/rig.py")
    text = open(path, encoding="utf-8").read()
    joints = None
    for node in ast.parse(text).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "JOINTS":
            joints = ast.literal_eval(node.value)[sex]
    at = re.search(r'HEAD_AT = \{.*?"%s": Vector\(\((.*?)\)\)' % ("female" if sex == "female" else "male"), text)
    return joints, tuple(float(v) for v in at.group(1).split(","))


def face_blend():
    return first_there("models/standard_face/baseline/female_face.blend",
                       ".worktrees/game/models/standard_face/baseline/female_face.blend")


def normals_of(v, t):
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    out = np.zeros_like(v)
    for k in range(3):
        np.add.at(out, t[:, k], n)
    out /= np.maximum(np.linalg.norm(out, axis=1), 1e-12)[:, None]
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    return out, n


def tree(v, t):
    return BVHTree.FromPolygons([tuple(p) for p in v], [tuple(int(i) for i in f) for f in t])


class Surface:
    """Triangles to fit cloth against: points on them with their normals, and a tree."""

    def __init__(self, v, t):
        self.v, self.t = v, t
        self.vn, self.fn = normals_of(v, t)
        used = np.unique(t)
        centres = v[t].mean(axis=1)
        self.p = np.vstack([v[used], centres])
        self.n = np.vstack([self.vn[used], self.fn])
        self.bvh = tree(v, t)

    @staticmethod
    def join(parts):
        vs, ts, base = [], [], 0
        for v, t in parts:
            vs.append(v)
            ts.append(t + base)
            base += len(v)
        return Surface(np.vstack(vs), np.vstack(ts))


def slice_loops(v, t, point, normal):
    """The closed outlines where a plane cuts the mesh, each an array of points."""
    d = (v - point) @ normal
    d[d == 0] = 1e-9
    side = d[t] > 0
    cut = t[(side.any(axis=1)) & (~side.all(axis=1))]
    parent, points = {}, {}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for f in cut:
        keys = []
        for k in range(3):
            a, b = int(f[k]), int(f[(k + 1) % 3])
            if (d[a] > 0) != (d[b] > 0):
                key = (min(a, b), max(a, b))
                if key not in points:
                    points[key] = v[a] + (v[b] - v[a]) * (d[a] / (d[a] - d[b]))
                    parent[key] = key
                keys.append(key)
        parent[find(keys[0])] = find(keys[1])
    groups = {}
    for key in points:
        groups.setdefault(find(key), []).append(points[key])
    return [np.array(g) for g in groups.values() if len(g) > 4]


def slice_points(v, t, point, normal):
    """The same cut as loose points, when it does not matter which outline each lies on."""
    d = (v - point) @ normal
    d[d == 0] = 1e-9
    side = d[t] > 0
    cut = t[(side.any(axis=1)) & (~side.all(axis=1))]
    e = np.vstack((cut[:, (0, 1)], cut[:, (1, 2)], cut[:, (2, 0)]))
    e = e[(d[e[:, 0]] > 0) != (d[e[:, 1]] > 0)]
    a, b = e.min(axis=1), e.max(axis=1)
    _, first = np.unique(a * len(v) + b, return_index=True)
    a, b = a[first], b[first]
    return v[a] + (v[b] - v[a]) * (d[a] / (d[a] - d[b]))[:, None]


def hull(points):
    pts = sorted(map(tuple, np.asarray(points).tolist()))
    if len(pts) < 3:
        return np.array(pts)

    def half(seq):
        out = []
        for p in seq:
            while len(out) > 1 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                    - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]

    return np.array(half(pts) + half(reversed(pts)))


def reach(points2d, dirs, hulled=False):
    """How far the convex outline of the points reaches from the origin along each 2D direction."""
    h = points2d if hulled else hull(points2d)
    a, b = h, np.roll(h, -1, axis=0)
    e = b - a
    out = np.zeros(len(dirs))
    for i, d in enumerate(dirs):
        den = d[0] * e[:, 1] - d[1] * e[:, 0]
        ok = np.abs(den) > 1e-12
        t = np.where(ok, (a[:, 0] * e[:, 1] - a[:, 1] * e[:, 0]) / np.where(ok, den, 1), -1)
        s = np.where(ok, (a[:, 0] * d[1] - a[:, 1] * d[0]) / np.where(ok, den, 1), -1)
        hit = t[(s >= -1e-6) & (s <= 1 + 1e-6) & (t > 0)]
        out[i] = hit.max() if len(hit) else max(0.0, (h @ d).max())
    return out


class Body:
    def __init__(self, stretch=(1.0, 1.0)):
        wide, tall = stretch
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=BODY_GLB)
        obj = next(o for o in bpy.data.objects if o not in before)
        world = obj.matrix_world
        me = obj.data
        me.calc_loop_triangles()
        raw = np.array([tuple(world @ v.co) for v in me.vertices])
        tris = np.array([tuple(lt.vertices) for lt in me.loop_triangles])
        bpy.data.objects.remove(obj)
        # glTF splits vertices; weld them back
        _, first, back = np.unique(np.round(raw, 5), axis=0, return_index=True, return_inverse=True)
        v, t = raw[first], back.reshape(-1)[tris]
        t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]
        scale = np.array((wide, wide, tall))
        self.v, self.t, self.scale, self.wide, self.tall = v * scale, t, scale, wide, tall
        joints, head_at = rig_numbers()
        self.j = {k: np.array(p) * scale for k, p in joints.items()}
        self.head_at = np.array(head_at) * scale
        self.top = self.v[:, 2].max()
        self.whole = Surface(self.v, self.t)
        self.shoulder_x = self.j["upperarm"][0] * 0.90
        self.arm_line = [self.j["upperarm"], self.j["lowerarm"], self.j["hand"]]
        self._label_arms()
        self._measure()
        self._cache = {}

    # ---- parts ---------------------------------------------------------------------------------------------------
    def _label_arms(self):
        """Arm = what hangs from the hands up to the shoulder's cut plane (found along the mesh, not by distance)."""
        v, t = self.v, self.t
        around = [[] for _ in v]
        for a, b, c in t:
            around[a] += (b, c)
            around[b] += (a, c)
            around[c] += (a, b)
        wall = (np.abs(v[:, 0]) < self.shoulder_x) & (v[:, 2] > self.j["upperarm"][2] - 0.09 * self.tall)
        arm = np.zeros(len(v), bool)
        for side in (1, -1):
            hand = self.j["hand"] * np.array((side, 1, 1))
            start = int(np.argmin(np.linalg.norm(v - hand, axis=1)))
            stack, arm[start] = [start], True
            while stack:
                a = stack.pop()
                for b in around[a]:
                    if not arm[b] and not wall[b] and v[b, 0] * side > 0:
                        arm[b] = True
                        stack.append(b)
        self.is_arm = arm
        faces = arm[t].sum(axis=1)
        self.torso_t = t[faces < 2]
        self.arm_t = t[faces >= 2]
        self.torso = Surface(v, self.torso_t)
        self.arms = Surface(v, self.arm_t)

    def _measure(self):
        z = self.j["pelvis"][2]
        step = 0.002
        while z > self.j["calf"][2]:
            loops = slice_loops(self.v, self.torso_t, np.array((0, 0, z)), np.array((0.0, 0, 1)))
            if not any(l[:, 0].min() < 0 < l[:, 0].max() for l in loops):
                break
            z -= step
        self.crotch = z
        loops = slice_loops(self.v, self.t, np.array((0, 0, self.top - 0.006)), np.array((0.0, 0, 1)))
        neck = min(loops, key=lambda l: abs(l[:, 0].mean()))
        self.neck_rx = (neck[:, 0].max() - neck[:, 0].min()) / 2
        self.neck_y = (neck[:, 1].max() + neck[:, 1].min()) / 2
        self.knee, self.ankle = self.j["calf"][2], self.j["foot"][2]
        self.levels = [(-1.0, (self.crotch + self.knee) / 2), (0.0, self.crotch), (1.0, self.j["pelvis"][2]),
                       (2.0, self.j["spine_02"][2]), (3.0, self.j["spine_04"][2]), (4.0, self.j["spine_05"][2]),
                       (5.0, self.j["neck_01"][2])]

    def z(self, level):
        """A torso height by name of its place: -1 mid thigh, 0 crotch, 1 pelvis, 2 waist, 3 under the bust,
        4 chest, 5 base of the neck."""
        ks, zs = zip(*self.levels)
        return float(np.interp(level, ks, zs))

    def level(self, z):
        ks, zs = zip(*self.levels)
        return float(np.interp(z, zs, ks))

    # ---- slices --------------------------------------------------------------------------------------------------
    def torso_points(self, z):
        """Points of the trunk's outline at a height (both legs below the crotch), arms left out."""
        key = ("t", round(z, 4))
        if key not in self._cache:
            pts = slice_points(self.v, self.torso_t, np.array((0, 0, z)), np.array((0.0, 0, 1)))
            if z > self.j["upperarm"][2] - 0.09 * self.tall:
                pts = pts[np.abs(pts[:, 0]) <= self.shoulder_x * 1.02]
            self._cache[key] = pts
        return self._cache[key]

    def leg_points(self, z):
        """The left leg's outline at a height."""
        key = ("l", round(z, 4))
        if key not in self._cache:
            pts = self.torso_points(min(z, self.j["pelvis"][2]))
            self._cache[key] = pts[pts[:, 0] >= 0]
        return self._cache[key]

    def arm_axis(self, s):
        """Along the left arm: 0 shoulder, 0.5 elbow, 1 wrist -> point and direction."""
        a, b, c = self.arm_line
        if s <= 0.5:
            p, d = a + (b - a) * (s / 0.5), b - a
        else:
            p, d = b + (c - b) * ((s - 0.5) / 0.5), c - b
        d = d / np.linalg.norm(d)
        if 0.40 < s < 0.60:  # the elbow turns the rings gradually
            d0, d1 = (b - a) / np.linalg.norm(b - a), (c - b) / np.linalg.norm(c - b)
            k = (s - 0.40) / 0.20
            d = d0 * (1 - k) + d1 * k
            d /= np.linalg.norm(d)
        return p, d

    def arm_ring(self, s, angles):
        """Where the left arm's outline lies at s, for angles (0 = outward, +90 = back): centre, unit directions,
        radii."""
        p, d = self.arm_axis(s)
        u = np.array((1.0, 0, 0)) - d * d[0]
        u /= np.linalg.norm(u)
        back = np.cross(u, d)
        if back[1] < 0:
            back = -back
        loops = slice_loops(self.v, self.arm_t, p, d)
        loops = [l[l[:, 0] > 0] for l in loops]
        loops = [l for l in loops if len(l) > 4]
        loop = min(loops, key=lambda l: np.linalg.norm(l.mean(axis=0) - p))
        loop = loop[np.linalg.norm(loop - p, axis=1) < 0.075 * self.wide]
        centre = (loop.max(axis=0) + loop.min(axis=0)) / 2
        centre = centre - d * ((centre - p) @ d)
        flat = np.stack(((loop - centre) @ u, (loop - centre) @ back), axis=1)
        a = np.radians(angles)
        dirs2 = np.stack((np.cos(a), np.sin(a)), axis=1)
        dirs = np.outer(np.cos(a), u) + np.outer(np.sin(a), back)
        return centre, dirs, reach(flat, dirs2)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
