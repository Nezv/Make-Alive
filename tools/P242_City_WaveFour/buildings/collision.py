"""S013 + P022 · Collision for one building.

    add_collision(building) -> {group: object}       (Blender; building as build.build_one returns it)
    plan_boxes(spec, openings, graph) -> manifest    (plain Python, no bpy: the convex boxes and ramps)

In lot space, Blender axes, like everything else.

LEGACY (the fallback, unchanged): one triangle-soup object per group, `<id>_col_<group>-colonly`:
  walls   the outer shell as built (exterior.py's `<id>_walls`): real holes at every opening, parapets included.
          Glass, frames and door leaves are not copied: doorways stay open, windows can be shot and climbed through.
  roof    the roof deck, stair box, penthouse, hip roof and roof clutter (`<id>_roof`)
  slabs   every floor slab, the roof slab included, holed over the stairs (interior.py's `<id>_int_floor_*`)
  inner   partitions and core walls, with their doorways open (`<id>_int_walls_*`)
  stairs  one smooth ramp per flight and the half landings: the player has no step-up, so steps would stop him
  steps   a ramp from the road's level up to floor 0 in front of every street-floor door (1.4 m out)
tools/unreal/prep.py takes every mesh whose name ends in `-colonly` into the building's unseen `<id>_col` mesh.

BOXES AND RAMPS (P022, step 1 of the collision reform): `plan_boxes` cuts the same building into closed, convex,
outward-wound hulls, each one a prism (a wall pier, the wall under a sill, a lintel, a door header, a floor slab
piece, a stair flight, a landing, a roof piece, a door step). Unreal takes a convex hull per `UCX_<mesh>_<nn>`
mesh, so nothing is a one-plane triangle any more and a body can no longer be let in from behind a face.
The manifest is plain JSON-able data:
  {"version": 1, "building": id, "legacy_col": {"mesh": "<id>_col", "fallback": True},
   "hulls": [{"name": "UCX_<id>_<group>_<nn>", "group", "kind", "level", "walk", "verts": [[x, y, z]], "faces": [[i]]}],
   "doors": [...], "stairs": [...], "stats": {...}}
`walk` marks a hull whose upper face is meant to be stood on (slabs, ramps, landings, steps, roof pieces).
`doors` and `stairs` carry the clear sizes the hulls must leave open; check_collision_boxes.py measures them.
`add_collision` also builds the hulls as hidden `UCX_` objects in `<id>_collision_boxes` (not exported with the
glb, not in the returned dict, so prep.py and the fingerprint do not see them) and keeps the manifest in
`building["collision_boxes"]`; `write_manifest` writes it to a folder.
"""
import json
import math

try:
    import bpy
except ImportError:  # the manifest is plain Python; only the objects need Blender
    bpy = None

import interior as I
import extras
import tall

SUFFIX = "-colonly"
GROUPS = ("walls", "roof", "slabs", "inner", "stairs", "steps")
PAVEMENT_Z = -0.30   # exterior.PAVEMENT_Z
ROAD_Z = -0.45       # exterior.ROAD_Z
Z_BOTTOM = PAVEMENT_Z - 0.25   # exterior.z_bottom: where the outer wall starts
STEP_RUN = 1.4       # how far the ramp in front of a street door reaches out
RAMP_T = 0.25        # thickness of a stair ramp under its walking face
GROUND_T = 0.5       # the ground slab reaches this far down: nothing falls through the street floor
BOX_WALL_T = 0.2     # the roof stair box's walls (exterior._stair_box)
BOX_H = 2.75         # its height over the roof
BOX_DOOR_W, BOX_DOOR_H = 1.0, 2.15
PENT_WALL_T = 0.25
MIN_WIDTH = 0.012    # a hull thinner than this in any direction is a sliver and is dropped
MIN_VOLUME = 2e-4
DOOR_KINDS = ("door", "shopfront", "garage", "balcony_door")
BOXES_SUFFIX = "_collision_boxes"


