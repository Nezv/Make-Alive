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
        self.detail = False                # the sedan and vans families set this: the revolved wheel (P319a)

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

def _wheel_legacy(b, x, y, r, width, kind="intact", rim_r=0.21, drop=0.0):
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


def _wheel_profile(b, kind, R, rim_r, w):
    """(radius, axial offset outwards from the tread's middle, part) along the wheel's outline, from the inner face's
    centre round the tread to the outer face's centre; the part names the faces that END at that point: 't' tread,
    'd' wheel picture (sidewall, rim, hub cap), 'i' the inner face (rubber)."""
    if kind == "rim":
        # the tyre burned off: a steel barrel, a dished disc with a hub
        r0 = rim_r
        return [(0.0, -0.42 * w, ""), (r0 * 0.94, -0.42 * w, "i"), (r0, -0.36 * w, "s"), (r0, 0.34 * w, "s"),
                (r0 * 0.94, 0.40 * w, "d"), (r0 * 0.66, 0.30 * w, "d"), (r0 * 0.30, 0.30 * w, "d"),
                (r0 * 0.24, 0.38 * w, "d"), (0.0, 0.38 * w, "d")]
    if b.lod == 0:
        return [(0.0, -0.46 * w, ""), (0.66 * R, -0.46 * w, "i"), (0.80 * R, -0.52 * w, "i"), (0.92 * R, -0.52 * w, "i"),
                (0.975 * R, -0.50 * w, "i"), (R, -0.40 * w, "i"),
                (R, 0.40 * w, "t"), (0.975 * R, 0.50 * w, "t"), (0.90 * R, 0.53 * w, "d"), (0.80 * R, 0.52 * w, "d"),
                (0.68 * R, 0.47 * w, "d"), (0.66 * R, 0.46 * w, "d"), (0.58 * R, 0.38 * w, "d"), (0.44 * R, 0.34 * w, "d"),
                (0.42 * R, 0.40 * w, "d"), (0.30 * R, 0.45 * w, "d"), (0.0, 0.46 * w, "d")]
    return [(0.0, -0.46 * w, ""), (0.80 * R, -0.46 * w, "i"), (R, -0.40 * w, "i"), (R, 0.40 * w, "t"),
            (0.94 * R, 0.52 * w, "d"), (0.66 * R, 0.46 * w, "d"), (0.50 * R, 0.36 * w, "d"), (0.0, 0.44 * w, "d")]


