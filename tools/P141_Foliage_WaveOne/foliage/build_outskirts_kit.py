"""Outskirts kit (P146, FOL-06 / S057): two walkable timber cabins in the woods and five forest-floor props, grey wave 1.

    python tools/night/turn.py -- powershell -ExecutionPolicy Bypass -File tools/blender.ps1 -b --factory-startup --python-exit-code 1 --python tools/P141_Foliage_WaveOne/foliage/build_outskirts_kit.py -- build  [--only cabin_hunter,...]
    ... same, last word `render`  -> tiles into work/gated/S057/tiles (cabins 3/4 front, back, cut-away; props; hull plans)
    python tools/P141_Foliage_WaveOne/foliage/build_outskirts_kit.py compose                                  (PIL: tiles -> the 3x2 sheets)

Models -> assets/foliage/outskirts/<id>.glb (+ <id>_lod1.glb, outskirts.json):
    cabin_hunter   round-log cabin, gable front, porch under the extended gable, fieldstone chimney, iron stove, bunk
    cabin_ranger   board-and-batten cabin, long-side entry, shed-roof veranda, stovepipe, cot and counter
    fallen_mossy_log (vaultable, 0.7 m crown), cut_tree_stump, forest_boulder_moss, chopped_firewood_pile, wooden_trail_signpost

Blender axes: x right, y front, z up, origin on the ground at the middle of the footprint; the .glb is Y up.
The cabins' door and porch face -y (a model placed with yaw 0 shows its front to the default 3/4 camera).
Every model is ONE drawn mesh (material slots by surface; the shared grey slots: bark, plank, shingle, stone, iron, moss,
fabric) with UVs in metres, plus simple collision hulls `UCX_<id>_NN` (each convex, closed, normals outward) and empties.

The cabins drop in beside the street buildings with no new code (what the game already uses):
  * the doorway is EMPTY: 1.12 m wide x 2.15 m high (the street's 1.0 m door +12%, SPECS 7.x) with a hull-free lane of
    1.57 m inside (the widened corridor); AMADoorActor (DoorWidth 112, DoorHeight 215) goes at `door_hinge`, its X along
    the doorway (+x), its Y the doorway normal (-y out). `door` in outskirts.json has the numbers.
  * every window opening is EMPTY (a frame, an open shutter each side): AMABreakableWindowActor::SpawnPane at `window_*`
    (centre of the opening, X out of the wall = the empty's -y/+-x outward normal listed in outskirts.json, SizeCm 90 x 110/120).
  * the floor top is the same height over the porch and the room (hull `floor`), the steps are hulls with 15-17 cm risers;
    walls are wall piers / sills / lintels hulls like tools/P242_City_WaveFour/buildings/collision.py's plan_boxes (hull for drawn mesh, no _col mesh).
  * `loot_slot_NN` / `bed_NN` / `spawn_inside` empties: floor spots for rooms.py furniture and the claimable Woods Safehouse (P117).
"""
import json
import math
import sys
import time
from pathlib import Path

try:
    import bmesh
    import bpy
    from mathutils import Vector
except ImportError:  # compose runs in plain Python (PIL)
    bpy = None

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "assets" / "foliage" / "outskirts"
GATED = ROOT / "work" / "gated" / "S057"
TILES = GATED / "tiles"

SLOTS = {  # slot -> (grey, roughness, metallic); wave 1 is grey, slot names = the shared tiling sets later
    "bark": (0.075, 0.94, 0.0), "plank": (0.34, 0.90, 0.0), "shingle": (0.07, 0.92, 0.0), "stone": (0.20, 0.95, 0.0),
    "iron": (0.04, 0.50, 0.7), "moss": (0.40, 0.98, 0.0), "fabric": (0.25, 0.95, 0.0),
}
if bpy:
    sys.path.insert(0, str(ROOT / "tools" / "P168_Props_WaveThree" / "props"))
    import street_cover as sc   # Soup, convex_hull, hull_object, check_hull, export, finish, studio
    sc.SLOTS.clear()
    sc.SLOTS.update(SLOTS)
    sc.SLOT_LIST[:] = list(SLOTS)

    def _fine_hull(points):
        """street_cover's convex hull, but merging only truly coplanar faces (its 1 degree merge bent curved hulls)."""
        bm = bmesh.new()
        for p in points:
            bm.verts.new(p)
        res = bmesh.ops.convex_hull(bm, input=list(bm.verts), use_existing_faces=False)
        dead = {v for v in res["geom_interior"] + res["geom_unused"] if isinstance(v, bmesh.types.BMVert)}
        bmesh.ops.delete(bm, geom=list(dead), context="VERTS")
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.02), verts=bm.verts, edges=bm.edges)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return bm
    sc.convex_hull = _fine_hull

DETAIL = 0      # 0 = full, 1 = LOD1 (shingle courses instead of tabs, fewer sides)
DOOR_W, DOOR_H = 1.12, 2.15          # the street's door +12%
LANE_W = 1.57                         # the widened corridor
FIGURE_H = 1.75


def jit(*k):
    h = math.sin(sum((i + 1) * 12.9898 * float(v) for i, v in enumerate(k)) + 78.233) * 43758.5453
    return h - math.floor(h)


class Model:
    def __init__(self, mid, kind):
        self.id, self.kind = mid, kind
        self.s = sc.Soup()
        self.hulls = []        # (kind, [points])
        self.anchors = {}      # name -> (x, y, z)
        self.walk = {}
        self.meta = {}

    def hull_box(self, kind, x0, x1, y0, y1, z0, z1):
        self.hulls.append((kind, sc.box_pts(x0, x1, y0, y1, z0, z1)))


# ------------------------------------------------------------------ helpers
def cylx(s, c, axis, r, length, n, side, cap, r2=None, spin=0.0):
    cx, cy, cz = c
    rings = []
    for t in (-0.5, 0.5):
        rr = r if t < 0 or r2 is None else r2
        ring = []
        for k in range(n):
            a = 2 * math.pi * k / n + spin
            co, si = math.cos(a) * rr, math.sin(a) * rr
            ring.append({"x": (cx + t * length, cy + co, cz + si), "y": (cx + co, cy + t * length, cz + si),
                         "z": (cx + co, cy + si, cz + t * length)}[axis])
        rings.append(ring)
    s.loft(rings, cap, face_mat=lambda k, i: side)


def tube(s, p0, p1, r0, r1, n, mat, cap=None):
    """A cylinder / cone from p0 to p1."""
    a, b = Vector(p0), Vector(p1)
    d = (b - a)
    ln = d.length
    d.normalize()
    ref = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0))
    u = d.cross(ref).normalized()
    v = d.cross(u).normalized()
    rings = []
    for p, r in ((a, r0), (b, r1)):
        rings.append([tuple(p + (u * math.cos(2 * math.pi * k / n) + v * math.sin(2 * math.pi * k / n)) * max(r, 1e-4))
                      for k in range(n)])
    s.loft(rings, cap or mat, face_mat=lambda k, i: mat)
    return ln


def wall_rects(u0, u1, z0, z1, ops):
    """Wall piers, sills and lintels around the openings (a, b, zlo, zhi), as (a, b, za, zb, kind)."""
    cuts = sorted({u0, u1, *[o[0] for o in ops], *[o[1] for o in ops]})
    out = []
    for a, b in zip(cuts, cuts[1:]):
        if b - a < 1e-6:
            continue
        hit = [o for o in ops if o[0] - 1e-6 <= a and b <= o[1] + 1e-6]
        if not hit:
            out.append((a, b, z0, z1, "pier"))
            continue
        o = hit[0]
        if o[2] > z0 + 1e-6:
            out.append((a, b, z0, o[2], "sill"))
        if o[3] < z1 - 1e-6:
            out.append((a, b, o[3], z1, "lintel"))
    return out


def free_spans(u0, u1, ops, zc, r):
    """The stretches of [u0, u1] a log at height zc (radius r) may run, outside the openings that reach it."""
    cuts = [(o[0], o[1]) for o in ops if zc + r > o[2] + 1e-6 and zc - r < o[3] - 1e-6]
    spans, a = [], u0
    for c0, c1 in sorted(cuts):
        if c0 > a + 1e-6:
            spans.append((a, c0))
        a = max(a, c1)
    if u1 > a + 1e-6:
        spans.append((a, u1))
    return [sp for sp in spans if sp[1] - sp[0] > 0.12]


def roof_geometry(m, mp, u0, u1, half, zr, al, th, shingle=True):
    """A gable roof: ridge along u (mapped to x,y by mp(u, v)), eaves at v = +-half, slab `th` thick + shingles."""
    s = m.s
    ta, ca, sa = math.tan(al), math.cos(al), math.sin(al)
    ze = zr - ta * half
    L = half / ca
    slabs = []
    for sg in (-1, 1):
        def P(u, sv, off, sg=sg):
            v = sg * (half - sv * ca) + sg * sa * off
            z = ze + sv * sa + ca * off
            x, y = mp(u, v)
            return (x, y, z)
        bottom = [P(u0, 0, -th), P(u1, 0, -th), P(u1, L, -th), P(u0, L, -th)]
        top = [P(u0, 0, 0), P(u1, 0, 0), P(u1, L, 0), P(u0, L, 0)]
        s.hexa(bottom, top, "plank")
        m.hulls.append(("roof", bottom + [P(u0, 0, 0.07), P(u1, 0, 0.07), P(u1, L, 0.07), P(u0, L, 0.07)]))
        pitch, ln = 0.19, 0.30
        k = 0
        while k * pitch < L - 0.05:
            s0, s1 = k * pitch, min(L, k * pitch + ln)
            if DETAIL:
                s.hexa([P(u0, s0, 0), P(u1, s0, 0), P(u1, s1, 0), P(u0, s1, 0)],
                       [P(u0, s0, 0.035), P(u1, s0, 0.035), P(u1, s1, 0.004), P(u0, s1, 0.004)], "shingle")
            else:
                w = 0.60
                uu = u0 - (w / 2 if k % 2 else 0)
                while uu < u1 - 0.01:
                    a, b = max(uu, u0), min(uu + w - 0.02, u1)
                    if b - a > 0.05:
                        s.hexa([P(a, s0, 0), P(b, s0, 0), P(b, s1, 0), P(a, s1, 0)],
                               [P(a, s0, 0.035), P(b, s0, 0.035), P(b, s1, 0.004), P(a, s1, 0.004)], "shingle")
                    uu += w
            k += 1
        slabs.append(P)
    # ridge cap
    ring = [(-0.30, zr - 0.18), (0, zr + 0.07), (0.30, zr - 0.18), (0, zr - 0.30)]
    s.loft([[mp(u0, v) + (z,) for v, z in ring], [mp(u1, v) + (z,) for v, z in ring]], "plank")
    return ze, L


