"""P293 · Civic and business exteriors: a building reads as what it is from the street (Blender 5.3 for the drawing).

    plan(spec, openings, clear=None) -> dict | None     plain Python, no bpy: the sign blanks and the entrance of
                                                         a program building, in lot space (None for any other)
    build(b, G)                                          exterior.build_exterior calls it between the balconies
                                                         and the lot: draws what plan() lays out

Driven by spec["program"] (topology/ gives the insides): hospital, school, police, military, supermarket, pizza,
burger, convenience.  Nothing here touches the openings, so doors, windows, rooms and collision stay as planned:
everything is drawn on or in front of the wall, in the `civic` object (exterior), the `signs` object and the
`glass` object; the pavement marks go to `lot`. The collision soup only takes `<id>_walls`, so none of it blocks
(fences and blast walls are for the eye until the collision reform takes them).

Sign blanks are geometry with a UV rect, no text: a flat quad on a frame in the `signs` object (slot `trim`),
UV (0,0)-(1,1) over its bounding box, facing the street. plan()["signs"] lists them in lot space, and
spec.street_fronts hands them on as the building's sign_blanks (id, kind, shape, w, h, at, normal, uv).
"""
from __future__ import annotations

import math

PROGRAMS = ("hospital", "school", "police", "military", "supermarket", "pizza", "burger", "convenience")
CURB_W = 0.30
PAVEMENT_Z = -0.30
FENCE_Y = {"school": 1.35, "police": 1.2, "military": 1.0}   # the street-side line of the fence, lot y
UV = [0.0, 0.0, 1.0, 1.0]


# ======================================================================================== plain-Python plan

def _edge(spec, e):
    poly = spec["footprint"]
    a, b = poly[e], poly[(e + 1) % len(poly)]
    L = math.dist(a, b)
    t = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
    return a, t, (t[1], -t[0]), L


def _fb(spec, k):
    return 0.0 if k <= 0 else float(spec["ground_h"]) + (k - 1) * float(spec["floor_h"])


def _ops(spec, openings, e, floor0=True):
    out = []
    for o in openings:
        if o["edge"] != e:
            continue
        f = int(o["floor"])
        if (f == 0) != floor0:
            continue
        z0 = _fb(spec, f) + float(o["sill"])
        out.append({"u0": float(o["u"]), "u1": float(o["u"]) + float(o["w"]), "z0": z0, "z1": z0 + float(o["h"]),
                    "kind": o.get("kind", "window"), "style": o.get("style", ""), "floor": f})
    return sorted(out, key=lambda o: o["u0"])


def wall_top(spec):
    roof = spec.get("roof") or {}
    top = _fb(spec, int(spec["floors"]))
    if roof.get("kind") == "hip":
        return top + 0.07
    return top + max(0.35, float(roof.get("parapet_h") or 0.9))


def _clamp_span(u0, u1, lo, hi):
    w = u1 - u0
    if w > hi - lo:
        return lo, hi
    if u0 < lo:
        return lo, lo + w
    if u1 > hi:
        return hi - w, hi
    return u0, u1


def _door(ops):
    doors = [o for o in ops if o["kind"] == "door" and o["z0"] < 0.1]
    pool = doors or [o for o in ops if o["kind"] in ("shopfront", "garage") and o["z0"] < 0.1]
    return max(pool, key=lambda o: o["u1"] - o["u0"]) if pool else None


def _sign(kind, mount, shape, e, u0, u1, z0, z1, o, spec, depth=0.12):
    """One blank: mount in the edge's frame (u0..u1 along, o out, z0..z1), plus its lot-space centre and normal."""
    a, t, n, L = _edge(spec, e)
    uc = (u0 + u1) / 2
    return {"id": kind, "kind": kind, "mount": mount, "shape": shape, "edge": e, "u0": round(u0, 3),
            "u1": round(u1, 3), "z0": round(z0, 3), "z1": round(z1, 3), "o": round(o, 3), "depth": depth,
            "w": round(u1 - u0, 3), "h": round(z1 - z0, 3), "uv": list(UV),
            "at": [round(a[0] + t[0] * uc + n[0] * (o + depth), 3), round(a[1] + t[1] * uc + n[1] * (o + depth), 3),
                   round(z0, 3)],
            "normal": [round(n[0], 4), round(n[1], 4)]}