def wheel(b, x, y, r, width, kind="intact", rim_r=0.21, drop=0.0):
    """A tyre (or the bare rim once burned) on its own: x is the centre of the tread, the hub faces outwards.
    kind: intact | flat (squashed onto the ground, its centre lowered by `drop`) | rim (the tyre burned away).
    A family that has not set `b.detail` (the heavy family) gets the old 12-sided wheel (_wheel_legacy).
    LOD0 is a revolved outline (tread, shoulder, bulging sidewall, rim lip, recessed rim, raised hub cap), 20 round."""
    if not b.detail:
        return _wheel_legacy(b, x, y, r, width, kind, rim_r, drop)
    side = 1 if x > 0 else -1
    n = (20, 12, 4)[b.lod]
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
    cz = rim_r if kind == "rim" else r - drop
    R = r
    cell_out = "rim_burnt" if kind == "rim" else "wheel_disc"
    squash = kind == "flat"
    xo_c = x + side * (width / 2)
    prof = _wheel_profile(b, kind, R, rim_r, width)
    tread = b.mode("tread", (x, y, cz), width)
    disc = b.mode("disc", cell_out, (xo_c, y, cz), R if kind != "rim" else rim_r)
    rubber = b.mode("solid", "rubber")
    steel = b.mode("solid", "steel")
    mode_of = {"t": tread, "d": disc, "i": rubber, "s": steel}

    def ring(rr, aa):
        pts = []
        for k in range(n):
            ang = 2 * math.pi * k / n - math.pi / 2        # a vertex straight down: the tyre touches the ground
            yy, zz = y + math.cos(ang) * rr, cz + math.sin(ang) * rr
            xx = x + side * aa
            if squash and zz < 0.004:
                zz = 0.004
                xx += side * 0.025 * (1 if abs(aa) > 0.01 else 0)
            pts.append((xx, yy, zz))
        return pts
    rings = [ring(rr, aa) for rr, aa, _ in prof]
    for j, ((r0, a0, _), (r1, a1, tag)) in enumerate(zip(prof, prof[1:])):
        nr, na = (a1 - a0), -(r1 - r0)          # the outline's outward normal (radial, axial)
        if abs(nr) < 1e-9 and abs(na) < 1e-9:
            continue
        for k in range(n):
            k2 = (k + 1) % n
            a_lo, a_hi = 2 * math.pi * k / n - math.pi / 2, 2 * math.pi * k2 / n - math.pi / 2
            am = (a_lo + a_hi) / 2
            out = (side * na, nr * math.cos(am), nr * math.sin(am))
            if r0 == 0.0 and r1 == 0.0:
                continue
            p00, p01 = rings[j][k], rings[j][k2]
            p10, p11 = rings[j + 1][k], rings[j + 1][k2]
            quad = [p00, p01, p11, p10]
            if r0 == 0.0:
                quad = [p00, p11, p10]
            elif r1 == 0.0:
                quad = [p00, p01, p10]
            b.face(quad, "trim", WHEEL, mode_of.get(tag, rubber), out=out)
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


def mirror(b, side, y, z, part=BODY, x=0.99, tall=0.11):
    """A door mirror: an arm, a tapered housing with a chrome glass facing back."""
    if b.lod >= 1:
        return
    blk = b.mode("solid", "black_plastic")
    chrome = b.mode("solid", "chrome")
    x0 = x
    xs = sorted((x0 - side * 0.02, x0 + side * 0.07))
    b.box(xs[0], xs[1], y - 0.02, y + 0.01, z - 0.045, z - 0.02, "trim", part, blk)           # the arm
    xs = sorted((x0 + side * 0.05, x0 + side * 0.19))
    b.hexa([(xs[0], y - 0.04, z), (xs[1], y - 0.04, z), (xs[1], y + 0.04, z), (xs[0], y + 0.04, z)],
           [(xs[0] + side * 0.015, y - 0.045, z + tall), (xs[1] - side * 0.025, y - 0.045, z + tall),
            (xs[1] - side * 0.025, y + 0.035, z + tall * 0.9), (xs[0] + side * 0.015, y + 0.035, z + tall * 0.9)],
           "trim", part, blk, skip=("s0",))
    gx0, gx1 = sorted((xs[0] + side * 0.012, xs[1] - side * 0.02))
    b.box(gx0, gx1, y - 0.0455, y - 0.04, z + 0.012, z + tall - 0.012, "trim", part, chrome, skip=("+y", "-z"))


def bezel(b, x0, x1, z0, z1, y_face, proud, thick=0.018, front=True, cell="chrome", part=BODY):
    """A frame round a lamp or grille: four thin bars standing `proud` off the front (+y) or rear (-y) face."""
    if b.lod >= 1:
        return
    m = b.mode("solid", cell)
    s = 1 if front else -1
    ya, yb = sorted((y_face - s * 0.004, y_face + s * proud))
    skip = ("-y",) if front else ("+y",)
    b.box(x0 - thick, x1 + thick, ya, yb, z1, z1 + thick, "trim", part, m, skip=skip)
    b.box(x0 - thick, x1 + thick, ya, yb, z0 - thick, z0, "trim", part, m, skip=skip)
    b.box(x0 - thick, x0, ya, yb, z0, z1, "trim", part, m, skip=skip)
    b.box(x1, x1 + thick, ya, yb, z0, z1, "trim", part, m, skip=skip)


