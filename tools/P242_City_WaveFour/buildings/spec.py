"""Categories, lots and building specs (S007). Plain Python, no bpy.

make_spec(seed, use=None, size=None, sector=None, corner=None) -> one building, in the format of
library/references/buildings_contract.md. make_block(seed, count, ...) -> lots along one street.
Same arguments, same result.

WHAT EACH CATEGORY DOES

Size (how big; every sector keeps these floor counts)
  size  floors      building front x depth, about   stair core   what it is
   1    1-2         6.5-12.5 x 8.5-13 m             2.4 x 4.6+   house, kiosk, small shed
   2    3           8-15 x 9.5-15.5 m               2.4 x 4.6+   small walk-up
   3    4-5         11-17 x 12-17 m                 2.6 x 4.6+   walk-up (reference 1)
   4    6-8         15-24 x 13-19 m                 3.0 x 4.6+   slab block (reference 2)
   5    9 and up    18-28 x 17-26 m                 4.8 x 5.5+   tower, setback penthouse (reference 3)

Sector (where; changes the lot, the storey heights, the shapes, the roof and the look)
  sector      front x depth  gap   apron  storeys, ground / upper     shapes                    look
  old_town    x0.95 x1.05    1.5   2.0    3.2-4.2 / 3.0-3.4 m         rect L U T chamfer court  reference 1: brick, render or
              brick/stone, cornices, quoins, sash and arched windows, fire escapes, water tanks, shutters, hanging signs
  centre      x1.10 x1.05    3.0   3.5    3.4-5.0 / 3.3-3.8 m         rect chamfer cut U court  reference 3: stone and render,
              pilasters; tall offices are glass curtain wall on a brick or stone base
  modern      x1.20 x0.92    4.0   3.0    3.1-4.2 / 3.0-3.2 m         rect L T U cut court      reference 2: panels with brick
              end walls, regular recessed or hung balconies, wide bays, flat roofs with a hatch
  suburb      x0.95 x0.95    3.0   2.0    2.9-3.8 / 2.9-3.1 m         rect L T U                houses with hip roofs, front
              gardens, garages, shutters
  industrial  x1.35 x1.25    5.0   2.5    3.8-6.0 / 3.6-4.5 m         rect L U T cut            sheds and lofts: brick, metal
              sheet, steel grid windows, loading doors, ducts
  gap   = the least distance between two neighbouring footprints (never under 1.5 m)
  apron = the pavement strip kept free along every street edge of the lot

Use (what for)
  commercial  shopfront, shutters, lobby or loading doors below; tall ground floor; signs; offices above
  mixed       shops below (tall ground floor, awnings, signs), homes above; always 2 floors or more
  residential a door with steps, a house door or a lobby; lower ground floor; balconies where the sector has them

Roofs: hip (suburb houses, some small old houses and sheds; rect and L only), parapet, parapet_rail, setback (size 5:
a penthouse set back from the edges, given in roof.penthouse, on top of the last floor).

ADDED TO THE CONTRACT'S SPEC (a reader may ignore any of them)
  shape            rect | L | U | T | chamfer | cut | court (a courtyard reached by a back passage)
  corner           None | "left" | "right": which side of the lot has the second street
  lot.apron        pavement width in metres; lot.street_sides: ["front"] plus "left" or "right"
  roof.pitch, roof.eave        hip roofs (degrees, metres of overhang)
  roof.penthouse   {"footprint": [[x, y] x4], "h": metres} on setback roofs; it covers the stair core
  style (see _style): wall, wall_alt, base {wall, floors} or None, cornice, string_courses, quoins, pilasters,
    bay_w, window, window_accent, window_ground, window_side, window_small, window_families, shutters,
    door, shopfront, ground, awnings, sign, balcony, balcony_edges, balcony_rhythm, fire_escapes,
    fire_escape_edges, drain_pipes (count), ac_units (0-1 share of windows), roof_clutter, end_edges
    (end walls: wall_alt, few windows), party_edges (under 1 m from the lot line), edge_clear (free metres
    in front of every edge, up to the lot line or the building's own next wall).

Window family names: sash_1x1 sash_2x2 casement arched segmental pivot ribbon curtain shuttered barred
industrial_grid bathroom. Door family names: panel_single panel_double shop_glazed shopfront_transom
roll_shutter garage recessed_steps french (openings.py adds service, stoop, portal, lobby). style.door is a
wish for the main street door; openings.py may vary it within its kind.
Wall: brick render stone panel siding corrugated curtain. Cornice: dentil heavy stepped simple slab eaves none.
Balcony: none juliet hung recessed. Ground: shopfront shutters stoop house garage lobby arcade loading.
"""
import json
import math
import random
import sys

SECTORS = ("old_town", "centre", "modern", "suburb", "industrial")
USES = ("commercial", "residential", "mixed")
SIZES = (1, 2, 3, 4, 5)
SHAPES = ("rect", "L", "U", "T", "chamfer", "cut", "court")
ROOFS = ("parapet", "parapet_rail", "hip", "setback")
MIN_GAP = 1.5
CORE_MIN_W = 2.4
CORE_MIN_D = 4.6

CATEGORIES = {
    "size": {
        1: {"floors": (1, 2), "front": (6.5, 12.5), "depth": (8.5, 13.0), "core_w": (2.4, 2.6), "street_clear": 2.5,
            "shapes": {"rect": 5, "L": 3, "chamfer": 1}},
        2: {"floors": (3, 3), "front": (8.0, 15.0), "depth": (9.5, 15.5), "core_w": (2.4, 2.8), "street_clear": 2.5,
            "shapes": {"rect": 4, "L": 3, "T": 2, "chamfer": 2, "cut": 1.5, "U": 1}},
        3: {"floors": (4, 5), "front": (11.0, 17.0), "depth": (11.5, 17.0), "core_w": (2.6, 3.0), "street_clear": 3.0,
            "shapes": {"rect": 3, "L": 3, "U": 2.5, "T": 2, "chamfer": 2.5, "cut": 1.5, "court": 0.7}},
        4: {"floors": (6, 8), "front": (15.0, 24.0), "depth": (13.0, 19.0), "core_w": (3.0, 4.2), "street_clear": 3.0,
            "shapes": {"rect": 3, "L": 2, "U": 2.5, "T": 2, "chamfer": 2, "cut": 2, "court": 2}},
        5: {"floors": (9, 18), "front": (18.0, 28.0), "depth": (17.0, 26.0), "core_w": (4.8, 6.5), "street_clear": 3.5,
            "shapes": {"rect": 4, "chamfer": 3, "cut": 3, "T": 1.5, "U": 1, "court": 0.5}},
    },
    "sector": {
        "old_town": {
            "front_mul": 0.95, "depth_mul": 1.05, "gap": 1.5, "apron": 2.0,
            "ground_shop": (3.6, 4.2), "ground_home": (3.2, 3.6), "floor_h": (3.0, 3.4), "wall_t": (0.35, 0.45),
            "side_extra": (0.0, 0.7), "back": (1.5, 4.0), "garden": (0.0, 0.0), "tower_floors": (9, 10),
            "shapes": {"rect": 1.0, "L": 1.2, "U": 1.0, "T": 0.4, "chamfer": 1.4, "court": 1.2},
            "sizes": {1: 1.0, 2: 3.0, 3: 5.0, 4: 1.0, 5: 0.2},
            "uses": {"residential": 3.0, "mixed": 5.0, "commercial": 2.0},
        },
        "centre": {
            "front_mul": 1.10, "depth_mul": 1.05, "gap": 3.0, "apron": 3.5,
            "ground_shop": (4.2, 5.0), "ground_home": (3.4, 3.9), "floor_h": (3.3, 3.8), "wall_t": (0.30, 0.35),
            "side_extra": (0.0, 1.0), "back": (1.5, 3.0), "garden": (0.0, 0.0), "tower_floors": (10, 18),
            "shapes": {"rect": 1.3, "chamfer": 1.4, "cut": 1.0, "U": 0.5, "T": 0.4, "court": 0.8},
            "sizes": {1: 0.5, 2: 1.0, 3: 3.0, 4: 3.0, 5: 3.0},
            "uses": {"commercial": 5.0, "mixed": 3.0, "residential": 2.0},
        },
        "modern": {
            "front_mul": 1.20, "depth_mul": 0.92, "gap": 4.0, "apron": 3.0,
            "ground_shop": (3.5, 4.2), "ground_home": (3.1, 3.5), "floor_h": (3.0, 3.2), "wall_t": (0.28, 0.32),
            "side_extra": (0.0, 1.5), "back": (2.0, 5.0), "garden": (0.0, 1.0), "tower_floors": (9, 16),
            "shapes": {"rect": 1.4, "L": 1.0, "T": 1.0, "U": 0.8, "cut": 1.0, "court": 0.6},
            "sizes": {1: 0.5, 2: 1.0, 3: 2.0, 4: 4.0, 5: 2.0},
            "uses": {"residential": 5.0, "mixed": 3.0, "commercial": 2.0},
        },
        "suburb": {
            "front_mul": 0.95, "depth_mul": 0.95, "gap": 3.0, "apron": 2.0,
            "ground_shop": (3.4, 3.8), "ground_home": (2.95, 3.2), "floor_h": (2.9, 3.05), "wall_t": (0.25, 0.30),
            "side_extra": (0.2, 2.0), "back": (3.0, 6.0), "garden": (0.5, 3.0), "tower_floors": (9, 11),
            "shapes": {"rect": 1.2, "L": 1.5, "T": 1.0, "U": 0.4},
            "sizes": {1: 6.0, 2: 3.0, 3: 1.0, 4: 0.3, 5: 0.1},
            "uses": {"residential": 7.0, "mixed": 1.5, "commercial": 1.5},
        },
        "industrial": {
            "front_mul": 1.35, "depth_mul": 1.25, "gap": 5.0, "apron": 2.5,
            "ground_shop": (4.5, 6.0), "ground_home": (3.8, 4.5), "floor_h": (3.6, 4.5), "wall_t": (0.35, 0.40),
            "side_extra": (0.0, 2.0), "back": (2.5, 5.0), "garden": (0.0, 0.0), "tower_floors": (9, 10),
            "shapes": {"rect": 1.6, "L": 0.9, "U": 0.8, "T": 0.4, "cut": 0.3},
            "sizes": {1: 3.0, 2: 4.0, 3: 2.0, 4: 0.5, 5: 0.2},
            "uses": {"commercial": 7.0, "mixed": 2.0, "residential": 1.0},
        },
    },
    "use": {
        "commercial": {"shop_floor": True, "min_floors": 1},
        "residential": {"shop_floor": False, "min_floors": 1},
        "mixed": {"shop_floor": True, "min_floors": 2},
    },
}