def roof_z(zr, al, v):
    """Roof top (shingle) height above lateral offset v."""
    return zr - math.tan(al) * abs(v) + 0.08


def footing(m, rects, fz, courses=(0.16, 0.16, 0.13)):
    """Fieldstone footing blocks around the outline segments [(x0, y0, x1, y1)] up to the floor."""
    s = m.s
    for si, (x0, y0, x1, y1) in enumerate(rects):
        along_x = abs(x1 - x0) > abs(y1 - y0)
        L = abs(x1 - x0) if along_x else abs(y1 - y0)
        z = 0.0
        for ci, ch in enumerate(courses):
            top = z + ch if ci < len(courses) - 1 else fz - 0.0
            if DETAIL:
                top = fz if ci == 0 else None
                if top is None:
                    break
            n = max(1, int(L / 0.55))
            cuts = [0.0] + sorted(jit(si, ci, k) * 0.2 + (k + 0.4) / n * 0.8 for k in range(n - 1)) + [1.0]
            cuts = [c * L for c in cuts]
            for k in range(len(cuts) - 1):
                a, b = cuts[k] + 0.012, cuts[k + 1] - 0.012
                ex = 0.012 * jit(si, ci, k, 3)
                if along_x:
                    xa = min(x0, x1) + a
                    s.box(xa, xa + (b - a), min(y0, y1) - 0.13 - ex, min(y0, y1) + 0.13 + ex, z, top, "stone")
                else:
                    ya = min(y0, y1) + a
                    s.box(min(x0, x1) - 0.13 - ex, min(x0, x1) + 0.13 + ex, ya, ya + (b - a), z, top, "stone")
            if DETAIL:
                break
            z = top


def stairs_and_porch(m, cfg):
    """Floor boards, porch deck, posts, rails, steps; adds the floor / porch / steps / posts / rail hulls."""
    s = m.s
    W, D, fz, pd = cfg["W"], cfg["D"], cfg["FZ"], cfg["porch_depth"]
    hx, hy = W / 2, D / 2
    sw = cfg["step_w"] / 2
    # solid underlay and the boards on top
    s.box(-hx, hx, -hy - pd, hy, 0.12, fz - 0.03, "plank")
    bw = 0.17
    n = int(round(W / bw))
    for i in range(n):
        x0 = -hx + i * W / n
        s.box(x0 + 0.006, x0 + W / n - 0.006, -hy - pd, hy, fz - 0.03, fz, "plank")
    m.hull_box("floor", -hx, hx, -hy, hy, 0.0, fz)
    m.hull_box("porch", -hx, hx, -hy - pd, -hy, 0.0, fz)
    # steps: tread tops fz - r, fz - 2r (ground at 0)
    risers = cfg["risers"]
    tread = 0.30
    for i in range(1, risers):
        top = fz - i * fz / risers
        y1 = -hy - pd - (i - 1) * tread
        y0 = y1 - tread
        s.box(-sw, sw, y0, y1, 0.0, top, "plank")
        m.hull_box("step", -sw, sw, y0, y1, 0.0, top)
        s.box(-sw - 0.06, -sw, y0 - 0.02, y1, 0.0, top + 0.02, "plank")     # stringers
        s.box(sw, sw + 0.06, y0 - 0.02, y1, 0.0, top + 0.02, "plank")
    cfg["tread_tops"] = [(-hy - pd - i * tread, -hy - pd - (i - 1) * tread, fz - i * fz / risers) for i in range(1, risers)]
    # posts, beam, rails
    pz1 = cfg["post_top"]
    px = cfg["posts_x"]
    py = -hy - pd + 0.12
    for x in px:
        s.box(x - 0.07, x + 0.07, py - 0.07, py + 0.07, fz, pz1, "bark" if cfg["log_posts"] else "plank")
        m.hull_box("post", x - 0.07, x + 0.07, py - 0.07, py + 0.07, fz, pz1)
        s.box(x - 0.12, x + 0.12, py - 0.12, py + 0.12, fz, fz + 0.12, "stone")      # post foot
    s.box(min(px) - 0.1, max(px) + 0.1, py - 0.09, py + 0.09, pz1 - 0.18, pz1, "bark" if cfg["log_posts"] else "plank")
    m.hull_box("beam", min(px) - 0.1, max(px) + 0.1, py - 0.09, py + 0.09, pz1 - 0.18, pz1)
    rail_h = 0.92
    xs = sorted(px)
    segs = [(a, b) for a, b in zip(xs, xs[1:]) if abs((a + b) / 2) > sw + 0.1]
    for a, b in segs:
        s.box(a, b, py - 0.04, py + 0.04, fz + rail_h - 0.07, fz + rail_h, "plank")
        s.box(a, b, py - 0.03, py + 0.03, fz + 0.30, fz + 0.36, "plank")
        nb = max(2, int((b - a) / 0.16))
        for k in range(1, nb):
            xb = a + k * (b - a) / nb
            s.box(xb - 0.02, xb + 0.02, py - 0.02, py + 0.02, fz + 0.36, fz + rail_h - 0.07, "plank")
        m.hull_box("rail", a, b, py - 0.05, py + 0.05, fz, fz + rail_h)
    for sx in (min(px), max(px)):       # side rails along y
        ya, yb = -hy - 0.0, py
        s.box(sx - 0.04, sx + 0.04, yb, ya, fz + rail_h - 0.07, fz + rail_h, "plank")
        s.box(sx - 0.03, sx + 0.03, yb, ya, fz + 0.30, fz + 0.36, "plank")
        m.hull_box("rail", sx - 0.05, sx + 0.05, yb, ya, fz, fz + rail_h)
    # the porch ceiling clearance measured by the walk test: post_top - 0.18 beam bottom
    cfg["beam_bottom"] = pz1 - 0.18


def frame_boards(s, plane, c, w, h, z0, t_out, mat="plank"):
    """Boards round an opening (plane 'x' or 'y' wall; c = centre along the wall, `t_out` = [(wall coordinate, outward sign)])."""
    bd = 0.09
    for wc, sg in t_out:
        pr = 0.035
        if plane == "y":     # wall along x, normal y
            lo, hi = (wc, wc + sg * pr) if sg > 0 else (wc + sg * pr, wc)
            s.box(c - w / 2 - bd, c - w / 2, lo, hi, z0 - bd, z0 + h + bd, mat)
            s.box(c + w / 2, c + w / 2 + bd, lo, hi, z0 - bd, z0 + h + bd, mat)
            s.box(c - w / 2 - bd, c + w / 2 + bd, lo, hi, z0 + h, z0 + h + bd, mat)
            if z0 > 0.6 + 0.0:
                s.box(c - w / 2 - bd * 1.4, c + w / 2 + bd * 1.4, lo - (0.03 if sg < 0 else 0), hi + (0.03 if sg > 0 else 0), z0 - bd, z0, mat)
        else:                # wall along y, normal x
            lo, hi = (wc, wc + sg * pr) if sg > 0 else (wc + sg * pr, wc)
            s.box(lo, hi, c - w / 2 - bd, c - w / 2, z0 - bd, z0 + h + bd, mat)
            s.box(lo, hi, c + w / 2, c + w / 2 + bd, z0 - bd, z0 + h + bd, mat)
            s.box(lo, hi, c - w / 2 - bd, c + w / 2 + bd, z0 + h, z0 + h + bd, mat)
            s.box(lo - (0.03 if sg < 0 else 0), hi + (0.03 if sg > 0 else 0), c - w / 2 - bd * 1.4, c + w / 2 + bd * 1.4, z0 - bd, z0, mat)


def shutters(s, plane, wc, sg, c, w, h, z0):
    """Two open shutter leaves flat against the outside of the wall, either side of the opening."""
    sw = w / 2 - 0.02
    for side in (-1, 1):
        a = c + side * (w / 2 + 0.11)
        b = a + side * sw
        lo, hi = sorted((a, b))
        o0, o1 = (wc + sg * 0.06, wc + sg * 0.09)
        o0, o1 = sorted((o0, o1))
        if plane == "y":
            s.box(lo, hi, o0, o1, z0, z0 + h, "plank")
            for zz in (z0 + 0.14, z0 + h - 0.22):
                s.box(lo, hi, min(o0 - 0.02, o1 + 0.02) if sg < 0 else o0, max(o1 + 0.02, o0 - 0.02) if sg > 0 else o1,
                      zz, zz + 0.08, "plank")
        else:
            s.box(o0, o1, lo, hi, z0, z0 + h, "plank")
            for zz in (z0 + 0.14, z0 + h - 0.22):
                s.box(min(o0 - 0.02, o1 + 0.02) if sg < 0 else o0, max(o1 + 0.02, o0 - 0.02) if sg > 0 else o1, lo, hi,
                      zz, zz + 0.08, "plank")


