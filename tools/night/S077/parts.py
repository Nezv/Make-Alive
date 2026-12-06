"""Wave two gun kit (S077): a copy of tools/guns/kit.py changed for hard edges and flat planes.

Axes as in the game: metres, x right, y up, z back, the barrel along -z. Blender gets (x, -z, y).
Changes from wave one: corners are one or two flat facets, bevels are single chamfers, shading is flat across any
edge over 32 degrees, colours are flat per piece (vertex colour, alpha 0.5, UV code 0: no textures, no wear), and
LIGHT builds the 4,000-triangle copy from the same code (no chamfers, fewer sides, pieces marked fine left out)."""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SLOTS = ["metal", "metal_worn", "polymer", "wood", "rubber", "glass"]
TO_BLENDER = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
LIGHT = False


def fillet(pts, r=0.0, closed=True):
    """Cuts the corners of a polygon into flat facets. pts: (a, b) or (a, b, radius)."""
    P = [Vector((p[0], p[1])) for p in pts]
    R = [p[2] if len(p) > 2 else r for p in pts]
    n = len(P)
    out = []
    for i in range(n):
        p = P[i]
        if (not closed and (i == 0 or i == n - 1)) or R[i] <= 0:
            out.append(p.copy())
            continue
        d1, d2 = P[i - 1] - p, P[(i + 1) % n] - p
        l1, l2 = d1.length, d2.length
        if l1 < 1e-9 or l2 < 1e-9:
            continue
        d1 /= l1
        d2 /= l2
        ang = math.acos(max(-1.0, min(1.0, d1.dot(d2))))
        if ang < 1e-3 or abs(ang - math.pi) < 1e-3:
            out.append(p.copy())
            continue
        rad = R[i]
        t = rad / math.tan(ang / 2)
        tmax = min(l1, l2) * 0.49
        if t > tmax:
            t = tmax
            rad = t * math.tan(ang / 2)
        c = p + (d1 + d2).normalized() * (rad / math.sin(ang / 2))
        s, e = p + d1 * t, p + d2 * t
        a0 = math.atan2(s.y - c.y, s.x - c.x)
        a1 = math.atan2(e.y - c.y, e.x - c.x)
        sw = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        # one facet for a small corner, more for a big one; the light copy always one
        steps = 1 if LIGHT or rad < 0.006 else max(1, round(abs(sw) / (math.pi / 2) * (3 if rad > 0.015 else 2)))
        for k in range(steps + 1):
            u = a0 + sw * k / steps
            out.append(Vector((c.x + rad * math.cos(u), c.y + rad * math.sin(u))))
    clean = []
    for q in out:
        if not clean or (q - clean[-1]).length > 1e-6:
            clean.append(q)
    if closed and len(clean) > 2 and (clean[0] - clean[-1]).length < 1e-6:
        clean.pop()
    return clean


def band(spine, half):
    """A bent strip's outline: the spine offset either side by half."""
    S = [Vector(p) for p in spine]
    left, right = [], []
    for i, p in enumerate(S):
        t = (S[min(i + 1, len(S) - 1)] - S[max(i - 1, 0)]).normalized()
        nrm = Vector((-t.y, t.x))
        left.append(p + nrm * half)
        right.append(p - nrm * half)
    return [tuple(v) for v in left] + [tuple(v) for v in reversed(right)]


def bez(p0, p1, p2, n):
    out = []
    for i in range(n + 1):
        t = i / n
        a, b, c = (1 - t) ** 2, 2 * (1 - t) * t, t * t
        out.append((a * p0[0] + b * p1[0] + c * p2[0], a * p0[1] + b * p1[1] + c * p2[1]))
    return out


class Piece:
    def __init__(self, bm, slot="metal", tint=(0.07, 0.072, 0.078), bev=0.0012, fine=False):
        assert slot in SLOTS, slot
        self.bm, self.slot, self.tint, self.bev, self.fine = bm, slot, tint, bev, fine
        self.cutters = []

    def cut(self, *others):
        self.cutters.extend(o for o in others if not (LIGHT and o.fine))
        return self

    def transform(self, m):
        bmesh.ops.transform(self.bm, matrix=m, verts=self.bm.verts)
        for c in self.cutters:
            c.transform(m)
        return self

    def move(self, x=0.0, y=0.0, z=0.0):
        return self.transform(Matrix.Translation((x, y, z)))

    def rot(self, axis, angle, pivot=(0, 0, 0)):
        p = Vector(pivot)
        return self.transform(Matrix.Translation(p) @ Matrix.Rotation(angle, 4, axis) @ Matrix.Translation(-p))

    def mirror_x(self):
        bm = self.bm.copy()
        bmesh.ops.transform(bm, matrix=Matrix.Scale(-1, 4, (1, 0, 0)), verts=bm.verts)
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        p = Piece(bm, self.slot, self.tint, self.bev, self.fine)
        p.cutters = [c.mirror_x() for c in self.cutters]
        return p