# ---------------------------------------------------------------- small helpers

def _r(v: float) -> float:
    return round(float(v), 2) + 0.0


def _u(rng: random.Random, span) -> float:
    return _r(rng.uniform(span[0], span[1]))


_PLASTIC = 1.2207440846057595  # x^4 = x + 1: the steps of an even three-way spread


def _spread(seed: int, axis: int) -> float:
    """0-1, spread evenly: any two seeds a few hundred apart differ clearly on at least one of the three axes."""
    return (0.5 + seed * _PLASTIC ** -(axis + 1)) % 1.0


def _span(q: float, lo: float, hi: float, least: float = 0.0) -> float:
    """A size between lo and hi, never under least (the range moves up rather than piling up there)."""
    lo = max(lo, least)
    return lo + q * (max(hi, lo + 3.0) - lo)


def _pick(rng: random.Random, weights: dict):
    keys = [k for k, w in weights.items() if w > 0]
    return rng.choices(keys, [weights[k] for k in keys])[0]


def floor_range(size: int, sector: str) -> tuple[int, int]:
    if size == 5:
        return CATEGORIES["sector"][sector]["tower_floors"]
    return CATEGORIES["size"][size]["floors"]


def floor_base(spec: dict, floor: int) -> float:
    return 0.0 if floor == 0 else spec["ground_h"] + (floor - 1) * spec["floor_h"]


def height(spec: dict) -> float:
    """Top of the last floor (the roof slab), without parapet, hip or penthouse."""
    return spec["ground_h"] + (spec["floors"] - 1) * spec["floor_h"]


def top_height(spec: dict) -> float:
    """The highest point of the building itself: parapet, hip ridge or penthouse roof."""
    roof = spec["roof"]
    if spec.get("tower"):                                      # P370: with its crown
        import tall
        return tall.top_height(spec)
    if roof["kind"] in ("hip", "gable"):
        xs, ys = [p[0] for p in spec["footprint"]], [p[1] for p in spec["footprint"]]
        if roof.get("ridge") == "x":
            xs = [0.0, 1e6]
        elif roof.get("ridge") == "y":
            ys = [0.0, 1e6]
        run = min(max(xs) - min(xs), max(ys) - min(ys)) / 2
        return height(spec) + math.tan(math.radians(roof["pitch"])) * run
    return height(spec) + roof.get("penthouse", {}).get("h", roof["parapet_h"])


def stair_depth_needed(storey: float) -> float:
    """Core depth for a two-flight stair: rise 0.18, run 0.28, two 1.2 m landings."""
    risers = math.ceil(storey / 0.18 - 1e-9)
    per_flight = math.ceil(risers / 2)
    return math.ceil((0.28 * (per_flight - 1) + 2.4) * 10 - 1e-6) / 10


def edges_of(poly):
    return [(tuple(poly[i]), tuple(poly[(i + 1) % len(poly)])) for i in range(len(poly))]


def outward(a, b) -> tuple[float, float]:
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy)
    return (dy / n, -dx / n)


def area(poly) -> float:
    """Positive when counter-clockwise."""
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in edges_of(poly)) / 2