def door_handle(b, side, x, y, z, length=0.16, part=BODY, push=False):
    """A door handle: a bar on two feet (LOD0 only), `side` +1 right / -1 left, x the skin."""
    if b.lod >= 1:
        return
    m = b.mode("solid", "chrome")
    lo, hi = sorted((x, x + side * 0.028))
    b.box(lo, hi, y - length / 2, y + length / 2, z, z + 0.022, "trim", part, m, skip=("-x" if side > 0 else "+x",))
    foot_lo, foot_hi = sorted((x - side * 0.035, x + side * 0.012))
    for yy in (y - length / 2 + 0.012, y + length / 2 - 0.012):
        b.box(foot_lo, foot_hi, yy - 0.01, yy + 0.01, z - 0.004, z + 0.026, "trim", part, m)


def cylinder(b, a, c, r, n=8, cell="steel", part=BODY, slot="trim", caps=True, r2=None):
    """A tube from point a to point c (radius r, r2 at c), n sides, on a solid cell."""
    if b.lod >= 2:
        return
    a, c = Vector(a), Vector(c)
    axis = (c - a).normalized()
    ref = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
    u = axis.cross(ref).normalized()
    v = axis.cross(u).normalized()
    m = b.mode("solid", cell)
    r2 = r if r2 is None else r2
    ra = [a + (u * math.cos(2 * math.pi * k / n) + v * math.sin(2 * math.pi * k / n)) * r for k in range(n)]
    rc = [c + (u * math.cos(2 * math.pi * k / n) + v * math.sin(2 * math.pi * k / n)) * r2 for k in range(n)]
    for k in range(n):
        j = (k + 1) % n
        mid = (ra[k] + ra[j] + rc[k] + rc[j]) / 4 - (a + c) / 2
        mid -= axis * mid.dot(axis)
        b.face([tuple(ra[k]), tuple(ra[j]), tuple(rc[j]), tuple(rc[k])], slot, part, m, out=tuple(mid))
    if caps:
        b.face([tuple(p) for p in ra], slot, part, m, out=tuple(-axis))
        b.face([tuple(p) for p in rc], slot, part, m, out=tuple(axis))


def wipers(b, base_l, base_r, along, normal, length=0.50, part=BODY):
    """Two wiper blades lying on the windscreen: from the bottom edge points base_l / base_r, `along` the screen's
    sloping line (unit), standing off the glass by `normal`."""
    if b.lod >= 1:
        return
    m = b.mode("solid", "black_plastic")
    for base in (base_l, base_r):
        p0 = Vector(base) + Vector(normal) * 0.012
        p1 = p0 + Vector(along) * length
        side = Vector((1, 0, 0)) * 0.006
        h = Vector(normal) * 0.010
        pts_b = [p0 - side, p0 + side, p1 + side, p1 - side]
        b.hexa([tuple(p) for p in pts_b], [tuple(p + h) for p in pts_b], "trim", part, m, skip=("bottom",))


def underside(b, axle_f, axle_r, hw=0.45, zb=0.24, track=0.80, tail_y=-2.74, wheel_r=0.32, tail_pipe_x=-0.55):
    """What hangs under the shell and shows through the arches and from low: two frame rails, axles with a
    differential, a muffler and its pipe to a tail pipe, a drive shaft, the tank. LOD0 only (about 200 triangles)."""
    if b.lod >= 1:
        return
    blk = b.mode("solid", "black_plastic")
    steel = b.mode("solid", "steel")
    za = wheel_r - 0.02
    zm = zb - 0.03
    length_f, length_r = axle_f + 0.45, min(axle_r - 0.45, tail_y + 0.2)
    for x in (-hw, hw):
        b.box(x - 0.045, x + 0.045, length_r, length_f, zb - 0.075, zb, "trim", BODY, blk, skip=("+z",))
    for ay in (axle_f, axle_r):
        cylinder(b, (-track + 0.1, ay, za), (track - 0.1, ay, za), 0.04, 8, "steel")
    b.box(-0.16, 0.16, axle_r - 0.17, axle_r + 0.17, za - 0.08, za + 0.08, "trim", BODY, steel)   # the differential
    cylinder(b, (0.0, axle_f - 0.1, za - 0.03), (0.0, axle_r + 0.17, za), 0.035, 8, "steel")       # drive shaft
    b.box(-0.30, 0.30, axle_f + 0.25, axle_f + 0.70, zb - 0.07, zb, "trim", BODY, blk, skip=("+z",))   # the sump
    cylinder(b, (tail_pipe_x, axle_r + 0.2, zm), (tail_pipe_x, axle_r - 0.7, zm), 0.075, 8, "steel", r2=0.07)   # muffler
    cylinder(b, (tail_pipe_x, axle_r - 0.7, zm), (tail_pipe_x, tail_y, zm + 0.02), 0.035, 8, "steel")          # tail pipe
    b.box(-0.45, 0.45, axle_r - 0.80, axle_r - 0.30, zb - 0.07, zb, "trim", BODY, blk, skip=("+z",))            # the tank