def stove(m, x, y, fz, pipe_top, face=-1):
    s = m.s
    s.box(x - 0.26, x + 0.26, y - 0.2, y + 0.2, fz + 0.2, fz + 0.72, "iron")
    for dx in (-0.2, 0.2):
        for dy in (-0.14, 0.14):
            s.box(x + dx - 0.02, x + dx + 0.02, y + dy - 0.02, y + dy + 0.02, fz, fz + 0.2, "iron")
    s.box(x - 0.2, x + 0.2, y + face * 0.2 - (0.015 if face < 0 else 0), y + face * 0.2 + (0.015 if face > 0 else 0)
          + (0.0), fz + 0.34, fz + 0.58, "stone")
    s.box(x - 0.27, x + 0.27, y - 0.21, y + 0.21, fz + 0.72, fz + 0.75, "iron")
    tube(s, (x, y - face * 0.08, fz + 0.75), (x, y - face * 0.08, pipe_top), 0.065, 0.065, 8, "iron")
    m.hull_box("stove", x - 0.28, x + 0.28, y - 0.23, y + 0.23, fz, fz + 0.75)


def figure_points():
    return FIGURE_H


# ------------------------------------------------------------------ the cabins
def build_hunter():
    m = Model("cabin_hunter", "cabin")
    s = m.s
    W, D, t, FZ = 5.6, 4.4, 0.22, 0.45
    hx, hy = W / 2, D / 2
    R, PITCH, COURSES = 0.11, 0.20, 12
    ZT = FZ + 2 * R + (COURSES - 1) * PITCH          # 2.87
    pd = 1.8
    al = math.radians(30)
    cfg = dict(W=W, D=D, FZ=FZ, porch_depth=pd, step_w=1.6, risers=3, post_top=2.95,
               posts_x=[-2.6, -1.3, 1.3, 2.6], log_posts=True)
    door_x = 0.0
    ops = {
        "front": [(door_x - DOOR_W / 2, door_x + DOOR_W / 2, FZ, FZ + DOOR_H),
                  (-2.3, -1.4, FZ + 0.9, FZ + 2.0), (1.4, 2.3, FZ + 0.9, FZ + 2.0)],
        "back": [(-2.05, -1.15, FZ + 0.9, FZ + 2.0), (1.15, 2.05, FZ + 0.9, FZ + 2.0)],
        "left": [(0.15, 1.05, FZ + 0.9, FZ + 2.0)],
        "right": [(-0.65, 0.25, FZ + 0.9, FZ + 2.0), (0.95, 1.85, FZ + 0.9, FZ + 2.0)],
    }
    wins = []
    for wall, lst in ops.items():
        for i, o in enumerate(lst):
            if wall == "front" and i == 0:
                continue
            wins.append((wall, o))
    # --- wall logs
    n_sides = 8 if not DETAIL else 6
    for ci in range(COURSES):
        zc = FZ + R + ci * PITCH
        odd = ci % 2
        for wall, along, wc in (("front", "x", -(hy - R)), ("back", "x", hy - R)):
            ext = (hx + (0.0 if odd else 0.22))
            for a, b in free_spans(-ext + (0 if odd else 0), ext, ops[wall], zc, R):
                cylx(s, ((a + b) / 2, wc, zc), "x", R * (0.97 + 0.06 * jit(ci, a)), b - a, n_sides, "bark", "plank", spin=0.4)
        for wall, wc in (("left", -(hx - R)), ("right", hx - R)):
            ext = (hy + (0.22 if odd else -t + 0.02))
            for a, b in free_spans(-ext, ext, ops[wall], zc, R):
                cylx(s, (wc, (a + b) / 2, zc), "y", R * (0.97 + 0.06 * jit(ci, b)), b - a, n_sides, "bark", "plank", spin=0.4)
    # --- wall hulls (piers / sills / lintels) and frames
    for wall, plane, (wlo, whi) in (("front", "y", (-hy, -hy + t)), ("back", "y", (hy - t, hy)),
                                    ("left", "x", (-hx, -hx + t)), ("right", "x", (hx - t, hx))):
        if plane == "y":
            for a, b, za, zb, kind in wall_rects(-hx, hx, FZ, ZT, ops[wall]):
                m.hull_box(f"wall_{wall}_{kind}", a, b, wlo, whi, za, zb)
        else:
            for a, b, za, zb, kind in wall_rects(-hy + t, hy - t, FZ, ZT, ops[wall]):
                m.hull_box(f"wall_{wall}_{kind}", wlo, whi, a, b, za, zb)
    # door frame (front)
    frame_boards(s, "y", door_x, DOOR_W, DOOR_H - 0.09, FZ, [(-hy, -1), (-hy + t, 1)])
    s.box(door_x - DOOR_W / 2, door_x + DOOR_W / 2, -hy - 0.02, -hy + t + 0.02, FZ, FZ + 0.03, "plank")   # threshold
    # windows: frames both sides, shutters outside
    win_info = []
    for wall, o in wins:
        c, w = (o[0] + o[1]) / 2, o[1] - o[0]
        h = o[3] - o[2]
        if wall in ("front", "back"):
            outer, sg = (-hy, -1) if wall == "front" else (hy, 1)
            inner = outer - sg * t
            frame_boards(s, "y", c, w, h, o[2], [(outer, sg), (inner, -sg)])
            shutters(s, "y", outer, sg, c, w, h, o[2])
            pos, nrm = (c, outer - sg * t / 2, o[2] + h / 2), (0, sg, 0)
        else:
            outer, sg = (-hx, -1) if wall == "left" else (hx, 1)
            inner = outer - sg * t
            frame_boards(s, "x", c, w, h, o[2], [(outer, sg), (inner, -sg)])
            shutters(s, "x", outer, sg, c, w, h, o[2])
            pos, nrm = (outer - sg * t / 2, c, o[2] + h / 2), (sg, 0, 0)
        win_info.append(dict(name=f"window_{wall}_{len(win_info):02d}", centre=pos, normal=nrm, size_m=(round(w, 2), round(h, 2))))
    # --- footing, floor, porch, steps
    foot = [(-hx, -hy - pd, hx, -hy - pd), (-hx, -hy - pd, -hx, hy), (hx, -hy - pd, hx, hy), (-hx, hy, hx, hy)]
    footing(m, foot, FZ)
    stairs_and_porch(m, cfg)
    # --- gable roof (ridge along y, extended over the porch)
    ta = math.tan(al)
    zu_edge = ZT + 0.04
    half_roof = hx + 0.55
    th = 0.14
    zr = zu_edge + th + ta * hx + 0.0
    u0, u1 = -hy - pd - 0.35, hy + 0.5
    mp = lambda u, v: (v, u)
    roof_geometry(m, mp, u0, u1, half_roof, zr, al, th)
    # gable log courses front and back (above the wall top)
    for ci in range(COURSES, COURSES + 8):
        zc = FZ + R + ci * PITCH
        wv = min(hx, (zr - th - 0.02 - zc - R * 0.8) / ta)
        if wv < 0.3:
            break
        for wc in (-(hy - R), hy - R):
            cylx(s, (0, wc, zc), "x", R, 2 * wv, n_sides, "bark", "plank", spin=0.4)
    # tie beams, ridge beam
    for yy in (-hy + 0.3, -0.6, 0.9, hy - 0.3):
        s.box(-hx - 0.1, hx + 0.1, yy - 0.07, yy + 0.07, ZT, ZT + 0.2, "bark")
    # --- chimney (outside the back wall, through the roof edge)
    cx0, cx1, cy0, cy1 = -0.5, 0.5, hy, hy + 0.75
    z = 0.0
    k = 0
    top = zr + 0.55
    while z < top:
        ch = 0.17 + 0.05 * jit(k)
        k += 1
        wx0, wx1 = (cx0 - 0.12, cx1 + 0.12) if z < 1.6 else (cx0, cx1)
        wy1 = cy1 + 0.1 if z < 1.6 else cy1
        nst = 3
        cuts = [wx0] + sorted(wx0 + (wx1 - wx0) * (j + 0.35 + 0.3 * jit(k, j)) / nst for j in range(nst - 1)) + [wx1]
        for j in range(nst):
            s.box(cuts[j] + 0.01, cuts[j + 1] - 0.01, cy0 - 0.02, wy1, z, z + ch - 0.015, "stone")
        z += ch
        if DETAIL and z > 0.6:
            pass
    m.hull_box("chimney", cx0 - 0.12, cx1 + 0.12, cy0, cy1 + 0.1, 0.0, 1.6)
    m.hull_box("chimney", cx0, cx1, cy0, cy1, 1.6, top)
    # --- interior: stove (pipe through the roof) and bunk
    sx_, sy_ = 1.05, hy - 0.5
    pipe_top = roof_z(zr, al, sx_) + 0.55
    stove(m, sx_, sy_, FZ, pipe_top, face=-1)
    bx0, bx1, by0, by1 = -hx + t + 0.02, -hx + t + 0.95, -0.35, 1.55
    for zlev, tag in ((0.45, "lower"), (1.35, "upper")):
        s.box(bx0, bx1, by0, by1, FZ + zlev - 0.06, FZ + zlev, "plank")
        s.box(bx0 + 0.04, bx1 - 0.04, by0 + 0.04, by1 - 0.04, FZ + zlev, FZ + zlev + 0.1, "fabric")
    for px_ in (bx0, bx1 - 0.07):
        for py_ in (by0, by1 - 0.07):
            s.box(px_, px_ + 0.07, py_, py_ + 0.07, FZ, FZ + 1.9, "plank")
    s.box(bx1 - 0.03, bx1, by0, by1, FZ + 1.35, FZ + 1.62, "plank")
    m.hull_box("bunk", bx0, bx1, by0, by1, FZ, FZ + 1.9)
    # --- anchors, walk, metadata
    m.anchors = {"front": (0, -hy - pd - 0.9, FZ), "interact": (door_x, -hy - 0.3, FZ + 1.0), "spawn_inside": (0.0, 0.0, FZ),
                 "door_hinge": (door_x - DOOR_W / 2, -hy + t / 2, FZ), "door_far_jamb": (door_x + DOOR_W / 2, -hy + t / 2, FZ),
                 "loot_slot_01": (1.9, -0.9, FZ), "loot_slot_02": (-0.9, 1.6, FZ), "loot_slot_03": (1.9, 0.4, FZ),
                 "bed_01": (-hx + t + 0.5, 0.6, FZ + 0.45), "bed_02": (-hx + t + 0.5, 0.6, FZ + 1.35),
                 "stove": (sx_, sy_, FZ + 0.75)}
    for w in win_info:
        m.anchors[w["name"]] = w["centre"]
    m.walk = {"porch": (0.0, -hy - pd / 2, FZ, W, pd), "room": (0.0, 0.0, FZ, W - 2 * t, D - 2 * t)}
    cfg.update(ops=ops, door_x=door_x, zt=ZT, fz=FZ, wall_t=t, hx=hx, hy=hy, front_wall="y-")
    m.meta = dict(cfg=cfg, windows=win_info, door=dict(centre=(door_x, -hy + t / 2, FZ), width=DOOR_W, height=DOOR_H, normal=(0, -1, 0),
                                                        hinge=(door_x - DOOR_W / 2, -hy + t / 2, FZ)),
                  lane=dict(y0=-hy + t, y1=0.45, width=LANE_W), roof=dict(ridge_z=round(zr, 3), pitch_deg=30, eave_z=round(zr - ta * half_roof, 3)))
    return m


