"""The male body, measured (S067). Clothes take every size from here, so a resized body refits with no edits.
Numbers written elsewhere in this folder are in "standard space" (metres on the S029 body as it stands); Body turns
them into the loaded body's space by its bounding box."""
import ast
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
BODY = os.path.join(ROOT, "library", "gated", "S029", "standard_pair", "male_smooth.glb")
RIG = os.path.join(ROOT, ".worktrees", "game", "tools", "unreal", "survivors", "rig.py")
FACE = os.path.join(ROOT, ".worktrees", "game", "models", "standard_face", "baseline", "male_face.blend")
STANDARD = np.array((0.606, 0.299, 1.596))            # width, depth, height of the standard body


def _rig_values():
    """JOINTS and HEAD_AT out of rig.py, read, never run."""
    tree = ast.parse(open(RIG, encoding="utf-8").read())
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("JOINTS", "HEAD_AT"):
            name = node.targets[0].id
            if name == "JOINTS":
                out[name] = ast.literal_eval(node.value)["male"]
            else:
                call = next(v for k, v in zip(node.value.keys, node.value.values) if k.value == "male")
                out[name] = ast.literal_eval(call.args[0])
    return out["JOINTS"], out["HEAD_AT"]


JOINTS, HEAD_AT = _rig_values()


def hull(points):
    """Convex hull of 2D points (monotone chain), counterclockwise."""
    pts = np.unique(np.round(points, 5), axis=0)
    if len(pts) < 3:
        return pts
    pts = pts[np.lexsort((pts[:, 1], pts[:, 0]))].tolist()

    def half(seq):
        out = []
        for p in seq:
            while len(out) > 1 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                    - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]

    return np.array(half(pts) + half(pts[::-1]))


def ray_radius(poly, centre, direction):
    """How far from centre the polygon's outline is along direction."""
    a = poly - centre
    e = np.roll(poly, -1, axis=0) - poly
    d = np.asarray(direction)
    den = d[0] * e[:, 1] - d[1] * e[:, 0]
    ok = np.abs(den) > 1e-12
    t = (a[ok, 0] * e[ok, 1] - a[ok, 1] * e[ok, 0]) / den[ok]
    u = (a[ok, 0] * d[1] - a[ok, 1] * d[0]) / den[ok]
    hit = t[(u >= -1e-6) & (u <= 1 + 1e-6) & (t > 0)]
    return float(hit.max()) if len(hit) else 0.0