def point_segment(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy or 1.0)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def segments_cross(a, b, c, d) -> bool:
    def side(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return 0 if abs(v) < 1e-9 else (1 if v > 0 else -1)

    def within(p, q, r):
        return (min(p[0], q[0]) - 1e-9 <= r[0] <= max(p[0], q[0]) + 1e-9
                and min(p[1], q[1]) - 1e-9 <= r[1] <= max(p[1], q[1]) + 1e-9)

    s1, s2, s3, s4 = side(a, b, c), side(a, b, d), side(c, d, a), side(c, d, b)
    if s1 * s2 < 0 and s3 * s4 < 0:
        return True
    return ((s1 == 0 and within(a, b, c)) or (s2 == 0 and within(a, b, d))
            or (s3 == 0 and within(c, d, a)) or (s4 == 0 and within(c, d, b)))


def segment_distance(a, b, c, d) -> float:
    if segments_cross(a, b, c, d):
        return 0.0
    return min(point_segment(a, c, d), point_segment(b, c, d), point_segment(c, a, b), point_segment(d, a, b))


def inside(p, poly) -> bool:
    hit = False
    for a, b in edges_of(poly):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            hit = not hit
    return hit


def rect_points(x, y, w, d):
    return [(x, y), (x + w, y), (x + w, y + d), (x, y + d)]


def rect_clearance(rect, poly, only=None) -> float:
    """Least distance from a rectangle (x, y, w, d) to the polygon's edges; -1 when it is not inside."""
    pts = rect_points(*rect)
    cx, cy = rect[0] + rect[2] / 2, rect[1] + rect[3] / 2
    if not inside((cx, cy), poly):
        return -1.0
    edges = edges_of(poly)
    for a, b in edges:
        if rect[0] + 1e-6 < a[0] < rect[0] + rect[2] - 1e-6 and rect[1] + 1e-6 < a[1] < rect[1] + rect[3] - 1e-6:
            return -1.0
    wanted = range(len(edges)) if only is None else only
    best = math.inf
    for i in wanted:
        a, b = edges[i]
        for c, d in edges_of(pts):
            best = min(best, segment_distance(a, b, c, d))
    return best


def world_points(spec: dict, pts):
    """Lot-space points moved into the world by the spec's placement."""
    p = spec["placement"]
    c, s = math.cos(math.radians(p["rot"])), math.sin(math.radians(p["rot"]))
    return [(p["x"] + x * c - y * s, p["y"] + x * s + y * c) for x, y in pts]


def world_footprint(spec: dict):
    return world_points(spec, spec["footprint"])


def footprint_distance(a: dict, b: dict) -> float:
    """Least distance between two buildings' footprints in the world; 0 when they touch or overlap."""
    pa, pb = world_footprint(a), world_footprint(b)
    if inside(pa[0], pb) or inside(pb[0], pa):
        return 0.0
    return min(segment_distance(p, q, r, s) for p, q in edges_of(pa) for r, s in edges_of(pb))


# ---------------------------------------------------------------- footprints

def _shape(name, rng, x0, y0, x1, y1, corner):
    """Points counter-clockwise, edge 0 the main street front; None when the shape does not fit."""
    bw, bd = x1 - x0, y1 - y0
    if name == "rect":
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    elif name == "L":
        if bw < 7.0 or bd < 8.0:
            return None
        nw = max(2.2, min(bw - 4.2, bw * rng.uniform(0.3, 0.55)))
        nd = max(2.2, min(bd - 4.5, bd * rng.uniform(0.28, 0.5)))
        notch = {"left": "right", "right": "left"}.get(corner) or rng.choice(("left", "right"))
        if notch == "right":
            pts = [(x0, y0), (x1, y0), (x1, y1 - nd), (x1 - nw, y1 - nd), (x1 - nw, y1), (x0, y1)]
        else:
            pts = [(x0, y0), (x1, y0), (x1, y1), (x0 + nw, y1), (x0 + nw, y1 - nd), (x0, y1 - nd)]

    elif name == "U":
        if bw < 11.0 or bd < 10.0:
            return None
        arm = max(4.0, min((bw - 3.0) / 2, bw * rng.uniform(0.24, 0.34)))
        nd = max(2.5, min(bd - 6.0, bd * rng.uniform(0.3, 0.5)))
        pts = [(x0, y0), (x1, y0), (x1, y1), (x1 - arm, y1), (x1 - arm, y1 - nd), (x0 + arm, y1 - nd),
               (x0 + arm, y1), (x0, y1)]

    elif name == "T":
        if bw < 9.5 or bd < 10.0:
            return None
        nw = max(1.8, min((bw - 4.5) / 2, bw * rng.uniform(0.18, 0.28)))
        if corner is None and rng.random() < 0.5:
            # a middle bay that steps out toward the street
            nd = rng.uniform(1.2, 2.4)
            pts = [(x0 + nw, y0), (x1 - nw, y0), (x1 - nw, y0 + nd), (x1, y0 + nd), (x1, y1), (x0, y1),
                   (x0, y0 + nd), (x0 + nw, y0 + nd)]
        elif corner is None:
            # a rear wing in the middle
            nd = max(2.5, min(bd - 6.0, bd * rng.uniform(0.28, 0.45)))
            pts = [(x0, y0), (x1, y0), (x1, y1 - nd), (x1 - nw, y1 - nd), (x1 - nw, y1), (x0 + nw, y1),
                   (x0 + nw, y1 - nd), (x0, y1 - nd)]
        else:
            return None

    elif name == "chamfer":
        c = min(rng.uniform(1.8, 3.6), 0.28 * min(bw, bd))
        if c < 1.4:
            return None
        which = corner or rng.choice(("both", "both", "left", "right"))
        if which == "both":
            pts = [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1), (x0, y1), (x0, y0 + c)]
        elif which == "left":
            pts = [(x0 + c, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0 + c)]
        else:
            pts = [(x0, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1), (x0, y1)]

    elif name == "cut":
        if bw < 9.0 or bd < 9.0:
            return None
        s = min(rng.uniform(1.3, 2.6), 0.2 * min(bw, bd))
        fl, fr, br, bl = rng.choice(((1, 1, 1, 1), (1, 1, 0, 0), (0, 0, 1, 1), (1, 1, 1, 1)))
        if corner == "left":
            fl, fr = 1, 0
        elif corner == "right":
            fl, fr = 0, 1
        pts = [(x0 + s, y0) if fl else (x0, y0)]
        pts += [(x1 - s, y0), (x1 - s, y0 + s), (x1, y0 + s)] if fr else [(x1, y0)]
        pts += [(x1, y1 - s), (x1 - s, y1 - s), (x1 - s, y1)] if br else [(x1, y1)]
        pts += [(x0 + s, y1), (x0 + s, y1 - s), (x0, y1 - s)] if bl else [(x0, y1)]
        if fl:
            pts += [(x0, y0 + s), (x0 + s, y0 + s)]

    elif name == "court":
        if bw < 16.0 or bd < 17.0:
            return None
        arm = min(rng.uniform(4.8, 6.2), (bw - 5.0) / 2)
        front = min(rng.uniform(6.0, 7.5), bd - 11.0)
        back = rng.uniform(4.5, 5.5)
        passage = rng.uniform(2.4, 3.2)
        cx0, cx1, cy0, cy1 = x0 + arm, x1 - arm, y0 + front, y1 - back
        if cy1 - cy0 < 4.5 or cx1 - cx0 < 5.0:
            return None
        px0 = (cx0 + cx1 - passage) / 2
        px1 = px0 + passage
        pts = [(x0, y0), (x1, y0), (x1, y1), (px1, y1), (px1, cy1), (cx1, cy1), (cx1, cy0), (cx0, cy0),
               (cx0, cy1), (px0, cy1), (px0, y1), (x0, y1)]
    else:
        raise ValueError(name)
    return [[_r(x), _r(y)] for x, y in pts]


def _street_edges(poly, corner) -> list[int]:
    """Front-facing edges near the front building line, and on a corner lot those facing the side street."""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    out = []
    for i, (a, b) in enumerate(edges_of(poly)):
        nx, ny = outward(a, b)
        front = ny < -0.5 and min(a[1], b[1]) <= min(ys) + 3.0
        side = ((corner == "left" and nx < -0.5 and min(a[0], b[0]) <= min(xs) + 3.0)
                or (corner == "right" and nx > 0.5 and max(a[0], b[0]) >= max(xs) - 3.0))
        if front or side:
            out.append(i)
    return out


def _core(rng, poly, street, size, cw, cd, wall_t, clear):
    """The stair core: inside the inner face of the walls, away from every street wall."""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    groups: dict[str, list] = {}
    for i, (a, b) in enumerate(edges_of(poly)):
        if i in street:
            continue
        dx, dy = b[0] - a[0], b[1] - a[1]
        if abs(dy) < 1e-6:
            lo, hi = sorted((a[0], b[0]))
            y = a[1] + wall_t if dx > 0 else a[1] - wall_t - cd
            kind = "back" if dx < 0 else "inner"
            for pos, x in (("end", lo + wall_t), ("end", hi - wall_t - cw), ("mid", (lo + hi - cw) / 2)):
                groups.setdefault(f"{kind}_{pos}", []).append((_r(x), _r(y), cw, cd))
        elif abs(dx) < 1e-6:
            lo, hi = sorted((a[1], b[1]))
            x = a[0] + wall_t if dy < 0 else a[0] - wall_t - cw
            for pos, y in (("end", hi - wall_t - cd), ("mid", (lo + hi - cd) / 2)):
                groups.setdefault(f"side_{pos}", []).append((_r(x), _r(y), cw, cd))
    cx = (min(xs) + max(xs) - cw) / 2
    for f in (0.5, 0.6, 0.7, 0.4):
        groups.setdefault("centre", []).append((_r(cx), _r(min(ys) + (max(ys) - min(ys)) * f - cd / 2), cw, cd))

    if size == 5:
        order = ("centre", "back_mid", "side_mid", "back_end", "side_end", "inner_mid", "inner_end")
    elif size == 4:
        order = ("back_mid", "back_end", "centre", "side_mid", "side_end", "inner_mid", "inner_end")
    else:
        order = ("back_end", "back_mid", "side_end", "side_mid", "centre", "inner_mid", "inner_end")
    for name in order:
        good = [c for c in groups.get(name, [])
                if rect_clearance(c, poly) >= wall_t - 0.006 and rect_clearance(c, poly, street) >= clear - 0.006]
        if good:
            x, y, w, d = good[0] if name == "centre" else rng.choice(good)
            return {"x": x, "y": y, "w": w, "d": d}
    return None