def build_ranger():
    m = Model("cabin_ranger", "cabin")
    s = m.s
    W, D, t, FZ = 6.4, 4.6, 0.16, 0.50
    hx, hy = W / 2, D / 2
    ZT = FZ + 2.8
    pd = 1.8
    al = math.radians(26)
    cfg = dict(W=W, D=D, FZ=FZ, porch_depth=pd, step_w=1.6, risers=3, post_top=2.80 + 0.0, posts_x=[-3.05, -1.5, 1.5, 3.05],
               log_posts=False)
    cfg["post_top"] = 2.70          # under the veranda roof's outer edge (its underside there: 2.70)
    door_x = 0.0
    wz = FZ + 0.85
    ops = {
        "front": [(door_x - DOOR_W / 2, door_x + DOOR_W / 2, FZ, FZ + DOOR_H),
                  (-2.45, -1.55, wz, wz + 1.2), (1.55, 2.45, wz, wz + 1.2)],
        "back": [(-2.25, -1.35, wz, wz + 1.2), (1.35, 2.25, wz, wz + 1.2)],
        "left": [(-0.45, 0.45, wz, wz + 1.2)],
        "right": [(-0.45, 0.45, wz, wz + 1.2)],
    }
    wins = [(w, o) for w, lst in ops.items() for i, o in enumerate(lst) if not (w == "front" and i == 0)]
    # --- walls: boards in piers / sills / lintels (the same boxes the hulls use) + battens outside
    for wall, plane, (wlo, whi), sgn in (("front", "y", (-hy, -hy + t), -1), ("back", "y", (hy - t, hy), 1),
                                         ("left", "x", (-hx, -hx + t), -1), ("right", "x", (hx - t, hx), 1)):
        ext = (-hx, hx) if plane == "y" else (-hy + t, hy - t)
        for a, b, za, zb, kind in wall_rects(ext[0], ext[1], FZ, ZT, ops[wall]):
            if plane == "y":
                s.box(a, b, wlo, whi, za, zb, "plank")
                m.hull_box(f"wall_{wall}_{kind}", a, b, wlo, whi, za, zb)
            else:
                s.box(wlo, whi, a, b, za, zb, "plank")
                m.hull_box(f"wall_{wall}_{kind}", wlo, whi, a, b, za, zb)
            if not DETAIL:
                outer = whi if sgn > 0 else wlo
                k = math.ceil((a + 1e-6) / 0.34)
                xx = k * 0.34
                while xx < b - 0.03:
                    if xx > a + 0.03:
                        lo, hi = (outer, outer + 0.022) if sgn > 0 else (outer - 0.022, outer)
                        if plane == "y":
                            s.box(xx - 0.03, xx + 0.03, lo, hi, za, zb, "plank")
                        else:
                            s.box(lo, hi, xx - 0.03, xx + 0.03, za, zb, "plank")
                    xx += 0.34
    # corner boards, belly band
    for sx in (-hx, hx - 0.07):
        for sy in (-hy, hy - 0.07):
            s.box(sx - (0.03 if sx < 0 else 0.0), sx + 0.07 + (0.03 if sx > 0 else 0.0) - (0.07 if sx > 0 else 0.0) + (0.07 if sx > 0 else 0.0),
                  sy - 0.03 if sy < 0 else sy, sy + 0.1 if sy < 0 else sy + 0.10, FZ, ZT, "plank")
    frame_boards(s, "y", door_x, DOOR_W, DOOR_H - 0.09, FZ, [(-hy, -1), (-hy + t, 1)])
    s.box(door_x - DOOR_W / 2, door_x + DOOR_W / 2, -hy - 0.02, -hy + t + 0.02, FZ, FZ + 0.03, "plank")
    win_info = []
    for wall, o in wins:
        c, w = (o[0] + o[1]) / 2, o[1] - o[0]
        h = o[3] - o[2]
        if wall in ("front", "back"):
            outer, sg = (-hy, -1) if wall == "front" else (hy, 1)
            inner = outer - sg * t
            frame_boards(s, "y", c, w, h, o[2], [(outer - sg * 0.022 * 0 + sg * 0.022, sg), (inner, -sg)])
            shutters(s, "y", outer + sg * 0.022, sg, c, w, h, o[2])
            pos, nrm = (c, outer - sg * t / 2, o[2] + h / 2), (0, sg, 0)
        else:
            outer, sg = (-hx, -1) if wall == "left" else (hx, 1)
            inner = outer - sg * t
            frame_boards(s, "x", c, w, h, o[2], [(outer + sg * 0.022, sg), (inner, -sg)])
            shutters(s, "x", outer + sg * 0.022, sg, c, w, h, o[2])
            pos, nrm = (outer - sg * t / 2, c, o[2] + h / 2), (sg, 0, 0)
        win_info.append(dict(name=f"window_{wall}_{len(win_info):02d}", centre=pos, normal=nrm, size_m=(round(w, 2), round(h, 2))))
    # --- footing, floor, veranda
    foot = [(-hx, -hy - pd, hx, -hy - pd), (-hx, -hy - pd, -hx, hy), (hx, -hy - pd, hx, hy), (-hx, hy, hx, hy)]
    footing(m, foot, FZ)
    stairs_and_porch(m, cfg)
    # --- gable roof (ridge along x), eave overhang 0.5; planks in the gable ends
    ta = math.tan(al)
    th = 0.14
    zr = ZT + 0.04 + th + ta * hy
    half_roof = hy + 0.5
    ox = hx + 0.5
    roof_geometry(m, lambda u, v: (u, v), -ox, ox, half_roof, zr, al, th)
    for sx in (-hx, hx - t):
        zu = lambda v: zr - th - ta * abs(v) - 0.01
        poly = [(-hy, ZT), (hy, ZT), (hy, zu(hy)), (0, zu(0)), (-hy, zu(hy))]
        s.loft([[(sx, v, z) for v, z in poly], [(sx + t, v, z) for v, z in poly]], "plank")
    # shed roof over the veranda (slab + shingle courses)
    za0, za1 = ZT - 0.30, ZT - 0.50
    y_in, y_out = -hy - 0.02, -hy - pd - 0.30
    for sx0, sx1 in ((-hx - 0.25, hx + 0.25),):
        bot = [(sx0, y_in, za0 - 0.1), (sx1, y_in, za0 - 0.1), (sx1, y_out, za1 - 0.1), (sx0, y_out, za1 - 0.1)]
        top = [(sx0, y_in, za0), (sx1, y_in, za0), (sx1, y_out, za1), (sx0, y_out, za1)]
        s.hexa(bot, top, "plank")
        m.hulls.append(("veranda_roof", bot + [(p[0], p[1], p[2] + 0.06) for p in top]))
        nrows = 9
        for k in range(nrows):
            f0, f1 = k / nrows, (k + 1.6) / nrows
            f1 = min(f1, 1.0)
            ya, yb = y_in + (y_out - y_in) * f0, y_in + (y_out - y_in) * f1
            za_, zb_ = za0 + (za1 - za0) * f0, za0 + (za1 - za0) * f1
            wd = 0.60
            xx = sx0 - (wd / 2 if k % 2 else 0)
            while xx < sx1 - 0.01:
                a, b = max(xx, sx0), min(xx + wd - 0.02, sx1)
                if b - a > 0.05:
                    s.hexa([(a, ya, za_), (b, ya, za_), (b, yb, zb_), (a, yb, zb_)],
                           [(a, ya, za_ + 0.004), (b, ya, za_ + 0.004), (b, yb, zb_ + 0.035), (a, yb, zb_ + 0.035)], "shingle") if False else \
                        s.hexa([(a, yb, zb_), (b, yb, zb_), (b, ya, za_), (a, ya, za_)],
                               [(a, yb, zb_ + 0.035), (b, yb, zb_ + 0.035), (b, ya, za_ + 0.004), (a, ya, za_ + 0.004)], "shingle")
                xx += wd
                if DETAIL:
                    break
    # tie beams
    for xx in (-2.6, -0.9, 0.9, 2.6):
        s.box(xx - 0.07, xx + 0.07, -hy - 0.0, hy, ZT, ZT + 0.2, "plank")
    # --- stovepipe, stove, cot, counter + shelf
    sx_, sy_ = -hx + 0.55, hy - 0.5
    pipe_top = roof_z(zr, al, sy_) + 0.6
    stove(m, sx_, sy_, FZ, pipe_top, face=-1)
    cx0, cx1, cy0, cy1 = -2.2, -0.2, hy - t - 0.8, hy - t - 0.02
    s.box(cx0, cx1, cy0, cy1, FZ + 0.30, FZ + 0.36, "plank")
    s.box(cx0 + 0.03, cx1 - 0.03, cy0 + 0.03, cy1 - 0.03, FZ + 0.36, FZ + 0.46, "fabric")
    for px_ in (cx0, cx1 - 0.06):
        for py_ in (cy0, cy1 - 0.06):
            s.box(px_, px_ + 0.06, py_, py_ + 0.06, FZ, FZ + 0.36, "plank")
    m.hull_box("cot", cx0, cx1, cy0, cy1, FZ, FZ + 0.46)
    kx0, kx1, ky0, ky1 = hx - t - 0.62, hx - t - 0.02, -0.4, 1.9
    s.box(kx0, kx1, ky0, ky1, FZ, FZ + 0.9, "plank")
    s.box(kx0 - 0.04, kx1, ky0 - 0.02, ky1 + 0.02, FZ + 0.9, FZ + 0.95, "plank")
    s.box(kx0 + 0.1, kx1, ky0 + 0.1, ky1 - 0.1, FZ + 1.5, FZ + 1.55, "plank")
    for yy in (ky0 + 0.1, ky1 - 0.14):
        s.box(kx1 - 0.2, kx1, yy, yy + 0.04, FZ + 0.95, FZ + 1.5, "plank")
    m.hull_box("counter", kx0 - 0.04, kx1, ky0 - 0.02, ky1 + 0.02, FZ, FZ + 0.95)
    m.anchors = {"front": (0, -hy - pd - 0.9, FZ), "interact": (door_x, -hy - 0.3, FZ + 1.0), "spawn_inside": (0.0, 0.0, FZ),
                 "door_hinge": (door_x - DOOR_W / 2, -hy + t / 2, FZ), "door_far_jamb": (door_x + DOOR_W / 2, -hy + t / 2, FZ),
                 "loot_slot_01": (-1.9, -0.9, FZ), "loot_slot_02": (1.5, -1.2, FZ), "loot_slot_03": (1.0, 1.0, FZ),
                 "bed_01": ((cx0 + cx1) / 2, (cy0 + cy1) / 2, FZ + 0.46), "stove": (sx_, sy_, FZ + 0.75)}
    for w in win_info:
        m.anchors[w["name"]] = w["centre"]
    m.walk = {"veranda": (0.0, -hy - pd / 2, FZ, W, pd), "room": (0.0, 0.0, FZ, W - 2 * t, D - 2 * t)}
    cfg.update(ops=ops, door_x=door_x, zt=ZT, fz=FZ, wall_t=t, hx=hx, hy=hy)
    m.meta = dict(cfg=cfg, windows=win_info, door=dict(centre=(door_x, -hy + t / 2, FZ), width=DOOR_W, height=DOOR_H, normal=(0, -1, 0),
                                                        hinge=(door_x - DOOR_W / 2, -hy + t / 2, FZ)),
                  lane=dict(y0=-hy + t, y1=0.45, width=LANE_W), roof=dict(ridge_z=round(zr, 3), pitch_deg=26, eave_z=round(zr - ta * half_roof, 3)))
    return m