def plan(spec, openings, clear=None):
    prog = spec.get("program")
    if prog not in PROGRAMS or not spec.get("street_edges"):
        return None
    e = int(spec["street_edges"][0])
    a, t, n, L = _edge(spec, e)
    c = float((clear if clear is not None else (spec.get("style") or {}).get("edge_clear") or [2.5] * 9)[e])
    gh = float(spec["ground_h"])
    ops = _ops(spec, openings, e)
    upper = _ops(spec, openings, e, floor0=False)
    door = _door(ops)
    if door is None:
        return None
    uc = (door["u0"] + door["u1"]) / 2
    wd = door["u1"] - door["u0"]
    top = wall_top(spec)
    hip = (spec.get("roof") or {}).get("kind") == "hip"
    pl = {"program": prog, "edge": e, "L": L, "clear": c, "gh": gh, "door": {"u0": door["u0"], "u1": door["u1"],
          "uc": uc, "w": wd, "z1": door["z1"]}, "wall_top": top, "hip": hip, "signs": [], "canopy": None,
          "vestibule": None, "street_n": [round(n[0], 4), round(n[1], 4)]}
    lo, hi = 0.35, L - 0.35

    def span_clear_z(u0, u1):
        """The band between the ground-floor openings' heads and the first upper sills over u0..u1."""
        heads = [o["z1"] for o in ops if o["u1"] > u0 and o["u0"] < u1] or [door["z1"]]
        sills = [o["z0"] for o in upper if o["u1"] > u0 and o["u0"] < u1] or [gh + 0.9]
        return max(heads), min(sills)

    def vestibule(width, depth, min_gate):
        """A glazed entrance porch in front of the door; its roof slab sits at z..z+0.2."""
        depth = max(1.2, min(depth, c - 0.8))
        u0, u1 = _clamp_span(uc - width / 2, uc + width / 2, lo, hi)
        z = min(max(door["z1"] + 0.3, 3.1), gh - 0.5)
        pl["vestibule"] = {"u0": round(u0, 3), "u1": round(u1, 3), "depth": round(depth, 3), "z": round(z, 3),
                           "gate_w": round(max(min_gate, wd + 0.2), 3)}

    def fascia(width, h, kind="fascia"):
        u0, u1 = _clamp_span(uc - width / 2, uc + width / 2, lo, hi)
        head, sill = span_clear_z(u0, u1)
        if pl["vestibule"]:
            head = max(head, pl["vestibule"]["z"] + 0.3)
        z1 = min(gh + 0.4, sill - 0.12)
        z0 = max(head + 0.1, z1 - h)
        if z1 - z0 < 0.45:
            z0 = z1 - 0.45
        return _sign(kind, "wall", "rect", e, u0, u1, z0, z1, 0.05, spec)

    def canopy(width, depth, over, fascia_h=0.55, clear_gap=0.15, posts=True):
        depth = max(1.2, min(depth, c - 0.5))
        u0, u1 = _clamp_span(uc - width / 2, uc + width / 2, lo, hi)
        z_under = max(door["z1"] + clear_gap, 2.7)
        z_under = min(z_under, gh - 0.3)
        pl["canopy"] = {"u0": round(u0, 3), "u1": round(u1, 3), "depth": round(depth, 3), "z": round(z_under, 3),
                        "t": 0.22, "fascia_h": fascia_h, "posts": posts}
        return _sign("canopy", "canopy", "rect", e, u0 + 0.35, u1 - 0.35, z_under + 0.08, z_under + fascia_h - 0.08,
                     depth, spec, depth=0.1)

    def roof_sign(kind, shape, w, h, lift=0.55):
        if hip:
            return None
        u0, u1 = _clamp_span(uc - w / 2, uc + w / 2, lo + 0.4, hi - 0.4)
        return _sign(kind, "roof", shape, e, u0, u1, top + lift, top + lift + h, -float(spec["wall_t"]) / 2, spec)

    def pylon(w, h, z0=4.3, left=True):
        """A mast sign at the curb; only for a lot whose street is its front (-y), as every library lot's is."""
        if abs(n[0]) > 1e-6 or n[1] > -0.999:
            return None
        x = max(0.9, min(1.4, spec["lot"]["w"] * 0.07)) if left else spec["lot"]["w"] - 1.2
        y = CURB_W + 0.65
        s = {"id": "pylon", "kind": "pylon", "mount": "pole", "shape": "rect", "edge": e, "w": w, "h": h,
             "uv": list(UV), "at": [round(x, 3), round(y, 3), z0], "normal": [round(n[0], 4), round(n[1], 4)],
             "x": round(x, 3), "y": round(y, 3), "z0": z0, "z1": z0 + h}
        return s

    sg = pl["signs"]
    if prog == "hospital":
        sg.append(canopy(max(7.0, wd + 4.2), 3.4, door))
        vestibule(max(wd + 1.8, 3.6), 1.4, 2.0)
        s = roof_sign("cross", "cross", 2.6, 2.6, 0.9)
        if s:
            sg.append(s)
    elif prog == "military":
        gate_w = 4.6
        x_door = a[0] + t[0] * uc
        gx = max(gate_w / 2 + 1.2, min(float(spec["lot"]["w"]) - gate_w / 2 - 3.3, x_door))
        fy = FENCE_Y["military"]
        pl["gate"] = {"x": round(gx, 3), "w": gate_w, "y": fy}
        # the board on the gate pillars, facing the street: bottom centre at the lot point just outside the line
        sg.append({"id": "gate", "kind": "gate", "mount": "pole", "shape": "rect", "edge": e, "w": round(gate_w, 3),
                   "h": 0.64, "uv": list(UV), "at": [round(gx, 3), round(fy - 0.304, 3), round(PAVEMENT_Z + 2.98, 3)],
                   "normal": [0.0, -1.0], "x": round(gx, 3), "y": fy, "z0": round(PAVEMENT_Z + 2.98, 3),
                   "z1": round(PAVEMENT_Z + 3.62, 3)})
    elif prog == "school":
        sg.append(canopy(wd + 2.6, 2.4, door, fascia_h=0.5))
        s = roof_sign("clock", "disc", 1.5, 1.5, 1.0)
        if s:
            sg.append(s)
        else:
            sg.append(fascia(3.6, 0.6, "clock"))
    elif prog == "police":
        sg.append(canopy(wd + 1.8, 2.0, door, fascia_h=0.5))
        sg.append(fascia(min(6.2, max(4.6, wd + 3.6)), 0.8, "station"))
    elif prog == "supermarket":
        vestibule(max(5.2, wd + 2.6), 1.9, 2.4)
        sg.append(fascia(min(10.0, max(6.0, wd + 4.0)), 1.1))
        sg.append(pylon(1.5, 2.2, 5.0, True))
    elif prog == "pizza":
        sg.append(fascia(min(5.6, max(4.2, wd + 2.4)), 0.8))
        s = roof_sign("pizza", "disc", 1.8, 1.8, 0.9)
        if s:
            sg.append(s)
    elif prog == "burger":
        sg.append(fascia(min(6.4, max(4.8, wd + 3.0)), 0.9))
        sg.append(pylon(1.7, 2.6, 4.6, False))
    elif prog == "convenience":
        sg.append(fascia(min(6.0, max(4.4, wd + 2.6)), 0.8))
        sg.append(pylon(1.3, 1.9, 4.0, True))
    pl["signs"] = [s for s in sg if s]
    return pl




# ======================================================================================== Blender drawing

