"""The vehicle kit (P202a): the parts every vehicle family is made of, the three states, LODs, hulls and the export.

Conventions (shared with tools/P168_Props_WaveThree/props/street_cover.py): metres, Blender axes x right, y front, z up; origin on the ground at
the middle of the footprint; the .glb is Y up. A family module (family_sedan.py, ...) builds one model with a Builder:

    b = Builder(livery="taxi", lod=0)          # lod 0, 1, 2: the same builder code with less detail
    ... b.loft(...), b.box(...), wheel(b, ...), bumper(b, ...), interior parts ...
    b.hull([...points...]); b.empty("walk_roof", (x, y, z))
    out = finish_model(b, state, deform)       # UVs and colours on the intact shape, then the state's deform, normals

Material slots (SLOTS): paint, trim, glass, interior on LOD0 (at most 4); LOD1 draws paint and trim as one `paint` slot
(the paint material reads the trim atlas through UV1 and its paint mask) and its glass as `glass_far` (opaque); LOD2 is all
`paint`. UV0 is metres (box projection) on every face: grunge, glass dirt, cracks. UV1 points into atlas.py's cells: a
paint face into its livery's side or top region, a trim face into its cell, an interior face into the interior atlas.
COLOR_0: R rust weight (arches, sills, lower panel edges), G occlusion (wheel wells, the underside), B 1.
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "P168_Props_WaveThree" / "props"))
import atlas  # noqa: E402
from street_cover import check_hull, convex_hull  # noqa: E402

SLOTS = ["paint", "trim", "glass", "interior", "glass_far"]
LOD_SLOTS = {0: ["paint", "trim", "glass", "interior"], 1: ["paint", "glass_far"], 2: ["paint"]}
BODY, WHEEL, DOOR, INTERIOR = 0, 1, 2, 3
STATES = ("intact", "crashed", "burned")
MAX_HULLS = 4


# ------------------------------------------------------------------ the builder

class Builder:
    """Faces gathered into one bmesh: a slot, a part and a UV1 mode on every face; hulls and empties beside."""

    def __init__(self, livery="civ_sedan", lod=0, state="intact"):
        self.livery, self.lod, self.state = livery, lod, state
        self.bm = bmesh.new()
        self.l_part = self.bm.faces.layers.int.new("part")
        self.l_mode = self.bm.faces.layers.int.new("mode")
        self.modes = [("paint",)]          # index 0: a paint face (livery by normal)
        self.hulls = []
        self.empties = {}
        self.wheels = []                   # (x, y, r) of each wheel centre as built, for rust and occlusion
        self.notes = {}

    # -- faces
    def mode(self, *m):
        self.modes.append(tuple(m))
        return len(self.modes) - 1

    def face(self, pts, slot="paint", part=BODY, mode=0, out=None):
        """out: a direction the face must look along (it is flipped if not)."""
        if out is not None:
            nrm = _newell(pts)
            if nrm.dot(Vector(out)) < 0:
                pts = list(reversed(pts))
        if self.lod == 1 and slot == "trim":
            slot = "paint"
        if self.lod == 1 and slot == "glass":
            slot = "glass_far"
        if self.lod == 2:
            if slot == "glass":
                mode = self.mode("solid", "glass_dark")
            slot = "paint"
        vs = [self.bm.verts.new(p) for p in pts]
        try:
            f = self.bm.faces.new(vs)
        except ValueError:
            for v in vs:
                self.bm.verts.remove(v)
            return None
        f.material_index = SLOTS.index(slot)
        f[self.l_part] = part
        f[self.l_mode] = mode
        return f

    def loft(self, rings, slot_of=None, closed=False, caps=False, part=BODY, mode_of=None, cap_slot="paint", cap_mode=0):
        """Rings (same point count) skinned in order. slot_of(segment, edge) / mode_of(segment, edge) per face; closed:
        the ring's last point joins its first; caps: a face on the first and the last ring. Faces point outwards when
        the rings run counter-clockwise seen from their end (the caller's job; recalc fixes the rest per part)."""
        n = len(rings[0])
        made = []
        edges = n if closed else n - 1
        for k, (a, b) in enumerate(zip(rings, rings[1:])):
            for i in range(edges):
                j = (i + 1) % n
                slot = slot_of(k, i) if slot_of else "paint"
                if slot is None:
                    continue
                m = mode_of(k, i) if mode_of else 0
                f = self.face([a[i], a[j], b[j], b[i]], slot, part, m)
                if f:
                    made.append(f)
        if caps:
            for ring, rev in ((rings[0], True), (rings[-1], False)):
                f = self.face(list(reversed(ring)) if rev else ring, cap_slot, part, cap_mode)
                if f:
                    made.append(f)
        return made

    def box(self, x0, x1, y0, y1, z0, z1, slot, part=BODY, mode=0, skip=()):
        """An axis box; skip: faces to leave out ('-x', '+x', '-y', '+y', '-z', '+z') where it sits against a panel."""
        c = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
        quads = {"-z": (0, 2, 3, 1), "+z": (4, 5, 7, 6), "-y": (0, 1, 5, 4), "+y": (2, 6, 7, 3), "-x": (0, 4, 6, 2),
                 "+x": (1, 3, 7, 5)}
        out = []
        for key, q in quads.items():
            if key in skip:
                continue
            m = mode(key) if callable(mode) else mode
            out.append(self.face([c[i] for i in q], slot, part, m))
        return out

    def hexa(self, bottom, top, slot, part=BODY, mode=0, skip=()):
        """Eight corners (bottom four counter-clockwise from above, then the four above them)."""
        v = list(bottom) + list(top)
        quads = {"bottom": (0, 3, 2, 1), "top": (4, 5, 6, 7), "s0": (0, 1, 5, 4), "s1": (1, 2, 6, 5), "s2": (2, 3, 7, 6),
                 "s3": (3, 0, 4, 7)}
        out = []
        for key, q in quads.items():
            if key in skip:
                continue
            m = mode(key) if callable(mode) else mode
            out.append(self.face([v[i] for i in q], slot, part, m))
        return out

    # -- collision and anchors
    def hull(self, points):
        self.hulls.append([tuple(p) for p in points])

    def empty(self, name, at):
        self.empties[name] = tuple(at)


def _newell(pts):
    n = Vector((0.0, 0.0, 0.0))
    for a, b in zip(pts, list(pts[1:]) + [pts[0]]):
        n.x += (a[1] - b[1]) * (a[2] + b[2])
        n.y += (a[2] - b[2]) * (a[0] + b[0])
        n.z += (a[0] - b[0]) * (a[1] + b[1])
    return n


def orient(faces, out_of):
    """Flips each face whose normal does not look along out_of(face centre)."""
    for f in faces:
        if f is None:
            continue
        f.normal_update()
        if f.normal.dot(Vector(out_of(f.calc_center_median()))) < 0:
            f.normal_flip()


# ------------------------------------------------------------------ UV1 modes

def _cell_uv(cell, s, t, interior=False):
    u0, v0, u1, v1 = (atlas.INTERIOR_CELLS if interior else atlas.CELLS)[cell]
    s, t = min(max(s, 0.0), 1.0), min(max(t, 0.0), 1.0)
    return (u0 + (u1 - u0) * s, v0 + (v1 - v0) * t)


def _px_uv(px, py):
    return (px / atlas.SIZE, 1 - py / atlas.SIZE)


def _axis_frame(n):
    """(u axis, v axis) for a face looking along its dominant axis, so a picture reads the right way from outside."""
    a = max(range(3), key=lambda i: abs(n[i]))
    s = 1 if n[a] > 0 else -1
    if a == 0:
        return (Vector((0, s, 0)), Vector((0, 0, 1)))
    if a == 1:
        return (Vector((-s, 0, 0)), Vector((0, 0, 1)))
    return (Vector((s, 0, 0)), Vector((0, s, 0)))


def assign_uvs(b, colour_fn=None):
    """UV0 (metres, box projection), UV1 (atlas by mode) and COLOR_0 on the shape as built (before any state's deform)."""
    bm = b.bm
    bm.normal_update()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UV1")
    col = bm.loops.layers.float_color.new("Col")
    # the extent of each fit mode's faces (a picture spans its whole part face, in the face's own frame)
    extents = {}
    for f in bm.faces:
        m = b.modes[f[b.l_mode]]
        if m[0] in ("fit", "ifit"):
            want = m[2]
            n = f.normal
            if want is not None and _dominant(n) != want:
                continue
            ua, va = _axis_frame(n)
            e = extents.setdefault((f[b.l_mode], _dominant(n)), [1e9, 1e9, -1e9, -1e9])
            for v in f.verts:
                pu, pv = v.co.dot(ua), v.co.dot(va)
                e[0], e[1], e[2], e[3] = min(e[0], pu), min(e[1], pv), max(e[2], pu), max(e[3], pv)
    for f in bm.faces:
        n = f.normal
        a = max(range(3), key=lambda i: abs(n[i]))
        pu_ax, pv_ax = [(1, 2), (0, 2), (0, 1)][a]
        for lp in f.loops:
            co = lp.vert.co
            lp[uv0].uv = (co[pu_ax], co[pv_ax])
        m = b.modes[f[b.l_mode]]
        kind = m[0]
        slot = SLOTS[f.material_index]
        for lp in f.loops:
            lp[uv1].uv = _uv1(b, f, lp.vert.co, m, extents)
            r, g = colour_fn(f, lp.vert.co) if colour_fn else (0.0, 1.0)
            lp[col] = (r, g, 1.0, 1.0)
        del kind, slot
    return uv0, uv1, col


def _dominant(n):
    a = max(range(3), key=lambda i: abs(n[i]))
    return ("+" if n[a] > 0 else "-") + "xyz"[a]


def _uv1(b, f, co, m, extents):
    kind = m[0]
    n = f.normal
    if kind == "paint":
        liv = m[1] if len(m) > 1 else b.livery
        if abs(n.x) >= max(abs(n.y), abs(n.z)) * 0.9 and abs(n.x) > 0.35:
            side = "R" if (f.calc_center_median().x > 0) else "L"
            return _px_uv(*atlas.side_px(liv, side, co.y, co.z))
        if n.z > 0.5:
            top = liv if f"top_{liv}" in atlas.PX else "civ_sedan"
            return _px_uv(*atlas.top_px(top, co.x, co.y))
        return _cell_uv("plain_paint", 0.5, 0.5)
    if kind == "solid":
        return _cell_uv(m[1], 0.5, 0.5)
    if kind == "isolid":
        return _cell_uv(m[1], 0.5, 0.5, interior=True)
    if kind in ("fit", "ifit"):
        # ("fit", cell, axis or None, side_cell, flip_u)
        cell, want, side_cell = m[1], m[2], m[3]
        flip = len(m) > 4 and m[4]
        interior = kind == "ifit"
        d = _dominant(n)
        if want is not None and d != want:
            return _cell_uv(side_cell, 0.5, 0.5, interior=interior and side_cell in atlas.INTERIOR_CELLS)
        e = extents[(f[b.l_mode], d)]
        ua, va = _axis_frame(n)
        s = (co.dot(ua) - e[0]) / max(e[2] - e[0], 1e-6)
        t = (co.dot(va) - e[1]) / max(e[3] - e[1], 1e-6)
        if flip:
            s = 1 - s
        return _cell_uv(cell, s, t, interior=interior)
    if kind == "disc":
        # ("disc", cell, centre, radius, axis 'x'): a planar circle on the wheel's outer face
        cell, c, r = m[1], m[2], m[3]
        s = 0.5 + (co.y - c[1]) / (2 * r) * (1 if c[0] > 0 else -1)
        t = 0.5 + (co.z - c[2]) / (2 * r)
        return _cell_uv(cell, s, t)
    if kind == "tread":
        # ("tread", centre, width): around the tyre, across its width
        c, w = m[1], m[2]
        ang = (math.atan2(co.z - c[2], co.y - c[1]) / (2 * math.pi)) % 1.0
        across = 0.5 + (co.x - c[0]) / w
        ang = (ang * 4) % 1.0          # the tread cell repeats four times round
        return _cell_uv("tread", across, ang)
    return _cell_uv("plain_paint", 0.5, 0.5)


# ------------------------------------------------------------------ parts

def wheel(b, x, y, r, width, kind="intact", rim_r=0.21, drop=0.0):
    """A tyre (or the bare rim once burned) on its own: x is the centre of the tread, the hub faces outwards.
    kind: intact | flat (squashed onto the ground, its centre lowered by `drop`) | rim (the tyre burned away)."""
    side = 1 if x > 0 else -1
    n = (12, 8, 4)[b.lod]
    if b.lod == 2:
        # a single quad facing out, the wheel picture on it
        z = r - drop
        xo = x + side * (width / 2 + 0.06)
        pts = [(xo, y - r, z - r), (xo, y + r, z - r), (xo, y + r, z + r), (xo, y - r, z + r)]
        if side < 0:
            pts = pts[::-1]
        b.face(pts, "trim", WHEEL, b.mode("disc", "wheel_disc" if kind != "rim" else "rim_burnt", (xo, y, z), r))
        b.wheels.append((x, y, r))
        return
    if kind == "rim":
        r_draw, cz = rim_r, rim_r
        cell_out, tread_slot = "rim_burnt", "rim"
    else:
        r_draw, cz = r, r - drop
        cell_out, tread_slot = "wheel_disc", "tyre"
    xi, xo = x - side * width / 2, x + side * width / 2

    def ring(xx, rr, squash=kind == "flat"):
        pts = []
        for k in range(n):
            a = 2 * math.pi * k / n - math.pi / 2          # a vertex straight down: the tyre touches the ground
            yy, zz = y + math.cos(a) * rr, cz + math.sin(a) * rr
            if squash and zz < 0.004:
                zz = 0.004
                xx2 = xx + side * 0.025 * (1 if abs(xx - x) > 0.01 else 0)
                pts.append((xx2, yy, zz))
                continue
            pts.append((xx, yy, zz))
        return pts

    outer, inner = ring(xo, r_draw), ring(xi, r_draw)
    tread = b.mode("tread", (x, y, cz), width) if kind != "rim" else b.mode("solid", "steel")
    # the tread band (rings run so the faces look outwards)
    rings = [inner, outer] if side > 0 else [outer, inner]
    b.loft(rings, lambda k, i: "trim", closed=True, part=WHEEL, mode_of=lambda k, i: tread)
    disc = b.mode("disc", cell_out, (xo, y, cz), r_draw)
    if b.lod == 0:
        # the outer side: a sloped sidewall down to a recessed centre face, both carry the wheel picture
        rec = ring(xo - side * 0.03, r_draw * 0.64, squash=False)
        rec = [(p[0], p[1], max(p[2], 0.01)) for p in rec]
        rings = [outer, rec] if side > 0 else [rec, outer]
        b.loft(rings if side < 0 else [outer, rec], lambda k, i: "trim", closed=True, part=WHEEL,
               mode_of=lambda k, i: disc)
        b.face(rec if side > 0 else rec[::-1], "trim", WHEEL, disc)
    else:
        b.face(outer if side > 0 else outer[::-1], "trim", WHEEL, disc)
    b.face(inner[::-1] if side > 0 else inner, "trim", WHEEL, b.mode("solid", "rubber"))
    b.wheels.append((x, y, r))


def bumper(b, y_face, z0, z1, half_w, wrap, front=True, part=BODY, chrome=True, guards=True):
    """A big bumper bar wrapping round the corners: a cross-section pulled along a plan path.
    y_face: its outer face; wrap: how far its ends turn back along the sides."""
    s = 1 if front else -1
    zm = (z0 + z1) / 2
    if b.lod == 0:
        # (depth outwards, z, slot/cell of the face that starts here)
        sec = [(-0.10, z1, "chrome"), (-0.012, z1, "chrome"), (0.0, z1 - 0.022, "chrome"), (0.0, zm + 0.03, "rubber"),
               (0.022, zm + 0.018, "rubber"), (0.022, zm - 0.018, "rubber"), (0.0, zm - 0.03, "chrome"),
               (0.0, z0 + 0.02, "black_plastic"), (-0.012, z0, "black_plastic"), (-0.10, z0, None)]
    elif b.lod == 1:
        sec = [(-0.10, z1, "chrome"), (0.0, z1 - 0.02, "chrome"), (0.0, z0 + 0.02, "black_plastic"), (-0.10, z0, None)]
    else:
        sec = [(-0.10, z1, "chrome"), (0.0, z1, "chrome"), (0.0, z0, "black_plastic"), (-0.10, z0, None)]
    if not chrome:
        sec = [(d, z, "black_plastic" if c else None) for d, z, c in sec]
    # plan path: corner wraps (x, y) and their outward normals
    path = [((-half_w + 0.03, y_face - s * wrap), (-1, 0)), ((-half_w + 0.10, y_face), (-0.45, s * 0.89)),
            ((half_w - 0.10, y_face), (0.45, s * 0.89)), ((half_w - 0.03, y_face - s * wrap), (1, 0))]
    if b.lod == 2:
        path = path[1:3]
    rings = []
    for (px, py), (nx, ny) in path:
        ln = math.hypot(nx, ny)
        nx, ny = nx / ln, ny / ln
        if abs(px) > half_w - 0.05:
            px += nx * 0.0
        rings.append([(px + nx * d, py + ny * d, z) for d, z, _ in sec])
    cells = [c for _, _, c in sec]
    modes = {c: b.mode("solid", c) for c in cells if c}
    made = b.loft(rings, lambda k, i: "trim" if cells[i] else None, part=part, mode_of=lambda k, i: modes.get(cells[i], 0))
    inside = Vector((0.0, y_face - s * 0.45, zm))
    orient(made, lambda c: (c - Vector((c.x * 0.6, inside.y, inside.z))))
    for ring, k in ((rings[0], 0), (rings[-1], len(path) - 1)):
        tang = Vector((path[k][0][0] - path[1 if k == 0 else k - 1][0][0], path[k][0][1] - path[1 if k == 0 else k - 1][0][1], 0))
        b.face(ring, "trim", part, modes["chrome" if chrome else "black_plastic"], out=tang)
    if guards and b.lod == 0:
        for gx in (-0.36, 0.36):
            yy = y_face + s * 0.03
            b.box(gx - 0.035, gx + 0.035, min(y_face - s * 0.02, yy), max(y_face - s * 0.02, yy), z0 + 0.01, z1 + 0.03,
                  "trim", part, b.mode("solid", "rubber"), skip=("-y",) if front else ("+y",))


def panel_box(b, x0, x1, z0, z1, y_face, proud, cell, side_cell="chrome", front=True, flip=False, part=BODY):
    """A lamp, grille or plate: a thin box standing `proud` off a front (+y) or rear (-y) face, its picture on the face."""
    s = 1 if front else -1
    y0, y1 = sorted((y_face - s * 0.01, y_face + s * proud))
    axis = "+y" if front else "-y"
    if b.lod >= 1:
        # one quad on the face
        y = y_face + s * proud
        pts = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
        if front:
            pts = pts[::-1]
        b.face(pts, "trim", part, b.mode("fit", cell, axis, side_cell, flip))
        return
    m = b.mode("fit", cell, axis, side_cell, flip)
    b.box(x0, x1, y0, y1, z0, z1, "trim", part, m, skip=("-y",) if front else ("+y",))


def mirror(b, side, y, z, part=BODY):
    if b.lod >= 1:
        return
    x = side * 0.99
    xs = sorted((x, x + side * 0.13))
    b.box(xs[0], xs[1], y - 0.05, y + 0.03, z, z + 0.11, "trim", part, b.mode("solid", "black_plastic"))
    xs = sorted((x - side * 0.02, x + side * 0.03))
    b.box(xs[0], xs[1], y - 0.03, y + 0.01, z - 0.06, z, "trim", part, b.mode("solid", "black_plastic"))


def pillow(b, centre, size, slot, part, mode, seg=2, round_=0.5):
    """A stuffed box (airbag): a grid pulled towards an ellipsoid."""
    cx, cy, cz = centre
    hx, hy, hz = [v / 2 for v in size]
    made = {}
    bm = b.bm

    def p(i, j, k):
        u, v, w = 2 * i / seg - 1, 2 * j / seg - 1, 2 * k / seg - 1
        ln = math.sqrt(u * u + v * v + w * w) or 1.0
        f = 1 - round_ + round_ / ln * max(abs(u), abs(v), abs(w))
        return (cx + u * f * hx, cy + v * f * hy, cz + w * f * hz)

    for fixed in range(3):
        ua, va = [a for a in range(3) if a != fixed]
        for end in (0, seg):
            for i in range(seg):
                for j in range(seg):
                    quad = []
                    for di, dj in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        idx = [0, 0, 0]
                        idx[fixed], idx[ua], idx[va] = end, i + di, j + dj
                        quad.append(p(*idx))
                    if (end == 0) == (fixed != 1):
                        quad = quad[::-1]
                    b.face(quad, slot, part, mode)
    del made, bm


def steering_wheel(b, centre, r, tilt_deg=25, part=INTERIOR, mode=0):
    """A six-sided flat ring and its column, facing the driver (-y), tilted back."""
    cx, cy, cz = centre
    t = math.radians(tilt_deg)
    n = 6

    def P(rr, a, dy):
        lx, lz = math.cos(a) * rr, math.sin(a) * rr
        # the wheel's plane is x-z, tilted about x by t (its top towards the driver)
        return (cx + lx, cy + dy * math.cos(t) - lz * math.sin(t), cz + lz * math.cos(t) + dy * math.sin(t))

    ro, ri, th = r, r - 0.035, 0.03
    rings = []
    for rr, dy in ((ro, -th / 2), (ro, th / 2), (ri, th / 2), (ri, -th / 2)):
        rings.append([P(rr, 2 * math.pi * k / n, dy) for k in range(n)])
    rings.append(rings[0])
    b.loft(rings, lambda k, i: "interior", closed=True, part=part, mode_of=lambda k, i: mode)
    # column to the dash
    b.box(cx - 0.025, cx + 0.025, cy + 0.02, cy + 0.30, cz - 0.10, cz - 0.05, "interior", part, mode)


# ------------------------------------------------------------------ states

def _lip(bm, edges, face_of, offset, uv_layers, col_layers):
    """A strip from each boundary edge to its copy moved by offset (sheet metal's thickness); returns the new verts."""
    moved, made = {}, []
    for e in edges:
        f = face_of(e)
        loops = {l.vert: l for l in f.loops}
        for v in e.verts:
            if v not in moved:
                moved[v] = bm.verts.new(v.co + offset)
        a, c = e.verts
        try:
            q = bm.faces.new([a, c, moved[c], moved[a]], f)
        except ValueError:
            continue
        q.normal_update()
        # facing out of the sheet's edge: away from the face it borders
        if q.normal.dot((a.co + c.co) / 2 - f.calc_center_median()) < 0:
            q.normal_flip()
        back = {m: k for k, m in moved.items()}
        for l in q.loops:
            src = loops[back.get(l.vert, l.vert)]
            for lay in uv_layers:
                l[lay].uv = src[lay].uv
            for lay in col_layers:
                l[lay] = src[lay]
        made.append(q)
    return made


def door_ajar(b, faces_of_door, hinge, angle_deg, edge_cap=None, thick=0.045):
    """Splits the door's faces off the body and swings them about a vertical hinge (x, y). The door gets an inner
    skin `thick` inside and edges joining the two; the body's opening gets the same lip, so neither reads as paper."""
    bm = b.bm
    door = set(faces_of_door)
    edges = [e for e in bm.edges if any(f in door for f in e.link_faces) and any(f not in door for f in e.link_faces)]
    bmesh.ops.split_edges(bm, edges=edges)
    uvs = list(bm.loops.layers.uv.values())
    cols = list(bm.loops.layers.float_color.values()) + list(bm.loops.layers.color.values())
    nrm = sum((f.normal for f in door), Vector())
    inward = -nrm.normalized() * thick
    door_edges = [e for e in {e for f in door for e in f.edges} if len(e.link_faces) == 1]
    def key(e):
        m = (e.verts[0].co + e.verts[1].co) / 2
        return (round(m.x, 4), round(m.y, 4), round(m.z, 4))
    seam = {key(e) for e in door_edges}
    body_edges = [e for e in bm.edges if len(e.link_faces) == 1 and e.link_faces[0] not in door and key(e) in seam]
    # the inner skin: the door's faces copied inside, facing in
    dup = bmesh.ops.duplicate(bm, geom=list(door))
    inner = [g for g in dup["geom"] if isinstance(g, bmesh.types.BMFace)]
    for v in {v for f in inner for v in f.verts}:
        v.co += inward
    bmesh.ops.reverse_faces(bm, faces=inner)
    vmap = dup["vert_map"]
    rims = []
    for e in door_edges:
        a, c = e.verts
        f = e.link_faces[0]
        try:
            q = bm.faces.new([a, c, vmap[c], vmap[a]], f)
        except (ValueError, KeyError):
            continue
        q.normal_update()
        mid = (a.co + c.co) / 2
        if q.normal.dot(mid - f.calc_center_median()) < 0:
            q.normal_flip()
        src = {l.vert: l for l in f.loops}
        src.update({vmap[k]: l for k, l in list(src.items()) if k in vmap})
        for l in q.loops:
            o = src[l.vert]
            for lay in uvs:
                l[lay].uv = o[lay].uv
            for lay in cols:
                l[lay] = o[lay]
        rims.append(q)
    _lip(bm, body_edges, lambda e: e.link_faces[0], inward, uvs, cols)
    verts = {v for f in list(door) + inner + rims for v in f.verts}
    hx, hy = hinge
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    for v in verts:
        dx, dy = v.co.x - hx, v.co.y - hy
        v.co.x, v.co.y = hx + dx * ca - dy * sa, hy + dx * sa + dy * ca
    return verts


def apply_deform(b, fn):
    """fn(point, part) -> point for every vertex (its part: wheel if any face is a wheel's, else door, else body)."""
    for v in b.bm.verts:
        parts = {f[b.l_part] for f in v.link_faces}
        part = WHEEL if WHEEL in parts else DOOR if parts == {DOOR} else INTERIOR if parts == {INTERIOR} else BODY
        v.co = Vector(fn(tuple(v.co), part))


def hash01(*key):
    h = math.sin(sum((i + 1) * 12.9898 * float(v) for i, v in enumerate(key)) + 78.233) * 43758.5453
    return h - math.floor(h)


def crash_field(front_y, start_y, crush, lean=0.18, buckle=0.13, noise=0.035):
    """The front crumpled: pushed back (more on the left), the hood buckled up, the sheet metal rippled.
    Deterministic from the intact position, so shared vertices move together."""

    def fn(p, part):
        x, y, z = p
        if part == WHEEL:
            return p
        t = (y - start_y) / (front_y - start_y)
        if t <= 0:
            return p
        t = min(t, 1.15)
        c = crush * (1.0 + lean * (-x))
        push = c * t * t
        k = hash01(round(x, 3), round(y, 3), round(z, 3))
        k2 = hash01(round(z, 3), round(x, 3), round(y, 3), 7)
        rip = noise * min(t * 1.5, 1.0)
        nx = x * (1 - 0.05 * t) + (k - 0.5) * rip
        ny = y - push + (k2 - 0.5) * rip
        nz = z
        if z > 0.6:
            nz += buckle * math.sin(math.pi * min(t, 1.0)) * (1 - min(abs(x) / 1.0, 1.0) * 0.6) + (k2 - 0.5) * rip * 0.6
        else:
            nz += (k - 0.5) * rip * 0.5 - 0.03 * t
        return (nx, ny, nz)
    return fn


def corner_drop(wheels_xy, drops):
    """A body lowered towards flat tyres: bilinear over the wheel rectangle (and on past it, as a tilted plane would)."""
    xs = sorted({round(w[0], 3) for w in wheels_xy})
    ys = sorted({round(w[1], 3) for w in wheels_xy})
    x0, x1, y0, y1 = xs[0], xs[-1], ys[0], ys[-1]

    def fn(p, part):
        if part == WHEEL:
            return p
        x, y, z = p
        u, v = (x - x0) / (x1 - x0), (y - y0) / (y1 - y0)
        dz = 0.0
        for (wx, wy), d in drops.items():
            wu = u if wx > 0 else 1 - u
            wv = v if wy > 0 else 1 - v
            dz += d * max(wu, -0.3) * max(wv, -0.3)
        return (x, y, z - dz)
    return fn


def burn_field(drop, sag, sag_y, sag_len, roof_z0):
    """On its rims: everything lowered by `drop`, the roof sagging in the middle."""

    def fn(p, part):
        if part == WHEEL:
            return p
        x, y, z = p
        z -= drop
        if z + drop > roof_z0:
            k = max(0.0, 1 - ((y - sag_y) / sag_len) ** 2) * (1 - 0.45 * min(abs(x) / 0.9, 1.0))
            z -= sag * k * min((z + drop - roof_z0) / 0.3, 1.0)
        return (x, y, z)
    return fn


def chain(*fns):
    def fn(p, part):
        for f in fns:
            p = f(p, part)
        return p
    return fn


# ------------------------------------------------------------------ to Blender objects

def make_materials():
    out = {}
    grey = {"paint": (0.35, 0.35, 0.35), "trim": (0.1, 0.1, 0.1), "glass": (0.05, 0.06, 0.07), "interior": (0.2, 0.12, 0.08),
            "glass_far": (0.03, 0.035, 0.04)}
    for name in SLOTS:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = grey[name] + (1.0,)
        out[name] = m
    return out


def to_object(b, name, mats, sharp_deg=32.0):
    bm = b.bm
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
    used = sorted({f.material_index for f in bm.faces})
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    # only the slots this LOD draws, in SLOTS order; remap the face indices
    remap = {old: k for k, old in enumerate(used)}
    for old in used:
        me.materials.append(mats[SLOTS[old]])
    idx = [0] * len(me.polygons)
    me.polygons.foreach_get("material_index", idx)
    me.polygons.foreach_set("material_index", [remap[i] for i in idx])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(sharp_deg))
    # shading: flat panels stay flat (face-area weighted normals, sharp edges kept)
    mod = ob.modifiers.new("wn", "WEIGHTED_NORMAL")
    mod.keep_sharp = True
    mod.mode = "FACE_AREA"
    mod.weight = 50
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    ob.modifiers.clear()
    old = ob.data
    ob.data = new
    bpy.data.meshes.remove(old)
    new.name = name
    if new.color_attributes:
        new.color_attributes.active_color = new.color_attributes[0]
        new.color_attributes.render_color_index = 0
    if "UVMap" in new.uv_layers:
        new.uv_layers["UVMap"].active_render = True
    return ob