def _penthouse(rng, poly, core, floor_h):
    """A rectangle round the stair core, grown until it is a few metres back from the roof edge."""
    rect = [core["x"], core["y"], core["w"], core["d"]]
    want = rng.uniform(3.0, 4.8)
    inset = [min(want, rect_clearance(tuple(rect), poly, (i,))) for i in range(len(poly))]
    limit_w = core["w"] + rng.uniform(5.0, 12.0)
    limit_d = core["d"] + rng.uniform(4.0, 9.0)
    grew = True
    while grew:
        grew = False
        for dx, dy, dw, dd in ((-0.25, 0, 0.25, 0), (0, 0, 0.25, 0), (0, -0.25, 0, 0.25), (0, 0, 0, 0.25)):
            cand = [rect[0] + dx, rect[1] + dy, rect[2] + dw, rect[3] + dd]
            if cand[2] <= limit_w and cand[3] <= limit_d and all(
                    rect_clearance(tuple(cand), poly, (i,)) >= v - 1e-6 for i, v in enumerate(inset)):
                rect, grew = cand, True
    pts = [[_r(x), _r(y)] for x, y in rect_points(*rect)]
    return {"footprint": pts, "h": _r(max(3.0, floor_h))}


# ---------------------------------------------------------------- the look

def edge_clearances(spec: dict) -> list[float]:
    """Free metres straight out from every footprint edge, to the lot line or another wall of the building."""
    w, d = spec["lot"]["w"], spec["lot"]["d"]
    poly = spec["footprint"]
    walls = edges_of(poly)
    lot = edges_of([(0, 0), (w, 0), (w, d), (0, d)])
    out = []
    for i, (a, b) in enumerate(walls):
        nx, ny = outward(a, b)
        best = 99.0
        for t in (0.04, 0.25, 0.5, 0.75, 0.96):
            px, py = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            for j, (c, e) in enumerate(lot + walls):
                if j == len(lot) + i:
                    continue
                ex, ey = e[0] - c[0], e[1] - c[1]
                den = nx * ey - ny * ex
                if abs(den) < 1e-9:
                    continue
                dist = ((c[0] - px) * ey - (c[1] - py) * ex) / den
                u = ((c[0] - px) * ny - (c[1] - py) * nx) / den
                if dist > 1e-6 and -1e-9 <= u <= 1 + 1e-9:
                    best = min(best, dist)
        out.append(_r(best))
    return out