class _Ctx:
    def __init__(self, b, G, X, pl):
        self.b, self.G, self.X, self.pl = b, G, X, pl
        self.c = G["civic"]
        self.s = G["signs"]
        self.gl = G["glass"]
        self.lotg = G["lot"]
        self.e = pl["edge"]
        self.fr = b.frames[self.e]
        self.rng = b.rng
        self.taken = []          # lot-space rects (x0, x1, y0, y1) the street furniture keeps off

    def line(self, p0, p1):
        """A lot-space frame; fence and gate lines run left to right (+x) with the street on their outward side."""
        return self.X.Frame(p0, p1)

    def lot_rect(self, u0, u1, o0, o1):
        pts = [self.fr.p(u, o, 0.0) for u in (u0, u1) for o in (o0, o1)]
        return (min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts), max(p[1] for p in pts))

    # ---- sign blanks
    def quad(self, fr, pts_uz, o, sgn, box):
        """One blank face (UV over `box` = (u0, u1, z0, z1)) at offset o, facing outward (sgn 1) or inward (-1)."""
        u0, u1, z0, z1 = box
        pts = [fr.p(u, o, z) for u, z in pts_uz]
        uv = [((u - u0) / (u1 - u0), (z - z0) / (z1 - z0)) for u, z in pts_uz]
        self.s.face_out(pts, (fr.n[0] * sgn, fr.n[1] * sgn, 0.0), "trim", uv=uv)

    def blank(self, s):
        """A framed blank from a plan sign (wall, canopy and roof mounts, in the entrance edge's frame)."""
        fr, o, d = self.fr, s["o"], s["depth"]
        u0, u1, z0, z1 = s["u0"], s["u1"], s["z0"], s["z1"]
        box = (u0, u1, z0, z1)
        if s["shape"] == "rect":
            self.c.ebox(fr, u0 - 0.06, u1 + 0.06, o, o + d, z0 - 0.06, z1 + 0.06, "trim", skip=("back",))
            self.quad(fr, [(u0, z0), (u1, z0), (u1, z1), (u0, z1)], o + d + 0.004, 1, box)
        elif s["shape"] == "disc":
            uc, zc, r = (u0 + u1) / 2, (z0 + z1) / 2, (u1 - u0) / 2
            self.c.pipe(fr.p(uc, o, zc), fr.p(uc, o + d, zc), r + 0.07, "trim", n=24)
            # pipe() axes are arbitrary around the line: only its cylinder matters, the blank is the flat face
            pts = [(uc + r * math.cos(2 * math.pi * k / 24), zc + r * math.sin(2 * math.pi * k / 24)) for k in range(24)]
            self.quad(fr, pts, o + d + 0.004, 1, box)
        elif s["shape"] == "cross":
            arm = (u1 - u0) / 3
            for a0, a1, b0, b1 in ((u0 + arm, u1 - arm, z0, z1), (u0, u0 + arm, z0 + arm, z1 - arm),
                                   (u1 - arm, u1, z0 + arm, z1 - arm)):
                self.c.ebox(fr, a0 - 0.03, a1 + 0.03, o, o + d, b0 - 0.03, b1 + 0.03, "trim", skip=("back",))
                self.quad(fr, [(a0, b0), (a1, b0), (a1, b1), (a0, b1)], o + d + 0.004, 1, box)
        if s["mount"] == "roof" and s["kind"] != "clock":
            uc, w = (u0 + u1) / 2, u1 - u0
            off = {"rect": 0.3, "disc": 0.25, "cross": 0.12}[s["shape"]] * w
            for u in (uc - off, uc + off):
                self.c.ebox(fr, u - 0.06, u + 0.06, o, o + 0.12, self.pl["wall_top"], z0 + 0.3, "metal", skip=("bottom",))
                self.c.beam(fr.p(u, o + 0.06, self.pl["wall_top"] + 0.35), fr.p(u, o - 0.9, self.pl["wall_top"]),
                            0.05, 0.05, "metal")

    def pylon(self, s):
        """A sign box on a mast at the curb: a blank facing the road (-y) and one facing the lot."""
        x, y, z0, z1, w = s["x"], s["y"], s["z0"], s["z1"], s["w"]
        c, d = self.c, 0.3
        c.pipe((x, y, PAVEMENT_Z), (x, y, z0), 0.11, "metal", n=10)
        c.wbox(x - 0.35, x + 0.35, y - 0.35, y + 0.35, PAVEMENT_Z, PAVEMENT_Z + 0.25, "trim", skip=("-z",))
        c.wbox(x - w / 2, x + w / 2, y - d / 2, y + d / 2, z0, z1, "trim")
        zz0, zz1 = z0 + 0.08, z1 - 0.08
        self.s.face_out([(x - w / 2 + 0.08, y - d / 2 - 0.004, zz0), (x + w / 2 - 0.08, y - d / 2 - 0.004, zz0),
                         (x + w / 2 - 0.08, y - d / 2 - 0.004, zz1), (x - w / 2 + 0.08, y - d / 2 - 0.004, zz1)],
                        (0.0, -1.0, 0.0), "trim", uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
        self.s.face_out([(x + w / 2 - 0.08, y + d / 2 + 0.004, zz0), (x - w / 2 + 0.08, y + d / 2 + 0.004, zz0),
                         (x - w / 2 + 0.08, y + d / 2 + 0.004, zz1), (x + w / 2 - 0.08, y + d / 2 + 0.004, zz1)],
                        (0.0, 1.0, 0.0), "trim", uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
        self.taken.append((x - w / 2 - 0.3, x + w / 2 + 0.3, y - 0.6, y + 0.6))

    def signs(self, kinds=None):
        for s in self.pl["signs"]:
            if kinds and s["kind"] not in kinds:
                continue
            if s["mount"] == "pole":
                self.pylon(s)
                continue
            self.blank(s)
            if s["mount"] == "wall":
                self.b.occupied[self.e].append((s["u0"] - 0.1, s["u1"] + 0.1, s["z0"] - 0.1, s["z1"] + 0.1))

    # ---- entrance pieces
    def canopy(self, posts=True):
        cn = self.pl["canopy"]
        fr, c = self.fr, self.c
        u0, u1, D, z, t, fh = cn["u0"], cn["u1"], cn["depth"], cn["z"], cn["t"], cn["fascia_h"]
        c.ebox(fr, u0, u1, 0.0, D, z + fh - t, z + fh, "trim", skip=("back",))          # the slab
        c.ebox(fr, u0, u1, D - 0.12, D, z, z + fh - t, "trim")                          # the deep front lip
        c.ebox(fr, u0 - 0.1, u1 + 0.1, 0.0, D + 0.1, z + fh, z + fh + 0.06, "metal", skip=("back",))  # drip edge
        if posts:
            for u in (u0 + 0.25, u1 - 0.25):
                c.ebox(fr, u - 0.13, u + 0.13, D - 0.38, D - 0.12, PAVEMENT_Z, z, "metal", skip=("bottom",))
        self.b.occupied[self.e].append((u0 - 0.1, u1 + 0.1, z - 0.1, z + fh + 0.1))
        self.taken.append(self.lot_rect(u0 - 0.4, u1 + 0.4, 0.0, D + 0.4))

    def vestibule(self):
        """The glazed porch: a glass box with a doorway in its front, a head beam and a flat roof."""
        v = self.pl["vestibule"]
        fr, c, g = self.fr, self.c, self.gl
        u0, u1, depth, z = v["u0"], v["u1"], v["depth"], v["z"]
        uc = (u0 + u1) / 2
        g0, g1 = uc - v["gate_w"] / 2, uc + v["gate_w"] / 2
        zb = PAVEMENT_Z + 0.02
        for u in (u0, u1 - 0.03):
            g.ebox(fr, u, u + 0.03, 0.0, depth, zb, z - 0.28, "glass")
        g.ebox(fr, u0, g0, depth - 0.03, depth, zb, z - 0.28, "glass")
        g.ebox(fr, g1, u1, depth - 0.03, depth, zb, z - 0.28, "glass")
        for u in (u0, g0 - 0.03, g1, u1 - 0.06):
            c.ebox(fr, u, u + 0.06, depth - 0.06, depth + 0.02, zb, z, "frame", skip=("bottom",))
        for u in (u0, u1 - 0.06):
            c.ebox(fr, u, u + 0.06, 0.0, depth, zb, z, "frame", skip=("bottom", "back"))
        c.ebox(fr, u0, u1, depth - 0.06, depth + 0.02, z - 0.28, z, "frame")
        c.ebox(fr, u0 - 0.12, u1 + 0.12, 0.0, depth + 0.12, z, z + 0.2, "trim", skip=("back",))
        self.b.occupied[self.e].append((u0, u1, zb, z + 0.2))
        self.taken.append(self.lot_rect(u0 - 0.5, u1 + 0.5, 0.0, depth + 0.5))

    # ---- fences and gates (lot space; o > 0 is the outside)
    def fence(self, p0, p1, h, kind, gaps=(), post_every=2.4, outrigger=False):
        fr = self.line(p0, p1)
        c, z0 = self.c, PAVEMENT_Z
        runs, start = [], 0.0
        for a, b in sorted(gaps):
            if a > start + 0.01:
                runs.append((start, a))
            start = max(start, b)
        if start < fr.L - 0.01:
            runs.append((start, fr.L))
        pitch = {"mesh": 0.22, "palisade": 0.15, "rail": 0.13}[kind]
        for ra, rb in runs:
            n = max(1, int(round((rb - ra) / post_every)))
            for k in range(n + 1):
                u = ra + (rb - ra) * k / n
                c.ebox(fr, u - 0.05, u + 0.05, -0.05, 0.05, z0, z0 + h + 0.06, "metal", skip=("bottom",))
                if outrigger:        # a barbed-wire arm leaning out over the street side
                    c.beam(fr.p(u, 0.0, z0 + h), fr.p(u, 0.45, z0 + h + 0.4), 0.05, 0.05, "metal")
            lo_rail = 0.25 if kind == "rail" else 0.35
            for zz in (z0 + h - 0.06, z0 + lo_rail):
                c.ebox(fr, ra, rb, -0.025, 0.025, zz, zz + 0.05, "metal")
            m = max(1, int((rb - ra) / pitch))
            for k in range(1, m):
                u = ra + (rb - ra) * k / m
                c.ebox(fr, u - 0.012, u + 0.012, -0.012, 0.012, z0 + 0.1, z0 + h - 0.06, "metal", skip=("bottom", "top"))
                if kind == "palisade":
                    c.ebox(fr, u - 0.03, u + 0.03, -0.01, 0.01, z0 + h - 0.06, z0 + h + 0.1, "metal", skip=("bottom",))
            if outrigger:
                for off, zz in ((0.0, z0 + h), (0.45, z0 + h + 0.4)):
                    c.ebox(fr, ra, rb, off - 0.012, off + 0.012, zz, zz + 0.03, "metal")
        return fr

    def pillar(self, fr, u, h=2.6, w=0.5, o=0.0):
        self.c.ebox(fr, u - w / 2, u + w / 2, o - w / 2, o + w / 2, PAVEMENT_Z, PAVEMENT_Z + h, "wall_alt", skip=("bottom",))
        self.c.ebox(fr, u - w / 2 - 0.05, u + w / 2 + 0.05, o - w / 2 - 0.05, o + w / 2 + 0.05, PAVEMENT_Z + h,
                    PAVEMENT_Z + h + 0.1, "trim")

    def sliding_gate(self, fr, u0, u1, h, o=0.0):
        c, z0 = self.c, PAVEMENT_Z
        c.ebox(fr, u0, u1, o - 0.03, o + 0.03, z0 + 0.1, z0 + 0.2, "metal")
        c.ebox(fr, u0, u1, o - 0.03, o + 0.03, z0 + h - 0.1, z0 + h, "metal")
        n = max(1, int((u1 - u0) / 0.16))
        for k in range(n + 1):
            u = u0 + (u1 - u0) * k / n
            c.ebox(fr, u - 0.015, u + 0.015, o - 0.015, o + 0.015, z0 + 0.2, z0 + h - 0.1, "metal", skip=("bottom", "top"))
        for u in (u0, u1 - 0.05):
            c.ebox(fr, u, u + 0.05, o - 0.04, o + 0.04, z0 + 0.1, z0 + h, "metal")

    def lot_sides(self):
        return self.X._lot_sides(self.b)

    def perimeter(self, h, kind, front_y, gate=None, outrigger=False, front=True):
        """Fence the lot's non-street sides; the street side along front_y, with a gap at gate = (x, width)."""
        b = self.b
        w, d = b.lot_w, b.lot_d
        sides = self.lot_sides()
        ins = 0.08
        px0 = CURB_W if "left" in sides else 0.0
        px1 = w - (CURB_W if "right" in sides else 0.0)
        if "left" not in sides:
            self.fence((ins, d - ins), (ins, front_y), h, kind, outrigger=outrigger)
        if "right" not in sides:
            self.fence((w - ins, front_y), (w - ins, d - ins), h, kind, outrigger=outrigger)
        if "back" not in sides:
            self.fence((w - ins, d - ins), (ins, d - ins), h, kind, outrigger=outrigger)
        if front and "front" in sides:
            gaps = [(gate[0] - gate[1] / 2 - px0 - ins, gate[0] + gate[1] / 2 - px0 - ins)] if gate else ()
            self.fence((px0 + ins, front_y), (px1 - ins, front_y), h, kind, gaps=gaps, outrigger=outrigger)

    def grilles(self, kinds):
        """Bars over every ground-floor window of the kinds, on every wall."""
        b, c = self.b, self.c
        for e in range(b.n):
            fr = b.frames[e]
            for o in b.ops[e]:
                if o["floor"] != 0 or o["kind"] not in kinds or o["z0"] > 2.0 or o["style"] == "barred":
                    continue
                u0, u1, z0, z1 = o["u0"], o["u1"], o["z0"], o["z1"]
                n = max(2, int((u1 - u0) / 0.13))
                for k in range(n + 1):
                    u = u0 + (u1 - u0) * k / n
                    c.ebox(fr, u - 0.011, u + 0.011, 0.025, 0.055, z0 - 0.04, z1 + 0.04, "metal", skip=("bottom", "top"))
                for zz in (z0 - 0.04, (z0 + z1) / 2, z1 + 0.01):
                    c.ebox(fr, u0 - 0.04, u1 + 0.04, 0.02, 0.07, zz, zz + 0.035, "metal")
                b.occupied[e].append((u0 - 0.05, u1 + 0.05, z0 - 0.05, z1 + 0.05))


def _stripes(c, fr, u0, u1, z_top, depth, drop, valance, n):
    """A slanted striped awning, the stripes alternating between two slots."""
    w = (u1 - u0) / n
    for k in range(n):
        prof = [(0.0, z_top), (depth, z_top - drop), (depth, z_top - drop - valance), (depth - 0.03, z_top - drop - valance),
                (depth - 0.03, z_top - drop - 0.03), (0.0, z_top - 0.03)]
        c.extrude(fr, prof, u0 + k * w, u0 + (k + 1) * w, "trim" if k % 2 == 0 else "wall_alt")


def build(b, G):
    """Draw the program's exterior; b is exterior.Building, G the Geo dict (with `civic` and `signs`)."""
    import exterior as X
    prog = b.spec.get("program")
    if prog not in PROGRAMS or not b.street:
        return
    pl = plan(b.spec, [o["op"] for e in range(b.n) for o in b.ops[e]], b.clear)
    if pl is None:
        b.warnings.append(f"civic: no entrance for {prog}")
        return
    ctx = _Ctx(b, G, X, pl)
    b.civic_plan = pl
    {"hospital": _hospital, "school": _school, "police": _police, "military": _military,
     "supermarket": _supermarket, "pizza": _pizza, "burger": _burger, "convenience": _convenience}[prog](ctx)
    b.civic_taken = ctx.taken


# ---- hospital ------------------------------------------------------------------------------------------------

def _hospital(ctx):
    pl = ctx.pl
    cn = pl["canopy"]
    ctx.canopy()
    ctx.vestibule()
    # the ambulance bay: painted hatching on the apron under and beyond the canopy, bollards at its edge
    fr, gl, c = ctx.fr, ctx.lotg, ctx.c
    u0, u1, D = cn["u0"] + 0.4, cn["u1"] - 0.4, cn["depth"]
    zz = PAVEMENT_Z + 0.004
    for a0, a1, o0, o1 in ((u0, u1, D - 0.08, D + 0.04), (u0, u0 + 0.12, 1.6, D + 0.04), (u1 - 0.12, u1, 1.6, D + 0.04)):
        gl.ebox(fr, a0, a1, o0, o1, zz, zz + 0.006, "trim", skip=("bottom",))
    k = u0 + 0.4
    while k < u1 - 0.9:
        gl.beam(fr.p(k, 1.7, zz + 0.006), fr.p(k + 0.5, D - 0.1, zz + 0.006), 0.1, 0.006, "trim")
        k += 0.55
    for u in (cn["u0"] + 0.25, cn["u1"] - 0.25):
        c.pipe(fr.p(u, D + 0.5, PAVEMENT_Z), fr.p(u, D + 0.5, PAVEMENT_Z + 0.9), 0.07, "metal", n=8)
    ctx.signs()
    _rooftop_plant(ctx)


def _rooftop_plant(ctx):
    """Chillers with fans, two air handlers with louvres and a flue stack: the roof of a hospital is plant."""
    b, X, c = ctx.b, ctx.X, ctx.c
    if b.rk == "hip":
        return
    z = b.roof_z
    for kind, w, d, h in (("chiller", 4.2, 1.9, 1.9), ("ahu", 3.0, 1.7, 1.7), ("ahu", 3.0, 1.7, 1.7), ("stack", 1.0, 1.0, 0.0)):
        r = X._place_on_roof(b, w, d, margin=0.9, tries=60)
        if r is None:
            continue
        x0, y0, x1, y1 = r
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if kind == "stack":
            c.wbox(cx - 0.5, cx + 0.5, cy - 0.5, cy + 0.5, z, z + 0.4, "trim", skip=("-z",))
            c.pipe((cx, cy, z + 0.4), (cx, cy, z + 5.6), 0.34, "metal", n=14)
            c.pipe((cx, cy, z + 5.6), (cx, cy, z + 5.75), 0.42, "metal", n=14)
            continue
        c.wbox(x0, x1, y0, y1, z, z + 0.2, "trim", skip=("-z",))
        c.wbox(x0 + 0.1, x1 - 0.1, y0 + 0.1, y1 - 0.1, z + 0.2, z + h, "metal", skip=("-z",))
        long_x = (x1 - x0) >= (y1 - y0)
        for k in range(int((h - 0.5) / 0.14)):
            zz = z + 0.45 + k * 0.14
            if long_x:
                c.wbox(x0 + 0.2, x1 - 0.2, y0 + 0.06, y0 + 0.14, zz, zz + 0.05, "trim")
                c.wbox(x0 + 0.2, x1 - 0.2, y1 - 0.14, y1 - 0.06, zz, zz + 0.05, "trim")
            else:
                c.wbox(x0 + 0.06, x0 + 0.14, y0 + 0.2, y1 - 0.2, zz, zz + 0.05, "trim")
                c.wbox(x1 - 0.14, x1 - 0.06, y0 + 0.2, y1 - 0.2, zz, zz + 0.05, "trim")
        if kind == "chiller":
            rr = min(0.55, ((y1 - y0) if long_x else (x1 - x0)) * 0.3)
            for k in range(3):
                t = (k + 0.5) / 3
                fx = x0 + (x1 - x0) * t if long_x else cx
                fy = cy if long_x else y0 + (y1 - y0) * t
                c.pipe((fx, fy, z + h), (fx, fy, z + h + 0.18), rr, "metal", n=14)
                c.pipe((fx, fy, z + h + 0.18), (fx, fy, z + h + 0.2), rr * 0.25, "frame", n=8)
        else:
            c.pipe((cx, cy, z + h), (cx, cy, z + h + 0.9), 0.22, "metal", n=10)


# ---- school --------------------------------------------------------------------------------------------------

def _school(ctx):
    b, pl = ctx.b, ctx.pl
    d = pl["door"]
    ctx.canopy()
    fr, c = ctx.fr, ctx.c
    fy = FENCE_Y["school"]
    x_door = fr.p(d["uc"], 0, 0)[0]
    gate_w = max(1.8, d["w"] + 0.8)
    ctx.perimeter(1.9, "palisade", fy, gate=(x_door, gate_w))
    front = ctx.line((CURB_W + 0.08, fy), (b.lot_w - CURB_W - 0.08, fy))
    for x in (x_door - gate_w / 2, x_door + gate_w / 2):
        ctx.pillar(front, x - (CURB_W + 0.08), 2.3, 0.3)
    ctx.taken.append((x_door - gate_w / 2 - 0.3, x_door + gate_w / 2 + 0.3, 0.0, fy + 1.0))
    # the yard: court lines on the side strip and a hoop on its pole
    gl = ctx.lotg
    sx0, sx1 = 0.4, min(p[0] for p in b.poly) - 0.3
    if sx1 - sx0 > 1.6:
        y0, y1 = fy + 0.8, min(b.lot_d - 0.6, fy + 9.0)
        zz = PAVEMENT_Z
        for a0, a1, c0, c1 in ((sx0, sx1, y0, y0 + 0.07), (sx0, sx1, y1 - 0.07, y1), (sx0, sx0 + 0.07, y0, y1),
                               (sx1 - 0.07, sx1, y0, y1), (sx0, sx1, (y0 + y1) / 2 - 0.035, (y0 + y1) / 2 + 0.035)):
            gl.wbox(a0, a1, c0, c1, zz, zz + 0.006, "trim", skip=("-z",))
        xm = (sx0 + sx1) / 2
        c.pipe((xm, y1 - 0.25, PAVEMENT_Z), (xm, y1 - 0.25, PAVEMENT_Z + 3.0), 0.05, "metal", n=8)
        c.wbox(xm - 0.45, xm + 0.45, y1 - 0.28, y1 - 0.22, PAVEMENT_Z + 2.7, PAVEMENT_Z + 3.3, "trim")
    # big classroom window bands: continuous sill and head courses tie each floor's windows into one ribbon
    for e in b.street:
        frm = b.frames[e]
        for f in range(1, b.floors):
            row = [o for o in b.ops[e] if o["floor"] == f and o["kind"] == "window"]
            if len(row) < 3:
                continue
            u0, u1 = min(o["u0"] for o in row) - 0.1, max(o["u1"] for o in row) + 0.1
            sill, head = min(o["z0"] for o in row), max(o["z1"] for o in row)
            c.ebox(frm, u0, u1, 0.0, 0.09, sill - 0.09, sill, "trim", skip=("back",))
            c.ebox(frm, u0, u1, 0.0, 0.07, head, head + 0.08, "trim", skip=("back",))
    ctx.signs()
    _bell_gable(ctx)


def _bell_gable(ctx):
    """The clock stands on a small gable over the entrance, a bell cote on top of it."""
    pl = ctx.pl
    s = next((s for s in pl["signs"] if s["kind"] == "clock"), None)
    if s is None or s["mount"] != "roof":
        return
    fr, c = ctx.fr, ctx.c
    uc, o, top = (s["u0"] + s["u1"]) / 2, s["o"], pl["wall_top"]
    w = 3.4
    c.ebox(fr, uc - w / 2, uc + w / 2, o - 0.35, o + 0.15, top, s["z0"] - 0.0, "trim", skip=("bottom",))
    c.ebox(fr, uc - w / 2 - 0.1, uc + w / 2 + 0.1, o - 0.4, o + 0.2, s["z0"] - 0.1, s["z0"], "trim")
    zc = s["z1"]
    for du in (-0.45, 0.45):
        for do in (-0.25, 0.1):
            c.ebox(fr, uc + du - 0.04, uc + du + 0.04, o + do - 0.04, o + do + 0.04, zc - 0.5, zc + 0.5, "metal")
    for k in range(3):
        c.ebox(fr, uc - 0.6 + k * 0.15, uc + 0.6 - k * 0.15, o - 0.35 + k * 0.08, o + 0.2 - k * 0.08, zc + 0.5 + k * 0.1,
               zc + 0.6 + k * 0.1, "roof")
    c.pipe(fr.p(uc, o - 0.08, zc + 0.35), fr.p(uc, o - 0.08, zc + 0.05), 0.17, "metal", n=10, r1=0.09)      # the bell


# ---- police --------------------------------------------------------------------------------------------------

def _police(ctx):
    b, pl = ctx.b, ctx.pl
    d = pl["door"]
    ctx.canopy()
    fr, c = ctx.fr, ctx.c
    ctx.signs()
    # the blue lamp: a lantern on a bracket beside the door, its globe in the glass object
    zl = min(d["z1"] + 0.1, pl["gh"] - 0.9)
    right = d["u1"] + 0.9 < pl["L"] - 0.5 and b.free(ctx.e, d["u1"] + 0.5, d["u1"] + 1.1, zl - 0.2, zl + 0.4)
    ul = d["u1"] + 0.8 if right else d["u0"] - 0.8
    c.ebox(fr, ul - 0.03, ul + 0.03, 0.0, 0.45, zl + 0.3, zl + 0.36, "metal", skip=("back",))
    c.ebox(fr, ul - 0.12, ul + 0.12, 0.3, 0.58, zl - 0.12, zl + 0.3, "frame")
    ctx.gl.sphere(fr.p(ul, 0.44, zl + 0.08), 0.22, "glass", seg=12, rings=6)
    b.occupied[ctx.e].append((ul - 0.25, ul + 0.25, zl - 0.2, zl + 0.4))
    ctx.grilles(("window", "shopfront"))
    # a railing along the street with a gap at the door and a sally-port gate at the wider end
    L, fy = b.lot_w, FENCE_Y["police"]
    x_door = fr.p(d["uc"], 0, 0)[0]
    gate_w = 4.4
    xs = [p[0] for p in b.poly]
    gx = CURB_W + 0.6 + gate_w / 2 if min(xs) >= L - max(xs) else L - CURB_W - 0.6 - gate_w / 2
    if abs(gx - x_door) < gate_w / 2 + d["w"] / 2 + 0.9:
        gx = x_door + (gate_w / 2 + d["w"] / 2 + 0.9) * (1 if gx >= x_door else -1)
    gx = max(gate_w / 2 + 0.4, min(L - gate_w / 2 - 0.4, gx))
    if "front" in ctx.lot_sides():
        p0x, p1x = CURB_W + 0.08, L - CURB_W - 0.08
        line = ctx.line((p0x, fy), (p1x, fy))
        gaps = [(x_door - d["w"] / 2 - 0.6 - p0x, x_door + d["w"] / 2 + 0.6 - p0x), (gx - gate_w / 2 - p0x, gx + gate_w / 2 - p0x)]
        ctx.fence((p0x, fy), (p1x, fy), 1.45, "rail", gaps=gaps)
        ctx.sliding_gate(line, gx - gate_w / 2 - p0x, gx + gate_w / 2 - p0x, 2.2)
        for x in (gx - gate_w / 2, gx + gate_w / 2):
            ctx.pillar(line, x - p0x, 2.6, 0.4)
        ctx.taken.append((gx - gate_w / 2 - 0.4, gx + gate_w / 2 + 0.4, 0.0, fy + 0.7))
        ctx.taken.append((x_door - d["w"] / 2 - 0.6, x_door + d["w"] / 2 + 0.6, 0.0, fy + 0.7))


# ---- military ------------------------------------------------------------------------------------------------

def _military(ctx):
    b, pl = ctx.b, ctx.pl
    d = pl["door"]
    fr, c = ctx.fr, ctx.c
    L, fy = b.lot_w, FENCE_Y["military"]
    x_door = fr.p(d["uc"], 0, 0)[0]
    gx, gate_w = pl["gate"]["x"], pl["gate"]["w"]
    ctx.perimeter(2.4, "mesh", fy, outrigger=True, front=False)
    # no shopfronts: the ground-floor display windows are plated over, the other windows barred
    for e in range(b.n):
        frm = b.frames[e]
        for o in b.ops[e]:
            if o["floor"] != 0 or o["z0"] > 2.0:
                continue
            if o["kind"] == "shopfront" or (o["kind"] == "window" and o["style"] == "display"):
                u0, u1, z0, z1 = o["u0"], o["u1"], o["z0"], o["z1"]
                c.ebox(frm, u0 - 0.05, u1 + 0.05, 0.0, 0.07, z0 - 0.05, z1 + 0.05, "metal", skip=("back",))
                n = max(1, int((z1 - z0) / 0.45))
                for k in range(1, n):
                    zz = z0 + (z1 - z0) * k / n
                    c.ebox(frm, u0 - 0.05, u1 + 0.05, 0.07, 0.1, zz, zz + 0.05, "trim")
                b.occupied[e].append((u0 - 0.1, u1 + 0.1, z0 - 0.1, z1 + 0.1))
    ctx.grilles(("window",))
    if "front" not in ctx.lot_sides():
        return
    # blast walls along the street line with the gate in the middle and the guard box beside it
    p0x, p1x = CURB_W + 0.1, L - CURB_W - 0.1
    line = ctx.line((p0x, fy), (p1x, fy))
    ga, gb = gx - gate_w / 2 - p0x, gx + gate_w / 2 - p0x
    for ra, rb in ((0.0, ga), (gb + 2.2, p1x - p0x)):
        n = int((rb - ra) / 1.26)
        for k in range(n):
            seg = (rb - ra) / n
            _t_wall(c, line, ra + k * seg + 0.03, ra + (k + 1) * seg - 0.03)
    ctx.pillar(line, ga, 2.8, 0.5)
    ctx.pillar(line, gb, 2.8, 0.5)
    ctx.sliding_gate(line, ga + 0.25, gb - 0.25, 2.4)
    _guard_box(ctx, line, gb + 0.2, gb + 2.1)
    # the barrier arm across the gate mouth, inside the gate, with its post
    zA, u = PAVEMENT_Z + 1.0, ga + 0.25
    k = 0
    while u < gb - 0.25:
        c.ebox(line, u, min(u + 0.4, gb - 0.25), -0.62, -0.55, zA, zA + 0.1, "metal" if k % 2 else "trim")
        u += 0.4
        k += 1
    c.ebox(line, ga + 0.05, ga + 0.35, -0.75, -0.45, PAVEMENT_Z, zA + 0.3, "metal", skip=("bottom",))
    # the board on the gate pillar: a blank facing the street
    zb0, zb1 = PAVEMENT_Z + 2.9, PAVEMENT_Z + 3.7
    ub0, ub1 = ga - 0.1, gb + 0.1
    c.ebox(line, ub0, ub1, 0.2, 0.3, zb0, zb1, "trim", skip=("back",))
    ctx.s.face_out([line.p(ub0 + 0.08, 0.304, zb0 + 0.08), line.p(ub1 - 0.08, 0.304, zb0 + 0.08),
                    line.p(ub1 - 0.08, 0.304, zb1 - 0.08), line.p(ub0 + 0.08, 0.304, zb1 - 0.08)],
                   (0.0, -1.0, 0.0), "trim", uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    c.ebox(line, ub0, ub0 + 0.12, -0.1, 0.2, PAVEMENT_Z + 2.8, zb0, "metal")
    c.ebox(line, ub1 - 0.12, ub1, -0.1, 0.2, PAVEMENT_Z + 2.8, zb0, "metal")
    ctx.taken.append((p0x, p1x, 0.0, fy + 1.3))


def _t_wall(c, line, a, bb):
    """One blast-wall (T-wall) segment: the stem, the foot and a cap."""
    z0 = PAVEMENT_Z
    c.ebox(line, a, bb, -0.18, 0.18, z0 + 0.3, z0 + 2.7, "wall_alt")
    c.ebox(line, a, bb, -0.5, 0.5, z0, z0 + 0.3, "wall_alt")
    c.ebox(line, a, bb, -0.22, 0.22, z0 + 2.7, z0 + 2.8, "trim")


def _guard_box(ctx, line, u0, u1):
    """The guard booth: a plinth, a solid base, glazed upper walls, a roof overhang and a floodlight."""
    c, gl, z0 = ctx.c, ctx.gl, PAVEMENT_Z
    c.ebox(line, u0, u1, -1.35, 0.05, z0, z0 + 0.15, "trim")
    c.ebox(line, u0 + 0.05, u1 - 0.05, -1.3, 0.0, z0 + 0.15, z0 + 1.0, "wall_alt")
    c.ebox(line, u0 + 0.05, u1 - 0.05, -1.3, 0.0, z0 + 2.2, z0 + 2.5, "wall_alt")
    for u in (u0 + 0.05, u1 - 0.17):
        c.ebox(line, u, u + 0.12, -1.3, 0.0, z0 + 1.0, z0 + 2.2, "frame")
    c.ebox(line, u0 + 0.05, u1 - 0.05, -0.12, 0.0, z0 + 1.0, z0 + 2.2, "frame")
    c.ebox(line, u0 + 0.05, u1 - 0.05, -1.3, -1.18, z0 + 1.0, z0 + 2.2, "frame")
    gl.ebox(line, u0 + 0.17, u1 - 0.17, -0.09, -0.06, z0 + 1.05, z0 + 2.15, "glass")
    gl.ebox(line, u0 + 0.17, u1 - 0.17, -1.24, -1.21, z0 + 1.05, z0 + 2.15, "glass")
    c.ebox(line, u0 - 0.2, u1 + 0.2, -1.5, 0.25, z0 + 2.5, z0 + 2.65, "roof")
    c.ebox(line, u0 + 0.3, u0 + 0.45, 0.25, 0.33, z0 + 2.55, z0 + 2.9, "metal")


# ---- businesses ----------------------------------------------------------------------------------------------

def _front_extent(ctx):
    pl = ctx.pl
    ops = [o for o in ctx.b.ops[ctx.e] if o["floor"] == 0 and o["kind"] in ("door", "shopfront", "window")]
    return (min([o["u0"] for o in ops] + [pl["door"]["u0"]]), max([o["u1"] for o in ops] + [pl["door"]["u1"]]))


def _awning(ctx, drop=0.55, valance=0.22, max_depth=1.4):
    pl = ctx.pl
    u0, u1 = _front_extent(ctx)
    u0, u1 = max(0.4, u0 - 0.1), min(pl["L"] - 0.4, u1 + 0.1)
    depth = min(max_depth, pl["clear"] - 0.3 - 0.45)
    if depth < 0.7:
        return u0, u1
    z_top = min(pl["door"]["z1"] + 0.5, pl["gh"] - 0.9)
    z_top = max(z_top, pl["door"]["z1"] + 0.05)
    fr = ctx.fr
    _stripes(ctx.c, fr, u0, u1, z_top, depth, drop, valance, max(4, int((u1 - u0) / 0.45)))
    for u in (u0 + 0.05, u1 - 0.05):
        ctx.c.beam(fr.p(u, 0.0, z_top - 0.45), fr.p(u, depth * 0.9, z_top - drop - 0.05), 0.03, 0.03, "metal")
    ctx.b.occupied[ctx.e].append((u0, u1, z_top - drop - valance - 0.05, z_top + 0.05))
    return u0, u1


def _terrace(ctx, u0, u1):
    """Dining front: a railing round a strip of pavement with tables and chairs, clear of the door."""
    pl = ctx.pl
    depth = min(1.25, pl["clear"] - 0.3 - 0.6)
    if depth < 0.75:
        return
    fr, c, d, zp = ctx.fr, ctx.c, pl["door"], PAVEMENT_Z
    for a, bb in ((u0, d["u0"] - 0.8), (d["u1"] + 0.8, u1)):
        if bb - a < 1.8:
            continue
        a, bb = a + 0.1, bb - 0.1
        c.ebox(fr, a, bb, depth - 0.02, depth + 0.02, zp + 0.9, zp + 0.95, "metal")
        c.ebox(fr, a, bb, depth - 0.02, depth + 0.02, zp + 0.45, zp + 0.48, "metal")
        nb = max(2, int((bb - a) / 0.3))
        for k in range(nb + 1):
            u = a + (bb - a) * k / nb
            c.ebox(fr, u - 0.012, u + 0.012, depth - 0.012, depth + 0.012, zp, zp + 0.9, "metal", skip=("bottom", "top"))
        for u in (a, bb):
            c.ebox(fr, u - 0.03, u + 0.03, depth - 0.03, depth + 0.03, zp, zp + 0.97, "metal", skip=("bottom",))
        n = max(1, int((bb - a) / 1.7))
        oc = min(depth * 0.5 + 0.1, 0.8)
        for k in range(n):
            u = a + (bb - a) * (k + 0.5) / n
            c.pipe(fr.p(u, oc, zp), fr.p(u, oc, zp + 0.72), 0.03, "metal", n=6)
            c.ebox(fr, u - 0.32, u + 0.32, oc - 0.32, oc + 0.32, zp + 0.72, zp + 0.76, "trim")
            for du in (-0.5, 0.5):
                c.ebox(fr, u + du - 0.18, u + du + 0.18, oc - 0.18, oc + 0.18, zp + 0.42, zp + 0.46, "wall_alt")
                c.ebox(fr, u + du - 0.18, u + du + 0.18, oc + 0.16, oc + 0.18, zp + 0.46, zp + 0.85, "wall_alt")
                for dx, dy in ((-0.16, -0.16), (0.16, -0.16), (-0.16, 0.16), (0.16, 0.16)):
                    c.ebox(fr, u + du + dx - 0.012, u + du + dx + 0.012, oc + dy - 0.012, oc + dy + 0.012, zp, zp + 0.42,
                           "metal", skip=("bottom", "top"))
    ctx.taken.append(ctx.lot_rect(u0, u1, 0.0, depth + 0.4))


def _pizza(ctx):
    u0, u1 = _awning(ctx)
    ctx.signs()
    _terrace(ctx, u0, u1)
    # the oven's flue: a brick stack on the roof, a plume of smoke is for later
    b = ctx.b
    if b.rk == "hip":
        return
    r = ctx.X._place_on_roof(b, 1.0, 1.0, margin=0.8, tries=60)
    if r is None:
        return
    cx, cy, z = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2, b.roof_z
    ctx.c.wbox(cx - 0.5, cx + 0.5, cy - 0.5, cy + 0.5, z, z + 3.4, "wall_alt", skip=("-z",))
    ctx.c.wbox(cx - 0.6, cx + 0.6, cy - 0.6, cy + 0.6, z + 3.4, z + 3.6, "trim")
    ctx.c.wbox(cx - 0.25, cx + 0.25, cy - 0.25, cy + 0.25, z + 3.6, z + 3.8, "metal")


def _burger(ctx):
    u0, u1 = _awning(ctx, drop=0.5, valance=0.3, max_depth=1.3)
    ctx.signs()
    _terrace(ctx, u0, u1)


def _supermarket(ctx):
    b, pl = ctx.b, ctx.pl
    fr, c = ctx.fr, ctx.c
    ctx.vestibule()
    v = pl["vestibule"]
    # the trolley bay: a low roofed rack with the trolleys nested in it, beside the entrance
    bay_w, od, zp = 3.4, min(1.2, pl["clear"] - 0.3 - 0.5), PAVEMENT_Z
    ub = v["u1"] + 0.9
    if ub + bay_w > pl["L"] - 0.4:
        ub = v["u0"] - 0.9 - bay_w
    if ub >= 0.4 and ub + bay_w <= pl["L"] - 0.4 and od > 0.7:
        for u in (ub, ub + bay_w):
            c.ebox(fr, u - 0.03, u + 0.03, 0.15, 0.21, zp, zp + 1.9, "metal", skip=("bottom",))
            c.ebox(fr, u - 0.03, u + 0.03, od - 0.06, od, zp, zp + 1.7, "metal", skip=("bottom",))
        c.ebox(fr, ub - 0.1, ub + bay_w + 0.1, 0.1, od + 0.1, zp + 1.7, zp + 1.78, "metal")
        for k in range(5):
            t = ub + 0.25 + k * 0.28
            c.ebox(fr, t, t + 0.55, 0.28, 0.28 + od * 0.7, zp + 0.28, zp + 0.31, "metal")
            for du in (0.0, 0.54):
                c.ebox(fr, t + du, t + du + 0.012, 0.28, 0.28 + od * 0.7, zp + 0.31, zp + 0.8, "metal")
            c.ebox(fr, t, t + 0.55, 0.28, 0.3, zp + 0.8, zp + 0.84, "metal")
        ctx.taken.append(ctx.lot_rect(ub - 0.3, ub + bay_w + 0.3, 0.0, od + 0.3))
        b.occupied[ctx.e].append((ub - 0.1, ub + bay_w + 0.1, zp, zp + 1.8))
    ctx.signs()


def _convenience(ctx):
    """24/7: one glazed door, every opening on the street under a roll-shutter cassette with its guide rails."""
    b, pl = ctx.b, ctx.pl
    fr, c = ctx.fr, ctx.c
    for e in b.street:
        frm = b.frames[e]
        for o in b.ops[e]:
            if o["floor"] != 0 or o["kind"] not in ("door", "window", "shopfront") or o["z0"] > 2.0:
                continue
            u0, u1, z0, z1 = o["u0"], o["u1"], o["z0"], o["z1"]
            top = min(z1 + 0.36, pl["gh"] + 0.05)
            c.ebox(frm, u0 - 0.1, u1 + 0.1, 0.0, 0.24, z1 + 0.02, top, "trim", skip=("back",))
            for u in (u0 - 0.09, u1 + 0.03):
                c.ebox(frm, u, u + 0.06, 0.0, 0.07, z0 - 0.02, z1 + 0.02, "frame", skip=("back",))
            b.occupied[e].append((u0 - 0.12, u1 + 0.12, z0 - 0.05, top + 0.05))
    d = pl["door"]
    for u in (d["u0"] - 0.24, d["u1"] + 0.12):      # a plain frame round the glazed door
        c.ebox(fr, u, u + 0.12, 0.0, 0.1, 0.0, d["z1"] + 0.02, "frame", skip=("back", "bottom"))
    ctx.signs()