def hull_object(name, points):
    # street_cover's convex_hull merges faces within 1 degree, which leaves millimetre bows in the cabin hull:
    # here only truly flat neighbours merge
    bm = bmesh.new()
    for p in points:
        bm.verts.new(p)
    res = bmesh.ops.convex_hull(bm, input=list(bm.verts), use_existing_faces=False)
    dead = {v for v in res["geom_interior"] + res["geom_unused"] if isinstance(v, bmesh.types.BMVert)}
    bmesh.ops.delete(bm, geom=list(dead), context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.02), verts=bm.verts, edges=bm.edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.display_type = "WIRE"
    bpy.context.scene.collection.objects.link(ob)
    return ob


def export(objs, path, colours=True):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    kw = dict(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
              export_normals=True, export_texcoords=True, export_materials="EXPORT", export_image_format="NONE",
              export_extras=False, export_cameras=False, export_lights=False, export_animations=False,
              export_skins=False, export_morph=False)
    try:
        bpy.ops.export_scene.gltf(**kw, export_vertex_color="ACTIVE" if colours else "NONE",
                                  export_active_vertex_color_when_no_material=True)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw, export_colors=colours)


def bounds_of(ob):
    pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def tri_count(ob, slots=None):
    me = ob.data
    me.calc_loop_triangles()
    if slots is None:
        return len(me.loop_triangles)
    names = [m.name.split(".")[0] for m in me.materials]
    return sum(1 for t in me.loop_triangles if names[t.material_index] in slots)