def engine_bay(b, y0, y1, zb, hw=0.7):
    """The engine bay of a burned-out vehicle whose hood has gone: block, heads, radiator, battery, strut towers, rails.
    y0 the bay's rear end (windscreen foot), y1 its front (the radiator at y1)."""
    if b.lod >= 1:
        return
    char = b.mode("isolid", "char")
    blk = b.mode("solid", "black_plastic")
    rust = b.mode("solid", "steel")
    ym = y0 + 0.30
    ye = y1 - 0.30
    z0 = zb + 0.12
    b.box(-0.30, 0.30, ym, ye, z0, z0 + 0.34, "interior", INTERIOR, char)
    for sx in (-1, 1):
        b.box(sx * 0.30 if sx > 0 else -0.42, 0.42 if sx > 0 else -0.30, ym + 0.1, ye - 0.05, z0 + 0.24, z0 + 0.36,
              "interior", INTERIOR, char)
        cylinder(b, (sx * hw, y0 + 0.5, z0 + 0.38), (sx * hw, y0 + 0.5, z0 + 0.54), 0.11, 8, "steel")
        b.box(sx * (hw - 0.04) - 0.04, sx * (hw - 0.04) + 0.04, y0 + 0.2, y1 - 0.15, z0 + 0.44, z0 + 0.50, "trim", BODY, rust)
    b.box(-0.50, 0.50, y1 - 0.06, y1, z0 + 0.04, z0 + 0.44, "interior", INTERIOR, char)           # radiator
    b.box(hw - 0.15, hw + 0.15, y1 - 0.45, y1 - 0.25, z0 + 0.26, z0 + 0.48, "trim", BODY, blk)   # battery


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


# ------------------------------------------------------------------ shaping (P319a): crown, bevels, glass in frames

def _is_shell(b, f):
    return f.material_index == SLOTS.index("paint") and f[b.l_part] in (BODY, DOOR)