def _finish(bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def _extrude(o, place, d0, d1):
    bm = bmesh.new()
    r0 = [bm.verts.new(place(p.x, p.y, d0)) for p in o]
    r1 = [bm.verts.new(place(p.x, p.y, d1)) for p in o]
    n = len(o)
    bm.faces.new(r0)
    bm.faces.new(list(reversed(r1)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    return _finish(bm)


def prism(pts, x0, x1, r=0.0, **kw):
    """A side profile [(z, y[, r])] pushed across x."""
    return Piece(_extrude(fillet(pts, r), lambda a, b, d: (d, b, a), x0, x1), **kw)


def side(pts, half, r=0.0, **kw):
    """prism, centred."""
    return prism(pts, -half, half, r, **kw)


def section(pts, z0, z1, r=0.0, **kw):
    """A cross-section [(x, y[, r])] pushed along z."""
    return Piece(_extrude(fillet(pts, r), lambda a, b, d: (a, b, d), z0, z1), **kw)


def box(x0, x1, y0, y1, z0, z1, c=0.0, **kw):
    """A box by its limits; c chamfers the four long (z) edges."""
    c = min(c, (x1 - x0) * 0.45, (y1 - y0) * 0.45)
    return section([(x0, y0, c), (x1, y0, c), (x1, y1, c), (x0, y1, c)], z0, z1, **kw)


def lathe(prof, at=(0, 0), axis="z", n=16, closed=False, phase=None, **kw):
    """Turned: prof [(t, r)] along the axis. at: the two other coordinates (x,y for z; y,z for x; x,z for y)."""
    if LIGHT:
        n = max(6, min(n, 10) if n >= 12 else n * 4 // 5)
    if phase is None:
        phase = math.pi / n  # a flat on top
    bm = bmesh.new()

    def co(t, c, s):
        if axis == "z":
            return (at[0] + c, at[1] + s, t)
        if axis == "x":
            return (t, at[0] + c, at[1] + s)
        return (at[0] + c, t, at[1] + s)

    rings = []
    for t, rad in prof:
        if rad <= 1e-9:
            rings.append(bm.verts.new(co(t, 0, 0)))
        else:
            rings.append([bm.verts.new(co(t, rad * math.cos(phase + 2 * math.pi * i / n),
                                          rad * math.sin(phase + 2 * math.pi * i / n))) for i in range(n)])
    m = len(prof)
    for a, b in [(k, k + 1) for k in range(m - 1)] + ([(m - 1, 0)] if closed else []):
        A, B = rings[a], rings[b]
        if not isinstance(A, list) and not isinstance(B, list):
            continue
        for i in range(n):
            j = (i + 1) % n
            if not isinstance(A, list):
                bm.faces.new((A, B[j], B[i]))
            elif not isinstance(B, list):
                bm.faces.new((A[i], A[j], B))
            else:
                bm.faces.new((A[i], A[j], B[j], B[i]))
    if not closed:
        if isinstance(rings[0], list):
            bm.faces.new(list(reversed(rings[0])))
        if isinstance(rings[-1], list):
            bm.faces.new(rings[-1])
    return Piece(_finish(bm), **kw)


def cyl(r, t0, t1, at=(0, 0), axis="z", n=12, **kw):
    return lathe([(t0, r), (t1, r)], at, axis, n, **kw)


def sweep(path, w, h, x=0.0, path_r=0.0, n=0, **kw):
    """A bar w across x by h in the side plane, bent along [(z, y[, r])]. n: sides of a round section."""
    P = fillet(path, path_r, closed=False)
    if n:
        n = 6 if LIGHT else n
        sec = [Vector((w / 2 * math.cos(2 * math.pi * i / n), h / 2 * math.sin(2 * math.pi * i / n))) for i in range(n)]
    else:
        c = min(w, h) * 0.25
        sec = fillet([(-w / 2, -h / 2, c), (w / 2, -h / 2, c), (w / 2, h / 2, c), (-w / 2, h / 2, c)])
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(P):
        t0 = (P[i] - P[i - 1]).normalized() if i > 0 else None
        t1 = (P[i + 1] - P[i]).normalized() if i < len(P) - 1 else None
        t = (t0 + t1).normalized() if t0 and t1 else (t0 or t1)
        nrm = Vector((-t.y, t.x))
        scale = 1.0 / max(0.4, t.dot(t1)) if t0 and t1 else 1.0
        rings.append([bm.verts.new((x + s.x, p.y + nrm.y * s.y * scale, p.x + nrm.x * s.y * scale)) for s in sec])
    m = len(sec)
    for A, B in zip(rings, rings[1:]):
        for i in range(m):
            j = (i + 1) % m
            bm.faces.new((A[i], A[j], B[j], B[i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    return Piece(_finish(bm), **kw)


def pin(z, y, half, r=0.0024, proud=0.0007, side_=0, **kw):
    """A flat round pin head on both sides of a part of half width `half` (side_ 1 or -1: that side only)."""
    kw.setdefault("slot", "metal_worn")
    kw.setdefault("tint", (0.22, 0.22, 0.23))
    kw.setdefault("fine", True)
    kw["bev"] = 0.0
    x0, x1 = -half - proud, half + proud
    if side_ > 0:
        x0 = half - 0.001
    elif side_ < 0:
        x1 = -half + 0.001
    return cyl(r, x0, x1, (y, z), "x", 8, **kw)


class Gun:
    def __init__(self, name):
        self.name = name
        self.parts = {"body": [], "mag": [], "action": []}
        self.anchors = {}

    def add(self, part, pieces):
        self.parts[part].extend(p for p in pieces if not (LIGHT and p.fine))

    def body(self, *p):
        self.add("body", p)

    def mag(self, *p):
        self.add("mag", p)

    def action(self, *p):
        self.add("action", p)

    def both(self, part, piece):
        self.add(part, (piece, piece.mirror_x()))

    def anchor(self, **kw):
        for k, v in kw.items():
            self.anchors[k] = tuple(v)


def _object(name, bm, coll):
    bm2 = bm.copy()
    bmesh.ops.transform(bm2, matrix=TO_BLENDER, verts=bm2.verts)
    me = bpy.data.meshes.new(name)
    bm2.to_mesh(me)
    bm2.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def _bake(piece, name, coll, materials):
    ob = _object(name, piece.bm, coll)
    cutters = []
    for i, c in enumerate(piece.cutters):
        co = _object(f"{name}_cut{i}", c.bm, coll)
        cutters.append(co)
        mod = ob.modifiers.new(f"cut{i}", "BOOLEAN")
        mod.operation, mod.solver, mod.object = "DIFFERENCE", "EXACT", co
    if piece.bev > 0 and not LIGHT:
        b = ob.modifiers.new("bevel", "BEVEL")
        b.width, b.segments, b.limit_method = piece.bev, 1, "ANGLE"
        b.angle_limit = math.radians(40)
        b.use_clamp_overlap = True
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)
    for co in cutters:
        m = co.data
        bpy.data.objects.remove(co)
        bpy.data.meshes.remove(m)
    me.materials.clear()
    me.materials.append(materials[piece.slot])
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    for d in col.data:
        d.color = tuple(piece.tint) + (0.5,)
    uv = me.uv_layers.new(name="UVMap")
    for d in uv.data:
        d.uv = (0.5, 0.5)
    return ob


def _tree(ob):
    me = ob.data
    return BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [list(p.vertices) for p in me.polygons])


def floating(objs, gap=0.0008):
    """The pieces (as baked) that touch no other piece of the gun: [(name, centre in game axes)]."""
    trees = [_tree(o) for o in objs]
    boxes = []
    for o in objs:
        vs = [v.co for v in o.data.vertices]
        boxes.append(([min(v[i] for v in vs) - gap for i in range(3)], [max(v[i] for v in vs) + gap for i in range(3)]))
    out = []
    for i, o in enumerate(objs):
        touches = False
        for j, p in enumerate(objs):
            if i == j or any(boxes[i][0][k] > boxes[j][1][k] or boxes[j][0][k] > boxes[i][1][k] for k in range(3)):
                continue
            if trees[i].overlap(trees[j]):
                touches = True
                break
            near = lambda a, t: any((h := t.find_nearest(v.co, gap))[0] is not None for v in a.data.vertices)
            if near(o, trees[j]) or near(p, trees[i]):
                touches = True
                break
        if not touches:
            vs = [v.co for v in o.data.vertices]
            c = sum(vs, Vector()) / len(vs)
            out.append((o.name, (round(c.x, 4), round(c.z, 4), round(-c.y, 4))))
    return out


def build(gun, coll, materials):
    """The gun's three parts as objects and its anchors as empties. Returns (objects, floating pieces)."""
    baked = {part: [_bake(p, f"{gun.name}_{part}_{i}", coll, materials) for i, p in enumerate(ps)]
             for part, ps in gun.parts.items() if ps}
    loose = floating([o for obs in baked.values() for o in obs])
    objs = []
    for part, obs in baked.items():
        target = obs[0]
        if len(obs) > 1:
            with bpy.context.temp_override(active_object=target, selected_editable_objects=obs,
                                           selected_objects=obs, object=target):
                bpy.ops.object.join()
        target.name = part
        me = target.data
        me.name = f"{gun.name}_{part}"
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(32))
        me.color_attributes.active_color = me.color_attributes["Col"]
        me.color_attributes.render_color_index = me.color_attributes.active_color_index
        objs.append(target)
    for name, at in gun.anchors.items():
        e = bpy.data.objects.new(name, None)
        e.empty_display_size = 0.01
        e.location = TO_BLENDER @ Vector(at)
        coll.objects.link(e)
        objs.append(e)
    return objs, loose


def triangles(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)