class _Soup:
    """Faces gathered from several places into one mesh."""

    def __init__(self):
        self.verts, self.faces = [], []

    def add_mesh(self, obj):
        me = obj.data
        mw = obj.matrix_basis  # before parent_up: every part is in lot space
        base = len(self.verts)
        self.verts += [tuple(mw @ v.co) for v in me.vertices]
        self.faces += [[base + i for i in p.vertices] for p in me.polygons]

    def prism(self, low, high):
        """A closed solid between two loops of the same length (any winding)."""
        n = len(low)
        base = len(self.verts)
        self.verts += [tuple(p) for p in low] + [tuple(p) for p in high]
        self.faces.append([base + i for i in reversed(range(n))])
        self.faces.append([base + n + i for i in range(n)])
        for i in range(n):
            j = (i + 1) % n
            self.faces.append([base + i, base + j, base + n + j, base + n + i])

    def make(self, name, collection):
        if not self.faces:
            return None
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.verts, [], self.faces)
        me.validate()
        me.update()
        ob = bpy.data.objects.new(name, me)
        collection.objects.link(ob)
        return ob


def _stairs(spec, graph, emit):
    """Ramps over the flights of interior.build_stair, from the same layout.
    emit(kind, level, low, high, top): a closed solid between two loops, its walking face `top` (4 points)."""
    st = graph.get("stair") if isinstance(graph, dict) else None
    if not st:
        return
    k = 1 if st["axis"] == "y" else 0
    o = 1 - k
    box, zone = st["box"], st["zone"]
    width = zone[o + 2] - zone[o]
    land, length, lane = st["landing"], st["length"], st["lane"]

    def point(s, w, z):
        a = box[k] + s if st["end"] == "lo" else box[k + 2] - s
        b = zone[o] + w
        return (b, a, z) if k == 1 else (a, b, z)

    def ramp(level, s0, z0, s1, z1, w0, w1):
        prof = [(s0, z0), (s1, z1), (s1, z1 - RAMP_T), (s0, z0 - RAMP_T)]
        low, high = [point(s, w0, z) for s, z in prof], [point(s, w1, z) for s, z in prof]
        emit("ramp", level, low, high, [low[0], low[1], high[1], high[0]])

    def base(level):
        return 0.0 if level == 0 else spec["ground_h"] + (level - 1) * spec["floor_h"]

    for level, f in enumerate(st["floors"]):
        z0, z1 = base(level), base(level + 1)
        n, rise, go, up = f["risers"], f["rise"], f["going"], f["up"]
        down = n - up
        zh = z0 + up * rise
        s1 = land + (up - 1) * go
        s2 = land + (down - 1) * go
        ramp(level, max(0.0, land - 0.5 * go), z0, s1, zh, 0.0, lane)
        ramp(level, s2 + 0.5 * go, zh, land, z1, width - lane, width)
        # the half landing across both lanes
        ring = [(s1, 0.0), (length, 0.0), (length, width), (s1, width)]
        low, high = [point(s, w, zh - 0.18) for s, w in ring], [point(s, w, zh) for s, w in ring]
        emit("landing", level, low, high, high)


def _door_steps(spec, openings, emit):
    poly = spec["footprint"]
    street = set(spec.get("street_edges", [0]))
    for op in openings:
        if op["floor"] != 0 or op["sill"] > 0.05 or op["kind"] not in ("door", "shopfront", "garage"):
            continue
        if op["edge"] not in street and op["kind"] == "garage":
            continue
        if any(e == op["edge"] and u0 - 0.1 <= op["u"] and op["u"] + op["w"] <= u1 + 0.1
               for e, u0, u1, _ in extras.porches(spec)):
            continue                                              # P370: it opens onto a porch, which has its own steps
        a, b = poly[op["edge"]], poly[(op["edge"] + 1) % len(poly)]
        L = math.dist(a, b)
        dx, dy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        nx, ny = dy, -dx  # outward

        def p(u, out, z):
            return (a[0] + dx * u + nx * out, a[1] + dy * u + ny * out, z)

        u0, u1 = op["u"] - 0.2, op["u"] + op["w"] + 0.2
        # down to the road's level: the game walks its pavements at the road's height
        side = [(0.0, 0.0), (STEP_RUN, ROAD_Z), (STEP_RUN, ROAD_Z - 0.1), (0.0, -0.1)]
        low, high = [p(u0, out, z) for out, z in side], [p(u1, out, z) for out, z in side]
        emit("step", 0, low, high, [low[0], low[1], high[1], high[0]])


# ---------------------------------------------------------------- boxes and ramps (plain Python)