def soften(b, lmax=0.5, crown=0.018, bevel=0.03, bevel_seg=2, min_angle=24.0, crown_min=0.45, crown_side=0.04, side_max=0.016):
    """The body's paint faces: long edges split to about `lmax`, each big smooth patch (hood, roof, deck, tall sides)
    swollen along its normal by `crown` x its smaller side (zero on its boundary, so neighbours stay joined), then the
    creases between paint faces of one part bevelled (rounded edges). Shared vertices move together, so glass, lamps and
    trims built on the shell follow. Call after the shape is built and before assign_uvs."""
    bm = b.bm
    big = [f for f in bm.faces if _is_shell(b, f) and len(f.verts) > 4]
    if big:
        bmesh.ops.triangulate(bm, faces=big)
    if lmax:
        for _ in range(4):
            edges = [e for e in bm.edges if e.link_faces and all(_is_shell(b, f) for f in e.link_faces)
                     and e.calc_length() > lmax]
            if not edges:
                break
            bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)
    bm.normal_update()
    if crown:
        # flood the shell into smooth patches
        seen, patches = set(), []
        for f0 in bm.faces:
            if f0 in seen or not _is_shell(b, f0):
                continue
            patch, stack = [], [f0]
            seen.add(f0)
            while stack:
                f = stack.pop()
                patch.append(f)
                for e in f.edges:
                    for g in e.link_faces:
                        if g not in seen and _is_shell(b, g) and f.normal.angle(g.normal, 3.0) < math.radians(20):
                            seen.add(g)
                            stack.append(g)
            patches.append(patch)
        moves = {}
        for patch in patches:
            if len(patch) < 4:
                continue
            n = sum((f.normal * f.calc_area() for f in patch), Vector())
            if n.length < 1e-6:
                continue
            n.normalize()
            ax = max(range(3), key=lambda i: abs(n[i]))
            if ax == 1:
                continue                                  # the end panels carry lamps and grilles: left flat
            a1, a2 = [i for i in range(3) if i != ax]
            verts = {v for f in patch for v in f.verts}
            lo = [min(v.co[i] for v in verts) for i in (a1, a2)]
            hi = [max(v.co[i] for v in verts) for i in (a1, a2)]
            ext = [hi[0] - lo[0], hi[1] - lo[1]]
            small = min(ext)
            if small < crown_min:
                continue
            amp = crown * small if ax == 2 else min(crown_side * small, side_max)
            pset = set(patch)

            def weight(v):
                w = 1.0
                for j in range(2):
                    u = (v.co[(a1, a2)[j]] - lo[j]) / max(ext[j], 1e-6)
                    t = max(0.0, 1.0 - (2 * u - 1) ** 2)
                    w *= t if ext[j] == small else t ** 0.4
                return w
            creased = [v for v in verts if any(_is_shell(b, f) and f not in pset for f in v.link_faces)]
            if any(weight(v) > 0.2 for v in creased):
                continue                                  # a hole inside (wheel arches): it would dent round the hole
            crease_set = set(creased)
            for v in verts:
                if v not in crease_set:
                    moves[v] = n * (amp * weight(v))
        for v, d in moves.items():
            v.co += d
        bm.normal_update()
    if bevel:
        edges = []
        for e in bm.edges:
            if len(e.link_faces) != 2:
                continue
            f1, f2 = e.link_faces
            if not (_is_shell(b, f1) and _is_shell(b, f2)) or f1[b.l_part] != f2[b.l_part]:
                continue
            ang = math.degrees(f1.normal.angle(f2.normal, 0.0))
            if min_angle < ang < 150.0 and e.calc_length() > 0.02:
                edges.append(e)
        if edges:
            bmesh.ops.bevel(bm, geom=edges, offset=bevel, offset_type="OFFSET", segments=bevel_seg, profile=0.5,
                            affect="EDGES", clamp_overlap=True, loop_slide=True)
    bm.normal_update()


def _unit(v):
    v = Vector(v)
    return v / v.length if v.length > 1e-9 else v