# ------------------------------------------------------------------ the props
def build_log():
    m = Model("fallen_mossy_log", "prop")
    s = m.s
    N, sides = 13, 12            # the hull's coarse rings (always)
    NV, SV = (25, 18) if not DETAIL else (13, 10)       # the drawn mesh's stations and sides

    def centre(t):
        r = 0.355 - 0.075 * t
        r *= 1.0 + 0.55 * max(0.0, 0.14 - t) / 0.14
        return -2.2 + 4.4 * t, 0.10 * math.sin(t * 3.1 + 0.4), r * (1 + 0.025 * math.sin(t * 27.0))

    def ring(t, n, ridged):
        x, yc, r = centre(t)
        pts = []
        for k in range(n):
            a = 2 * math.pi * k / n
            rk = r * (1 + (0.045 * math.cos(a * 7 + t * 9) + 0.03 * math.sin(a * 11 - t * 5)) * (1.5 if t < 0.15 else 1.0)) if ridged else r
            pts.append((x, yc + rk * math.cos(a), max(0.0, r + rk * math.sin(a))))
        return pts

    stations = [centre(i / (N - 1)) for i in range(N)]
    rings = [ring(i / (NV - 1), SV, True) for i in range(NV)]

    def fm(k, i):
        a = (i + 0.5) * 360 / SV
        up = math.sin(math.radians(a))
        return "moss" if up > 0.55 and jit(k // 2, i // 2) > 0.45 else "bark"

    s.loft(rings, "plank", face_mat=fm)
    # moss cushions along the top and the shaded side
    for k in range(7 if not DETAIL else 3):
        t = 0.1 + 0.8 * jit(k, 1)
        x, yc, r = centre(t)
        a = math.radians(70 + 70 * jit(k, 2))
        s.pillow((x, yc + 0.8 * r * math.cos(a), r + 0.82 * r * math.sin(a)), (0.5 + 0.35 * jit(k, 3), 0.30, 0.17), "moss",
                 seg=(2, 1, 1) if DETAIL else (3, 2, 2), round_=0.95, spin=0.3 * k)
    # snapped branch stubs
    for (x, ang, ln) in ((-0.9, 0.9, 0.36), (0.4, -0.8, 0.30), (1.3, 0.7, 0.26)):
        _, yc, r = centre((x + 2.2) / 4.4)
        z0 = r + r * math.cos(ang) * 0.9
        y0 = yc + r * math.sin(ang) * 0.9
        tube(s, (x, y0, z0), (x + 0.05, y0 + math.sin(ang) * ln, z0 + math.cos(ang) * ln * 0.9), 0.05, 0.035, 6, "bark", cap="plank")
    # splintered break at the thin end
    x, yc, r = centre(1.0)
    for k in range(3):
        a = k * 2.1 + 0.4
        tube(s, (x, yc + 0.45 * r * math.cos(a), r + 0.45 * r * math.sin(a)),
             (x + 0.20 + 0.1 * jit(k), yc + 0.35 * r * math.cos(a), r + 0.35 * r * math.sin(a) + 0.03), 0.05, 0.004, 4, "plank")
    # root plate at the thick end: flaring root buttresses
    x0, yc0, r0 = centre(0.0)
    for k, a in enumerate((2.5, 3.0, 3.6, -0.6, 0.2)):
        tube(s, (x0 + 0.15, yc0 + r0 * 0.6 * math.cos(a), r0 + r0 * 0.6 * math.sin(a)),
             (x0 - 0.30 - 0.12 * jit(k), yc0 + r0 * 1.25 * math.cos(a), 0.05), 0.10, 0.025, 6, "bark")
    # hulls: 3 groups of 5 coarse stations
    hr = [ring(i / (N - 1), sides, False) for i in range(N)]
    for g in range(3):
        pts = []
        for i in range(g * 4, g * 4 + 5):
            pts += hr[i]
        m.hulls.append(("log", pts))
    top = max(z for r_ in hr for _, _, z in r_)
    m.anchors = {"vault_a": (0.0, -0.95, 0.0), "vault_b": (0.0, 0.95, 0.0), "interact": (0.0, 0.0, top)}
    m.walk = {"top": (0.4, 0.0, centre(0.5)[2] * 2, 3.2, 0.3)}
    return m


def build_stump():
    m = Model("cut_tree_stump", "prop")
    s = m.s
    n = 14 if not DETAIL else 10
    H = 0.55
    prof = [(0.0, 0.50), (0.07, 0.43), (0.24, 0.345), (0.42, 0.325), (H, 0.315)]
    rings = []
    for z, r in prof:
        rings.append([(r * (1 + 0.05 * math.sin(k * 2.1 + z * 4)) * math.cos(2 * math.pi * k / n),
                       r * (1 + 0.05 * math.sin(k * 2.1 + z * 4)) * math.sin(2 * math.pi * k / n), z) for k in range(n)])
    # top: the cut face with annual-ring ridges (cap material 'plank' = cut wood)
    for rf, dz in ((0.93, 0.006), (0.66, -0.012), (0.40, 0.008), (0.16, -0.01)):
        rings.append([(0.315 * rf * math.cos(2 * math.pi * k / n), 0.315 * rf * math.sin(2 * math.pi * k / n), H + dz) for k in range(n)])
    s.loft(rings, "plank", face_mat=lambda k, i: "bark" if k < len(prof) - 1 else "plank")
    # an axe-bitten wedge of bark flakes and root buttresses
    for k, a in enumerate((0.3, 1.7, 3.4, 4.9)):
        tube(s, (0.3 * math.cos(a), 0.3 * math.sin(a), 0.14), (0.62 * math.cos(a + 0.12), 0.62 * math.sin(a + 0.12), 0.04), 0.11, 0.035, 6, "bark")
    # moss collar on one side
    for k in range(3):
        a = 4.0 + 0.5 * k
        s.pillow((0.31 * math.cos(a), 0.31 * math.sin(a), 0.1 + 0.03 * k), (0.2, 0.18, 0.1), "moss", seg=(1, 1, 1), round_=0.7, spin=a)
    pts = [(0.5 * math.cos(2 * math.pi * k / n), 0.5 * math.sin(2 * math.pi * k / n), 0.0) for k in range(n)]
    pts += [(0.33 * math.cos(2 * math.pi * k / n), 0.33 * math.sin(2 * math.pi * k / n), H) for k in range(n)]
    m.hulls.append(("stump", pts))
    m.anchors = {"interact": (0, 0, H)}
    m.walk = {"top": (0.0, 0.0, H, 0.55, 0.55)}
    return m


def build_boulder():
    m = Model("forest_boulder_moss", "prop")
    s = m.s
    sub = 3 if not DETAIL else 2
    cuts = []
    for k in range(9):       # the planes that break the blob into a rock
        a, e = 2 * math.pi * jit(k, 1), math.asin(2 * jit(k, 2) - 1) * 0.9
        n = (math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))
        cuts.append((n, 0.62 + 0.25 * jit(k, 3)))

    def deform(p):
        x, y, z = p
        for (nx, ny, nz), d in cuts:
            o = x * nx + y * ny + z * nz - d
            if o > 0:
                x, y, z = x - o * nx, y - o * ny, z - o * nz
        n = 1 + 0.07 * math.sin(x * 7.1 + z * 3.3) * math.sin(y * 6.3 + 1.1) + 0.05 * math.sin(z * 9.7 + y * 4.1)
        x, y, z = x * n, y * n, z * n
        z = max(z, -0.62)
        return (x * 0.98, y * 0.74, (z + 0.62) * 0.78)

    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    for v in bm.verts:
        v.co = Vector(deform(tuple(v.co)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        n = f.normal
        c = f.calc_center_median()
        mossy = n.z > 0.25 and (math.sin(c.x * 6.1 + 0.3) * math.sin(c.y * 5.3) + n.z * 1.1 > 0.30)
        f.material_index = sc.SLOT_LIST.index("moss" if mossy else "stone")
    mp = {v: s.bm.verts.new(v.co) for v in bm.verts}
    for f in bm.faces:
        nf = s.bm.faces.new([mp[v] for v in f.verts])
        nf.material_index = f.material_index
    bm.free()
    bm2 = bmesh.new()
    bmesh.ops.create_icosphere(bm2, subdivisions=2, radius=1.0)
    pts = [deform(tuple(v.co)) for v in bm2.verts]
    bm2.free()
    top = max(p[2] for p in pts)
    # moss cushions on the top face
    for k in range(5 if not DETAIL else 2):
        a = 2 * math.pi * jit(k, 8)
        rx, ry = 0.55 * jit(k, 9), 0.4 * jit(k, 10)
        px, py = rx * math.cos(a), ry * math.sin(a)
        zt = max((p[2] for p in pts if abs(p[0] - px) < 0.35 and abs(p[1] - py) < 0.3), default=top * 0.7)
        s.pillow((px, py, zt - 0.02), (0.6, 0.45, 0.24), "moss", seg=(2, 2, 2), round_=0.95, spin=a)
    m.hulls.append(("boulder", pts))
    m.anchors = {"interact": (0, 0, top)}
    m.walk = {"top": (0.0, 0.0, top * 0.85, 0.9, 0.7)}
    return m


def build_firewood():
    m = Model("chopped_firewood_pile", "prop")
    s = m.s
    rows, per = 6, 7
    pitch_x, pitch_z, ln = 0.205, 0.178, 0.46
    n = 8 if not DETAIL else 6
    top_z = 0.0
    for row in range(rows):
        cnt = per - (1 if row % 2 else 0)
        for k in range(cnt):
            r = 0.078 + 0.014 * jit(row, k)
            x = (k - (cnt - 1) / 2) * pitch_x + 0.01 * (jit(row, k, 1) - 0.5)
            z = r + row * pitch_z
            y = 0.02 * (jit(row, k, 2) - 0.5)
            cylx(s, (x, y, z), "y", r, ln + 0.05 * jit(row, k, 3), n, "bark", "plank", spin=jit(row, k, 4) * 3)
            top_z = max(top_z, z + r)
    hw = (per * pitch_x) / 2 + 0.04
    for sx in (-hw - 0.04, hw + 0.04):
        for sy in (-ln / 2 - 0.03, ln / 2 + 0.03):
            s.box(sx - 0.035, sx + 0.035, sy - 0.035, sy + 0.035, 0.0, top_z - 0.06, "bark")
    s.box(-hw - 0.07, hw + 0.07, -ln / 2 - 0.0, ln / 2 + 0.0, 0.0, 0.0 + 0.0001 * 0 + 0.012, "plank") if False else None
    for sy in (-ln / 2 - 0.03, ln / 2 + 0.03):
        s.box(-hw - 0.04, hw + 0.04, sy - 0.02, sy + 0.02, 0.2, 0.25, "plank")
    m.hull_box("pile", -hw - 0.07, hw + 0.07, -ln / 2 - 0.07, ln / 2 + 0.07, 0.0, top_z)
    m.anchors = {"interact": (0.0, -ln / 2 - 0.4, 0.5)}
    return m


def build_signpost():
    m = Model("wooden_trail_signpost", "prop")
    s = m.s
    s.box(-0.065, 0.065, -0.065, 0.065, 0.0, 2.12, "bark")
    s.hexa([(-0.085, -0.085, 2.12), (0.085, -0.085, 2.12), (0.085, 0.085, 2.12), (-0.085, 0.085, 2.12)],
           [(-0.03, -0.03, 2.2), (0.03, -0.03, 2.2), (0.03, 0.03, 2.2), (-0.03, 0.03, 2.2)], "bark")
    # two arrow boards pointing different ways
    def arrow(z, yaw, length, tag):
        tip = 0.17
        ca, sa = math.cos(yaw), math.sin(yaw)
        poly = [(0.0, -0.085), (length - tip, -0.085), (length, 0.0), (length - tip, 0.085), (0.0, 0.085)] if tag > 0 else \
               [(0.0, -0.085), (-(length - tip), -0.085), (-length, 0.0), (-(length - tip), 0.085), (0.0, 0.085)]
        ring = lambda dy: [((px * ca - dy * sa), (px * sa + dy * ca), z + py) for px, py in poly]
        s.loft([[(x, y + 0.0, zz) for x, y, zz in ring(0.073)], [(x, y, zz) for x, y, zz in ring(0.073 + 0.03)]], "plank") if False else None
        # board lies in the plane through the post's face: outline (u along the arm, z up), thickness 0.03 along the arm normal
        out = [(px, z + py) for px, py in poly]
        nrm = (-sa, ca)
        for o0, o1 in ((0.066, 0.096),):
            r0 = [(px * ca + nrm[0] * o0, px * sa + nrm[1] * o0, zz) for px, zz in out]
            r1 = [(px * ca + nrm[0] * o1, px * sa + nrm[1] * o1, zz) for px, zz in out]
            s.loft([r0, r1], "plank")
        # two cut grooves for the carved letters
        for g in (-0.025, 0.02):
            pa = (0.12, z + g)
            pb = (length - 0.2, z + g)
            s.box(0, 0, 0, 0, 0, 0, "plank") if False else None
    arrow(1.88, 0.0, 0.78, 1)
    arrow(1.60, math.pi * 0.62, 0.66, -1)
    arrow(1.36, math.pi * -0.45, 0.50, 1)
    # cairn footing
    for k, (a, rr_) in enumerate(((0.3, 0.17), (2.1, 0.15), (3.9, 0.16), (5.2, 0.13))):
        s.pillow((0.17 * math.cos(a), 0.17 * math.sin(a), 0.10), (rr_ * 2, rr_ * 1.7, 0.17), "stone", seg=((1, 1, 1) if DETAIL else (2, 2, 1))[0:3], round_=0.6, spin=a)
    m.hull_box("post", -0.075, 0.075, -0.075, 0.075, 0.0, 2.2)
    m.hull_box("cairn", -0.3, 0.3, -0.3, 0.3, 0.0, 0.14)
    m.anchors = {"interact": (0.0, -0.3, 1.5)}
    return m


BUILDERS = {"cabin_hunter": build_hunter, "cabin_ranger": build_ranger, "fallen_mossy_log": build_log,
            "cut_tree_stump": build_stump, "forest_boulder_moss": build_boulder,
            "chopped_firewood_pile": build_firewood, "wooden_trail_signpost": build_signpost}
NICE = {"cabin_hunter": "Hunter's log cabin", "cabin_ranger": "Ranger's board cabin", "fallen_mossy_log": "Fallen mossy log (vaultable)",
        "cut_tree_stump": "Cut tree stump", "forest_boulder_moss": "Mossy forest boulder",
        "chopped_firewood_pile": "Chopped firewood pile", "wooden_trail_signpost": "Wooden trail signpost"}


# ------------------------------------------------------------------ collision checks (pure Python)
def aabb(pts):
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def overlap(a, b):
    return all(a[0][i] < b[1][i] - 1e-6 and b[0][i] < a[1][i] - 1e-6 for i in range(3))


def walk_checks(m):
    """Sweep a 0.70 x 1.80 m player through the front door and 1.57 m wide lane; measure the clear doorway."""
    cfg = m.meta["cfg"]
    hy, t, fz, pd = cfg["hy"], cfg["wall_t"], cfg["fz"], cfg["porch_depth"]
    boxes = [(k, aabb(p)) for k, p in m.hulls]
    tops = cfg["tread_tops"]

    def surf(y):
        """Walkable top under the body's centre (the capsule climbs a riser of <= 0.20 m by itself; UE steps 0.45 m)."""
        if y > -hy - pd:
            return fz
        z = 0.0
        for y0, y1, zt in tops:
            if y0 <= y <= y1:
                z = max(z, zt)
        return z

    fails = []
    y = -hy - pd - 1.2
    cx = cfg["door_x"]
    while y <= 0.45:
        z0 = max(surf(y), surf(y + 0.25))
        # box swept: 0.70 wide through the doorway, 1.57 wide for the room lane
        inside = y - 0.35 >= -hy + t
        half = LANE_W / 2 if inside else 0.35
        body = ([cx - half, y - 0.35, z0 + 0.20], [cx + half, y + 0.35, z0 + 1.80])
        for k, b in boxes:
            if overlap(body, b):
                fails.append((round(y, 2), k))
        y += 0.05
    # clear doorway: nearest hull edges left / right of the door centre across the wall plane
    ym = -hy + t / 2
    zlo, zhi = fz + 0.05, fz + 1.9
    left, right = -1e9, 1e9
    for k, (lo, hi) in boxes:
        if lo[1] < ym < hi[1] and lo[2] < zhi and hi[2] > zlo:
            if hi[0] <= cx + 1e-6:
                left = max(left, hi[0])
            if lo[0] >= cx - 1e-6:
                right = min(right, lo[0])
    clear = right - left
    # headroom on the route: lowest hull underside above the route that the body would touch is covered by the sweep;
    # report the lowest underside over the lane
    under = [b[0][2] for k, b in boxes if k in ("post", "beam", "roof", "veranda_roof", "chimney") and b[0][0] <= cx <= b[1][0] and b[0][2] > fz]
    return {"sweep_fails": fails, "clear_door_width_m": round(clear, 3), "ok": not fails and clear >= DOOR_W - 1e-3,
            "lane_width_m": LANE_W, "player_box_m": [0.70, 1.80],
            "lowest_overhead_on_axis_m": round(min(under) - fz, 3) if under else None}


# ------------------------------------------------------------------ Blender: objects, export, build
def make_materials():
    out = {}
    for name, (g, rough, metal) in SLOTS.items():
        mt = bpy.data.materials.new(name)
        mt.use_nodes = True
        b = mt.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (g, g, g, 1.0)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        out[name] = mt
    return out


def finish_model(m, name, mats):
    bm = m.s.bm.copy()
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    ob = sc.finish(bm, name, mats, 1.0)
    bm.free()
    return ob


def build_one(mid, out):
    global DETAIL
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = make_materials()
    DETAIL = 0
    m = BUILDERS[mid]()
    lod0 = finish_model(m, mid, mats)
    DETAIL = 1
    lod1 = finish_model(BUILDERS[mid](), f"{mid}_lod1", mats)
    DETAIL = 0
    for o in (lod0, lod1):
        o.data.calc_loop_triangles()
    tris = [len(lod0.data.loop_triangles), len(lod1.data.loop_triangles)]
    lo, hi = sc.bounds(lod0)
    hulls = [sc.hull_object(f"UCX_{mid}_{i:02d}", pts) for i, (k, pts) in enumerate(m.hulls)]
    checks = [dict(name=h.name, kind=m.hulls[i][0], **sc.check_hull(h)) for i, h in enumerate(hulls)]
    empties = []
    for name, at in list(m.anchors.items()) + [(f"walk_{k}", w[:3]) for k, w in m.walk.items()]:
        e = bpy.data.objects.new(name, None)
        e.empty_display_size = 0.1
        e.location = at
        bpy.context.scene.collection.objects.link(e)
        empties.append(e)
    sc.export([lod0] + hulls + empties, out / f"{mid}.glb")
    sc.export([lod1], out / f"{mid}_lod1.glb")
    info = {"id": mid, "name": NICE[mid], "kind": m.kind, "slots": list(SLOTS), "lods": {"lod0": {"file": f"{mid}.glb", "triangles": tris[0]},
            "lod1": {"file": f"{mid}_lod1.glb", "triangles": tris[1]}},
            "size_m": [round(hi[i] - lo[i], 3) for i in range(3)], "min_z_m": round(lo[2], 4),
            "bounds_m": {"min": [round(v, 3) for v in lo], "max": [round(v, 3) for v in hi]},
            "hull_count": len(hulls), "hulls": checks,
            "anchors": {k: [round(c, 3) for c in v] for k, v in m.anchors.items()},
            "walkable": {k: {"centre_m": [round(c, 3) for c in w[:3]], "size_xy_m": [round(w[3], 2), round(w[4], 2)]} for k, w in m.walk.items()}}
    ok = {"grounded": abs(lo[2]) < 0.005, "hulls_convex_closed_outward": all(h["ok"] for h in checks), "lods_descend": tris[0] > tris[1]}
    if m.kind == "cabin":
        wc = walk_checks(m)
        info["door"] = {k: ([round(c, 3) for c in v] if isinstance(v, tuple) else v) for k, v in m.meta["door"].items()}
        info["door"]["doorway_unreal_cm"] = {"DoorWidth": round(DOOR_W * 100), "DoorHeight": round(DOOR_H * 100), "DoorThickness": 5}
        info["windows"] = [dict(name=w["name"], centre_m=[round(c, 3) for c in w["centre"]], outward_normal=w["normal"],
                                pane_size_cm=[round(w["size_m"][0] * 100), round(w["size_m"][1] * 100)]) for w in m.meta["windows"]]
        info["roof"] = m.meta["roof"]
        info["walk_check"] = wc
        ok["door_walk_clear"] = wc["ok"]
        ok["doorway_clear_ge_1_12"] = wc["clear_door_width_m"] >= DOOR_W - 1e-3
        ok["tris_le_20k"] = tris[0] <= 20000
    else:
        ok["tris_le_6k"] = tris[0] <= 6000
    info["pass"] = dict(ok, all=all(ok.values()))
    print(f"outskirts {mid}: LOD {tris[0]}/{tris[1]} tris, {len(hulls)} hulls, size {info['size_m']}, min z {info['min_z_m']}, "
          f"walk {info.get('walk_check', {}).get('ok', 'n/a')}, pass {info['pass']['all']}", flush=True)
    if not info["pass"]["all"]:
        print("  FAIL", {k: v for k, v in info["pass"].items() if not v}, [c for c in checks if not c["ok"]][:4],
              info.get("walk_check", {}).get("sweep_fails", [])[:6], flush=True)
    return info


# ------------------------------------------------------------------ pictures
def make_figure(loc=(0, 0, 0), yaw=0.0):
    """A plain 1.75 m mannequin for scale (feet at loc)."""
    bm = bmesh.new()
    def cone(c0, c1, r0, r1, n=8):
        a, b = Vector(c0), Vector(c1)
        d = (b - a).normalized()
        ref = Vector((0, 0, 1)) if abs(d.z) < 0.95 else Vector((1, 0, 0))
        u, v = d.cross(ref).normalized(), d.cross(d.cross(ref)).normalized()
        rings = [[bm.verts.new(p + (u * math.cos(2 * math.pi * k / n) + v * math.sin(2 * math.pi * k / n)) * r) for k in range(n)] for p, r in ((a, r0), (b, r1))]
        for k in range(n):
            j = (k + 1) % n
            bm.faces.new((rings[0][k], rings[0][j], rings[1][j], rings[1][k]))
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[1])
    for sx in (-0.1, 0.1):
        cone((sx, 0.03, 0.0), (sx, 0, 0.9), 0.055, 0.075)
        cone((sx, 0, 0.9), (sx, 0, 0.88), 0.0, 0.0) if False else None
    cone((0, 0, 0.88), (0, 0, 1.46), 0.19, 0.2, 10)
    for sx in (-0.26, 0.26):
        cone((sx, 0, 1.42), (sx, 0, 0.92), 0.05, 0.04)
    cone((0, 0, 1.46), (0, 0, 1.58), 0.07, 0.07)
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=8, radius=0.108, matrix=__import__("mathutils").Matrix.Translation((0, 0, 1.75 - 0.108)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("figure")
    bm.to_mesh(me)
    bm.free()
    mt = bpy.data.materials.new("figure")
    mt.use_nodes = True
    mt.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.62, 0.20, 0.07, 1)
    mt.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.7
    me.materials.append(mt)
    ob = bpy.data.objects.new("figure", me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (0, 0, yaw)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def import_model(mid, hulls=False, cut_x=None, no_roof=False, hide_mesh_flag=False):
    n0 = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT / f"{mid}.glb"))
    got = [o for o in bpy.data.objects if o not in n0]
    meshes = [o for o in got if o.type == "MESH" and not o.name.startswith("UCX_")]
    for o in got:
        if o.name.startswith("UCX_"):
            kinds = {h["name"]: h["kind"] for e in json.loads((OUT / "outskirts.json").read_text(encoding="utf-8")) if e["id"] == mid for h in e["hulls"]}
            if no_roof and kinds.get(o.name.split(".")[0]) in (("roof", "veranda_roof", "chimney") + (("floor", "porch", "beam") if hide_mesh_flag else ())):
                o.hide_render = True
            elif hulls:
                o.display_type = "WIRE"
                o.show_wire = True
                mt = bpy.data.materials.new("h")
                mt.use_nodes = True
                mt.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (1.0, 0.25, 0.1, 1)
                mt.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.30
                mt.surface_render_method = "BLENDED"
                o.data.materials.clear()
                o.data.materials.append(mt)
            else:
                o.hide_render = True
        elif o.type == "EMPTY":
            o.hide_render = True
    if cut_x is not None:
        bpy.context.view_layer.update()
        for o in meshes:
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=(cut_x, 0, 0), plane_no=(1, 0, 0),
                                   clear_outer=True)
            old = set(bm.faces)
            bnd = [e for e in bm.edges if e.is_boundary and all(abs(v.co.x - cut_x) < 1e-5 for v in e.verts)]
            if bnd:
                try:
                    bmesh.ops.holes_fill(bm, edges=bnd, sides=64)
                except Exception as ex:
                    print("cap fill failed", ex, flush=True)
            cap = None
            for f in bm.faces:
                if f not in old:
                    f.normal_update()
                    if f.normal.x < 0:
                        f.normal_flip()
                    f.material_index = len(o.data.materials)
            bm.to_mesh(o.data)
            bm.free()
            capm = bpy.data.materials.new("cap")
            capm.use_nodes = True
            capm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.78, 0.66, 0.45, 1)
            capm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
            o.data.materials.append(capm)
    return got, meshes