def _volume(verts, faces):
    """Signed volume of a closed polyhedron (positive when the faces wind outwards)."""
    vol = 0.0
    for f in faces:
        p0 = verts[f[0]]
        for a, b in zip(f[1:], f[2:]):
            p1, p2 = verts[a], verts[b]
            vol += (p0[0] * (p1[1] * p2[2] - p1[2] * p2[1]) - p0[1] * (p1[0] * p2[2] - p1[2] * p2[0])
                    + p0[2] * (p1[0] * p2[1] - p1[1] * p2[0]))
    return vol / 6.0


def _newell(verts, face):
    nx = ny = nz = 0.0
    for i in range(len(face)):
        a, b = verts[face[i]], verts[face[(i + 1) % len(face)]]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    n = math.sqrt(nx * nx + ny * ny + nz * nz)
    return (nx / n, ny / n, nz / n) if n > 1e-12 else (0.0, 0.0, 0.0)


def planes(verts, faces):
    """[(nx, ny, nz, d)] per face, normals outwards for an outward-wound hull: n . p <= d inside."""
    out = []
    for f in faces:
        n = _newell(verts, f)
        c = [sum(verts[i][k] for i in f) / len(f) for k in range(3)]
        out.append((*n, n[0] * c[0] + n[1] * c[1] + n[2] * c[2]))
    return out


def _hull2d(points):
    """Convex hull of 2D points, counter-clockwise (monotone chain)."""
    pts = sorted({(round(p[0], 6), round(p[1], 6)) for p in points})
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 1e-9:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 1e-9:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def _prism(low, high):
    """A closed solid between two loops of the same length, faces wound outwards whatever the loops' winding."""
    n = len(low)
    verts = [tuple(round(float(v), 5) for v in p) for p in list(low) + list(high)]
    faces = [list(reversed(range(n))), [n + i for i in range(n)]]
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, j, n + j, n + i])
    if _volume(verts, faces) < 0:
        faces = [f[::-1] for f in faces]
    return verts, faces


def _width(verts, faces):
    """The thinnest the solid is along any of its face normals."""
    best = 1e9
    for f in faces:
        n = _newell(verts, f)
        proj = [n[0] * v[0] + n[1] * v[1] + n[2] * v[2] for v in verts]
        best = min(best, max(proj) - min(proj))
    return best


class _Hulls:
    """The hulls of one building, named UCX_<id>_<group>_<nn>."""

    def __init__(self, bid):
        self.bid = bid
        self.items = []
        self.count = {}
        self.dropped = 0

    def add(self, group, kind, level, low, high, walk=False, top=None):
        verts, faces = _prism(low, high)
        if abs(_volume(verts, faces)) < MIN_VOLUME or _width(verts, faces) < MIN_WIDTH:
            self.dropped += 1
            return None
        n = self.count.get(group, 0)
        self.count[group] = n + 1
        rec = {"name": f"UCX_{self.bid}_{group}_{n:02d}", "group": group, "kind": kind, "level": level,
               "walk": bool(walk), "verts": [list(v) for v in verts], "faces": faces}
        if top is not None:
            rec["top"] = [[round(float(v), 5) for v in p] for p in top]
        self.items.append(rec)
        return rec

    def column(self, group, kind, level, poly, z0, z1, walk=False):
        """A vertical prism over a plan polygon (any convex polygon, hulled and made counter-clockwise)."""
        loop = _hull2d(poly)
        if len(loop) < 3 or z1 - z0 < 1e-4:
            self.dropped += 1
            return None
        return self.add(group, kind, level, [(x, y, z0) for x, y in loop], [(x, y, z1) for x, y in loop], walk=walk,
                        top=[(x, y, z1) for x, y in loop] if walk else None)

    def rect(self, group, kind, level, r, z0, z1, walk=False):
        return self.column(group, kind, level, I.box_points(r), z0, z1, walk=walk)