def window_glass(b, grings, slot_of, state, depth=0.028, frame=0.042, broken=None):
    """LOD0 window glass set into its frame: every run of glass quads down one side (or the screen) becomes a recessed
    pane `depth` inside the shell, `frame` in from its edge, joined to the outer edge by a sloped rubber seal. slot_of(k, i):
    'glass', None (open) or 'paint'. broken(i, k0, k1) -> 0..1 (the share of the pane's shards missing) in a crash."""
    nk = len(grings) - 1
    rubber = b.mode("solid", "rubber")
    cells = {(k, i) for k in range(nk) for i in range(5) if slot_of(k, i) == "glass"}
    for i in range(5):
        k = 0
        while k < nk:
            if (k, i) not in cells:
                k += 1
                continue
            k0 = k
            while k < nk and (k, i) in cells:
                k += 1
            k1 = k                                        # rows k0 .. k1 (k1 is the far row)
            P = [[Vector(grings[r][i]), Vector(grings[r][i + 1])] for r in range(k0, k1 + 1)]
            n = _newell([tuple(p) for p in (P[0][0], P[0][1], P[1][1], P[1][0])]).normalized()
            mid = sum((p for row in P for p in row), Vector()) / (2 * len(P))
            if n.dot(mid - Vector((0.0, mid.y, 0.9))) < 0:
                n = -n
            rows = len(P)
            G = []
            for r in range(rows):
                row = []
                for c in (0, 1):
                    v = P[r][1 - c] - P[r][c]
                    q = P[r][c] + _unit(v) * frame - n * depth
                    if r == 0:
                        q += _unit(P[1][c] - P[0][c]) * frame
                    if r == rows - 1:
                        q += _unit(P[-2][c] - P[-1][c]) * frame
                    row.append(q)
                G.append(row)
            share = broken(i, k0, k1) if broken else 0.0
            if share > 0:
                _shards(b, G, n, share, seed=i * 7 + k0)
            else:
                for r in range(rows - 1):
                    b.face([tuple(G[r][0]), tuple(G[r][1]), tuple(G[r + 1][1]), tuple(G[r + 1][0])], "glass", BODY, 0, out=tuple(n))
            ctr = sum((q for row in G for q in row), Vector()) / (2 * rows)
            edges = [((P[r][0], P[r + 1][0]), (G[r][0], G[r + 1][0])) for r in range(rows - 1)]
            edges += [((P[r][1], P[r + 1][1]), (G[r][1], G[r + 1][1])) for r in range(rows - 1)]
            edges += [((P[0][0], P[0][1]), (G[0][0], G[0][1])), ((P[-1][0], P[-1][1]), (G[-1][0], G[-1][1]))]
            for (pa, pb), (ga, gb) in edges:
                m = (pa + pb) / 2
                b.face([tuple(pa), tuple(pb), tuple(gb), tuple(ga)], "trim", BODY, rubber, out=tuple(n + (ctr - m).normalized() * 0.8))


def _shards(b, G, n, share, seed=0):
    """A broken pane: the recessed quad strip cut into a grid of triangles, a jagged share of them gone (most near the
    edges and one impact point), the rest slightly tilted out of plane."""
    rows = len(G)
    nu, nv = 6, 4 * (rows - 1)

    def point(u, v):
        r = min(int(v * (rows - 1)), rows - 2)
        t = v * (rows - 1) - r
        left = G[r][0] * (1 - t) + G[r + 1][0] * t
        right = G[r][1] * (1 - t) + G[r + 1][1] * t
        return left * (1 - u) + right * u
    imp = (0.25 + 0.5 * hash01(seed, 1), 0.3 + 0.4 * hash01(seed, 2))
    grid = {}
    for a in range(nu + 1):
        for c in range(nv + 1):
            u, v = a / nu, c / nv
            p = point(u, v)
            if 0 < a < nu and 0 < c < nv:
                p = p + n * ((hash01(a, c, seed) - 0.5) * 0.02)
            grid[(a, c)] = p
    for a in range(nu):
        for c in range(nv):
            for tri in (((a, c), (a + 1, c), (a + 1, c + 1)), ((a, c), (a + 1, c + 1), (a, c + 1))):
                cu = sum(t[0] for t in tri) / 3 / nu
                cv = sum(t[1] for t in tri) / 3 / nv
                d = math.hypot(cu - imp[0], (cv - imp[1]) * 0.8)
                edge = min(cu, 1 - cu, cv, 1 - cv)
                p_gone = share * (1.2 * max(0.0, 1.0 - d / 0.45) + 0.5 * max(0.0, 1.0 - edge / 0.22))
                if hash01(tri[0][0], tri[0][1], tri[1][0], tri[2][1], seed) < p_gone:
                    continue
                b.face([tuple(grid[t]) for t in tri], "glass", BODY, 0, out=tuple(n))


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
