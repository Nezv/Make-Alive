"""The gun kit (S026): rounded parts built with bmesh, written in Godot's axes, turned into Blender objects.

Every coordinate here is the game's: metres, x right, y up, z back, the barrel pointing -z, the origin near the
trigger. Blender gets (x, -z, y), so the exported .glb (Y up) lands back on the same numbers.

A gun is three parts, each one mesh: `body` (fixed), `mag` (comes out on reload), `action` (slide, bolt, pump or
charging handle). A part is many pieces; each piece has a material slot (`metal`, `metal_worn`, `polymer`, `wood`,
`rubber`, `glass`), a tint (its linear colour, the vertex colour) and a surface texture code (the UV's u):

    0 plain   1 stipple (grips)   2 checkering   3 lines along the part (z)   4 lines across it   5 knurl

The vertex colour's alpha is how worn the spot is: 0.5 flat, towards 1 on convex edges (bright bare metal),
towards 0 in creases (grime). It is worked out from the finished mesh.

Shapes, all with rounded corners and bevelled edges (curvy, the reference):
    prism(pts, x0, x1)      a side profile [(z, y[, r])] pushed across x
    section(pts, z0, z1)    a cross-section [(x, y[, r])] pushed along z
    plan(pts, y0, y1)       a top view [(x, z[, r])] pushed along y
    rbox(size, centre, r)   a rounded box
    lathe(prof, at, axis)   turned: [(t, r)] along the axis
    sweep(path, w, h, x)    a rounded bar bent along a side path [(z, y[, r])]
Pieces can be cut (`piece.cut(other)`), turned (`rot_x`), moved and mirrored.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

SLOTS = ["metal", "metal_worn", "polymer", "wood", "rubber", "glass"]
TEX = {"plain": 0, "stipple": 1, "checker": 2, "lines_z": 3, "lines_x": 4, "knurl": 5}

# Godot (x, y, z) -> Blender (x, -z, y)
TO_BLENDER = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))

QUARTER = 4  # arc segments per quarter turn of a fillet


# ------------------------------------------------------------------ 2D

def fillet(pts, r=0.0, closed=True, quarter=QUARTER):
    """Rounds the corners of a polygon. pts: (a, b) or (a, b, radius); r: the radius of corners without one."""
    P = [Vector((p[0], p[1])) for p in pts]
    R = [p[2] if len(p) > 2 else r for p in pts]
    n = len(P)
    out = []
    for i in range(n):
        p = P[i]
        if not closed and (i == 0 or i == n - 1) or R[i] <= 0:
            out.append(p.copy())
            continue
        a, b = P[i - 1], P[(i + 1) % n]
        d1, d2 = a - p, b - p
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
        tmax = 0.5 * min(l1, l2) if closed or 0 < i < n - 1 else min(l1, l2)
        if t > tmax * 0.98:
            t = tmax * 0.98
            rad = t * math.tan(ang / 2)
        c = p + (d1 + d2).normalized() * (rad / math.sin(ang / 2))
        s, e = p + d1 * t, p + d2 * t
        a0 = math.atan2(s.y - c.y, s.x - c.x)
        a1 = math.atan2(e.y - c.y, e.x - c.x)
        sw = a1 - a0
        while sw > math.pi:
            sw -= 2 * math.pi
        while sw < -math.pi:
            sw += 2 * math.pi
        steps = max(1, round(abs(sw) / (math.pi / 2) * quarter))
        for k in range(steps + 1):
            u = a0 + sw * k / steps
            out.append(Vector((c.x + rad * math.cos(u), c.y + rad * math.sin(u))))
    # drop duplicates
    clean = []
    for q in out:
        if not clean or (q - clean[-1]).length > 1e-7:
            clean.append(q)
    if closed and len(clean) > 2 and (clean[0] - clean[-1]).length < 1e-7:
        clean.pop()
    return clean


def rrect(w, h, r, cx=0.0, cy=0.0):
    """A rounded rectangle's corners, for fillet()."""
    return [(cx - w / 2, cy - h / 2, r), (cx + w / 2, cy - h / 2, r), (cx + w / 2, cy + h / 2, r), (cx - w / 2, cy + h / 2, r)]