def _tall_walls(spec, openings, H, doors):
    """P370: the base and the open shaft floors as any storey, the shut runs and the decks' parapets as one piece
    an edge."""
    shaft = tall.first(spec)
    _outer_walls(spec, openings, H, doors, range(shaft))
    for r in tall.runs(spec):
        if r["kind"] == "open":
            _outer_walls(tall.at(spec, r["from"]), openings, H, doors, range(r["from"], r["to"]))
    for poly, z0, z1, kind in tall.shut_walls(spec):
        H.column("walls", "pier" if kind == "shut" else "parapet", None, poly, z0, z1)
    for level in range(shaft, spec["floors"]):
        if tall.deck(spec, level):
            for r in tall.columns(spec, level):
                H.rect("walls", "pier", level, r, I.floor_base(spec, level), I.floor_base(spec, level + 1) - I.SLAB)


def _outer_walls(spec, openings, H, doors, levels=None):
    """The outer shell, edge by edge and storey by storey: piers, the wall under every sill, the lintel over every
    opening. Openings are holes (glass and leaves are not collision)."""
    poly = [tuple(p) for p in spec["footprint"]]
    n = len(poly)
    t = spec["wall_t"]
    inner = I.inset(poly, t)
    floors = spec["floors"]
    levels = range(floors) if levels is None else levels
    roof_z = I.floor_base(spec, floors)
    roof = spec.get("roof") or {}
    if roof.get("kind") in ("hip", "gable"):
        top_z = roof_z + 0.07
    else:
        top_z = roof_z + max(0.35, float(roof.get("parapet_h") or 0.9))
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        L = math.dist(a, b)
        d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        nrm = (-d[1], d[0])

        def out_pt(u):
            return (a[0] + d[0] * u, a[1] + d[1] * u)

        def in_pt(u):
            if u <= 1e-6:
                return inner[i]
            if u >= L - 1e-6:
                return inner[(i + 1) % n]
            return (a[0] + d[0] * u + nrm[0] * t, a[1] + d[1] * u + nrm[1] * t)

        def piece(kind, level, u0, u1, z0, z1):
            if u1 - u0 > 1e-4 and z1 - z0 > 1e-4:
                H.column("walls", kind, level, [out_pt(u0), out_pt(u1), in_pt(u1), in_pt(u0)], z0, z1)

        for k in levels:
            zb = Z_BOTTOM if k == 0 else I.floor_base(spec, k)
            zt = top_z if k == floors - 1 else I.floor_base(spec, k + 1)
            base = I.floor_base(spec, k)
            ops = [o for o in openings if o["floor"] == k and o["edge"] == i]
            cuts = sorted({0.0, L, *[min(L, max(0.0, v)) for o in ops for v in (o["u"], o["u"] + o["w"])]})
            runs = []   # (u0, u1, lo, hi): lo/hi None for a full pier
            for u0, u1 in zip(cuts, cuts[1:]):
                if u1 - u0 < 1e-4:
                    continue
                cover = [o for o in ops if o["u"] <= u0 + 1e-6 and o["u"] + o["w"] >= u1 - 1e-6]
                state = (None, None) if not cover else (
                    base + min(o["sill"] for o in cover), min(zt, base + max(o["sill"] + o["h"] for o in cover)))
                if runs and runs[-1][2:] == state and abs(runs[-1][1] - u0) < 1e-6:
                    runs[-1] = (runs[-1][0], u1, *state)
                else:
                    runs.append((u0, u1, *state))
            for u0, u1, lo, hi in runs:
                if lo is None:
                    piece("pier", k, u0, u1, zb, zt)
                    continue
                piece("sill", k, u0, u1, zb, max(zb, lo))
                head = any(o["kind"] in DOOR_KINDS and o["u"] <= u0 + 1e-6 and o["u"] + o["w"] >= u1 - 1e-6 for o in ops)
                piece("header" if head else "lintel", k, u0, u1, hi, zt)
            for o in ops:
                if o["kind"] in DOOR_KINDS:
                    u0, u1 = max(0.0, o["u"]), min(L, o["u"] + o["w"])
                    mid = (u0 + u1) / 2
                    doors.append({"id": o["id"], "kind": o["kind"], "level": k, "where": "outer",
                                  "p": [round(a[0] + d[0] * mid + nrm[0] * t / 2, 4),
                                        round(a[1] + d[1] * mid + nrm[1] * t / 2, 4), round(base + o["sill"], 4)],
                                  "d": [round(d[0], 5), round(d[1], 5)], "n": [round(nrm[0], 5), round(nrm[1], 5)],
                                  "w": round(u1 - u0, 4), "h": round(min(o["h"], zt - base - o["sill"]), 4),
                                  "depth": round(t / 2 + 0.15, 4)})