def frame_camera(sc_, pts, yaw, pitch, size, lens=70, ortho=None):
    from bpy_extras.object_utils import world_to_camera_view
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    centre = (lo + hi) / 2
    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    cam = bpy.data.objects.new("cam", cd)
    sc_.collection.objects.link(cam)
    sc_.camera = cam
    sc_.render.resolution_x, sc_.render.resolution_y = size
    ya, pi = math.radians(yaw), math.radians(pitch)
    away = Vector((math.sin(ya) * math.cos(pi), -math.cos(ya) * math.cos(pi), math.sin(pi)))
    if ortho:
        cd.type = "ORTHO"
    dist = 2.0
    for it in range(2000):
        cam.location = centre + away * (dist if not ortho else 30)
        cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
        if ortho:
            cd.ortho_scale = dist
        for _ in range(3):
            bpy.context.view_layer.update()
            uv = [world_to_camera_view(sc_, cam, p) for p in pts]
            us, vs = [p.x for p in uv], [p.y for p in uv]
            cd.shift_x += (min(us) + max(us)) / 2 - 0.5
            cd.shift_y += ((min(vs) + max(vs)) / 2 - 0.5) * size[1] / size[0]
        bpy.context.view_layer.update()
        uv = [world_to_camera_view(sc_, cam, p) for p in pts]
        us, vs = [p.x for p in uv], [p.y for p in uv]
        if max(us) - min(us) < 0.9 and max(vs) - min(vs) < 0.9:
            break
        dist *= 1.03
    return dist