def _style(spec: dict) -> dict:
    """The facade choices, from the seed, the category and the footprint (rerun when the lot changes)."""
    rng = random.Random(f"style:{spec['seed']}")
    sector, use, size = spec["sector"], spec["use"], spec["size"]
    shop = CATEGORIES["use"][use]["shop_floor"]
    homes = use in ("residential", "mixed")
    tall = size >= 4
    poly = spec["footprint"]
    street = spec["street_edges"]
    clear = edge_clearances(spec)
    lengths = [math.dist(a, b) for a, b in edges_of(poly)]

    s = {"wall_alt": "render", "base": None, "string_courses": False, "quoins": False, "pilasters": False,
         "shutters": False, "shopfront": None, "awnings": False, "sign": "none", "balcony": "none",
         "balcony_rhythm": "all", "fire_escapes": False, "window_small": "bathroom"}
    loft = False

    if sector == "old_town":
        loft = use == "commercial" and size >= 2 and rng.random() < 0.45
        s["wall"] = _pick(rng, {"brick": 4, "render": 3, "stone": 2})
        s["wall_alt"] = "render" if s["wall"] == "brick" else "brick"
        s["cornice"] = rng.choice(("dentil", "heavy", "stepped", "dentil"))
        s["string_courses"] = rng.random() < 0.8
        s["quoins"] = not loft and rng.random() < 0.55
        s["pilasters"] = loft or (not s["quoins"] and rng.random() < 0.3)
        s["bay_w"] = _u(rng, (2.9, 3.6) if loft else (2.2, 2.9))
        s["window"] = "industrial_grid" if loft else rng.choice(("sash_1x1", "sash_2x2", "sash_2x2", "segmental", "arched"))
        s["window_accent"] = rng.choice(("arched", "segmental", "shuttered"))
        s["window_ground"] = rng.choice(("segmental", "arched", "barred"))
        s["window_side"] = rng.choice(("sash_1x1", "segmental", "sash_2x2"))
        s["shutters"] = not loft and rng.random() < 0.3
        if homes:
            s["balcony"] = _pick(rng, {"none": 5, "juliet": 2, "hung": 2})
        s["fire_escapes"] = size >= 3 and rng.random() < 0.65
        clutter = ["stair_box", "vents", "chimneys", "hatch", "ac_boxes"]
        if size >= 2 and rng.random() < (0.75 if size >= 3 else 0.3):
            clutter.append("water_tank")
        drains, ac = rng.randint(1, 4), rng.uniform(0.1, 0.45)

    elif sector == "centre":
        glass = size >= 3 and use != "residential" and rng.random() < {3: 0.25, 4: 0.75, 5: 0.95}[size]
        if glass:
            s["wall"] = "curtain"
            s["base"] = {"wall": rng.choice(("brick", "brick", "stone")),
                         "floors": min(spec["floors"] - 1, rng.randint(1, 3 if size == 5 else 2))}
            s["wall_alt"] = s["base"]["wall"]
            s["cornice"] = rng.choice(("slab", "simple", "none"))
            s["bay_w"] = _u(rng, (1.4, 1.9))
            s["window"] = "curtain"
            s["window_accent"] = rng.choice(("curtain", "ribbon"))
            s["window_ground"] = rng.choice(("arched", "segmental", "casement"))
            s["window_side"] = "curtain"
        else:
            s["wall"] = _pick(rng, {"stone": 4, "render": 3, "brick": 2})
            s["wall_alt"] = "stone" if s["wall"] != "stone" else "render"
            s["cornice"] = rng.choice(("heavy", "dentil", "slab", "simple"))
            s["string_courses"] = rng.random() < 0.65
            s["pilasters"] = rng.random() < 0.6
            s["bay_w"] = _u(rng, (2.7, 3.6))
            s["window"] = rng.choice(("casement", "casement", "ribbon", "sash_1x1", "arched"))
            s["window_accent"] = rng.choice(("arched", "segmental", "casement"))
            s["window_ground"] = rng.choice(("arched", "casement", "segmental"))
            s["window_side"] = rng.choice(("casement", "sash_1x1"))
            if homes:
                s["balcony"] = _pick(rng, {"none": 4, "juliet": 3, "recessed": 2})
            s["fire_escapes"] = 2 <= size <= 3 and rng.random() < 0.15
        clutter = ["ac_boxes", "vents", "ducts", "hatch", "lift_room" if tall else "stair_box"]
        drains, ac = (0, 0.0) if glass else (rng.randint(0, 2), rng.uniform(0.0, 0.2))

    elif sector == "modern":
        s["wall"] = _pick(rng, {"panel": 4, "render": 3, "brick": 1.5})
        s["wall_alt"] = "brick" if s["wall"] != "brick" else "panel"
        s["cornice"] = rng.choice(("none", "slab", "slab", "simple"))
        s["string_courses"] = rng.random() < 0.45
        s["bay_w"] = _u(rng, (3.0, 3.9))
        if use == "commercial":
            s["window"] = rng.choice(("ribbon", "ribbon", "pivot"))
        else:
            s["window"] = rng.choice(("casement", "pivot", "casement", "ribbon"))
            s["balcony"] = _pick(rng, {"recessed": 5, "hung": 3, "none": 1})
            s["balcony_rhythm"] = rng.choice(("all", "all", "alternate", "centre"))
        s["window_accent"] = rng.choice(("pivot", "ribbon", "casement"))
        s["window_ground"] = rng.choice(("ribbon", "pivot", "casement"))
        s["window_side"] = rng.choice(("casement", "pivot"))
        clutter = ["hatch", "vents", "ac_boxes", "stair_box"] + (["ducts"] if rng.random() < 0.5 else [])
        drains, ac = rng.randint(0, 2), rng.uniform(0.0, 0.3)

    elif sector == "suburb":
        s["wall"] = _pick(rng, {"render": 4, "siding": 3, "brick": 3})
        s["wall_alt"] = "brick" if s["wall"] != "brick" else "render"
        s["cornice"] = "eaves" if spec["roof"]["kind"] == "hip" else rng.choice(("simple", "none", "slab"))
        s["string_courses"] = rng.random() < 0.25
        s["bay_w"] = _u(rng, (2.7, 3.5))
        s["window"] = rng.choice(("casement", "sash_1x1", "sash_2x2", "shuttered"))
        s["window_accent"] = rng.choice(("arched", "casement", "shuttered"))
        s["window_ground"] = rng.choice(("casement", "sash_1x1", "shuttered"))
        s["window_side"] = rng.choice(("casement", "sash_1x1"))
        s["shutters"] = rng.random() < 0.35
        if homes and spec["floors"] > 1:
            s["balcony"] = _pick(rng, {"none": 6, "hung": 2, "juliet": 1})
        clutter = ["chimneys", "vents"] if spec["roof"]["kind"] == "hip" else ["vents", "ac_boxes", "hatch"]
        drains, ac = rng.randint(1, 3), rng.uniform(0.0, 0.2)

    else:  # industrial
        s["wall"] = _pick(rng, {"brick": 4, "corrugated": 3, "panel": 2})
        s["wall_alt"] = "corrugated" if s["wall"] == "brick" else "brick"
        s["cornice"] = rng.choice(("simple", "stepped", "none"))
        s["pilasters"] = s["wall"] != "corrugated" and rng.random() < 0.65
        s["bay_w"] = _u(rng, (3.4, 4.6))
        s["window"] = rng.choice(("industrial_grid", "industrial_grid", "pivot", "ribbon"))
        s["window_accent"] = rng.choice(("barred", "pivot", "segmental"))
        s["window_ground"] = rng.choice(("barred", "barred", "industrial_grid"))
        s["window_side"] = rng.choice(("barred", "pivot", "industrial_grid"))
        if use == "residential" and rng.random() < 0.4:
            s["balcony"] = "juliet"
        s["fire_escapes"] = size >= 2 and rng.random() < 0.6
        clutter = ["vents", "ducts", "skylights"] + (["water_tank"] if rng.random() < 0.55 else [])
        clutter += ["stack"] if rng.random() < 0.35 else ["ac_boxes"]
        drains, ac = rng.randint(1, 4), rng.uniform(0.0, 0.25)

    # ground floor
    if shop:
        if sector == "industrial":
            s["ground"] = rng.choice(("loading", "loading", "garage", "shutters"))
        elif sector == "centre":
            s["ground"] = rng.choice(("arcade", "shopfront", "lobby" if use == "commercial" else "shopfront"))
        elif sector == "modern":
            s["ground"] = rng.choice(("shopfront", "shopfront", "lobby" if use == "commercial" else "shopfront"))
        elif sector == "old_town":
            s["ground"] = rng.choice(("shopfront", "shutters", "shutters"))
        else:
            s["ground"] = "shopfront"
        s["shopfront"] = {"shutters": "roll_shutter", "garage": "garage", "loading": "roll_shutter",
                          "lobby": "shopfront_transom", "arcade": "shopfront_transom"}.get(
            s["ground"], rng.choice(("shopfront_transom", "shop_glazed")))
        s["door"] = {"loading": "roll_shutter", "garage": "panel_single", "lobby": "panel_double",
                     "arcade": "panel_double"}.get(s["ground"], rng.choice(("shop_glazed", "panel_double")))
        s["awnings"] = s["ground"] in ("shopfront", "shutters") and rng.random() < 0.55
        if s["ground"] in ("loading", "lobby"):
            s["sign"] = _pick(rng, {"fascia": 2, "roof": 1, "none": 1})
        else:
            s["sign"] = _pick(rng, {"fascia": 4, "hanging": 3 if sector == "old_town" else 1,
                                    "roof": 1 if size <= 4 else 0})
    else:
        if sector == "suburb" and size <= 2:
            s["ground"] = "garage" if lengths[0] >= 8.0 and rng.random() < 0.45 else "house"
            s["door"] = rng.choice(("panel_single", "panel_single", "recessed_steps"))
        elif sector in ("old_town", "industrial"):
            s["ground"] = "stoop"
            s["door"] = rng.choice(("recessed_steps", "panel_double", "panel_single"))
        else:
            s["ground"] = "lobby"
            s["door"] = rng.choice(("panel_double", "recessed_steps", "shop_glazed"))

    # which walls take what: nothing may stick out of the lot
    roomy = [i for i, c in enumerate(clear) if c >= 1.3]
    if s["balcony"] == "hung":
        s["balcony_edges"] = [i for i in roomy if i in street and lengths[i] >= 3.0]
    elif s["balcony"] == "juliet":
        s["balcony_edges"] = [i for i in street if clear[i] >= 0.3 and lengths[i] >= 2.5]
    elif s["balcony"] == "recessed":
        s["balcony_edges"] = [i for i in street if lengths[i] >= 4.0]
    else:
        s["balcony_edges"] = []
    if not s["balcony_edges"]:
        s["balcony"] = "none"

    s["fire_escape_edges"] = []
    if s["fire_escapes"]:
        # never on a street wall (that is where the doors are) and never over a door: on the side walls, else
        # the back (Nez 2026-12-03)
        options = [i for i in roomy if lengths[i] >= 4.5 and i not in street
                   and i not in (s["balcony_edges"] if s["balcony"] != "juliet" else [])]
        if options:
            sides = {i for i in options if abs(outward(*edges_of(poly)[i])[0]) > 0.7}
            options.sort(key=lambda i: (i not in sides, -lengths[i]))
            s["fire_escape_edges"] = [options[0] if rng.random() < 0.7 else rng.choice(options)]
        s["fire_escapes"] = bool(s["fire_escape_edges"])

    ends = [i for i, (a, b) in enumerate(edges_of(poly)) if i not in street and abs(outward(a, b)[0]) > 0.9]
    s["end_edges"] = ends if sector == "modern" and rng.random() < 0.75 else []
    s["party_edges"] = [i for i in ends if clear[i] < 1.0]
    s["edge_clear"] = clear
    s["drain_pipes"] = drains
    s["ac_units"] = _r(ac)
    s["roof_clutter"] = clutter
    families = [s["window"], s["window_accent"], s["window_ground"], s["window_side"], s["window_small"]]
    s["window_families"] = list(dict.fromkeys(families))
    return s


# ---------------------------------------------------------------- one building