def _slab_thick(spec, level):
    if level == 0:
        return GROUND_T
    return min(I.SLAB, max(0.1, I.storey(spec, max(0, level - 1)) - 2.6))


def _slabs(spec, graph, shell, H):
    """Every floor slab (the ground one deep, the roof one as the roof deck), holed over the stairs."""
    st = graph["stair"]
    floors = spec["floors"]
    shells = {}
    for level in range(floors + 1):
        z = I.floor_base(spec, level)
        holes = []
        shell = I.shell_at(spec, max(0, level - 1), shells)
        if level > 0 and st:
            rid = f"r{min(level, floors - 1)}_stair"
            room = next(r for r in graph["rooms"] if r["id"] == rid)
            holes = [I.hole_rect(st, [tuple(r) for r in room["rects"]])]
        whole = [tuple(st["core"])] if tall.slab_rects(spec, level) == "core" else list(shell.region)
        solid = I.reg_sub(whole, holes) if holes else whole
        roof = level == floors
        for rect in solid:
            for piece in shell.pieces(rect):
                H.column("roof" if roof else "slabs", "roof" if roof else "slab", level, piece,
                         z - _slab_thick(spec, level), z, walk=True)


def _inner_walls(spec, graph, H):
    """Partitions and core walls with their doorways open (the clear size of the frame), a header over each."""
    for level in range(spec["floors"]):
        z0 = I.floor_base(spec, level)
        z1 = I.floor_base(spec, level + 1) - min(I.SLAB, max(0.1, I.storey(spec, level) - 2.6))
        gaps = []
        for d in (d for d in graph["doors"] if d["floor"] == level):
            h, w = d["t"] / 2 + 0.002, d["w"] / 2
            gap = (I.r4(d["c"] - h), I.r4(d["u"] - w), I.r4(d["c"] + h), I.r4(d["u"] + w)) if d["axis"] == "x" else \
                (I.r4(d["u"] - w), I.r4(d["c"] - h), I.r4(d["u"] + w), I.r4(d["c"] + h))
            gaps.append((gap, d))
        for wall in graph["walls"][level]:
            pieces = [tuple(wall)]
            for gap, _ in gaps:
                pieces = [q for p in pieces for q in I.r_sub(p, gap)]
            for r in pieces:
                H.rect("inner", "wall", level, r, z0, z1)
        for gap, d in gaps:
            hh = d["h"]
            H.rect("inner", "header", level, gap, z0 + hh, z1)


def _door_records(spec, graph, doors):
    for d in graph["doors"]:
        along = (0.0, 1.0) if d["axis"] == "x" else (1.0, 0.0)
        through = (1.0, 0.0) if d["axis"] == "x" else (0.0, 1.0)
        c = (d["c"], d["u"]) if d["axis"] == "x" else (d["u"], d["c"])
        doors.append({"id": f"{d['a']}-{d['b']}", "kind": "doorway", "level": d["floor"], "where": "inner",
                      "p": [round(c[0], 4), round(c[1], 4), round(I.floor_base(spec, d["floor"]), 4)],
                      "d": list(along), "n": list(through), "w": round(d["w"], 4), "h": round(d["h"], 4),
                      "depth": round(d["t"] / 2 + 0.10, 4)})