def ellipse(rx, ry, n=16, cx=0.0, cy=0.0):
    return [(cx + rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]


def band(spine, half):
    """A bent strip's outline: the spine [(a, b)] offset either side by half (a number or one per point)."""
    S = [Vector(p) for p in spine]
    hw = half if isinstance(half, (list, tuple)) else [half] * len(S)
    left, right = [], []
    for i, p in enumerate(S):
        t = (S[min(i + 1, len(S) - 1)] - S[max(i - 1, 0)]).normalized()
        nrm = Vector((-t.y, t.x))
        left.append(p + nrm * hw[i])
        right.append(p - nrm * hw[i])
    return [tuple(v) for v in left] + [tuple(v) for v in reversed(right)]


def arc(cx, cy, r, a0, a1, n=8):
    """Points on an arc (degrees), for building outlines."""
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


# ------------------------------------------------------------------ pieces

class Piece:
    def __init__(self, bm, slot="metal", tint=(0.05, 0.05, 0.055), tex=0, bev=0.0012, seg=2):
        assert slot in SLOTS, slot
        self.bm = bm
        self.slot = slot
        self.tint = tint
        self.tex = TEX[tex] if isinstance(tex, str) else tex
        self.bev = bev
        self.seg = seg
        self.cutters = []

    def cut(self, *others):
        self.cutters.extend(others)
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

    def rot_x(self, angle, pivot=(0, 0, 0)):
        return self.rot("X", angle, pivot)

    def mirror_x(self):
        """A copy on the other side (x -> -x)."""
        bm = self.bm.copy()
        bmesh.ops.transform(bm, matrix=Matrix.Scale(-1, 4, (1, 0, 0)), verts=bm.verts)
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        p = Piece(bm, self.slot, self.tint, self.tex, self.bev, self.seg)
        p.cutters = [c.mirror_x() for c in self.cutters]
        return p

    def copy(self):
        p = Piece(self.bm.copy(), self.slot, self.tint, self.tex, self.bev, self.seg)
        p.cutters = [c.copy() for c in self.cutters]
        return p


def _finish(bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def _extrude(outline2d, place, d0, d1):
    """outline (a, b) points -> two rings placed by place(a, b, d) at depths d0, d1, capped."""
    bm = bmesh.new()
    r0 = [bm.verts.new(place(p.x, p.y, d0)) for p in outline2d]
    r1 = [bm.verts.new(place(p.x, p.y, d1)) for p in outline2d]
    n = len(outline2d)
    bm.faces.new(r0)
    bm.faces.new(list(reversed(r1)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    return _finish(bm)


def prism(pts, x0, x1, r=0.0, **kw):
    """A side profile [(z, y[, r])] pushed across x from x0 to x1."""
    o = fillet(pts, r)
    return Piece(_extrude(o, lambda a, b, d: (d, b, a), x0, x1), **kw)


def section(pts, z0, z1, r=0.0, **kw):
    """A cross-section [(x, y[, r])] pushed along z from z0 to z1."""
    o = fillet(pts, r)
    return Piece(_extrude(o, lambda a, b, d: (a, b, d), z0, z1), **kw)


def plan(pts, y0, y1, r=0.0, **kw):
    """A top view [(x, z[, r])] pushed along y from y0 to y1."""
    o = fillet(pts, r)
    return Piece(_extrude(o, lambda a, b, d: (a, d, b), y0, y1), **kw)


def rbox(size, centre, r=0.002, **kw):
    """A box whose long edges along z are rounded by r (the ends get the bevel)."""
    sx, sy, sz = size
    cx, cy, cz = centre
    return section(rrect(sx, sy, min(r, sx * 0.49, sy * 0.49), cx, cy), cz - sz / 2, cz + sz / 2, **kw)


def lathe(prof, at=(0, 0, 0), axis="z", n=24, closed=False, phase=0.0, **kw):
    """Turned shape: prof [(t, r)] along the axis through `at` (t added to at's coordinate on that axis).
    closed: the profile is a loop (a hollow shape: outside then back along the inside)."""
    bm = bmesh.new()
    rings = []
    ax, ay, az = at
    for t, rad in prof:
        if rad <= 1e-9:
            rings.append([None])
            continue
        ring = []
        for i in range(n):
            u = phase + 2 * math.pi * i / n
            c, s = rad * math.cos(u), rad * math.sin(u)
            if axis == "z":
                co = (ax + c, ay + s, az + t)
            elif axis == "x":
                co = (ax + t, ay + c, az + s)
            else:
                co = (ax + c, ay + t, az + s)
            ring.append(co)
        rings.append(ring)
    vrings = []
    for ring in rings:
        if ring[0] is None:
            vrings.append(None)
        else:
            vrings.append([bm.verts.new(c) for c in ring])
    # poles
    poles = []
    for k, (t, rad) in enumerate(prof):
        if vrings[k] is None:
            if axis == "z":
                co = (ax, ay, az + t)
            elif axis == "x":
                co = (ax + t, ay, az)
            else:
                co = (ax, ay + t, az)
            poles.append(bm.verts.new(co))
        else:
            poles.append(None)
    m = len(prof)
    pairs = [(k, k + 1) for k in range(m - 1)] + ([(m - 1, 0)] if closed else [])
    for a, b in pairs:
        A, B = vrings[a], vrings[b]
        if A is None and B is None:
            continue
        for i in range(n):
            j = (i + 1) % n
            if A is None:
                bm.faces.new((poles[a], B[j], B[i]))
            elif B is None:
                bm.faces.new((A[i], A[j], poles[b]))
            else:
                bm.faces.new((A[i], A[j], B[j], B[i]))
    if not closed:
        if vrings[0] is not None:
            bm.faces.new(list(reversed(vrings[0])))
        if vrings[-1] is not None:
            bm.faces.new(vrings[-1])
    return Piece(_finish(bm), **kw)


def cyl(r, z0, z1, at=(0, 0), axis="z", n=20, **kw):
    """A plain cylinder; `at` is its centre in the two other axes (x, y for z; y, z for x; x, z for y)."""
    if axis == "z":
        c = (at[0], at[1], 0)
    elif axis == "x":
        c = (0, at[0], at[1])
    else:
        c = (at[0], 0, at[1])
    return lathe([(z0, r), (z1, r)], c, axis, n, **kw)


def sweep(path, w, h, x=0.0, r=None, round_=False, path_r=0.0, n=12, **kw):
    """A bar of section w (across x) by h (in the side plane) bent along a side path [(z, y[, r])].
    round_: an elliptic section instead of a rounded rectangle."""
    P = fillet(path, path_r, closed=False)
    if round_:
        sec = [Vector(p) for p in ellipse(w / 2, h / 2, n)]
    else:
        rr = min(w, h) * 0.45 if r is None else r
        sec = fillet(rrect(w, h, rr))
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(P):
        t0 = (P[i] - P[i - 1]).normalized() if i > 0 else None
        t1 = (P[i + 1] - P[i]).normalized() if i < len(P) - 1 else None
        t = (t0 + t1).normalized() if t0 and t1 else (t0 or t1)
        nrm = Vector((-t.y, t.x))
        scale = 1.0
        if t0 and t1:
            scale = 1.0 / max(0.3, t.dot(t1))
        ring = []
        for s in sec:
            off = nrm * (s.y * scale)
            ring.append(bm.verts.new((x + s.x, p.y + off.y, p.x + off.x)))
        rings.append(ring)
    m = len(sec)
    for a in range(len(rings) - 1):
        A, B = rings[a], rings[a + 1]
        for i in range(m):
            j = (i + 1) % m
            bm.faces.new((A[i], A[j], B[j], B[i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    return Piece(_finish(bm), **kw)


# ------------------------------------------------------------------ small parts

def pin(z, y, r=0.0018, x0=None, x1=None, half=0.0, **kw):
    """A cross pin showing both sides (heads standing 0.4 mm proud) at side position (z, y), or x0..x1."""
    kw.setdefault("slot", "metal_worn")
    kw.setdefault("bev", 0.0003)
    if x0 is None:
        x0, x1 = -half - 0.0004, half + 0.0004
    return lathe([(x0, 0), (x0, r * 0.85), (x0 + 0.0004, r), (x1 - 0.0004, r), (x1, r * 0.85), (x1, 0)],
                 (0, y, z), "x", 12, **kw)


def screw(x, z, y, r=0.0025, side=1, **kw):
    """A slotted screw head on a side face (side +1 right, -1 left)."""
    kw.setdefault("slot", "metal")
    kw.setdefault("bev", 0.0003)
    h = 0.0012
    p = lathe([(0, 0), (0, r), (h * 0.6, r), (h, r * 0.6), (h, 0)], (x, y, z), "x", 14, **kw)
    if side < 0:
        p.rot("Z", math.pi, (x, y, z))
    slot_cut = rbox((0.003, r * 0.4, r * 2.4), (x + side * h, y, z), 0.0001)
    return p.cut(slot_cut)


def rail(z0, z1, y, w=0.021, teeth=True, **kw):
    """A Picatinny rail on top at height y (its base), running z0..z1 (z0 < z1)."""
    kw.setdefault("slot", "metal")
    sec = [(-w / 2 + 0.002, y), (w / 2 - 0.002, y), (w / 2 - 0.002, y + 0.003), (w / 2, y + 0.0045, 0.0004),
           (w / 2 - 0.0025, y + 0.0075, 0.0006), (-w / 2 + 0.0025, y + 0.0075, 0.0006), (-w / 2, y + 0.0045, 0.0004),
           (-w / 2 + 0.002, y + 0.003)]
    p = section(sec, z0, z1, bev=0.0004, **kw)
    if teeth:
        pitch = 0.01
        k = int((z1 - z0 - 0.006) / pitch)
        start = (z0 + z1) / 2 - (k - 1) * pitch / 2
        for i in range(k):
            p.cut(rbox((w + 0.004, 0.006, 0.0052), (0, y + 0.0075, start + i * pitch), 0.0002))
    return p


def ring_band(r, z0, z1, at=(0, 0), thick=0.002, **kw):
    """A clamp ring around a tube of radius r."""
    kw.setdefault("bev", 0.0005)
    R = r + thick
    return lathe([(z0, r), (z0, R), (z1, R), (z1, r)], (at[0], at[1], 0), "z", 24, closed=True, **kw)


# ------------------------------------------------------------------ the gun

class Gun:
    def __init__(self, name):
        self.name = name
        self.parts = {"body": [], "mag": [], "action": []}
        self.anchors = {}

    def add(self, part, *pieces):
        for p in pieces:
            self.parts[part].append(p)
        return pieces[0] if len(pieces) == 1 else pieces

    def body(self, *p):
        return self.add("body", *p)

    def mag(self, *p):
        return self.add("mag", *p)

    def action(self, *p):
        return self.add("action", *p)

    def both(self, part, piece):
        """The piece and its mirror on the left."""
        return self.add(part, piece, piece.mirror_x())

    def anchor(self, **kw):
        for k, v in kw.items():
            self.anchors[k] = tuple(v)


# ------------------------------------------------------------------ to Blender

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
    """One piece -> a mesh with its cuts and bevels applied, its slot, tint and texture code set."""
    ob = _object(name, piece.bm, coll)
    cutters = []
    for i, c in enumerate(piece.cutters):
        co = _object(f"{name}_cut{i}", c.bm, coll)
        co.hide_render = True
        cutters.append(co)
        mod = ob.modifiers.new(f"cut{i}", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = co
    if piece.bev > 0:
        b = ob.modifiers.new("bevel", "BEVEL")
        b.width = piece.bev
        b.segments = piece.seg
        b.limit_method = "ANGLE"
        b.angle_limit = math.radians(32)
        b.use_clamp_overlap = True
        b.miter_outer = "MITER_ARC"
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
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
    tint = tuple(piece.tint) + (0.5,)
    for d in col.data:
        d.color = tint
    uv = me.uv_layers.new(name="UVMap")
    for d in uv.data:
        d.uv = (piece.tex + 0.5, 0.5)
    me.set_sharp_from_angle(angle=math.radians(48))
    return ob


NARROW = 0.0024  # a face thinner than this (2 x area / perimeter, metres) is a bevel strip, a pin or an edge


def _wear(me):
    """Vertex colour alpha (per face corner) from how convex each spot is: edges bright, creases dark.

    Only narrow faces (the bevel strips, small parts) take the corner's convexity; a wide face stays at 0.5 all
    over, or its few corners would smear the edge's wear across the whole face."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    bm.faces.index_update()
    conv = {}
    for v in bm.verts:
        s, k = 0.0, 0
        for e in v.link_edges:
            o = e.other_vert(v)
            d = v.co - o.co
            if d.length > 1e-9:
                s += v.normal.dot(d.normalized())
                k += 1
        conv[v.index] = s / k if k else 0.0
    smooth = {}
    for v in bm.verts:
        nb = [conv[e.other_vert(v).index] for e in v.link_edges]
        smooth[v.index] = 0.5 * conv[v.index] + 0.5 * (sum(nb) / len(nb) if nb else 0.0)
    # flat regions: faces joined across edges that do not bend (a big face cut into slivers by a boolean is
    # still one region; a bevel strip along an edge is one long thin region)
    region = {}
    for f in bm.faces:
        if f.index in region:
            continue
        region[f.index] = f.index
        stack = [f]
        while stack:
            a = stack.pop()
            for e in a.edges:
                for b in e.link_faces:
                    if b.index not in region and a.normal.dot(b.normal) > 0.9994:
                        region[b.index] = f.index
                        stack.append(b)
    area, per = {}, {}
    for f in bm.faces:
        r = region[f.index]
        area[r] = area.get(r, 0.0) + f.calc_area()
        for e in f.edges:
            if not any(region[g.index] == r for g in e.link_faces if g is not f):
                per[r] = per.get(r, 0.0) + e.calc_length()
    corner = {}
    li = 0  # the mesh's loop order: faces in order, each face's corners in order (from_mesh keeps both)
    for f in bm.faces:
        r = region[f.index]
        narrow = per.get(r, 0.0) > 0 and 2 * area[r] / per[r] < NARROW
        for lp in f.loops:
            c = smooth[lp.vert.index]
            corner[li] = 0.5 + 1.4 * c if narrow or c < 0 else 0.5
            li += 1
    bm.free()
    col = me.color_attributes["Col"]
    for i, d in enumerate(col.data):
        c = d.color
        d.color = (c[0], c[1], c[2], max(0.0, min(1.0, corner[i])))


def build(gun, coll, materials):
    """The gun's three parts as objects (origin at the gun's origin) and its anchors as empties."""
    objs = []
    for part, pieces in gun.parts.items():
        if not pieces:
            continue
        baked = [_bake(p, f"{gun.name}_{part}_{i}", coll, materials) for i, p in enumerate(pieces)]
        target = baked[0]
        if len(baked) > 1:
            with bpy.context.temp_override(active_object=target, selected_editable_objects=baked,
                                           selected_objects=baked, object=target):
                bpy.ops.object.join()
        target.name = part
        target.data.name = f"{gun.name}_{part}"
        wn = target.modifiers.new("wn", "WEIGHTED_NORMAL")
        wn.keep_sharp = True
        wn.weight = 50
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(target.evaluated_get(dg))
        old = target.data
        target.modifiers.clear()
        target.data = me
        bpy.data.meshes.remove(old)
        me.name = f"{gun.name}_{part}"
        _wear(me)
        objs.append(target)
    for name, at in gun.anchors.items():
        e = bpy.data.objects.new(name, None)
        e.empty_display_size = 0.01
        e.location = TO_BLENDER @ Vector(at)
        coll.objects.link(e)
        objs.append(e)
    return objs


def triangles(objs):
    n = 0
    for o in objs:
        if o.type == "MESH":
            o.data.calc_loop_triangles()
            n += len(o.data.loop_triangles)
    return n