def shoot(mids, path, size=(960, 720), yaw=38, pitch=19, hulls=False, cut_x=None, figure=None, offsets=None, ortho=None, lens=70, no_roof=False, hide_mesh=False):
    """mids: models in one picture (offsets = x shift each); figure: [(x, y, z, yaw)] mannequins."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc.studio()
    scn = bpy.context.scene
    allm = []
    for i, mid in enumerate(mids):
        got, meshes = import_model(mid, hulls=hulls, cut_x=cut_x, no_roof=no_roof, hide_mesh_flag=hide_mesh)
        dx = (offsets or [0.0] * len(mids))[i]
        for o in got:
            if o.parent is None:
                o.location.x += dx
        allm += meshes
        if hide_mesh:
            for o in meshes:
                o.hide_render = True
    for f in figure or []:
        allm.append(make_figure(f[:3], f[3] if len(f) > 3 else 0.0))
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in allm for c in o.bound_box]
    if hulls:
        pts += [o.matrix_world @ Vector(c) for o in bpy.data.objects if o.name.startswith("UCX_") for c in o.bound_box]
    d = frame_camera(scn, pts, yaw, pitch, size, lens=lens, ortho=ortho)
    scn.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print(f"rendered {mids} -> {path} (distance {d:.1f})", flush=True)


def render_all(info):
    TILES.mkdir(parents=True, exist_ok=True)
    for mid in ("cabin_hunter", "cabin_ranger"):
        i = info[mid]
        dz, dy = i["door"]["centre"][2], i["door"]["centre"][1]
        shoot([mid], TILES / f"{mid}_front.png", yaw=38, pitch=15)
        shoot([mid], TILES / f"{mid}_back.png", yaw=148, pitch=15)
        shoot([mid], TILES / f"{mid}_cut.png", yaw=64, pitch=14, cut_x=0.0, figure=[(0.0, dy, dz, 0.0)], lens=60)
        shoot([mid], TILES / f"{mid}_hulls.png", yaw=38, pitch=18, hulls=True, no_roof=True)
        shoot([mid], TILES / f"{mid}_plan.png", size=(960, 720), yaw=0, pitch=89, hulls=True, ortho=True, no_roof=True, hide_mesh=True)
        shoot([mid], TILES / f"{mid}_elev.png", size=(960, 720), yaw=0, pitch=0, hulls=True, ortho=True, no_roof=True,
              figure=[(0.0, dy, dz, 0.0)])
    props = ["fallen_mossy_log", "cut_tree_stump", "forest_boulder_moss", "chopped_firewood_pile", "wooden_trail_signpost"]
    for mid in props:
        sz = info[mid]["size_m"]
        shoot([mid], TILES / f"{mid}.png", yaw=(18 if mid == "wooden_trail_signpost" else 38), pitch=16,
              figure=[(sz[0] / 2 + 0.7, 0.2, 0.0, 1.0)], lens=60)
    shoot(props, TILES / "props_lineup.png", size=(1280, 540), yaw=18, pitch=10, offsets=[0.0, 3.4, 4.9, 6.7, 8.1],
          figure=[(1.8, 1.6, 0.0, 0.5)], lens=70)


# ------------------------------------------------------------------ sheet (plain Python)
def compose():
    from PIL import Image, ImageDraw, ImageFont
    info = {e["id"]: e for e in json.loads((OUT / "outskirts.json").read_text(encoding="utf-8"))}

    def font(sz):
        for p in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"):
            if Path(p).exists():
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    def sheet(items, title, sub, out_name):
        cols, rows, pad, hdr, lbl = 3, 2, 12, 64, 54
        ims = [Image.open(TILES / f).convert("RGB") for f, _, _ in items]
        tw, th = ims[0].size
        ims = [im.resize((tw, th)) for im in ims]
        W, H = cols * tw + (cols + 1) * pad, hdr + rows * (th + lbl) + (rows + 1) * pad
        cv = Image.new("RGB", (W, H), (16, 18, 22))
        d = ImageDraw.Draw(cv)
        d.text((pad, 10), title, fill=(235, 238, 242), font=font(22))
        d.text((pad, 40), sub, fill=(158, 166, 178), font=font(14))
        for i, ((f, nice, line), im) in enumerate(zip(items, ims)):
            r, c = divmod(i, cols)
            x, y = pad + c * (tw + pad), hdr + pad + r * (th + lbl + pad)
            cv.paste(im, (x, y))
            d.rectangle([x, y + th, x + tw, y + th + lbl], fill=(24, 28, 34))
            d.text((x + 10, y + th + 6), nice, fill=(228, 232, 238), font=font(17))
            d.text((x + 10, y + th + 30), line, fill=(160, 170, 184), font=font(14))
        GATED.mkdir(parents=True, exist_ok=True)
        cv.save(GATED / out_name)
        print("SHEET", GATED / out_name)

    def cab_line(mid, what):
        i = info[mid]
        return f"{what} · {i['lods']['lod0']['triangles']} tris (LOD1 {i['lods']['lod1']['triangles']}) · {i['hull_count']} hulls · {i['size_m'][0]:.1f} x {i['size_m'][1]:.1f} x {i['size_m'][2]:.1f} m"
    items = []
    for mid in ("cabin_hunter", "cabin_ranger"):
        nm = NICE[mid]
        items += [(f"{mid}_front.png", f"{nm}: 3/4 front", cab_line(mid, "porch, steps, door, shuttered windows")),
                  (f"{mid}_back.png", f"{nm}: back", cab_line(mid, "back wall, chimney / stovepipe, roof")),
                  (f"{mid}_cut.png", f"{nm}: cut-away at the door + 1.75 m figure",
                   f"doorway {DOOR_W:.2f} x {DOOR_H:.2f} m clear {info[mid]['walk_check']['clear_door_width_m']:.2f} m · {LANE_W} m lane · room for lootable furniture")]
    sheet(items, "Make Alive · P146 Outskirts cabins in the woods (wave 1 · grey, UCX_ hulls, empty door + window openings)",
          "Top: hunter's round-log cabin. Bottom: ranger's board-and-batten cabin. Cut-away at the door's centre plane, 1.75 m figure standing in the doorway.",
          "outskirts_cabins_3x2.png")
    items = []
    for mid in ("cabin_hunter", "cabin_ranger"):
        nm = NICE[mid]
        w = info[mid]["walk_check"]
        items += [(f"{mid}_hulls.png", f"{nm}: collision hulls", f"{info[mid]['hull_count']} convex hulls, all closed + outward-wound: "
                   f"{'PASS' if all(h['ok'] for h in info[mid]['hulls']) else 'FAIL'}"),
                  (f"{mid}_plan.png", f"{nm}: plan of hulls", f"walls = piers / sills / lintels round {len(info[mid]['windows'])} windows + 1 doorway"),
                  (f"{mid}_elev.png", f"{nm}: front, doorway + 1.75 m figure", f"0.70 x 1.80 m player swept {'with no hit' if w['ok'] else 'HIT'} · doorway {w['clear_door_width_m']:.2f} m")]
    sheet(items, "Make Alive · P146 Outskirts cabin collision (UCX_ hulls in orange)",
          "Hull wire over the model (roof hulls hidden), the hull plan from above, and the front elevation with a 1.75 m figure beside the doorway.", "outskirts_hulls_3x2.png")
    pr = ["fallen_mossy_log", "cut_tree_stump", "forest_boulder_moss", "chopped_firewood_pile", "wooden_trail_signpost"]
    items = []
    for mid in pr:
        i = info[mid]
        items.append((f"{mid}.png", NICE[mid], f"{i['size_m'][0]:.2f} x {i['size_m'][1]:.2f} x {i['size_m'][2]:.2f} m · {i['lods']['lod0']['triangles']} tris (LOD1 {i['lods']['lod1']['triangles']}) · {i['hull_count']} hulls"))
    items.append(("props_lineup.png", "All five, with the same 1.75 m figure", "the kit at one scale"))
    sheet(items, "Make Alive · P146 Forest-floor props (wave 1 · grey, UCX_ hulls)", "Orange 1.75 m figure beside each prop for scale.", "outskirts_props_3x2.png")


# ------------------------------------------------------------------ entry
def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    mode = a[0]
    only = None
    if "--only" in a:
        only = a[a.index("--only") + 1].split(",")
    OUT.mkdir(parents=True, exist_ok=True)
    info_path = OUT / "outskirts.json"
    info = {}
    if info_path.exists():
        info = {e["id"]: e for e in json.loads(info_path.read_text(encoding="utf-8"))}
    if mode == "build":
        for mid in [i for i in BUILDERS if not only or i in only]:
            t = time.time()
            info[mid] = build_one(mid, OUT)
            print(f"outskirts {mid} done in {time.time() - t:.1f}s", flush=True)
        info_path.write_text(json.dumps([info[k] for k in BUILDERS if k in info], indent=1) + "\n", encoding="utf-8", newline="\n")
    elif mode == "render":
        render_all(info)


if __name__ == "__main__":
    if bpy is None:
        if len(sys.argv) > 1 and sys.argv[1] == "compose":
            compose()
        else:
            print(__doc__)
    else:
        main()