def _box_shell(H, doors, kind, rect, wt, z0, z1, top, side, gap, gap_h, rid):
    """A walled box on the roof (stair box, penthouse): four walls, a door gap on one side with a header over it, a lid."""
    x0, y0, x1, y1 = rect
    sides = [(x0, y0, x1, y0 + wt), (x1 - wt, y0, x1, y1), (x0, y1 - wt, x1, y1), (x0, y0, x0 + wt, y1)]
    # the two long sides run the full length, the other two between them
    sides[1] = (x1 - wt, y0 + wt, x1, y1 - wt)
    sides[3] = (x0, y0 + wt, x0 + wt, y1 - wt)
    for s, r in enumerate(sides):
        pieces, header = [r], None
        if s == side and gap is not None:
            u0, u1 = gap
            if s == 0:
                g = (x0 + u0, r[1], x0 + u1, r[3])
            elif s == 1:
                g = (r[0], y0 + u0, r[2], y0 + u1)
            elif s == 2:
                g = (x1 - u1, r[1], x1 - u0, r[3])
            else:
                g = (r[0], y1 - u1, r[2], y1 - u0)
            pieces = I.r_sub(r, g)
            header = g
            along = (1.0, 0.0) if s in (0, 2) else (0.0, 1.0)
            nrm = ((0.0, 1.0), (-1.0, 0.0), (0.0, -1.0), (1.0, 0.0))[s]
            doors.append({"id": rid, "kind": "roof_door", "level": None, "where": "roof",
                          "p": [round((g[0] + g[2]) / 2 - nrm[0] * 0.0, 4), round((g[1] + g[3]) / 2, 4), round(z0 + 0.05, 4)],
                          "d": list(along), "n": list(nrm), "w": round(u1 - u0, 4), "h": round(gap_h, 4),
                          "depth": round(wt / 2 + 0.15, 4)})
        for q in pieces:
            H.rect("roof", f"{kind}_wall", None, q, z0, top)
        if header is not None:
            H.rect("roof", f"{kind}_header", None, header, z0 + 0.05 + gap_h, top)
            if gap_h and z0 + 0.05 > z0:
                H.rect("roof", f"{kind}_sill", None, header, z0, z0 + 0.05)
    H.rect("roof", f"{kind}_lid", None, (x0 + wt, y0 + wt, x1 - wt, y1 - wt), z1 - 0.2, z1)


def _side_of_core(st):
    return {("y", "lo"): 0, ("y", "hi"): 2, ("x", "lo"): 3, ("x", "hi"): 1}.get((st["axis"], st["end"]), 0)