class Body:
    def __init__(self, stretch=(1.0, 1.0)):
        """stretch = (wide, tall): the standard body made wider and deeper, and taller, for the resize test."""
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=BODY)
        obj = next(o for o in bpy.data.objects if o not in before)
        me = obj.data
        me.transform(obj.matrix_world)
        obj.matrix_world.identity()
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        for v in bm.verts:
            v.co.x *= stretch[0]
            v.co.y *= stretch[0]
            v.co.z *= stretch[1]
        bm.normal_update()
        bm.verts.index_update()
        self.pts = np.array([v.co[:] for v in bm.verts])
        self.normals = np.array([v.normal[:] for v in bm.verts])
        tris = [[v.index for v in f.verts] for f in bm.faces]
        bm.to_mesh(me)
        bm.free()
        if me.has_custom_normals:
            bpy.context.view_layer.objects.active = obj
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
        obj.name = me.name = "male_body"
        self.obj = obj
        self.bvh = BVHTree.FromPolygons(self.pts.tolist(), tris)
        size = self.pts.max(0) - self.pts.min(0)
        self.s = size / STANDARD
        q = self.pts / self.s
        xa = np.interp(q[:, 2], [0.70, 0.90, 1.00, 1.10, 1.20, 1.28, 1.36, 1.45, 1.52],
                       [0.205, 0.200, 0.190, 0.170, 0.164, 0.163, 0.174, 0.188, 0.200])
        arm = (np.abs(q[:, 0]) > xa) & (q[:, 2] > 0.72) & (q[:, 2] < 1.52)
        self.arm = arm
        self.q = q
        # 0 torso, 1 arm +x, 2 arm -x, 3 leg +x, 4 leg -x
        self.label = np.zeros(len(q), int)
        self.label[arm & (q[:, 0] > 0)] = 1
        self.label[arm & (q[:, 0] < 0)] = 2
        low = ~arm & (q[:, 2] < 0.82)
        self.label[low & (q[:, 0] > 0)] = 3
        self.label[low & (q[:, 0] < 0)] = 4
        trunk = self.pts[~arm]
        self.trunk = trunk[np.argsort(trunk[:, 2])]
        sh, el, wr = (self.p(*JOINTS[n]) for n in ("upperarm", "lowerarm", "hand"))
        self.path = [sh, el, wr, wr + (wr - el).normalized() * 0.15]
        self.lengths = [(b - a).length for a, b in zip(self.path, self.path[1:])]
        arm_pts = self.pts[self.label == 1]
        self.arm_pts = arm_pts
        self.cache = {}

    # standard space -> this body
    def p(self, x, y, z):
        return Vector((x * self.s[0], y * self.s[1], z * self.s[2]))

    def x(self, v):
        return v * self.s[0]

    def y(self, v):
        return v * self.s[1]

    def z(self, v):
        return v * self.s[2]

    def head_at(self):
        return self.p(*HEAD_AT)

    # ---- torso: a cylindrical map round the upright axis -------------------------------------------------------
    def slab(self, cloud, z, h):
        a, b = np.searchsorted(cloud[:, 2], (z - h, z + h))
        return cloud[a:b]

    def torso_slice(self, z, h=0.014):
        """The trunk's outline at height z (arms left out; below the crotch, both legs): hull and its centre y."""
        key = ("torso", round(z, 4), h)
        if key not in self.cache:
            pts = self.slab(self.trunk, z, h)[:, :2]
            poly = hull(np.concatenate((pts, pts * (-1, 1))))
            self.cache[key] = poly, (poly[:, 1].min() + poly[:, 1].max()) / 2
        return self.cache[key]

    # ---- arms: slices across the bone --------------------------------------------------------------------------
    def arm_frame(self, s):
        """Point and frame at s metres (standard) down the arm: centre, axis, outward, front."""
        s = s * self.s[2]
        i = 0
        while i < 2 and s > self.lengths[i]:
            s -= self.lengths[i]
            i += 1
        a, b = self.path[i], self.path[i + 1]
        d = (b - a).normalized()
        c = a + d * s
        for j in (0, 1):                                   # round the bends
            if i == j and self.lengths[i] - s < 0.04:
                k = 0.5 * (1 - (self.lengths[i] - s) / 0.04)
                d = d.lerp((self.path[j + 2] - self.path[j + 1]).normalized(), k).normalized()
            if i == j + 1 and s < 0.04:
                k = 0.5 * (1 - s / 0.04)
                d = d.lerp((self.path[j + 1] - self.path[j]).normalized(), k).normalized()
        out = Vector((1, 0, 0))
        out = (out - d * out.dot(d)).normalized()
        front = Vector((0, -1, 0))
        front = (front - d * front.dot(d) - out * front.dot(out)).normalized()
        return c, d, out, front

    def limb_slice(self, cloud, c, n, u, v, h=0.012, reach=0.11):
        rel = cloud - np.array(c)
        along = rel @ np.array(n)
        sel = rel[np.abs(along) < h]
        flat = np.stack((sel @ np.array(u), sel @ np.array(v)), 1)
        flat = flat[np.hypot(flat[:, 0], flat[:, 1]) < reach]
        poly = hull(flat)
        mid = (poly.max(0) + poly.min(0)) / 2
        return poly, mid

    def arm_ring(self, s, phis, ease, rmin=0.0, mirror=1):
        c, d, out, front = self.arm_frame(s)
        key = ("arm", round(s, 4))
        if key not in self.cache:
            self.cache[key] = self.limb_slice(self.arm_pts, c, d, out, front)
        poly, mid = self.cache[key]
        centre = c + out * mid[0] + front * mid[1]
        ring = []
        for phi in phis:
            dr = (math.cos(phi), math.sin(phi))
            r = max(ray_radius(poly, mid, dr) + ease, rmin)
            ring.append(centre + out * (dr[0] * r) + front * (dr[1] * r))
        return ring, centre

    # ---- legs: level slices ------------------------------------------------------------------------------------
    def leg_slice(self, z, h=0.012):
        """The +x leg's outline at height z: hull and its middle."""
        key = ("leg", round(z, 4), h)
        if key not in self.cache:
            pts = self.slab(self.trunk, z, h)
            pts = pts[pts[:, 0] > 0.0015][:, :2]
            poly = hull(pts)
            self.cache[key] = poly, (poly.max(0) + poly.min(0)) / 2
        return self.cache[key]

    # ---- rays --------------------------------------------------------------------------------------------------
    def out_from(self, origin, target):
        """The body's surface from an inside point toward target."""
        d = (target - origin).normalized()
        hit = self.bvh.ray_cast(origin, d, 1.0)[0]
        return (hit if hit is not None else target), d

    def top_at(self, x, y, default):
        hit = self.bvh.ray_cast(Vector((x, y, 2.2)), Vector((0, 0, -1)), 2.0)[0]
        return hit.z if hit is not None else default