def make_spec(seed: int, use: str | None = None, size: int | None = None, sector: str | None = None,
              corner: str | None = None) -> dict:
    if sector is not None and sector not in SECTORS:
        raise ValueError(f"unknown sector {sector!r}")
    if use is not None and use not in USES:
        raise ValueError(f"unknown use {use!r}")
    if size is not None and size not in SIZES:
        raise ValueError(f"unknown size {size!r}")
    if corner not in (None, "left", "right"):
        raise ValueError(f"unknown corner {corner!r}")
    pick = random.Random(f"category:{seed}")
    drawn_sector = pick.choice(SECTORS)
    sector = sector or drawn_sector
    sec = CATEGORIES["sector"][sector]
    drawn_use = _pick(pick, sec["uses"])
    drawn_size = _pick(pick, sec["sizes"])
    use = use or drawn_use
    size = size or drawn_size
    siz = CATEGORIES["size"][size]
    shop = CATEGORIES["use"][use]["shop_floor"]
    rng = random.Random(f"building:{seed}:{sector}:{use}:{size}:{corner}")

    lo, hi = floor_range(size, sector)
    floors = rng.randint(max(lo, CATEGORIES["use"][use]["min_floors"]), hi)
    g_lo, g_hi = sec["ground_shop"] if shop else sec["ground_home"]
    ground_h = _r(g_lo + _spread(seed, 2) * (g_hi - g_lo))
    floor_h = _u(rng, sec["floor_h"])
    wall_t = _u(rng, sec["wall_t"])

    core_w = _u(rng, siz["core_w"])
    need = stair_depth_needed(max(ground_h, floor_h if floors > 1 else ground_h))
    core_d = _r(max(CORE_MIN_D, need) + rng.uniform(0.0, 0.4))
    if size == 5:
        core_d = _r(max(core_d, rng.uniform(5.8, 7.2)))
    clear = siz["street_clear"]

    front_lo, front_hi = (v * sec["front_mul"] for v in siz["front"])
    depth_lo, depth_hi = (v * sec["depth_mul"] for v in siz["depth"])
    least_w = max(core_w + 2 * wall_t + 3.0, core_w + wall_t + clear + 0.5 if corner else 0.0)
    least_d = core_d + wall_t + clear + 0.4

    # roof, then a shape that can carry it
    if size == 5:
        roof_kind = "setback"
    elif sector == "suburb":
        roof_kind = "hip" if size <= 2 and rng.random() < 0.85 else _pick(rng, {"parapet": 3, "parapet_rail": 1, "hip": 1 if size == 3 else 0})
    elif sector == "old_town":
        roof_kind = _pick(rng, {"hip": 2 if size <= 2 else 0, "parapet": 4, "parapet_rail": 2 if size <= 2 else 4})
    elif sector == "industrial":
        roof_kind = _pick(rng, {"hip": 1 if size == 1 else 0, "parapet": 4, "parapet_rail": 2})
    elif sector == "centre":
        roof_kind = _pick(rng, {"parapet": 4, "parapet_rail": 2})
    else:
        roof_kind = _pick(rng, {"parapet": 5, "parapet_rail": 2})

    weights = {k: w * sec["shapes"].get(k, 0.0) for k, w in siz["shapes"].items()}
    if roof_kind == "hip":
        weights = {k: w for k, w in weights.items() if k in ("rect", "L")}
    shape = _pick(rng, weights)
    need_w, need_d = {"court": (18.0, 19.0), "U": (11.5, 10.5), "T": (10.0, 10.5), "cut": (9.5, 9.5),
                      "L": (7.5, 8.5)}.get(shape, (0.0, 0.0))
    bw = _r(_span(_spread(seed, 0), front_lo, front_hi, max(least_w, need_w)))
    bd = _r(_span(_spread(seed, 1), depth_lo, depth_hi, max(least_d, need_d)))

    # the lot round the building
    apron = sec["apron"]
    half = max(MIN_GAP, sec["gap"]) / 2
    left = apron + _u(rng, (0.0, 0.6)) if corner == "left" else _r(half + rng.uniform(*sec["side_extra"]))
    right = apron + _u(rng, (0.0, 0.6)) if corner == "right" else _r(half + rng.uniform(*sec["side_extra"]))
    front = _r(apron + rng.uniform(*sec["garden"]))
    if roof_kind == "hip":
        front = _r(front + 0.2)
    back = _u(rng, sec["back"])
    left, right = _r(left), _r(right)

    core = poly = None
    for attempt in range(8):
        x0, y0 = left, front
        x1, y1 = _r(x0 + bw), _r(y0 + bd)
        name = shape if attempt < 3 else "rect"
        poly = _shape(name, rng, x0, y0, x1, y1, corner)
        if poly is not None:
            street = _street_edges(poly, corner)
            core = _core(rng, poly, street, size, core_w, core_d, wall_t, clear)
            if core is not None:
                shape = name
                break
        if attempt >= 3:
            bw, bd = _r(bw + 0.6), _r(bd + 0.8)
    if core is None:
        raise RuntimeError(f"no room for a stair core: seed {seed} {sector} {use} size {size}")

    if roof_kind == "hip":
        roof = {"kind": "hip", "parapet_h": 0.0, "pitch": _u(rng, (24.0, 42.0)), "eave": _u(rng, (0.25, 0.55))}
    else:
        span = {"parapet": (0.55, 1.2), "parapet_rail": (0.45, 1.0), "setback": (1.0, 1.2)}[roof_kind]
        roof = {"kind": roof_kind, "parapet_h": _u(rng, span)}
    if roof_kind == "setback":
        roof["penthouse"] = _penthouse(rng, poly, core, floor_h)

    sides = ["front"] + ([corner] if corner else [])
    spec = {
        "id": f"b{seed}", "seed": seed, "use": use, "size": size, "sector": sector,
        "lot": {"w": _r(left + bw + right), "d": _r(front + bd + back), "apron": apron, "street_sides": sides},
        "placement": {"x": 0.0, "y": 0.0, "rot": 0.0},
        "shape": shape, "corner": corner,
        "footprint": poly, "street_edges": street,
        "floors": floors, "ground_h": ground_h, "floor_h": floor_h, "wall_t": wall_t,
        "roof": roof, "core": core,
    }
    spec["style"] = _style(spec)
    return spec


# ---------------------------------------------------------------- a street of lots

def looks_alike(a: dict, b: dict) -> bool:
    """True when footprint, height and roof are all too close to tell apart from the street."""
    if a["roof"]["kind"] != b["roof"]["kind"]:
        return False
    if abs(top_height(a) - top_height(b)) >= 0.6:
        return False
    dims = []
    for s in (a, b):
        xs, ys = [p[0] for p in s["footprint"]], [p[1] for p in s["footprint"]]
        dims.append((max(xs) - min(xs), max(ys) - min(ys), area(s["footprint"])))
    return abs(dims[0][0] - dims[1][0]) < 0.6 and abs(dims[0][1] - dims[1][1]) < 0.8 and abs(dims[0][2] - dims[1][2]) < 10.0


def _widen(spec: dict, left: float, right: float) -> None:
    """Add (or take away) side yard on each side of the building; the look is chosen again."""
    spec["lot"]["w"] = _r(spec["lot"]["w"] + left + right)
    spec["footprint"] = [[_r(x + left), y] for x, y in spec["footprint"]]
    spec["core"]["x"] = _r(spec["core"]["x"] + left)
    if "penthouse" in spec["roof"]:
        spec["roof"]["penthouse"]["footprint"] = [[_r(x + left), y] for x, y in spec["roof"]["penthouse"]["footprint"]]
    spec["style"] = _style(spec)


def _spare(spec: dict) -> tuple[float, float]:
    """Side yard beyond the least the sector allows, left and right."""
    xs = [p[0] for p in spec["footprint"]]
    half = CATEGORIES["sector"][spec["sector"]]["gap"] / 2
    left = 0.0 if spec["corner"] == "left" else min(xs) - half
    right = 0.0 if spec["corner"] == "right" else spec["lot"]["w"] - max(xs) - half
    return max(0.0, left), max(0.0, right)


def make_block(seed: int, count: int, frontage: float | None = None, sector: str | None = None,
               use: str | None = None, size: int | None = None, mix: list | None = None,
               origin: tuple = (0.0, 0.0)) -> list[dict]:
    """Lots side by side along one street (the street is at y < origin y), corner lots at both ends.

    The lot rectangles sit next to each other so the pavement runs on; the footprints keep the sector's gap.
    frontage: the street length to fill, in metres. Side yards stretch or shrink to meet it; a block whose
    buildings cannot be squeezed that far is simply longer. mix: one dict per lot with any of sector, use,
    size. Lot i's seed is seed * 1000 + i (plus 100000 steps when it would copy its neighbour).
    """
    if count < 1:
        return []
    if mix is not None and len(mix) != count:
        raise ValueError("mix needs one entry per lot")
    sector = sector or random.Random(f"block:{seed}").choice(SECTORS)
    out: list[dict] = []
    for i in range(count):
        want = dict(mix[i]) if mix else {}
        corner = "left" if i == 0 else ("right" if i == count - 1 else None)
        for attempt in range(6):
            spec = make_spec(seed * 1000 + i + attempt * 100000, use=want.get("use", use),
                             size=want.get("size", size), sector=want.get("sector", sector), corner=corner)
            if not out or not looks_alike(out[-1], spec):
                break
        out.append(spec)

    if frontage is not None:
        total = sum(s["lot"]["w"] for s in out)
        if total < frontage:
            # share the extra among the sides that face a neighbour or the block's open end
            open_sides = [(s, side) for s in out for side in ("left", "right") if s["corner"] != side]
            if open_sides:
                each = math.floor((frontage - total) / len(open_sides) * 100) / 100
                for s in out:
                    _widen(s, each if s["corner"] != "left" else 0.0, each if s["corner"] != "right" else 0.0)
        elif total > frontage:
            spare = sum(sum(_spare(s)) for s in out)
            if spare > 0:
                share = min(1.0, (total - frontage) / spare)
                for s in out:
                    left, right = _spare(s)
                    _widen(s, -math.floor(left * share * 100) / 100, -math.floor(right * share * 100) / 100)

    x = origin[0]
    for s in out:
        s["placement"] = {"x": _r(x), "y": _r(origin[1]), "rot": 0.0}
        x += s["lot"]["w"]
    return out