def roof_structures(spec, openings, graph):
    """What stands on the roof over the stairs: [{kind, rect, wt, z0, z1, top, side, gap, gap_h}], and where it came
    from. With Blender around it is exterior.py's own plan; without, an estimate from the core."""
    floors = spec["floors"]
    roof_z = I.floor_base(spec, floors)
    roof = spec.get("roof") or {}
    if roof.get("kind") in ("hip", "gable") or not spec.get("core"):
        return [], "none (hip roof: no way up)"
    spec, openings = tall.top_spec(spec), [] if tall.is_tall(spec) else openings
    try:
        import exterior as X
        b = X.Building(spec, openings)
        if b.rk == "hip":
            return [], "none (hip roof: no way up)"
        core = X._core_rect(b)
        if b.rk == "setback":
            rect = X._penthouse_rect(b, core)
            if rect is None:
                return [], "exterior.py"
            side = X._door_side(b, rect)
            h = float((b.roof.get("penthouse") or {}).get("h") or max(3.2, b.fh))
            L = (rect[2] - rect[0]) if side in (0, 2) else (rect[3] - rect[1])
            u0, u1 = 0.6, L - 0.6
            count = max(1, round((u1 - u0) / 1.5))
            mod = (u1 - u0) / count
            g0 = u0 + (count // 2) * mod
            return [{"kind": "penthouse", "rect": tuple(rect), "wt": PENT_WALL_T, "z0": roof_z - 0.05, "z1": roof_z + h,
                     "top": roof_z + h + 0.6, "side": side, "gap": (g0, g0 + mod),
                     "gap_h": h - 0.5 - 0.05}], "exterior.py"
        rect = X._stair_box_rect(b, core)
        if rect is None:
            return [], "exterior.py"
        side = X._landing_side(b, rect)
        side = X._door_side(b, rect) if side is None else side
        L = (rect[2] - rect[0]) if side in (0, 2) else (rect[3] - rect[1])
        g0 = (L - BOX_DOOR_W) / 2
        return [{"kind": "stairbox", "rect": tuple(rect), "wt": BOX_WALL_T, "z0": roof_z - 0.05, "z1": roof_z + BOX_H,
                 "top": roof_z + BOX_H, "side": side, "gap": (g0, g0 + BOX_DOOR_W), "gap_h": BOX_DOOR_H}], "exterior.py"
    except ImportError:
        pass
    # no Blender: the box over the core, 0.2 m outside it where the roof allows, the door on the landing's side
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    c = graph["stair"]["core"]
    rect = tuple(c)
    grown = (c[0] - 0.2, c[1] - 0.2, c[2] + 0.2, c[3] + 0.2)
    if all(I.inside(p, shell.poly) for p in I.box_points(grown)):
        rect = grown
    side = _side_of_core(graph["stair"])
    L = (rect[2] - rect[0]) if side in (0, 2) else (rect[3] - rect[1])
    g0 = (L - BOX_DOOR_W) / 2
    return [{"kind": "stairbox", "rect": rect, "wt": BOX_WALL_T, "z0": roof_z - 0.05, "z1": roof_z + BOX_H,
             "top": roof_z + BOX_H, "side": side, "gap": (g0, g0 + BOX_DOOR_W), "gap_h": BOX_DOOR_H}], "estimate from the core"


def plan_boxes(spec, openings, graph=None):
    """The building's collision as convex boxes and ramps: the manifest described at the top of this file.
    `graph` is interior.plan_rooms(spec, openings) (made here when not given). Plain Python."""
    graph = graph or I.plan_rooms(spec, openings)
    bid = spec["id"]
    shell = I.Shell(spec["footprint"], spec["wall_t"])
    H = _Hulls(bid)
    doors, stairs = [], []
    if tall.is_tall(spec):
        _tall_walls(spec, openings, H, doors)
    else:
        _outer_walls(spec, openings, H, doors)
    _slabs(spec, graph, shell, H)
    _inner_walls(spec, graph, H)
    _door_records(spec, graph, doors)

    def emit(kind, level, low, high, top):
        group = "steps" if kind == "step" else "stairs"
        H.add(group, kind, level, low, high, walk=True, top=top)

    _stairs(spec, graph, emit)
    _door_steps(spec, openings, emit)
    for low, high in extras.ramps(spec, openings):                # P370: porches, canopies, silos
        H.add("steps", "step", 0, low, high, walk=True, top=high)
    for x0, y0, x1, y1, z0, z1 in extras.solids(spec):
        H.rect("steps" if z1 <= 0.01 else "walls", "step" if z1 <= 0.01 else "pier", 0, (x0, y0, x1, y1), z0, z1, walk=z1 <= 0.01)
    structs, source = roof_structures(spec, openings, graph)
    for i, sct in enumerate(structs):
        _box_shell(H, doors, sct["kind"], sct["rect"], sct["wt"], sct["z0"], sct["z1"], sct["top"], sct["side"],
                   sct["gap"], sct["gap_h"], f"{bid}_{sct['kind']}")
    st = graph["stair"]
    if st:
        stairs.append({"axis": st["axis"], "end": st["end"], "core": list(st["core"]), "box": list(st["box"]),
                   "zone": list(st["zone"]), "lane": st["lane"], "landing": st["landing"], "length": st["length"],
                   "levels": len(st["floors"]), "min_headroom": 2.2})
    by_group = {}
    for h in H.items:
        by_group[h["group"]] = by_group.get(h["group"], 0) + 1
    return {"version": 1, "building": bid, "legacy_col": {"mesh": f"{bid}_col", "fallback": True},
            "hulls": H.items, "doors": doors, "stairs": stairs,
            "roof_structures": {"source": source, "kinds": [s["kind"] for s in structs]},
            "stats": {"hulls": len(H.items), "by_group": by_group, "dropped_slivers": H.dropped}}


def write_manifest(manifest, folder):
    """<folder>/<id>_boxes_and_ramps.json"""
    import pathlib
    path = pathlib.Path(folder) / f"{manifest['building']}_boxes_and_ramps.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return path


def hull_objects(manifest, collection):
    """The manifest's hulls as hidden `UCX_` mesh objects in `collection` (Blender)."""
    out = []
    for h in manifest["hulls"]:
        me = bpy.data.meshes.new(h["name"])
        me.from_pydata([tuple(v) for v in h["verts"]], [], h["faces"])
        me.update()
        ob = bpy.data.objects.new(h["name"], me)
        ob["group"], ob["kind"] = h["group"], h["kind"]
        collection.objects.link(ob)
        ob.hide_viewport = ob.hide_render = True
        out.append(ob)
    return out


def add_collision(building):
    """Make the building's collision objects in its collection (a `collision` sub-collection). Returns them."""
    spec = building["spec"]
    bid = spec["id"]
    col = building["collection"]
    sub = bpy.data.collections.new(f"{bid}_collision")
    col.children.link(sub)
    objs = {o.name: o for role in building["objects"].values() for o in role}
    soups = {g: _Soup() for g in GROUPS}
    for name, ob in sorted(objs.items()):
        if ob.type != "MESH":
            continue
        if name == f"{bid}_walls":
            soups["walls"].add_mesh(ob)
        elif name == f"{bid}_roof":
            soups["roof"].add_mesh(ob)
        elif name.startswith(f"{bid}_int_floor_"):
            soups["slabs"].add_mesh(ob)
        elif name.startswith(f"{bid}_int_walls_"):
            soups["inner"].add_mesh(ob)
    _stairs(spec, building.get("rooms") or {}, lambda kind, level, low, high, top: soups["stairs"].prism(low, high))
    _door_steps(spec, building["openings"], lambda kind, level, low, high, top: soups["steps"].prism(low, high))
    for low, high in extras.ramps(spec, building["openings"]):
        soups["steps"].prism(low, high)
    for x0, y0, x1, y1, z0, z1 in extras.solids(spec):
        ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        soups["steps" if z1 <= 0.01 else "walls"].prism([(x, y, z0) for x, y in ring], [(x, y, z1) for x, y in ring])
    for poly, z0, z1, _ in tall.shut_walls(spec) if tall.is_tall(spec) else ():       # P370: the shaft's plain walls
        soups["walls"].prism([(x, y, z0) for x, y in poly], [(x, y, z1) for x, y in poly])
    for level in range(spec["floors"]):
        for x0, y0, x1, y1 in tall.columns(spec, level) if tall.deck(spec, level) else ():
            z0, z1 = I.floor_base(spec, level), I.floor_base(spec, level + 1) - I.SLAB
            ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            soups["walls"].prism([(x, y, z0) for x, y in ring], [(x, y, z1) for x, y in ring])
    out = {}
    for g in GROUPS:
        ob = soups[g].make(f"{bid}_col_{g}{SUFFIX}", sub)
        if ob is not None:
            out[g] = ob
    # P022: the same building as convex boxes and ramps, kept beside the legacy soup (not in `out`: build.py exports
    # and fingerprints `out`, and prep.py turns every `-colonly` mesh into the `_col` mesh)
    manifest = plan_boxes(spec, building["openings"], building.get("rooms") or None)
    boxes = bpy.data.collections.new(f"{bid}{BOXES_SUFFIX}")
    col.children.link(boxes)
    hull_objects(manifest, boxes)
    boxes.hide_viewport = boxes.hide_render = True
    boxes["boxes_and_ramps"] = json.dumps(manifest["stats"])
    building["collision_boxes"] = manifest
    return out


def triangles(objs) -> int:
    return sum(len(p.vertices) - 2 for ob in objs for p in ob.data.polygons)


def roof_exit(spec, openings):
    """Where the stairs come out onto the roof: the doorway of the roof stair box (or the penthouse's way out),
    lot space: {"door": [x, y, z], "out": [nx, ny], "inside": [x, y, z]} or None (a hip roof: no way up)."""
    import exterior as X
    if not spec.get("core"):
        return None
    b = X.Building(tall.top_spec(spec), [] if tall.is_tall(spec) else openings)
    if b.rk in ("hip", "gable"):
        return None
    core = X._core_rect(b)
    rect = X._penthouse_rect(b, core) if b.rk == "setback" else None
    pent = rect is not None
    if not pent:
        rect = X._stair_box_rect(b, core)
        if rect is None:
            return None
        side = X._landing_side(b, rect)
        side = X._door_side(b, rect) if side is None else side
    else:
        side = X._door_side(b, rect)
    fr = X.Outline(X._rect_pts(rect)).frames[side]
    if pent:
        # the gap in the glazing is the middle pane of that side
        u0, u1 = 0.6, fr.L - 0.6
        count = max(1, round((u1 - u0) / 1.5))
        mod = (u1 - u0) / count
        u = u0 + (count // 2 + 0.5) * mod
    else:
        u = fr.L / 2
    door = fr.p(u, 0.0, b.roof_z)
    inside = fr.p(u, -0.8, b.roof_z)
    return {"door": [round(v, 3) for v in door], "out": [round(v, 4) for v in fr.n],
            "inside": [round(v, 3) for v in inside]}