# ---------------------------------------------------------------- the game's shop street (S012)
#
# The street's axes (glTF's): Y up, the street runs along -Z from the spawn end (z = STREET_END_Z). The road is x in [-4, 4], the
# game's pavements run to x = +-7 (STREET_FRONT_X). Every lot's front line stands on that pavement line, so the lot's
# own apron carries the pavement on to the building; the backs go away from the road. A glb exported with +Y up
# holds the lot as (x, z_up, -y); a building in the street is that glb turned about Y by placement.rot degrees,
# at (placement.x, STREET_FLOOR_Y, -placement.y). placement is also the contract's Blender placement (Z up).

STREET_END_Z = 6.0
STREET_FRONT_X = 7.0
STREET_ROAD_HALF = 4.0
STREET_PAVEMENT_Y = 0.12     # top of the game's pavement
LOT_PAVEMENT_Z = -0.30       # top of a lot's apron below its floor 0 (exterior.PAVEMENT_Z)
STREET_FLOOR_Y = round(STREET_PAVEMENT_Y - LOT_PAVEMENT_Z, 2)  # floor 0 of every building, in the street's axes
SIDE_STREET_W = 9.0          # between the lot lines either side of the side street
STREET_SECTORS = {"old_town": 0.65, "centre": 0.35}
STREET_USES = {"mixed": 5.0, "commercial": 4.0, "residential": 0.6}
STREET_SIZES = {2: 4.0, 3: 4.0, 4: 2.0, 1: 1.2}
DOOR_KINDS = ("door", "shopfront")


def _street_cat(rng: random.Random, size: int | None = None, homes: list | None = None) -> dict:
    """A category for one lot of the shop street; `homes` counts the residential ones: one per stretch at most."""
    sector = _pick(rng, STREET_SECTORS)
    size = size or _pick(rng, STREET_SIZES)
    use = _pick(rng, STREET_USES)
    if use == "residential" and homes is not None:
        if homes:
            use = "mixed"
        homes.append(1)
    if size == 1:
        use = "commercial"  # a kiosk or a one-room shop
    return {"sector": sector, "use": use, "size": size}


def _street_lot(seed: int, k: int, want: dict, corner, prev, room: float | None, smaller: bool = True):
    """One lot that is not like its neighbour and, with room given, no wider than it; None when none fits.
    Of the first few that do, the narrowest: a shop street has narrow fronts."""
    tries = [dict(want)]
    if smaller and room is not None:
        tries += [dict(want, size=s) for s in (2, 1) if s < want["size"]]
        tries += [dict(t, sector="old_town") for t in tries if t["sector"] != "old_town"]
    for w in tries:
        found = []
        for attempt in range(10):
            s = make_spec(seed * 1000 + k + attempt * 100000, use=w["use"], size=w["size"], sector=w["sector"],
                          corner=corner)
            if room is not None and s["lot"]["w"] > room + 1e-6:
                continue
            if prev is not None and looks_alike(prev, s):
                continue
            found.append(s)
            if len(found) == 3:
                break
        if found:
            return min(found, key=lambda s: s["lot"]["w"])
    return None


def _fill_section(seed: int, k0: int, length: float, corners: tuple, rng: random.Random, tower: bool) -> list[dict]:
    """Lots for one stretch of one row, in order from the spawn end; corners = (first, last) corner sides or None.
    The lots' widths add up to exactly `length`."""
    k = k0
    homes: list = []
    head = tail = big = None
    room = length
    ends = sum(1 for c in corners if c)
    if tower:  # the one size 5 first: it needs the most room
        for attempt in range(60):
            s = make_spec(seed * 1000 + k + attempt * 100000, use=rng.choice(("commercial", "mixed")), size=5,
                          sector="centre")
            if s["lot"]["w"] <= length - 10.5 * ends - 1.0:
                big = s
                break
        else:
            raise RuntimeError(f"street {seed}: the tower does not fit")
        room -= big["lot"]["w"]
        k += 1
    # then the corner lots: they must be there
    for which in (1, 0):
        if not corners[which]:
            continue
        others = sum(1 for c in corners[:which] if c)
        limit = min(length * 0.45, room - 10.5 * others)
        s = _street_lot(seed, k, _street_cat(rng, rng.choice((2, 2, 3)), homes), corners[which], None, limit)
        k += 1
        if s is None:
            raise RuntimeError(f"street {seed}: no corner lot fits")
        room -= s["lot"]["w"]
        if which:
            tail = s
        else:
            head = s
    middle: list[dict] = []
    prev = head
    if big is not None:
        if head is not None and looks_alike(head, big):
            raise RuntimeError(f"street {seed}: the tower looks like its neighbour")
        middle.append(big)
        prev = big
    while room >= 7.0:
        s = _street_lot(seed, k, _street_cat(rng, None, homes), None, prev, room)
        k += 1
        if s is None:
            break
        middle.append(s)
        prev = s
        room -= s["lot"]["w"]
    # the last middle lot must not look like the corner lot after it
    if tail is not None and middle and middle[-1] is not big and looks_alike(middle[-1], tail):
        gone = middle.pop()
        room += gone["lot"]["w"]
        before = middle[-1] if middle else head
        for attempt in range(6):
            s = _street_lot(seed, k + 50 + attempt, _street_cat(rng, 2, homes), None, before, room)
            if s is not None and not looks_alike(s, tail):
                middle.append(s)
                room -= s["lot"]["w"]
                break
    lots = ([head] if head else []) + middle + ([tail] if tail else [])
    # the spare metres go to the side yards that face a neighbour (never the corner's street side)
    open_sides = [(s, side) for s in lots for side in ("left", "right") if s["corner"] != side]
    each = math.floor(room / len(open_sides) * 100) / 100
    for s in lots:
        _widen(s, each if s["corner"] != "left" else 0.0, each if s["corner"] != "right" else 0.0)
    rest = _r(length - sum(s["lot"]["w"] for s in lots))
    if abs(rest) > 1e-9:  # the cents rounding left over
        s = lots[0] if lots[0]["corner"] != "left" else lots[-1]
        side = "left" if s["corner"] != "left" else "right"
        _widen(s, rest if side == "left" else 0.0, rest if side == "right" else 0.0)
    return lots


def street_point(spec: dict, x: float, y: float, z: float) -> list[float]:
    """A lot-space point (Blender axes) in the street's axes: [x, y, z]."""
    bx, by = world_points(spec, [(x, y)])[0]
    return [_r(bx), _r(z + STREET_FLOOR_Y), _r(-by)]


def street_dir(spec: dict, nx: float, ny: float) -> list[float]:
    """A lot-space direction on the ground in the street's axes: [x, z]."""
    a = math.radians(spec["placement"]["rot"])
    c, s = math.cos(a), math.sin(a)
    return [_r(nx * c - ny * s), _r(-(nx * s + ny * c))]


def street_fronts(spec: dict, openings: list | None = None) -> dict:
    """The street doors, shopfronts and sign blanks of one placed building, in the street's axes.
    Every point stands on the wall's outer face; `normal` is the way out, on the ground (x, z)."""
    if openings is None:
        from openings import plan_openings
        openings = plan_openings(spec)
    edges = edges_of(spec["footprint"])
    shop = CATEGORIES["use"][spec["use"]]["shop_floor"]
    z_sign = floor_base(spec, 1) - 0.39 if spec["floors"] > 1 else spec["ground_h"] - 0.55
    doors, fronts, blanks = [], [], []
    for o in openings:
        if o["floor"] != 0 or o["edge"] not in spec["street_edges"]:
            continue
        if o["kind"] not in DOOR_KINDS and o["kind"] != "garage":
            continue
        a, b = edges[o["edge"]]
        length = math.dist(a, b)
        dx, dy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        nx, ny = outward(a, b)
        u = o["u"] + o["w"] / 2
        px, py = a[0] + dx * u, a[1] + dy * u
        entry = {"id": o["id"], "kind": o["kind"], "edge": o["edge"], "w": _r(o["w"]), "h": _r(o["h"]),
                 "at": street_point(spec, px, py, 0.0), "normal": street_dir(spec, nx, ny),
                 "front": o["edge"] == spec["street_edges"][0]}
        if o["kind"] in DOOR_KINDS:
            doors.append(entry)
        if o["kind"] == "shopfront":
            fronts.append(entry)
        if shop and o["w"] >= 1.2 and z_sign > o["h"] + 0.25:
            w = min(o["w"] + 0.3, 4.6)
            blanks.append({"id": o["id"], "w": _r(w), "h": 0.5, "at": street_point(spec, px + nx * 0.06, py + ny * 0.06, z_sign),
                           "normal": entry["normal"], "front": entry["front"], "over": o["kind"]})
    if spec.get("program"):
        blanks = program_blanks(spec, openings) or blanks
    return {"doors": doors, "shopfronts": fronts, "sign_blanks": blanks}


def program_blanks(spec: dict, openings: list) -> list:
    """P293: the sign blanks of a civic or business building (tools/P242_City_WaveFour/buildings/civic.py plans them), in the
    street's axes like street_fronts' own: id, kind, shape (rect, disc, cross), w, h, at (the bottom centre of the
    blank on its face), normal, uv (the UV rect a later texture fills), front, over."""
    import civic
    pl = civic.plan(spec, openings)
    out = []
    for s in (pl or {}).get("signs", []):
        x, y, z = s["at"]
        out.append({"id": s["id"], "kind": s["kind"], "shape": s["shape"], "mount": s["mount"], "w": _r(s["w"]),
                    "h": _r(s["h"]), "at": street_point(spec, x, y, z), "normal": street_dir(spec, *s["normal"]),
                    "uv": s["uv"], "front": True, "over": spec["program"]})
    return out


def make_street(seed: int, length: float = 92.0) -> dict:
    """The shop street: two rows of lots facing the road, a side street halfway, corner lots on it and at the far
    end. Old town and centre, mostly mixed and commercial, sizes 2-4 with a few size 1 and one size 5 tower.
    Returns {"seed", "length", "end_z", "far_z", "side_street": [z_hi, z_lo], "front_x", "floor_y",
    "buildings": [spec + "row", "section", "placed"]}. Same seed, same street."""
    rng = random.Random(f"street:{seed}")
    z0 = STREET_END_Z
    z1 = _r(z0 - length)
    mid = (z0 + z1) / 2
    side = (_r(mid + SIDE_STREET_W / 2), _r(mid - SIDE_STREET_W / 2))
    sections = [(z0, side[0]), (side[1], z1)]
    tower_at = (rng.choice(("left", "right")), 0)  # the half by the spawn: the other has two corners
    out = []
    k = 0
    for row in ("left", "right"):
        # which end of a lot (its local left or right) looks toward the far end of the street
        far_side = "left" if row == "right" else "right"
        near_side = "right" if row == "right" else "left"
        for si, (hi, lo) in enumerate(sections):
            corners = (None, far_side) if si == 0 else (near_side, far_side)
            lots = _fill_section(seed, k, _r(hi - lo), corners, rng, tower_at == (row, si))
            k += 40
            z = hi
            for s in lots:
                w = s["lot"]["w"]
                if row == "right":  # lot +X runs toward +Z, its back toward +X
                    s["placement"] = {"x": STREET_FRONT_X, "y": _r(-(z - w)), "rot": -90.0}
                else:               # lot +X runs toward -Z, its back toward -X
                    s["placement"] = {"x": -STREET_FRONT_X, "y": _r(-z), "rot": 90.0}
                s["row"], s["section"] = row, si
                z = _r(z - w)
                out.append(s)
    for s in out:
        p = s["placement"]
        s["placed"] = {"origin": [p["x"], STREET_FLOOR_Y, _r(-p["y"]) + 0.0], "rot_y": p["rot"]}
    return {"seed": seed, "length": length, "end_z": z0, "far_z": z1, "side_street": list(side),
            "front_x": STREET_FRONT_X, "road_half": STREET_ROAD_HALF, "floor_y": STREET_FLOOR_Y,
            "pavement_y": STREET_PAVEMENT_Y, "buildings": out}


def street_json(street: dict) -> dict:
    """What models/street/street.json holds: the street, and per building its spec (for the build), where it
    stands in the street, its street doors, shopfronts and sign blanks, and its footprint on the ground (x, z)."""
    from openings import plan_openings
    out = {k: v for k, v in street.items() if k != "buildings"}
    out["axes"] = "Y up, the street along -Z; a glb is placed at placed.origin turned placed.rot_y degrees about Y"
    out["buildings"] = []
    for s in street["buildings"]:
        ops = plan_openings(s)
        fronts = street_fronts(s, ops)
        lot = s["lot"]
        spec = {k: v for k, v in s.items() if k not in ("row", "section", "placed")}
        out["buildings"].append({
            "id": s["id"], "seed": s["seed"], "glb": f"{s['id']}.glb", "row": s["row"], "section": s["section"],
            "sector": s["sector"], "use": s["use"], "size": s["size"], "floors": s["floors"], "corner": s["corner"],
            "height": _r(height(s)), "top": _r(top_height(s)), "roof": s["roof"]["kind"],
            "placement": s["placement"], "placed": s["placed"],
            "lot": [[p[0], p[2]] for p in (street_point(s, x, y, 0) for x, y in rect_points(0, 0, lot["w"], lot["d"]))],
            "footprint": [[p[0], p[2]] for p in (street_point(s, x, y, 0) for x, y in s["footprint"])],
            "core": [[p[0], p[2]] for p in (street_point(s, x, y, 0) for x, y in rect_points(
                s["core"]["x"], s["core"]["y"], s["core"]["w"], s["core"]["d"]))],
            **fronts, "spec": spec,
        })
    return out


def describe(spec: dict) -> str:
    return (f"{spec['id']:>10} {spec['sector']:<10} {spec['use']:<11} size {spec['size']}  {spec['floors']:>2} fl "
            f"{height(spec):5.1f} m  {spec['shape']:<7} {spec['roof']['kind']:<12} lot {spec['lot']['w']:.1f} x "
            f"{spec['lot']['d']:.1f}  {spec['style']['wall']}, {spec['style']['window']}, {spec['style']['ground']}")


def main(argv: list[str]) -> None:
    import argparse
    ap = argparse.ArgumentParser(description="Print building specs.")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--count", type=int, default=0, help="make a block of this many lots")
    ap.add_argument("--sector", choices=SECTORS)
    ap.add_argument("--use", choices=USES)
    ap.add_argument("--size", type=int, choices=SIZES)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--street", action="store_true", help="the game's shop street (make_street)")
    ap.add_argument("--length", type=float, default=92.0)
    ap.add_argument("--write", help="with --street: write street.json here (models/street/street.json)")
    a = ap.parse_args(argv)
    if a.street:
        street = make_street(a.seed, a.length)
        if a.write:
            from pathlib import Path
            path = Path(a.write)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(street_json(street), indent=1), encoding="utf-8")
            print(f"wrote {path}: {len(street['buildings'])} buildings")
        for s in street["buildings"]:
            print(f"{s['row']:>5} {s['section']} {str(s['corner']):>5}  " + describe(s))
        return
    if a.count:
        specs = make_block(a.seed, a.count, sector=a.sector, use=a.use, size=a.size)
    else:
        specs = [make_spec(a.seed, use=a.use, size=a.size, sector=a.sector)]
    if a.json:
        print(json.dumps(specs if a.count else specs[0], indent=1))
    else:
        for s in specs:
            print(describe(s))


if __name__ == "__main__":
    main(sys.argv[1:])
