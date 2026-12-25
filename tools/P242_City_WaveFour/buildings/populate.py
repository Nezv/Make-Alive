"""Deterministic room furniture placement for city buildings (P206 / P169).

    python tools/P242_City_WaveFour/buildings/populate.py --json models/city/city.json --out rooms.json

populate_city(city) -> list of
    {"model", "at": [x, y, z] (metres, city axes, Y up), "yaw" (UE degrees, model front +z at 0),
     "building", "room", "loot"}

Rooms come from interior.plan_rooms(spec, plan_openings(spec)) in lot space.  A prop is placed in lot
space against the real wall faces / within the room's valid region (walls, doors, window keep-outs and
the stair core subtracted), with model bounds from assets/props/props.json, collision checks, and a
walkable check that keeps every doorway in the room connected.  The placement is then moved into city
coordinates with the building's per-instance placement transform (spec.world_points / placed.origin +
rot_y), and yaw is converted from the model's building-local front to Unreal degrees.

Dictionaries live in tools/P242_City_WaveFour/buildings/rooms/<name>.json (schema: rooms/README.md): a mapping of room
kind -> {"props": [...], "clutter": [...], "loot": "...", "missing": [...]}.  spec["program"] is keyed
first (pizza, burger, supermarket, convenience, school, hospital, police, military, ...); otherwise the
dictionary is chosen by actual room use (residential / commercial / office / industrial) and a mixed
use building looks a kind up across them.  When a dictionary file is absent, a built-in fallback
covers the same real room kinds and models so city furnishing never depends on a file being present.

Beyond the floor (P301), a dictionary entry may also say where up the wall or on what a piece goes; the item's
`at` y is then the floor plus that lift (no new keys):
    "against": "hung", "height": 1.1         on a wall, its bottom 1.1 m up (notice board, clock, wall cabinet)
    "on": ["desk", "dining_table"]           on top of a placed piece (model id or catalog group), at its top
    "above": ["stove_closed"], "height": 1.5   hangs 1.5 m over a placed piece (a range hood), flush with its back
    "against": "ceiling"                     hangs from the ceiling over the middle of the room (a chandelier)
Lifted pieces are placed after the floor ones, collide only with what reaches their height, and never block
the walk.
"""

import argparse
import copy
import hashlib
import json
import math
import random
import sys
from collections import deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import interior as I  # noqa: E402
import tall  # noqa: E402

try:
    from openings import plan_openings  # noqa: E402
except Exception:  # pragma: no cover - the city always has openings.py
    plan_openings = None

ROOMS_DIR = HERE / "rooms"
PROPS_JSON = ROOT / "assets" / "props" / "props.json"
STILL_JSON = ROOMS_DIR / "still.json"     # P373: city models that also stand still in rooms (no .glb of their own)

WALL_GAP = 0.015          # metres between a wall prop's back and the wall face
ITEM_GAP = 0.02           # minimum gap between two pieces
DOOR_CLEAR = 0.90         # walk path in front of an inner door
KEEP_PAD = 0.02           # extra pad around an outer opening keep box
STAIR_CLEAR = 0.12        # clearance around the stair core / stair rooms
WALK_RADIUS = 0.32        # body radius for the door path check: the survivor's capsule (P370; was 0.18)
WALK_STEP = 0.20          # grid step of the door path check
FLAT_TOP = 0.08           # pieces lower than this (door mats, gym mats) do not block the walk

# building-local model orientations: front direction in lot space (x, y), UE yaw inside the building,
# footprint sizes (along lot x, along lot y).
ORIENTATIONS = (
    ((0.0, -1.0), 0.0, "width", "depth"),
    ((1.0, 0.0), -90.0, "depth", "width"),
    ((0.0, 1.0), 180.0, "width", "depth"),
    ((-1.0, 0.0), 90.0, "depth", "width"),
)

_STATE_ORDER = ("residential", "commercial", "office", "industrial")


# ------------------------------------------------------------------------------------------ helpers

def _r(v):
    """Round for stable JSON, with no negative zero."""
    v = round(float(v), 4)
    return 0.0 if v == 0.0 else v


def _norm_yaw(y):
    y = float(y) % 360.0
    if y > 180.0:
        y -= 360.0
    if y <= -180.0 + 1e-9:
        y = 180.0
    y = round(y, 4)
    return 0.0 if y == 0.0 else y


def _norm_name(s):
    return str(s or "").strip().lower().replace(" ", "_").replace("-", "_")


def _count_range(c):
    if isinstance(c, (list, tuple)):
        if not c:
            return 1, 1
        lo = int(c[0])
        hi = int(c[-1])
    elif isinstance(c, int):
        lo = hi = int(c)
    else:
        return 1, 1
    if hi < lo:
        lo, hi = hi, lo
    return max(0, lo), max(0, hi)


def _box_hit(a, b, gap=0.0):
    return (a[0] < b[2] + gap and a[2] > b[0] - gap and
            a[1] < b[3] + gap and a[3] > b[1] - gap)


def _point_in_rect(p, r, eps=1e-6):
    return r[0] - eps <= p[0] <= r[2] + eps and r[1] - eps <= p[1] <= r[3] + eps


def _expand_rect(r, pad):
    return (r[0] - pad, r[1] - pad, r[2] + pad, r[3] + pad)


def _placement_for(building, spec):
    """(origin_x, origin_y, origin_z, rot_y) in city axes from placed / placement."""
    placed = building.get("placed")
    if isinstance(placed, dict) and placed.get("origin") is not None and len(placed["origin"]) >= 3:
        ox, oy, oz = [float(v) for v in placed["origin"][:3]]
        rot = float(placed.get("rot_y", 0.0))
        return ox, oy, oz, rot
    pl = spec.get("placement") or building.get("placement") or {}
    x = float(pl.get("x", 0.0))
    y = float(pl.get("y", 0.0))
    rot = float(pl.get("rot", 0.0))
    floor_y = float(building.get("floor_y", 0.42))
    return x, floor_y, -y, rot


def _lot_to_city(ox, oy, oz, rot, lx, ly):
    r = math.radians(rot)
    c, s = math.cos(r), math.sin(r)
    city_x = ox + lx * c - ly * s
    city_z = oz - lx * s - ly * c
    return city_x, city_z


def _world_yaw(rot, local_yaw):
    # building actor yaw is -rot_y; prop yaw adds in Unreal; model front +z at 0
    return _norm_yaw(local_yaw - rot)


def _lot_front_to_yaw(pl, front):
    """World UE yaw for a model whose front faces lot-space direction `front`.

    At yaw 0 model front +z is city +z (Unreal +Y); UE yaw turns front to city
    (-sin(yaw), cos(yaw)).  The building actor is turned by -placement.rot.
    """
    fx, fy = front
    _, _, rot = pl
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    dx = fx * c - fy * s
    dz = -(fx * s + fy * c)
    return _norm_yaw(math.degrees(math.atan2(-dx, dz)))


def _lot_front_to_yaw(pl, front):
    """World UE yaw facing a lot-space direction `front` under placement pl=(x,y,rot).

    At yaw 0 a model's front is city +z = Unreal +Y; UE yaw turns it to
    city (x,z) = (-sin(yaw), cos(yaw)).
    """
    fx, fy = front
    _, _, rot = pl
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    dx = fx * c - fy * s
    dz = -(fx * s + fy * c)
    return _norm_yaw(math.degrees(math.atan2(-dx, dz)))


# ------------------------------------------------------------------------------------------ catalog

def _load_catalog(path=None):
    p = Path(path or PROPS_JSON)
    entries = json.loads(p.read_text(encoding="utf-8-sig"))
    if not isinstance(entries, list):
        raise ValueError(f"{p}: expected a list of props")
    out = {}
    for e in entries:
        if isinstance(e, dict) and e.get("id"):
            out[str(e["id"])] = e
    if path is None and STILL_JSON.is_file():
        for e in json.loads(STILL_JSON.read_text(encoding="utf-8")):
            out[e["id"]] = e
    return out


def _resolve_model(name, catalog):
    if not isinstance(name, str) or not name:
        return None
    if name in catalog:
        return name
    # tolerate a dictionary naming a storage family without its closed/full suffix
    for suffix in ("_closed", "_full"):
        if name + suffix in catalog:
            return name + suffix
    return None


def _model_size(entry):
    size = entry.get("size_m") if isinstance(entry, dict) else None
    if not isinstance(size, (list, tuple)) or len(size) != 3:
        return None
    try:
        w, h, d = (float(v) for v in size)
    except (TypeError, ValueError):
        return None
    if not (w > 0 and h > 0 and d > 0):
        return None
    return w, h, d


def _loot_for(model, catalog, room_def, entry_loot=None):
    if entry_loot is not None:
        return str(entry_loot) if entry_loot else None
    info = catalog.get(model)
    if not isinstance(info, dict):
        return None
    if info.get("lootable") and info.get("state") == "closed":
        loot = room_def.get("loot") if isinstance(room_def, dict) else None
        return str(loot) if loot else "Default"
    return None


# ------------------------------------------------------------------------------------------ dictionary selection

def _actual_use(spec, room, building):
    use = _norm_name(spec.get("use") or building.get("use"))
    kind = _norm_name(room.get("kind"))
    floor = int(room.get("floor", 0) or 0)
    role = _norm_name(building.get("role") or spec.get("role"))
    sector = _norm_name(spec.get("sector") or building.get("sector"))
    office_kinds = {"office", "office_open", "meeting"}
    if use in ("residential", "office", "industrial"):
        return use
    if use == "commercial":
        if kind in office_kinds:
            return "office"
        industrial = role in ("warehouse", "barn", "fire_station") or (
            sector == "industrial" and role not in ("shop", "supermarket", "townhall"))
        if industrial:
            return "industrial" if floor == 0 else "office"
        return "commercial" if floor == 0 else "office"
    if use in ("mixed", "mix"):
        if kind in office_kinds:
            return "office"
        return "commercial" if floor == 0 else "residential"
    if kind in office_kinds:
        return "office"
    if role in ("warehouse", "barn", "fire_station"):
        return "industrial"
    return "commercial" if floor == 0 else "residential"


def _dictionary_names(spec, room, building):
    names = []
    program = spec.get("program")
    if program:
        p = _norm_name(program)
        p = {"convenience_store": "convenience", "24_7": "convenience",
             "pizza_restaurant": "pizza", "burger_restaurant": "burger",
             "burger_joint": "burger", "supermarket_store": "supermarket"}.get(p, p)
        if p:
            names.append(p)
    actual = _actual_use(spec, room, building)
    names.append(actual)
    # Mixed uses look up across all the ordinary uses; single-use buildings fall back the same way
    # when their own dictionary lacks a kind (or the dictionary file is not on disk yet).
    for n in _STATE_ORDER:
        if n not in names:
            names.append(n)
    return names


class _Dictionaries:
    def __init__(self, rooms_dir):
        self.dir = Path(rooms_dir) if rooms_dir is not None else Path(ROOMS_DIR)
        self.external = {}
        self.cache = {}

    def _ext(self, name):
        if name in self.external:
            return self.external[name]
        p = self.dir / f"{name}.json"
        data = None
        if p.is_file():
            try:
                loaded = json.loads(p.read_text(encoding="utf-8-sig"))
                if isinstance(loaded, dict):
                    data = loaded
            except (OSError, ValueError):
                data = None
        self.external[name] = data
        return data

    def lookup(self, kind, names):
        key = (kind, tuple(names))
        if key in self.cache:
            return self.cache[key]
        result = None
        # Authored dictionaries first, in key order (program, actual use, mixed/further uses);
        # a file that exists but omits the kind moves on to the next use.
        saw_external = False
        for name in names:
            ext = self._ext(name)
            if ext is not None:
                saw_external = True
                if kind in ext and isinstance(ext[kind], dict):
                    result = ext[kind]
                    break
        if result is None:
            # Built-in fallbacks, same order (used when files are not on disk yet).
            for name in names:
                bdict = BUILTIN_DICTS.get(name)
                if bdict and kind in bdict:
                    result = bdict[kind]
                    break
        if result is None and not saw_external:
            # Unknown kind in a use with no authored dictionary: a small category default.
            k = kind.lower()
            if any(t in k for t in ("bath", "toilet", "shower", "wc")):
                result = BUILTIN_DICTS["residential"]["bathroom"]
            elif any(t in k for t in ("bed", "dorm", "ward", "cell", "single")):
                result = BUILTIN_DICTS["residential"]["bedroom"]
            elif any(t in k for t in ("kitchen", "canteen", "mess", "break_room")):
                result = BUILTIN_DICTS["residential"]["kitchen"]
            elif any(t in k for t in ("corridor", "stair", "hall")):
                result = {"props": [], "clutter": [], "loot": "Default"}
            else:
                result = BUILTIN_DICTS["office"]["office"]
        self.cache[key] = result
        return result


# ------------------------------------------------------------------------------------------ room geometry

def _room_rects(room):
    out = []
    for r in room.get("rects") or ():
        if isinstance(r, (list, tuple)) and len(r) == 4:
            x0, y0, x1, y1 = (float(v) for v in r)
            if x1 > x0 + 1e-5 and y1 > y0 + 1e-5:
                out.append((x0, y0, x1, y1))
    return out


def _hole_boxes(room):
    out = []
    for hole in room.get("holes") or ():
        if isinstance(hole, (list, tuple)) and len(hole) >= 3:
            xs = [float(p[0]) for p in hole]
            ys = [float(p[1]) for p in hole]
            if max(xs) > min(xs) and max(ys) > min(ys):
                out.append((min(xs), min(ys), max(xs), max(ys)))
    return out


def _poly_edges(poly):
    n = len(poly)
    return [(poly[i], poly[(i + 1) % n]) for i in range(n)]


def _point_in_edges(p, edges):
    x, y = p
    hit = False
    for (ax, ay), (bx, by) in edges:
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            hit = not hit
    return hit


def _prepare_room_geom(room):
    """Room rects + a fast flag for whether its polygon/holes actually need point tests.

    When the room outline is the plain orthogonal boundary of its rects (no chamfer clip, no hole),
    being inside the rects is already being inside the polygon, so candidate tests can skip I.inside.
    """
    rects = _room_rects(room)
    if not rects:
        return {"rects": [], "poly": None, "poly_edges": [], "hole_edges": [], "poly_needed": False}
    poly = room.get("polygon")
    holes = [h for h in (room.get("holes") or ()) if isinstance(h, (list, tuple)) and len(h) >= 3]
    poly_needed = bool(holes)
    if not poly_needed and isinstance(poly, list) and len(poly) >= 3:
        bx0 = min(r[0] for r in rects)
        by0 = min(r[1] for r in rects)
        bx1 = max(r[2] for r in rects)
        by1 = max(r[3] for r in rects)
        rect_area = sum((r[2] - r[0]) * (r[3] - r[1]) for r in rects)
        n = len(poly)
        poly_area = abs(sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1]
                            for i in range(n))) / 2.0
        rect_poly = (len(poly) == 4 and
                     abs(min(p[0] for p in poly) - bx0) < 1e-4 and
                     abs(max(p[0] for p in poly) - bx1) < 1e-4 and
                     abs(min(p[1] for p in poly) - by0) < 1e-4 and
                     abs(max(p[1] for p in poly) - by1) < 1e-4)
        poly_needed = not (rect_poly or abs(poly_area - rect_area) <= max(1e-3, 1e-4 * rect_area))
    poly_edges = _poly_edges(poly) if poly_needed and isinstance(poly, list) and len(poly) >= 3 else []
    hole_edges = [_poly_edges(h) for h in holes] if poly_needed else []
    return {"rects": rects, "poly": poly if poly_edges else None,
            "poly_edges": poly_edges, "hole_edges": hole_edges,
            "holes": holes if poly_needed else [], "poly_needed": poly_needed}


def _point_in_geom(geom, p):
    if not geom["poly_needed"]:
        return True
    if geom["poly_edges"] and not _point_in_edges(p, geom["poly_edges"]):
        return False
    for edges in geom["hole_edges"]:
        if _point_in_edges(p, edges):
            return False
    return True


def _room_has_point(room, p, geom=None):
    if geom is not None:
        if not any(_point_in_rect(p, r) for r in geom["rects"]):
            return False
        return _point_in_geom(geom, p)
    rects = _room_rects(room)
    if not any(_point_in_rect(p, r) for r in rects):
        return False
    poly = room.get("polygon")
    if isinstance(poly, list) and len(poly) >= 3 and not I.inside(p, poly):
        return False
    for hole in room.get("holes") or ():
        if isinstance(hole, list) and len(hole) >= 3 and I.inside(p, hole):
            return False
    return True


def _rect_in_polygon(room, rect, geom=None):
    if geom is not None:
        if not geom["poly_needed"]:
            return True
        poly_edges = geom["poly_edges"]
        hole_edges = geom["hole_edges"]
    else:
        poly = room.get("polygon")
        poly_edges = _poly_edges(poly) if isinstance(poly, list) and len(poly) >= 3 else []
        hole_edges = [_poly_edges(h) for h in (room.get("holes") or ())
                      if isinstance(h, list) and len(h) >= 3]
    if not hole_edges and not poly_edges:
        return True
    x0, y0, x1, y1 = rect
    w, h = x1 - x0, y1 - y0
    ins = min(0.003, w / 4.0, h / 4.0)
    if ins <= 0:
        return False
    pts = [(x0 + ins, y0 + ins), (x1 - ins, y0 + ins), (x1 - ins, y1 - ins), (x0 + ins, y1 - ins),
           ((x0 + x1) / 2.0, y0 + ins), ((x0 + x1) / 2.0, y1 - ins),
           (x0 + ins, (y0 + y1) / 2.0), (x1 - ins, (y0 + y1) / 2.0),
           ((x0 + x1) / 2.0, (y0 + y1) / 2.0)]
    for p in pts:
        if poly_edges and not _point_in_edges(p, poly_edges):
            return False
        for edges in hole_edges:
            if _point_in_edges(p, edges):
                return False
    return True


def _door_rect(door):
    c = float(door.get("c", 0.0))
    u = float(door.get("u", 0.0))
    half = max(float(door.get("hole_w", door.get("w", 1.0))), float(door.get("w", 1.0))) / 2.0 + 0.08
    t = float(door.get("t", 0.12))
    reach = t / 2.0 + DOOR_CLEAR
    if door.get("axis") == "x":
        return (c - reach, u - half, c + reach, u + half)
    return (u - half, c - reach, u + half, c + reach)


def _opening_keepout(spec, opening):
    if opening.get("kind") == "vent":
        return None
    try:
        quad = I.keep_box(spec, opening)
    except Exception:
        return None
    if not quad:
        return None
    xs = [float(p[0]) for p in quad]
    ys = [float(p[1]) for p in quad]
    return (min(xs) - KEEP_PAD, min(ys) - KEEP_PAD, max(xs) + KEEP_PAD, max(ys) + KEEP_PAD)


def _floor_context(level, graph, openings, spec, shell):
    walls = []
    wall_list = graph.get("walls") or []
    if 0 <= level < len(wall_list):
        for w in wall_list[level] or ():
            if isinstance(w, (list, tuple)) and len(w) >= 4:
                x0, y0, x1, y1 = (float(v) for v in w[:4])
                if x1 > x0 and y1 > y0:
                    walls.append((x0, y0, x1, y1))
    stair_rects = []
    for room in graph.get("rooms") or ():
        if int(room.get("floor", 0)) == level and room.get("kind") == "stair":
            stair_rects.extend(_room_rects(room))
    core = None
    c = spec.get("core")
    if isinstance(c, dict):
        try:
            core = (float(c["x"]), float(c["y"]), float(c["x"]) + float(c["w"]), float(c["y"]) + float(c["d"]))
        except (KeyError, TypeError, ValueError):
            core = None
    if core is not None:
        stair_rects.append(core)
    if tall.is_tall(spec) and tall.deck(spec, level):          # P370: the columns of an open floor
        stair_rects.extend(tuple(float(v) for v in c[:4]) for c in tall.columns(spec, level))
    # unique sorted stair rects so subtraction order is deterministic
    stair_rects = sorted(set(tuple(round(v, 4) for v in r) for r in stair_rects))
    keepouts = []
    for d in graph.get("doors") or ():
        if int(d.get("floor", 0)) == level:
            keepouts.append(_door_rect(d))
    for o in openings:
        if int(o.get("floor", 0)) != level:
            continue
        ko = _opening_keepout(spec, o)
        if ko is not None:
            keepouts.append(ko)
    keepouts = sorted(set(tuple(round(v, 4) for v in r) for r in keepouts))
    blockers_place = list(walls) + [_expand_rect(r, STAIR_CLEAR) for r in stair_rects] + keepouts
    blockers_walk = list(walls) + stair_rects
    return {"walls": walls, "stair": stair_rects, "keepouts": keepouts,
            "blockers_place": blockers_place, "blockers_walk": blockers_walk,
            "core": core, "shell": shell, "shell_region": shell.region,
            "shell_edges": _poly_edges(shell.poly)}


def _floor_y(city, building, spec):
    placed = building.get("placed")
    if isinstance(placed, dict) and placed.get("origin") is not None and len(placed["origin"]) >= 3:
        return float(placed["origin"][1])
    if city.get("floor_y") is not None:
        return float(city["floor_y"])
    return 0.42


def _opening_approach_points(spec, openings, graph, room, level):
    rid = room.get("id")
    rects = _room_rects(room)
    pts = []
    window_map = graph.get("windows") or {}
    for o in openings:
        if int(o.get("floor", 0)) != level:
            continue
        if o.get("kind") not in I.DOORS:
            continue
        mapped = window_map.get(o.get("id"))
        if mapped is not None and mapped != rid:
            continue
        try:
            p = I.inner_point(spec, o, 0.5, 0.45)
        except Exception:
            continue
        if mapped == rid or any(_point_in_rect(p, r) for r in rects):
            pts.append((float(p[0]), float(p[1])))
    return pts


def _door_approach_points(room, doors, level):
    rid = room.get("id")
    rects = _room_rects(room)
    pts = []
    eps = 0.06
    for d in doors:
        if int(d.get("floor", 0)) != level:
            continue
        if rid not in (d.get("a"), d.get("b")):
            continue
        axis = d.get("axis")
        c = float(d.get("c", 0.0))
        u = float(d.get("u", 0.0))
        t = float(d.get("t", 0.12))
        sign = 0
        if axis == "x":
            for r in rects:
                if r[1] - eps <= u <= r[3] + eps:
                    if abs(r[0] - c) <= eps and r[2] > c + eps:
                        sign = 1
                        break
                    if abs(r[2] - c) <= eps and r[0] < c - eps:
                        sign = -1
                        break
        else:
            for r in rects:
                if r[0] - eps <= u <= r[2] + eps:
                    if abs(r[1] - c) <= eps and r[3] > c + eps:
                        sign = 1
                        break
                    if abs(r[3] - c) <= eps and r[1] < c - eps:
                        sign = -1
                        break
        if sign == 0:
            continue
        for off in (t / 2.0 + 0.35, t / 2.0 + 0.20, t / 2.0 + 0.60):
            p = (c + sign * off, u) if axis == "x" else (u, c + sign * off)
            if any(_point_in_rect(p, r) for r in rects):
                pts.append(p)
                break
    return pts


def _unique_points(points):
    out = []
    seen = set()
    for p in points:
        k = (round(p[0], 2), round(p[1], 2))
        if k not in seen:
            seen.add(k)
            out.append((float(p[0]), float(p[1])))
    return out


# ------------------------------------------------------------------------------------------ placement

def _orient_for_front(front, width, depth):
    fx, fy = front
    if abs(fx) > 0.5:
        sx, sy = depth, width
    else:
        sx, sy = width, depth
    phi = math.degrees(math.atan2(-fx, -fy))
    if abs(fx) < 0.5:
        phi = 0.0 if fy < 0 else 180.0
    else:
        phi = -90.0 if fx > 0 else 90.0
    return phi, sx, sy


def _wall_backed(shell, walls, cx, cy, front, width, depth):
    fx, fy = front
    # outward (behind the prop) is -front
    bx = cx - fx * (depth / 2.0 + 0.05)
    by = cy - fy * (depth / 2.0 + 0.05)
    px, py = -fy, fx  # along the back face
    for t in (-0.36 * width, 0.0, 0.36 * width):
        p = (bx + px * t, by + py * t)
        in_wall = any(_point_in_rect(p, w, 1e-4) for w in walls)
        if not in_wall and shell.has(shell.region, p):
            return False
    return True


def _wall_backed_in(context, cx, cy, front, width, depth):
    fx, fy = front
    bx = cx - fx * (depth / 2.0 + 0.05)
    by = cy - fy * (depth / 2.0 + 0.05)
    px, py = -fy, fx
    walls = context["walls"]
    shell_rects = context.get("shell_region")
    shell_edges = context.get("shell_edges")
    for t in (-0.36 * width, 0.0, 0.36 * width):
        p = (bx + px * t, by + py * t)
        if any(_point_in_rect(p, w, 1e-4) for w in walls):
            continue
        if shell_rects is not None and shell_edges is not None:
            in_shell = (any(r[0] - 1e-4 <= p[0] <= r[2] + 1e-4 and r[1] - 1e-4 <= p[1] <= r[3] + 1e-4
                            for r in shell_rects) and _point_in_edges(p, shell_edges))
            if in_shell:
                return False
        elif context["shell"].has(context["shell"].region, p):
            return False
    return True


def _whole_rects(rects, blockers):
    """P370: every largest free rectangle of a room, overlapping. reg_sub cuts the free floor into strips at each door
    and corner, and a bed that fits the room fits no strip."""
    if not rects:
        return []
    x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
    x1, y1 = max(r[2] for r in rects), max(r[3] for r in rects)
    free = [(x0, y0, x1, y1)]
    outside = I.reg_sub(free, rects) if len(rects) > 1 else []
    for b in list(outside) + list(blockers):
        cut = []
        for r in free:
            if b[0] >= r[2] - 1e-6 or b[2] <= r[0] + 1e-6 or b[1] >= r[3] - 1e-6 or b[3] <= r[1] + 1e-6:
                cut.append(r)
                continue
            cut += [p for p in ((r[0], r[1], b[0], r[3]), (b[2], r[1], r[2], r[3]), (r[0], r[1], r[2], b[1]), (r[0], b[3], r[2], r[3]))
                    if p[2] - p[0] > 0.1 and p[3] - p[1] > 0.1]
        cut = sorted(set(cut), key=lambda r: (-(r[2] - r[0]) * (r[3] - r[1]), r))
        free = []
        for r in cut:
            if not any(o[0] <= r[0] + 1e-6 and o[1] <= r[1] + 1e-6 and o[2] >= r[2] - 1e-6 and o[3] >= r[3] - 1e-6 for o in free):
                free.append(r)
    return free


def _wall_candidates(valid_rects, width, depth, rng, corner_only=False):
    sides = []
    for r in valid_rects:
        x0, y0, x1, y1 = r
        if x1 - x0 < depth + 2 * WALL_GAP or y1 - y0 < width + 2 * WALL_GAP:
            # orientation-specific fit is checked per side below; this side list is generic
            pass
        sides.append(("x", x0, y0, y1, 1))
        sides.append(("x", x1, y0, y1, -1))
        sides.append(("y", y0, x0, x1, 1))
        sides.append(("y", y1, x0, x1, -1))
    rng.shuffle(sides)
    for axis, face, lo, hi, inward in sides:
        if axis == "x":
            front = (float(inward), 0.0)
        else:
            front = (0.0, float(inward))
        phi, sx, sy = _orient_for_front(front, width, depth)
        across = depth
        along = width
        pos_lo = lo + along / 2.0 + WALL_GAP
        pos_hi = hi - along / 2.0 - WALL_GAP
        if pos_hi < pos_lo - 1e-7:
            continue
        if axis == "x":
            cx = face + inward * (across / 2.0 + WALL_GAP)
        else:
            cy = face + inward * (across / 2.0 + WALL_GAP)
        if pos_hi - pos_lo < 1e-6:
            positions = [(pos_lo + pos_hi) / 2.0]
        else:
            positions = [pos_lo, pos_hi]
            if not corner_only:
                n = max(1, int((pos_hi - pos_lo) / 0.15))
                for k in range(1, n):
                    positions.append(pos_lo + (pos_hi - pos_lo) * k / n)
        for pos in positions:
            if axis == "x":
                yield cx, pos, front, phi, sx, sy
            else:
                yield pos, cy, front, phi, sx, sy


def _free_candidates(valid_rects, width, depth, rng):
    options = []
    for r in valid_rects:
        x0, y0, x1, y1 = r
        for front, phi, a, b in ORIENTATIONS:
            sx = width if a == "width" else depth
            sy = width if b == "width" else depth
            if x1 - x0 < sx + 2 * WALL_GAP or y1 - y0 < sy + 2 * WALL_GAP:
                continue
            mx0 = x0 + sx / 2.0 + WALL_GAP
            mx1 = x1 - sx / 2.0 - WALL_GAP
            my0 = y0 + sy / 2.0 + WALL_GAP
            my1 = y1 - sy / 2.0 - WALL_GAP
            if mx1 < mx0 - 1e-7 or my1 < my0 - 1e-7:
                continue
            area = max(1e-4, (mx1 - mx0 + 0.05) * (my1 - my0 + 0.05))
            options.append((r, front, phi, sx, sy, mx0, mx1, my0, my1, area))
    if not options:
        return
    total = sum(o[-1] for o in options)
    for _ in range(140):
        pick = rng.random() * total
        acc = 0.0
        chosen = options[-1]
        for o in options:
            acc += o[-1]
            if pick <= acc:
                chosen = o
                break
        r, front, phi, sx, sy, mx0, mx1, my0, my1, _a = chosen
        cx = rng.uniform(mx0, mx1) if mx1 > mx0 else mx0
        cy = rng.uniform(my0, my1) if my1 > my0 else my0
        yield cx, cy, front, phi, sx, sy
    # systematic fallback (small rooms / tight spots)
    for r, front, phi, sx, sy, mx0, mx1, my0, my1, _a in options:
        pts = [(mx0, my0), (mx1, my0), (mx0, my1), (mx1, my1),
               ((mx0 + mx1) / 2.0, (my0 + my1) / 2.0)]
        if mx1 > mx0 and my1 > my0:
            for cx in (mx0, (mx0 + mx1) / 2.0, mx1):
                for cy in (my0, (my0 + my1) / 2.0, my1):
                    pts.append((cx, cy))
        for cx, cy in pts:
            yield cx, cy, front, phi, sx, sy


def _candidate_ok(box, rect, placed_boxes, context, front, width, depth, cx, cy, is_wall, room=None, geom=None):
    if box[0] < rect[0] - 1e-5 or box[1] < rect[1] - 1e-5 or box[2] > rect[2] + 1e-5 or box[3] > rect[3] + 1e-5:
        return False
    if geom is not None:
        if not _rect_in_polygon(room, box, geom):
            return False
    elif room is not None and not _rect_in_polygon(room, box):
        return False
    if is_wall and not _wall_backed_in(context, cx, cy, front, width, depth):
        return False
    for b in placed_boxes:
        if _box_hit(box, b, ITEM_GAP):
            return False
    return True


def _try_place(model, against, valid_rects, placed_boxes, context, rng, width, depth, need=False, room=None, geom=None):
    is_wall = "wall" in against or "corner" in against
    corner_only = "corner" in against
    if not valid_rects:
        return None
    if is_wall:
        gen = _wall_candidates(valid_rects, width, depth, rng, corner_only=corner_only)
    else:
        gen = _free_candidates(valid_rects, width, depth, rng)
    for cx, cy, front, phi, sx, sy in gen:
        if abs(sx - (depth if abs(front[0]) > 0.5 else width)) > 1e-6:
            continue
        box = (cx - sx / 2.0, cy - sy / 2.0, cx + sx / 2.0, cy + sy / 2.0)
        # find containing valid rect (generator uses one rect; check anyway)
        rect_ok = None
        for rect in valid_rects:
            if box[0] >= rect[0] - 1e-5 and box[1] >= rect[1] - 1e-5 and \
               box[2] <= rect[2] + 1e-5 and box[3] <= rect[3] + 1e-5:
                rect_ok = rect
                break
        if rect_ok is None:
            continue
        if _candidate_ok(box, rect_ok, placed_boxes, context, front, width, depth, cx, cy, is_wall, room, geom):
            return {"box": box, "front": front, "local_yaw": phi, "x": cx, "y": cy}
    return None


# ------------------------------------------------------------------------------------------ door paths

def _walk_grid(walk_rects, boxes, points, room_area, room=None, geom=None):
    """Are all door approach points in one connected walkable region?  (grid BFS)"""
    if not walk_rects:
        return True
    if not points:
        return True
    x0 = min(r[0] for r in walk_rects)
    y0 = min(r[1] for r in walk_rects)
    x1 = max(r[2] for r in walk_rects)
    y1 = max(r[3] for r in walk_rects)
    step = WALK_STEP
    nx = max(1, int(math.ceil((x1 - x0) / step)))
    ny = max(1, int(math.ceil((y1 - y0) / step)))
    blocked = bytearray(nx * ny)

    def cell_open(ix, iy):
        return 0 <= ix < nx and 0 <= iy < ny and not blocked[iy * nx + ix]

    def sample(cx, cy):
        if not any(r[0] - 1e-6 <= cx <= r[2] + 1e-6 and r[1] - 1e-6 <= cy <= r[3] + 1e-6 for r in walk_rects):
            return False
        if geom is not None:
            if geom["poly_needed"] and not _point_in_geom(geom, (cx, cy)):
                return False
        elif room is not None and not _room_has_point(room, (cx, cy)):
            return False
        for b in boxes:
            if b[0] - WALK_RADIUS <= cx <= b[2] + WALK_RADIUS and \
               b[1] - WALK_RADIUS <= cy <= b[3] + WALK_RADIUS:
                return False
        return True

    # mark blocked cells if outside floor or near furniture/walls
    for iy in range(ny):
        cy = y0 + (iy + 0.5) * step
        for ix in range(nx):
            cx = x0 + (ix + 0.5) * step
            if not sample(cx, cy):
                blocked[iy * nx + ix] = 1

    def nearest_cell(p):
        px, py = p
        if not any(r[0] - 1e-5 <= px <= r[2] + 1e-5 and r[1] - 1e-5 <= py <= r[3] + 1e-5 for r in walk_rects):
            return None
        for b in boxes:
            if b[0] - WALK_RADIUS <= px <= b[2] + WALK_RADIUS and b[1] - WALK_RADIUS <= py <= b[3] + WALK_RADIUS:
                return None
        base_ix = int((px - x0) / step)
        base_iy = int((py - y0) / step)
        best = None
        for rad in range(0, 4):
            for iy in range(base_iy - rad, base_iy + rad + 1):
                for ix in range(base_ix - rad, base_ix + rad + 1):
                    if not cell_open(ix, iy):
                        continue
                    cxp = x0 + (ix + 0.5) * step
                    cyp = y0 + (iy + 0.5) * step
                    # cell must be inside the floor, not just open flag
                    if not any(r[0] - 1e-6 <= cxp <= r[2] + 1e-6 and r[1] - 1e-6 <= cyp <= r[3] + 1e-6 for r in walk_rects):
                        continue
                    if geom is not None:
                        if geom["poly_needed"] and not _point_in_geom(geom, (cxp, cyp)):
                            continue
                    elif room is not None and not _room_has_point(room, (cxp, cyp)):
                        continue
                    d = (cxp - px) ** 2 + (cyp - py) ** 2
                    if best is None or d < best[0]:
                        best = (d, ix, iy)
            if best is not None:
                break
        return None if best is None else (best[1], best[2])

    starts = []
    for p in points:
        c = nearest_cell(p)
        if c is None:
            return False
        starts.append(c)
    if not starts:
        return True
    seen = bytearray(nx * ny)
    q = deque([starts[0]])
    seen[starts[0][1] * nx + starts[0][0]] = 1
    count = 0
    while q:
        ix, iy = q.popleft()
        count += 1
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            jx, jy = ix + dx, iy + dy
            if not cell_open(jx, jy) or seen[jy * nx + jx]:
                continue
            seen[jy * nx + jx] = 1
            q.append((jx, jy))
    for ix, iy in starts[1:]:
        if not seen[iy * nx + ix]:
            return False
    min_area = min(1.0, max(0.25, 0.08 * max(0.0, room_area)))
    return count * step * step >= min_area


def _enforce_paths(walk_rects, placed, points, room_area, room=None, geom=None):
    if not placed:
        return placed
    # a doormat or a floor mat (under 8 cm) is walked over, not round
    boxes = [p["box"] for p in placed if p.get("top", 1.0) > FLAT_TOP]
    if _walk_grid(walk_rects, boxes, points, room_area, room, geom):
        return placed
    # remove clutter first, then optional props, then required props, newest first in each class
    order = sorted(range(len(placed)), key=lambda i: (
        0 if placed[i].get("clutter") else (1 if not placed[i].get("need") else 2), -i))
    alive = set(range(len(placed)))
    for idx in order:
        if idx not in alive:
            continue
        trial_idx = [i for i in range(len(placed)) if i in alive and i != idx]
        trial_boxes = [placed[i]["box"] for i in trial_idx if placed[i].get("top", 1.0) > FLAT_TOP]
        if _walk_grid(walk_rects, trial_boxes, points, room_area, room, geom):
            alive.remove(idx)
            break
    # if still disconnected (should not happen), drop until it is
    for idx in order:
        if not alive:
            break
        trial_boxes = [placed[i]["box"] for i in sorted(alive) if placed[i].get("top", 1.0) > FLAT_TOP]
        if _walk_grid(walk_rects, trial_boxes, points, room_area, room, geom):
            break
        alive.discard(idx)
    return [placed[i] for i in sorted(alive)]


# ------------------------------------------------------------------------------------------ room furnish

def _place_room(spec, building, room, graph, openings, context, room_def, catalog, rng, level):
    rid = str(room.get("id"))
    geom = _prepare_room_geom(room)
    rects = geom["rects"]
    if not rects:
        return []
    holes = _hole_boxes(room)
    valid_rects = _whole_rects(rects, context["blockers_place"] + holes)
    walk_rects = I.reg_sub(rects, context["blockers_walk"] + holes)
    if not valid_rects:
        return []
    placed = []
    placed_boxes = []
    placed_tops = []     # height of each floor piece (parallel to placed_boxes)
    lifted = []          # P301: wall-hung pieces and pieces standing on another piece (z0 > 0)

    def do_place(model, against, loot, need, clutter):
        info = catalog.get(model)
        size = _model_size(info)
        if size is None:
            return False
        width, depth = size[0], size[2]
        cand = _try_place(model, against, valid_rects, placed_boxes, context, rng, width, depth,
                          need=need, room=room, geom=geom)
        if cand is None:
            return False
        item = {
            "model": model,
            "box": cand["box"],
            "x": cand["x"],
            "y": cand["y"],
            "local_yaw": cand["local_yaw"],
            "front": cand["front"],
            "z0": 0.0,
            "top": size[1],
            "loot": loot,
            "need": need,
            "clutter": clutter,
            "order": len(placed),
            "on_count": 0,
        }
        placed.append(item)
        placed_boxes.append(cand["box"])
        placed_tops.append(size[1])
        return True

    def put(model, box, cx, cy, front, phi, top, loot, need, z0=0.0):
        placed.append({"model": model, "box": box, "x": cx, "y": cy, "local_yaw": phi, "front": front, "z0": z0,
                       "top": top, "loot": loot, "need": need, "clutter": False, "order": len(placed), "on_count": 0})
        if z0 == 0.0:
            placed_boxes.append(box)
            placed_tops.append(top)

    def fits(box):
        return not I.reg_sub([box], valid_rects) and _rect_in_polygon(room, box, geom) \
            and not any(_box_hit(box, b, 0.0) for b in placed_boxes)

    def do_rows(entry, model, n, loot, need):
        """P370: ordered rows with aisles (pews, cinema seats, racks), see rooms/README.md. Returns how many stand."""
        width, top, depth = _model_size(catalog.get(model))
        face = entry.get("face", "back")
        face = rng.choice(face) if isinstance(face, list) else face
        front = {"street": (0.0, -1.0), "back": (0.0, 1.0), "left": (-1.0, 0.0), "right": (1.0, 0.0)}[face]
        gap, block = float(entry.get("gap", 0.02)), max(1, int(entry.get("block", 4)))
        seat = _resolve_model(entry["seat"], catalog) if entry.get("seat") else None       # a chair pulled up to each piece
        aisle, margin = float(entry.get("aisle", 1.2)), float(entry.get("margin", 0.9))
        pair = bool(entry.get("pair"))
        pitch = max(float(entry.get("pitch", depth + 1.1)), depth + 0.02)
        phi, sx, sy = _orient_for_front(front, width, depth)
        x0, y0, x1, y1 = I.reg_bbox(rects)
        along_x = abs(front[0]) < 0.5                         # the row runs across the way the pieces face
        a0, a1, b0, b1 = (x0, x1, y0, y1) if along_x else (y0, y1, x0, x1)
        a0, a1, b0, b1 = a0 + margin, a1 - margin, b0 + margin, b1 - margin
        spots, a, k = [], 0.0, 0
        while a + width <= a1 - a0 + 1e-6:
            spots.append(a + width / 2)
            k += 1
            a += width + (aisle if k % block == 0 else gap)
        if not spots:
            return 0
        shift = a0 + ((a1 - a0) - (spots[-1] + width / 2)) / 2          # the whole pattern in the middle of the room
        lines, b, sign = [], b0 + depth / 2, front[1] if along_x else front[0]
        while b + depth / 2 <= b1 + 1e-6:
            if pair and b + depth * 1.5 <= b1 + 1e-6:         # back to back
                lines += [(b, -1.0), (b + depth + 0.01, 1.0)]
                b += depth + pitch
            else:
                lines.append((b, sign))
                b += pitch
        rows = max(1, math.ceil(n / (0.8 * len(spots))))
        if entry.get("per") and rows < len(lines):            # fewer rows than would fit: over the whole room, not in one end
            lines = [lines[round((k + 0.5) * len(lines) / rows - 0.5)] for k in range(rows)]
        made = 0
        for c, way in lines:
            fr = ((0.0, way) if along_x else (way, 0.0))
            turn, sx, sy = _orient_for_front(fr, width, depth)
            for s in spots:
                if made >= n:
                    return made
                if rng.random() < float(entry.get("lost", 0.05)):
                    continue
                cx, cy = (shift + s, c) if along_x else (c, shift + s)
                box = (cx - sx / 2, cy - sy / 2, cx + sx / 2, cy + sy / 2)
                if fits(box):
                    put(model, box, cx, cy, fr, turn, top, loot, need)
                    made += 1
                    if seat and rng.random() < 0.85:
                        sw, stop, sd = _model_size(catalog.get(seat))
                        back = (-fr[0], -fr[1])               # it looks at the piece
                        sturn, tx, ty = _orient_for_front(back, sw, sd)
                        out, slip = depth / 2 + sd / 2 + 0.04 + 0.3 * rng.random(), (rng.random() - 0.5) * 0.5
                        px, py = cx + fr[0] * out + abs(fr[1]) * slip, cy + fr[1] * out + abs(fr[0]) * slip
                        sbox = (px - tx / 2, py - ty / 2, px + tx / 2, py + ty / 2)
                        if fits(sbox):
                            put(seat, sbox, px, py, back, sturn, stop, None, False)
        return made

    def do_wall_mid(entry, model, n, loot, need):
        """P370: near the middle of the wall the piece turns its back to (`face`: where it looks): an altar, a screen."""
        width, top, depth = _model_size(catalog.get(model))
        front = {"street": (0.0, -1.0), "back": (0.0, 1.0), "left": (-1.0, 0.0), "right": (1.0, 0.0)}[entry.get("face", "street")]
        turn, sx, sy = _orient_for_front(front, width, depth)
        off = float(entry.get("off", 0.0))                    # metres out from the wall
        lift = float(entry.get("height", 0.0))                # hung over whatever stands there
        x0, y0, x1, y1 = I.reg_bbox(rects)
        across = 0 if abs(front[0]) < 0.5 else 1
        mid, wall = ((x0 + x1) / 2, y1 if front[1] < 0 else y0) if across == 0 else ((y0 + y1) / 2, x1 if front[0] < 0 else x0)
        mid += float(entry.get("aside", 0.0))                  # P373: metres along the wall from its middle
        sign = front[1] if across == 0 else front[0]
        made = 0
        for deep in range(1 if lift else 50):
            c = wall + sign * (depth / 2 + WALL_GAP + off + deep * 0.1)
            for k in range(0, 60):
                u = mid + (1 if k % 2 else -1) * ((k + 1) // 2) * 0.15
                cx, cy = (u, c) if across == 0 else (c, u)
                box = (cx - sx / 2, cy - sy / 2, cx + sx / 2, cy + sy / 2)
                if made < n and (_rect_in_polygon(room, box, geom) if lift else fits(box)):
                    put(model, box, cx, cy, front, turn, top, loot, need, lift)
                    made += 1
            if made:
                break
        return made

    def do_wall_row(entry, model, n, loot, need):
        """P370: pieces side by side along the wall with the most room for them (washing machines, lockers)."""
        width, top, depth = _model_size(catalog.get(model))
        step, best = width + float(entry.get("gap", 0.03)), []
        for r in sorted(valid_rects, key=lambda r: -(max(r[2] - r[0], r[3] - r[1])))[:14]:
            for axis, face, lo, hi, inward in (("x", r[0], r[1], r[3], 1), ("x", r[2], r[1], r[3], -1),
                                               ("y", r[1], r[0], r[2], 1), ("y", r[3], r[0], r[2], -1)):
                fr = (float(inward), 0.0) if axis == "x" else (0.0, float(inward))
                turn, sx, sy = _orient_for_front(fr, width, depth)
                line, u = [], lo + width / 2 + WALL_GAP
                while u + width / 2 <= hi and len(line) < n:
                    c = face + inward * (depth / 2 + WALL_GAP)
                    cx, cy = (c, u) if axis == "x" else (u, c)
                    box = (cx - sx / 2, cy - sy / 2, cx + sx / 2, cy + sy / 2)
                    if fits(box) and _wall_backed_in(context, cx, cy, fr, width, depth):
                        line.append((box, cx, cy, fr, turn))
                        u += step
                    else:
                        u += 0.15
                if len(line) > len(best):
                    best = line
        for box, cx, cy, fr, turn in best:
            put(model, box, cx, cy, fr, turn, top, loot, need)
        return len(best)

    def _lifted_free(box, z0, z1, ignore=None):
        for it in lifted:
            if it is ignore:
                continue
            if it["z0"] < z1 - 1e-6 and it["z1"] > z0 + 1e-6 and _box_hit(box, it["box"], ITEM_GAP):
                return False
        return True

    def do_hung(model, height, loot):
        """A wall-hung piece: against a wall, `height` m above the floor, clear of whatever reaches that high."""
        size = _model_size(catalog.get(model))
        if size is None:
            return False
        z0, z1 = float(height), float(height) + size[1]
        blockers = [b for b, top in zip(placed_boxes, placed_tops) if top > z0 + 0.02]
        blockers += [it["box"] for it in lifted if it["z0"] < z1 - 1e-6 and it["z1"] > z0 + 1e-6]
        blockers += [p["box"] for p in placed if p["z0"] > 0 and p["z0"] < z1 and p["z0"] + p["top"] > z0]
        cand = _try_place(model, "wall", valid_rects, blockers, context, rng, size[0], size[2],
                          room=room, geom=geom)
        if cand is None:
            return False
        lifted.append({"model": model, "box": cand["box"], "x": cand["x"], "y": cand["y"],
                       "local_yaw": cand["local_yaw"], "front": cand["front"], "z0": z0, "z1": z1,
                       "loot": loot, "need": False, "clutter": False, "host": None})
        return True

    def do_ceiling(model, n, loot):
        """P373: hung from the ceiling over the middle of the room's longest rectangle, `n` in a line, clear of
        whatever reaches up to it. Never under head height."""
        size = _model_size(catalog.get(model))
        if size is None:
            return
        w, h, d = size
        clear = (spec["ground_h"] if level == 0 else spec["floor_h"]) - I.SLAB
        z0 = clear - h
        if z0 < 2.1:
            return
        x0, y0, x1, y1 = max(rects, key=lambda r: ((r[2] - r[0]) * (r[3] - r[1]), r))
        for k in range(n):
            t = (k + 0.5) / n
            cx, cy = (x0 + (x1 - x0) * t, (y0 + y1) / 2) if x1 - x0 >= y1 - y0 else ((x0 + x1) / 2, y0 + (y1 - y0) * t)
            box = (cx - w / 2, cy - d / 2, cx + w / 2, cy + d / 2)
            if any(top > z0 and _box_hit(box, b, 0.0) for b, top in zip(placed_boxes, placed_tops)) \
                    or not _rect_in_polygon(room, box, geom) or not _lifted_free(box, z0, clear):
                continue
            lifted.append({"model": model, "box": box, "x": cx, "y": cy, "local_yaw": 0.0, "front": (0.0, -1.0),
                           "z0": z0, "z1": clear, "loot": loot, "need": False, "clutter": False, "host": None})

    def do_on(model, hosts, loot, height=None):
        """A piece standing on top of a placed floor piece whose model (or catalog group) is in `hosts`;
        with `height` it hangs that high over the host instead (a range hood over the stove)."""
        size = _model_size(catalog.get(model))
        if size is None:
            return False
        w, h, d = size
        cands = [p for p in placed if not p["clutter"] and (
            p["model"] in hosts or (catalog.get(p["model"]) or {}).get("group") in hosts)]
        rng.shuffle(cands)
        cands.sort(key=lambda p: p["on_count"])   # the emptiest surface first
        for host in cands:
            hx0, hy0, hx1, hy1 = host["box"]
            hfront = host["front"]
            sx, sy = (d, w) if abs(hfront[0]) > 0.5 else (w, d)
            z0 = _model_size(catalog.get(host["model"]))[1] if height is None else float(height)
            if height is None:
                if sx > hx1 - hx0 - 0.04 or sy > hy1 - hy0 - 0.04:
                    continue
                spots = [(rng.uniform(hx0 + sx / 2 + 0.02, hx1 - sx / 2 - 0.02),
                          rng.uniform(hy0 + sy / 2 + 0.02, hy1 - sy / 2 - 0.02)) for _ in range(14)]
            else:
                hcx, hcy = host["x"], host["y"]
                # centred on the host, flush with its back, nudged along the wall
                bx = hcx - hfront[0] * ((hx1 - hx0) / 2.0 - sx / 2.0)
                by = hcy - hfront[1] * ((hy1 - hy0) / 2.0 - sy / 2.0)
                along = (0.0, 1.0) if abs(hfront[0]) > 0.5 else (1.0, 0.0)
                spots = [(bx + along[0] * t, by + along[1] * t) for t in (0.0, 0.15, -0.15, 0.3, -0.3)]
            for cx, cy in spots:
                box = (cx - sx / 2.0, cy - sy / 2.0, cx + sx / 2.0, cy + sy / 2.0)
                if height is not None:
                    if any(top > z0 + 0.02 and _box_hit(box, b, 0.0)
                           for b, top, pl in zip(placed_boxes, placed_tops, placed) if pl is not host):
                        continue
                    if not _rect_in_polygon(room, box, geom) or not any(
                            box[0] >= r[0] - 1e-5 and box[1] >= r[1] - 1e-5 and box[2] <= r[2] + 1e-5 and
                            box[3] <= r[3] + 1e-5 for r in valid_rects):
                        continue      # keep clear of doors, windows and the stair core like any piece
                if _lifted_free(box, z0, z0 + h):
                    lifted.append({"model": model, "box": box, "x": cx, "y": cy,
                                   "local_yaw": host["local_yaw"], "front": hfront, "z0": z0, "z1": z0 + h,
                                   "loot": loot, "need": False, "clutter": False, "host": host})
                    host["on_count"] += 1
                    return True
        return False

    room_area = sum((r[2] - r[0]) * (r[3] - r[1]) for r in walk_rects)
    props = room_def.get("props") if isinstance(room_def, dict) else []
    if not isinstance(props, list):
        props = []
    requests = []
    lifted_requests = []
    for idx, entry in enumerate(props):
        if not isinstance(entry, dict):
            continue
        model = _resolve_model(entry.get("model"), catalog)
        if model is None or _model_size(catalog.get(model)) is None:
            continue
        if entry.get("ground") and level:     # P373: shop gear stays out of the flats above a shop with the same room kinds
            continue
        lo, hi = _count_range(entry.get("count", [1, 1]))
        n = rng.randint(lo, hi)
        if entry.get("per") and room_area >= float(entry.get("from", 100)):      # P370: a big floor holds more
            n += min(int(entry.get("most", 99)), int(room_area / float(entry["per"])))
        if n <= 0:
            continue
        against = str(entry.get("against") or "floor").strip().lower()
        need = bool(entry.get("need", False))
        loot = _loot_for(model, catalog, room_def, entry.get("loot"))
        if entry.get("on") or entry.get("above"):
            # P301: "on" stands on a placed piece (a monitor on a desk); "above" hangs `height` m over one
            # (a range hood over the stove)
            host = entry.get("on") or entry.get("above")
            host = host if isinstance(host, list) else [host]
            height = float(entry.get("height", 1.5)) if entry.get("above") else None
            lifted_requests.append((idx, model, ("on", set(str(o) for o in host), height), n, loot))
        elif against == "ceiling":
            lifted_requests.append((idx, model, ("ceiling",), n, loot))
        elif against in ("hung", "wall-hung", "wall_hung"):    # P301: on a wall, `height` m up
            lifted_requests.append((idx, model, ("hung", float(entry.get("height", 1.4))), n, loot))
        else:
            requests.append((0 if need else 1, idx, model, against, n, loot, need, entry))
    requests.sort(key=lambda r: (r[0], r[1]))
    for _prio, _idx, model, against, n, loot, need, entry in requests:
        if against in ("rows", "wall-row", "wall-mid"):
            {"rows": do_rows, "wall-row": do_wall_row, "wall-mid": do_wall_mid}[against](entry, model, n, loot, need)
            continue
        for _ in range(n):
            if not do_place(model, against, loot, need, False):
                break

    clutter = room_def.get("clutter") if isinstance(room_def, dict) else []
    if isinstance(clutter, list):
        for c in clutter:
            if isinstance(c, str):
                model_name, cagainst, ccount, cloot = c, "floor", 1, None
            elif isinstance(c, dict):
                model_name = c.get("model")
                cagainst = str(c.get("against") or "floor").strip().lower()
                lo, hi = _count_range(c.get("count", [1, 1]))
                ccount = rng.randint(lo, hi)
                cloot = c.get("loot")
            else:
                continue
            if ccount <= 0:
                continue
            model = _resolve_model(model_name, catalog)
            if model is None or _model_size(catalog.get(model)) is None:
                continue
            loot = _loot_for(model, catalog, room_def, cloot)
            for _ in range(ccount):
                if not do_place(model, cagainst, loot, False, True):
                    break

    for _idx, model, spec_, n, loot in lifted_requests:     # last: they sit on / above what stands
        if spec_[0] == "ceiling":
            do_ceiling(model, n, loot)
            continue
        for _ in range(n):
            if spec_[0] == "on":
                ok = do_on(model, spec_[1], loot, spec_[2])
            else:
                ok = do_hung(model, spec_[1], loot)
            if not ok:
                break

    if not placed:
        return []
    points = _unique_points(
        _door_approach_points(room, graph.get("doors") or [], level) +
        _opening_approach_points(spec, openings, graph, room, level))
    placed = _enforce_paths(walk_rects, placed, points, float(room.get("area", sum(
        (r[2] - r[0]) * (r[3] - r[1]) for r in rects))), room=room, geom=geom)
    standing = {id(p) for p in placed}
    return placed + [it for it in lifted if it["host"] is None or id(it["host"]) in standing]


# ------------------------------------------------------------------------------------------ built-in dictionaries
# Fallback only when rooms/<name>.json is absent: all models are real assets/props catalog ids.

def _e(model, count=(1, 1), against="wall", need=False):
    d = {"model": model, "count": list(count), "against": against}
    if need:
        d["need"] = True
    return d


def _room(props, clutter=None, loot=None):
    out = {"props": props}
    if clutter:
        out["clutter"] = list(clutter)
    if loot is not None:
        out["loot"] = loot
    return out


_BATH = _room([
    _e("toilet", (1, 1), "wall", True),
    _e("washbasin_closed", (1, 1), "wall", True),
    _e("bathtub", (0, 1)),
    _e("bathroom_shelves_closed", (0, 1)),
    _e("pedal_bin_closed", (0, 1)),
], loot="Default")

_KITCHEN = _room([
    _e("fridge_closed", (1, 1), "wall", True),
    _e("stove_closed", (1, 1), "wall", True),
    _e("kitchen_sink_closed", (1, 1), "wall", True),
    _e("kitchen_base_closed", (1, 2)),
    _e("kitchen_wall_closed", (0, 1)),
    _e("microwave_closed", (0, 1)),
    _e("dining_table", (0, 1)),
    _e("dining_chair", (0, 3)),
], clutter=["cardboard_box_closed"], loot="Kitchen")

_LIVING = _room([
    _e("sofa", (1, 1), "wall", True),
    _e("coffee_table", (1, 1), "floor"),
    _e("tv", (0, 1), "wall"),
    _e("sideboard_closed", (0, 1)),
    _e("armchair", (0, 1), "floor"),
    _e("floor_lamp", (0, 1), "wall"),
], clutter=["cardboard_box_closed"], loot="Living")

_BEDROOM = _room([
    _e("bed", (1, 1), "wall", True),
    _e("wardrobe_closed", (0, 1)),
    _e("nightstand_closed", (0, 2)),
    _e("drawers_closed", (0, 1)),
    _e("floor_lamp", (0, 1), "wall"),
], clutter=["cardboard_box_closed"], loot="Bedroom")

_STORAGE = _room([
    _e("shelf_full", (1, 3)),
    _e("cabinet_closed", (0, 2)),
    _e("cardboard_box_closed", (0, 3), "floor"),
    _e("crate_legs_closed", (0, 2), "floor"),
], clutter=["cardboard_box_closed"], loot="Default")

_HALL = _room([_e("floor_lamp", (0, 1), "wall")], loot="Default")

_OFFICE = _room([
    _e("desk_closed", (1, 1), "wall", True),
    _e("office_chair", (1, 1), "floor", True),
    _e("filing_cabinet_closed", (0, 2)),
    _e("shelf_full", (0, 1)),
    _e("floor_lamp", (0, 1), "wall"),
], clutter=["file_box_closed"], loot="Office")

_OFFICE_OPEN = _room([
    _e("desk_closed", (2, 4), "wall", True),
    _e("office_chair", (2, 4), "floor"),
    _e("filing_cabinet_closed", (1, 2)),
    _e("shelf_full", (0, 1)),
    _e("floor_lamp", (0, 1), "wall"),
], clutter=["file_box_closed"], loot="Office")

_MEETING = _room([
    _e("dining_table", (1, 1), "wall", True),
    _e("dining_chair", (2, 4), "floor"),
    _e("media_unit_closed", (0, 1)),
    _e("shelf_full", (0, 1)),
], loot="Office")

_SHOP = _room([
    _e("checkout_counter_closed", (1, 1), "wall", True),
    _e("shop_shelf_closed", (2, 4)),
    _e("display_fridge_closed", (0, 1)),
    _e("drink_cooler_closed", (0, 1)),
    _e("produce_stand_closed", (0, 1), "floor"),
    _e("bin_counter_closed", (0, 1)),
], clutter=["shopping_basket_closed", "grocery_bag_closed", "shopping_cart_closed"], loot="Default")

_BACK_ROOM = _room([
    _e("shelf_full", (1, 3)),
    _e("cabinet_closed", (0, 2)),
    _e("cardboard_box_closed", (1, 3), "floor"),
    _e("desk_closed", (0, 1)),
    _e("filing_cabinet_closed", (0, 1)),
], clutter=["cardboard_box_closed"], loot="Default")

_INDUSTRIAL_SHOP = _room([
    _e("pallet_load_closed", (1, 3), "floor"),
    _e("crate_legs_closed", (1, 3), "floor"),
    _e("crate_wheels_closed", (0, 2), "floor"),
    _e("shelf_full", (1, 2)),
    _e("shop_shelf_closed", (0, 2)),
    _e("cabinet_closed", (0, 1)),
], clutter=["cardboard_box_closed"], loot="Default")

_INDUSTRIAL_BACK = _room([
    _e("pallet_load_closed", (1, 3), "floor"),
    _e("crate_legs_closed", (1, 3), "floor"),
    _e("crate_wheels_closed", (0, 2), "floor"),
    _e("shelf_full", (1, 3)),
    _e("cabinet_closed", (0, 1)),
    _e("cardboard_box_closed", (0, 2), "floor"),
], clutter=["cardboard_box_closed"], loot="Default")

_PIZZA_SHOP = _room([
    _e("checkout_counter_closed", (1, 1), "wall", True),
    _e("dining_table", (1, 3), "floor"),
    _e("dining_chair", (2, 6), "floor"),
    _e("display_fridge_closed", (1, 2)),
    _e("drink_cooler_closed", (0, 1)),
    _e("bin_counter_closed", (0, 1)),
], clutter=["shopping_basket_closed", "grocery_bag_closed"], loot="Default")

_BURGER_SHOP = _room([
    _e("checkout_counter_closed", (1, 1), "wall", True),
    _e("dining_table", (1, 3), "floor"),
    _e("dining_chair", (2, 6), "floor"),
    _e("display_fridge_closed", (1, 2)),
    _e("drink_cooler_closed", (0, 1)),
    _e("bin_counter_closed", (0, 1)),
], clutter=["shopping_basket_closed", "grocery_bag_closed"], loot="Default")

_SUPERMARKET_SHOP = _room([
    _e("gondola_closed", (2, 4), "floor"),
    _e("shop_shelf_closed", (2, 4)),
    _e("produce_stand_closed", (1, 3), "floor"),
    _e("display_fridge_closed", (1, 2)),
    _e("ice_chest_closed", (0, 1)),
    _e("checkout_counter_closed", (1, 2), "wall", True),
    _e("shopping_cart_closed", (0, 2), "wall"),
], clutter=["shopping_cart_closed", "shopping_basket_closed", "grocery_bag_closed"], loot="Default")

_CONVENIENCE_SHOP = _room([
    _e("shop_shelf_closed", (2, 4)),
    _e("display_fridge_closed", (1, 2)),
    _e("drink_cooler_closed", (1, 2)),
    _e("endcap_stand_closed", (0, 2), "floor"),
    _e("checkout_counter_closed", (1, 1), "wall", True),
    _e("bin_counter_closed", (0, 1)),
], clutter=["shopping_basket_closed", "grocery_bag_closed"], loot="Default")


def _merge(base, extra):
    out = {k: v for k, v in base.items()}
    out.update(extra)
    return out


_RESIDENTIAL = {
    "living": _LIVING, "kitchen": _KITCHEN, "bedroom": _BEDROOM, "bathroom": _BATH,
    "storage": _STORAGE, "hall": _HALL, "corridor": _room([], loot="Default"),
}
_COMMERCIAL = {
    "shop": _SHOP, "back_room": _BACK_ROOM, "storage": _STORAGE, "bathroom": _BATH,
    "hall": _HALL, "corridor": _room([], loot="Default"),
    "office": _OFFICE, "office_open": _OFFICE_OPEN, "meeting": _MEETING,
}
_OFFICE_DICT = {
    "office_open": _OFFICE_OPEN, "office": _OFFICE, "meeting": _MEETING,
    "bathroom": _BATH, "storage": _STORAGE, "hall": _HALL,
    "corridor": _room([], loot="Default"),
}
_INDUSTRIAL = _merge(_OFFICE_DICT, {
    "shop": _INDUSTRIAL_SHOP, "back_room": _INDUSTRIAL_BACK, "storage": _INDUSTRIAL_BACK,
    "warehouse": _INDUSTRIAL_SHOP, "loading": _INDUSTRIAL_SHOP, "loading_bay": _INDUSTRIAL_SHOP,
    "workshop": _room([
        _e("cart_table", (1, 2), "floor", True), _e("cabinet_closed", (1, 2)),
        _e("shelf_full", (1, 2)), _e("crate_legs_closed", (1, 2), "floor"),
        _e("pallet_load_closed", (0, 2), "floor"),
    ], clutter=["cardboard_box_closed"], loot="Default"),
})

_SCHOOL = {
    "hall": _HALL, "reception": _OFFICE, "gym": _room([
        _e("dumbbell_rack_closed", (1, 2)), _e("kettlebell_rack_closed", (0, 2)),
        _e("weight_bench", (1, 2), "floor"), _e("bath_bench_closed", (0, 2)),
    ], loot="Default"),
    "assembly_hall": _room([
        _e("dining_chair", (3, 6), "floor"), _e("shelf_full", (0, 2)),
        _e("cabinet_closed", (0, 1)),
    ], loot="Default"),
    "canteen": _room([
        _e("dining_table", (2, 4), "floor"), _e("dining_chair", (4, 8), "floor"),
        _e("bin_counter_closed", (1, 1), "wall"), _e("display_fridge_closed", (0, 1)),
    ], clutter=["grocery_bag_closed"], loot="Default"),
    "kitchen": _KITCHEN, "toilet_boys": _BATH, "toilet_girls": _BATH,
    "toilet": _BATH, "bathroom": _BATH, "nurse": _room([
        _e("desk_closed", (1, 1), "wall", True), _e("office_chair", (1, 1), "floor"),
        _e("filing_cabinet_closed", (0, 1)), _e("bed", (0, 1), "wall"),
        _e("washbasin_closed", (0, 1)),
    ], loot="Office"),
    "staff_room": _room([
        _e("desk_closed", (1, 2), "wall"), _e("office_chair", (1, 2), "floor"),
        _e("shelf_full", (1, 1)), _e("floor_lamp", (0, 1), "wall"),
        _e("cabinet_closed", (0, 1)),
    ], loot="Office"),
    "storage": _STORAGE, "classroom": _room([
        _e("desk_closed", (2, 4), "wall"), _e("office_chair", (2, 4), "floor"),
        _e("book_rack_closed", (1, 2), "wall"), _e("shelf_full", (0, 1)),
    ], loot="Default"),
    "corridor": _room([], loot="Default"), "janitor": _room([
        _e("cabinet_closed", (1, 2)), _e("shelf_full", (1, 1)),
        _e("pedal_bin_closed", (0, 1)), _e("cardboard_box_closed", (0, 1), "floor"),
    ], clutter=["cardboard_box_closed"], loot="Default"),
    "science_lab": _room([
        _e("desk_closed", (2, 3), "wall"), _e("office_chair", (1, 2), "floor"),
        _e("cabinet_closed", (1, 2)), _e("shelf_full", (1, 1)),
    ], loot="Default"),
    "library": _room([
        _e("shelf_full", (2, 4)), _e("book_rack_closed", (1, 2), "wall"),
        _e("desk_closed", (1, 1), "wall"), _e("office_chair", (1, 1), "floor"),
    ], loot="Default"),
    "computer_room": _room([
        _e("desk_closed", (2, 4), "wall"), _e("office_chair", (2, 4), "floor"),
        _e("filing_cabinet_closed", (1, 1)), _e("shelf_full", (0, 1)),
    ], loot="Office"),
    "office": _OFFICE,
}

_HOSPITAL = {
    "bathroom": _BATH, "toilet": _BATH, "corridor": _room([], loot="Default"),
    "exam": _room([
        _e("desk_closed", (1, 1), "wall", True), _e("office_chair", (1, 1), "floor"),
        _e("bath_bench_closed", (1, 1)), _e("washbasin_closed", (0, 1)),
        _e("cabinet_closed", (0, 1)),
    ], loot="Office"),
    "linen": _room([
        _e("shelf_full", (1, 2)), _e("cabinet_closed", (1, 1)),
        _e("bathroom_shelves_closed", (0, 1)),
    ], loot="Default"),
    "office": _OFFICE, "records": _room([
        _e("filing_cabinet_closed", (1, 2)), _e("shelf_full", (1, 2)),
        _e("desk_closed", (1, 1), "wall"),
    ], loot="Office"),
    "plant": _INDUSTRIAL_BACK, "loading": _INDUSTRIAL_SHOP,
    "storage": _STORAGE, "morgue": _room([
        _e("cabinet_closed", (1, 2)), _e("shelf_full", (1, 2)),
    ], loot="Default"),
    "single": _room([
        _e("bed", (1, 1), "wall", True), _e("nightstand_closed", (0, 1)),
        _e("cabinet_closed", (0, 1)), _e("office_chair", (0, 1), "floor"),
    ], loot="Default"),
    "ward": _room([
        _e("bed", (2, 4), "wall", True), _e("nightstand_closed", (1, 2)),
        _e("cabinet_closed", (0, 1)), _e("bath_bench_closed", (0, 1)),
    ], loot="Default"),
    "icu": _room([
        _e("bed", (1, 2), "wall"), _e("cabinet_closed", (0, 1)),
        _e("desk_closed", (0, 1), "wall"), _e("office_chair", (0, 1), "floor"),
    ], loot="Default"),
    "operating_room": _room([
        _e("cabinet_closed", (1, 2)), _e("shelf_full", (1, 2)),
        _e("washbasin_closed", (1, 1)), _e("cart_table", (0, 1), "floor"),
    ], loot="Default"),
    "scrub_room": _room([
        _e("washbasin_closed", (1, 1)), _e("cabinet_closed", (1, 1)),
        _e("shelf_full", (0, 1)),
    ], loot="Default"),
    "recovery": _room([
        _e("bed", (1, 2), "wall"), _e("cabinet_closed", (0, 1)),
        _e("washbasin_closed", (0, 1)), _e("office_chair", (0, 1), "floor"),
    ], loot="Default"),
    "waiting": _room([
        _e("armchair", (2, 3), "wall"), _e("coffee_table", (0, 1), "floor"),
        _e("floor_lamp", (0, 1), "wall"),
    ], loot="Default"),
    "triage": _room([
        _e("desk_closed", (1, 1), "wall", True), _e("office_chair", (1, 1), "floor"),
        _e("bed", (0, 1), "wall"), _e("cabinet_closed", (0, 1)),
    ], loot="Office"),
    "reception": _OFFICE, "pharmacy": _room([
        _e("shop_shelf_closed", (1, 2)), _e("cabinet_closed", (1, 1)),
        _e("checkout_counter_closed", (0, 1), "wall"),
    ], loot="Default"),
    "security": _OFFICE, "imaging": _room([
        _e("desk_closed", (1, 1), "wall"), _e("office_chair", (1, 1), "floor"),
        _e("cabinet_closed", (1, 1)), _e("bed", (0, 1), "wall"),
    ], loot="Office"),
    "nurse_station": _OFFICE,
    "observation": _room([
        _e("bed", (1, 2), "wall"), _e("nightstand_closed", (0, 1)),
        _e("desk_closed", (0, 1), "wall"), _e("office_chair", (0, 1), "floor"),
    ], loot="Default"),
    "laboratory": _room([
        _e("desk_closed", (1, 2), "wall"), _e("cabinet_closed", (1, 2)),
        _e("shelf_full", (1, 1)), _e("office_chair", (1, 1), "floor"),
    ], loot="Default"),
}

_POLICE = {
    "corridor": _room([], loot="Default"), "holding_corridor": _room([], loot="Default"),
    "reception": _OFFICE,
    "waiting": _room([
        _e("armchair", (1, 2), "wall"), _e("coffee_table", (0, 1), "floor"),
    ], loot="Default"),
    "interview": _OFFICE, "booking": _OFFICE,
    "cell": _room([
        _e("bed", (1, 1), "wall", True), _e("toilet", (0, 1), "wall"),
    ], loot="Default"),
    "evidence": _room([
        _e("shelf_full", (1, 3)), _e("cabinet_closed", (1, 2)),
        _e("filing_cabinet_closed", (0, 2)),
    ], loot="Default"),
    "armory": _room([
        _e("cabinet_closed", (2, 3)), _e("shelf_full", (1, 2)),
        _e("filing_cabinet_closed", (0, 2)),
    ], loot="Default"),
    "locker_room": _room([
        _e("wardrobe_closed", (1, 3)), _e("bath_bench_closed", (1, 2)),
        _e("cabinet_closed", (0, 1)), _e("washbasin_closed", (0, 1)),
    ], loot="Default"),
    "toilet": _BATH, "bathroom": _BATH,
    "bullpen": _room([
        _e("desk_closed", (2, 4), "wall"), _e("office_chair", (2, 4), "floor"),
        _e("filing_cabinet_closed", (1, 2)), _e("shelf_full", (0, 1)),
    ], clutter=["file_box_closed"], loot="Office"),
    "chief_office": _OFFICE,
    "briefing": _MEETING,
    "records": _room([
        _e("filing_cabinet_closed", (2, 4)), _e("shelf_full", (1, 3)),
        _e("desk_closed", (0, 1), "wall"), _e("office_chair", (0, 1), "floor"),
    ], loot="Office"),
    "break_room": _room([
        _e("dining_table", (1, 1), "wall", True), _e("dining_chair", (1, 3), "floor"),
        _e("mini_fridge_closed", (1, 1)), _e("microwave_closed", (0, 1)),
    ], loot="Kitchen"),
    "radio_room": _room([
        _e("desk_closed", (1, 2), "wall"), _e("office_chair", (1, 2), "floor"),
        _e("cabinet_closed", (1, 1)), _e("shelf_full", (0, 1)),
    ], loot="Office"),
    "storage": _STORAGE, "office": _OFFICE,
}

_MILITARY = {
    "corridor": _room([], loot="Default"),
    "guard_room": _room([
        _e("desk_closed", (1, 1), "wall", True), _e("office_chair", (1, 1), "floor"),
        _e("cabinet_closed", (0, 1)), _e("shelf_full", (0, 1)),
    ], loot="Office"),
    "operations_room": _room([
        _e("desk_closed", (2, 4), "wall"), _e("office_chair", (2, 4), "floor"),
        _e("filing_cabinet_closed", (1, 2)), _e("shelf_full", (0, 1)),
    ], loot="Office"),
    "briefing_room": _room([
        _e("dining_table", (1, 2), "floor"), _e("dining_chair", (2, 4), "floor"),
        _e("desk_closed", (0, 1), "wall"), _e("office_chair", (0, 1), "floor"),
        _e("media_unit_closed", (0, 1)),
    ], loot="Office"),
    "radio_room": _room([
        _e("desk_closed", (1, 2), "wall"), _e("office_chair", (1, 2), "floor"),
        _e("cabinet_closed", (1, 1)), _e("shelf_full", (0, 1)),
    ], loot="Office"),
    "medical_bay": _room([
        _e("bed", (1, 2), "wall"), _e("cabinet_closed", (1, 1)),
        _e("washbasin_closed", (0, 1)), _e("desk_closed", (0, 1), "wall"),
        _e("office_chair", (0, 1), "floor"),
    ], loot="Default"),
    "armory": _room([
        _e("cabinet_closed", (1, 3)), _e("shelf_full", (1, 2)),
        _e("filing_cabinet_closed", (0, 1)),
    ], loot="Default"),
    "weapons_vault": _room([
        _e("cabinet_closed", (1, 3)), _e("shelf_full", (1, 2)),
        _e("crate_legs_closed", (0, 2), "floor"),
    ], loot="Default"),
    "ammo_store": _room([
        _e("crate_legs_closed", (1, 3), "floor"), _e("crate_wheels_closed", (1, 2), "floor"),
        _e("pallet_load_closed", (0, 2), "floor"), _e("shelf_full", (0, 1)),
    ], loot="Default"),
    "dormitory": _room([
        _e("bed", (1, 3), "wall", True), _e("nightstand_closed", (1, 2)),
        _e("wardrobe_closed", (1, 2)), _e("footlocker" if False else "crate_legs_closed", (0, 1), "floor"),
    ], loot="Default"),
    "shower_block": _room([
        _e("washbasin_closed", (1, 2)), _e("bathroom_shelves_closed", (0, 1)),
        _e("bath_bench_closed", (0, 1)), _e("toilet", (0, 1)),
    ], loot="Default"),
    "mess_hall": _room([
        _e("dining_table", (2, 4), "floor"), _e("dining_chair", (4, 8), "floor"),
        _e("bin_counter_closed", (1, 1), "wall"), _e("display_fridge_closed", (0, 1)),
    ], clutter=["grocery_bag_closed"], loot="Default"),
    "kitchen": _KITCHEN,
    "locker_room": _room([
        _e("wardrobe_closed", (1, 3)), _e("bath_bench_closed", (1, 2)),
        _e("cabinet_closed", (0, 1)),
    ], loot="Default"),
    "sergeant_room": _room([
        _e("desk_closed", (1, 1), "wall"), _e("office_chair", (1, 1), "floor"),
        _e("bed", (0, 1), "wall"), _e("wardrobe_closed", (0, 1)),
    ], loot="Default"),
    "laundry": _room([
        _e("washing_machine_closed", (1, 3)), _e("shelf_full", (0, 2)),
        _e("cabinet_closed", (0, 1)), _e("pedal_bin_closed", (0, 1)),
    ], loot="Default"),
    "issue_counter": _room([
        _e("desk_closed", (1, 1), "wall", True), _e("office_chair", (1, 1), "floor"),
        _e("cabinet_closed", (1, 2)), _e("shelf_full", (0, 1)),
    ], loot="Office"),
    "workshop": _room([
        _e("cart_table", (1, 2), "floor"), _e("cabinet_closed", (1, 2)),
        _e("shelf_full", (1, 1)), _e("crate_legs_closed", (1, 2), "floor"),
    ], loot="Default"),
    "storage": _STORAGE, "toilet": _BATH, "bathroom": _BATH, "office": _OFFICE,
}

_PROGRAMS = {
    "pizza": _merge(_merge(_COMMERCIAL, _RESIDENTIAL), {
        "shop": _PIZZA_SHOP, "dining": _PIZZA_SHOP, "seating": _PIZZA_SHOP,
        "counter": _PIZZA_SHOP, "kitchen": _KITCHEN, "prep": _KITCHEN,
        "prep_kitchen": _KITCHEN, "back_room": _BACK_ROOM, "storage": _STORAGE,
        "shop_floor": _PIZZA_SHOP, "restroom": _BATH, "stockroom": _BACK_ROOM,
        "staff_room": _OFFICE,
        "cold_storage": _room([
            _e("display_fridge_closed", (1, 2)), _e("ice_chest_closed", (0, 1)),
            _e("shelf_full", (0, 1)),
        ], loot="Default"),
    }),
    "burger": _merge(_merge(_COMMERCIAL, _RESIDENTIAL), {
        "shop": _BURGER_SHOP, "dining": _BURGER_SHOP, "seating": _BURGER_SHOP,
        "counter": _BURGER_SHOP, "kitchen": _KITCHEN, "prep": _KITCHEN,
        "prep_kitchen": _KITCHEN, "back_room": _BACK_ROOM, "storage": _STORAGE,
        "shop_floor": _BURGER_SHOP, "restroom": _BATH, "stockroom": _BACK_ROOM,
        "staff_room": _OFFICE,
        "cold_storage": _room([
            _e("display_fridge_closed", (1, 2)), _e("ice_chest_closed", (0, 1)),
            _e("shelf_full", (0, 1)),
        ], loot="Default"),
    }),
    "supermarket": _merge(_merge(_COMMERCIAL, _OFFICE_DICT), {
        "shop": _SUPERMARKET_SHOP, "shop_floor": _SUPERMARKET_SHOP,
        "sales_floor": _SUPERMARKET_SHOP, "aisle": _SUPERMARKET_SHOP,
        "dining": _room([
            _e("dining_table", (1, 2), "floor", True), _e("dining_chair", (2, 6), "floor")],
            loot="Default"),
        "seating": _room([
            _e("dining_table", (1, 1), "floor", True), _e("dining_chair", (2, 4), "floor")],
            loot="Default"),
        "counter": _room([
            _e("checkout_counter_closed", (1, 1), "wall", True),
            _e("bin_counter_closed", (0, 1), "wall")], loot="Default"),
        "checkout": _room([
            _e("checkout_counter_closed", (1, 2), "wall", True),
            _e("scale_stand_closed", (0, 1)), _e("shopping_basket_closed", (0, 1), "floor"),
        ], loot="Default"),
        "coffee_station": _room([
            _e("checkout_counter_closed", (0, 1), "wall"),
            _e("drink_cooler_closed", (0, 1), "wall"),
            _e("bin_counter_closed", (0, 1), "wall")], loot="Default"),
        "cold_storage": _room([
            _e("display_fridge_closed", (1, 2)), _e("ice_chest_closed", (0, 1)),
            _e("shelf_full", (0, 1)),
        ], loot="Default"),
        "back_room": _BACK_ROOM, "storage": _STORAGE, "office": _OFFICE,
        "stockroom": _BACK_ROOM, "restroom": _BATH, "staff_room": _OFFICE,
        "prep": _KITCHEN, "prep_kitchen": _KITCHEN, "kitchen": _KITCHEN,
    }),
    "convenience": _merge(_merge(_COMMERCIAL, _OFFICE_DICT), {
        "shop": _CONVENIENCE_SHOP, "store": _CONVENIENCE_SHOP,
        "shop_floor": _CONVENIENCE_SHOP, "sales_floor": _CONVENIENCE_SHOP,
        "checkout": _CONVENIENCE_SHOP,
        "coffee_station": _room([
            _e("checkout_counter_closed", (0, 1), "wall"),
            _e("drink_cooler_closed", (0, 1), "wall"),
            _e("bin_counter_closed", (0, 1), "wall"), _e("microwave_closed", (0, 1), "wall")],
            loot="Default"),
        "seating": _room([
            _e("dining_table", (1, 1), "floor", True), _e("dining_chair", (2, 4), "floor")],
            loot="Default"),
        "dining": _room([
            _e("dining_table", (1, 1), "floor", True), _e("dining_chair", (2, 4), "floor")],
            loot="Default"),
        "counter": _room([
            _e("checkout_counter_closed", (1, 1), "wall", True),
            _e("bin_counter_closed", (0, 1), "wall")], loot="Default"),
        "back_room": _BACK_ROOM, "stockroom": _BACK_ROOM, "storage": _STORAGE,
        "restroom": _BATH, "staff_room": _OFFICE, "office": _OFFICE,
        "kitchen": _KITCHEN, "prep": _KITCHEN, "prep_kitchen": _KITCHEN,
        "cold_storage": _room([
            _e("display_fridge_closed", (1, 2)), _e("ice_chest_closed", (0, 1)),
            _e("shelf_full", (0, 1)),
        ], loot="Default"),
    }),
}

BUILTIN_DICTS = {
    "residential": _RESIDENTIAL,
    "commercial": _COMMERCIAL,
    "office": _OFFICE_DICT,
    "industrial": _INDUSTRIAL,
    "school": _SCHOOL,
    "hospital": _HOSPITAL,
    "police": _POLICE,
    "military": _MILITARY,
    **__import__("copy").deepcopy(_PROGRAMS),
}


# ------------------------------------------------------------------------------------------ public API

def populate_city(city, *, rooms_dir=None, catalog=None):
    """Place furniture in every building of a city dict.  Deterministic and side-effect free.

    Returns a flat list of {"model", "at": [x, y, z], "yaw", "building", "room", "loot"}.
    """
    if not isinstance(city, dict):
        return []
    buildings = city.get("buildings")
    if not isinstance(buildings, list):
        return []
    cat = catalog if catalog is not None else _load_catalog()
    dicts = _Dictionaries(rooms_dir)
    plan_cache = {}
    shell_cache = {}
    floor_ctx_cache = {}
    items_out = []

    archetypes = {}
    for a in city.get("archetypes") or ():
        if isinstance(a, dict) and a.get("id") is not None:
            archetypes[str(a["id"])] = a

    for b_idx, building in enumerate(buildings):
        if not isinstance(building, dict):
            continue
        spec = building.get("spec")
        if not isinstance(spec, dict):
            arch_id = building.get("archetype")
            arch = archetypes.get(str(arch_id)) if arch_id is not None else None
            if isinstance(arch, dict):
                spec = copy.deepcopy(arch)
                if building.get("placement") is not None:
                    spec["placement"] = building["placement"]
            else:
                continue
        bid = str(building.get("id") or spec.get("id") or f"b{_value(b_idx)}")
        floors = int(spec.get("floors", 0) or 0)
        if floors <= 0:
            continue
        local_openings = building.get("openings")
        if not isinstance(local_openings, list):
            local_openings = None
        plan_key = hashlib.sha256(json.dumps(
            {k: v for k, v in spec.items() if k != "placement"}, sort_keys=True, default=str).encode()).hexdigest()
        if local_openings is not None:
            plan_key += ":" + hashlib.sha256(json.dumps(local_openings, sort_keys=True, default=str).encode()).hexdigest()
        if plan_key not in plan_cache:
            export = city.get("exported_plans", {}).get(spec.get("id"))
            if export is not None:
                local_openings = export["openings"]
            if local_openings is None:
                if plan_openings is None:
                    raise RuntimeError("openings.plan_openings is unavailable")
                local_openings = plan_openings(spec)
            graph = export["rooms"] if export is not None else I.plan_rooms(spec, local_openings)
            plan_cache[plan_key] = (local_openings, graph)
        openings, graph = plan_cache[plan_key]
        if plan_key not in shell_cache:
            shell_cache[plan_key] = I.Shell(spec["footprint"], spec["wall_t"])
        shell = shell_cache[plan_key]

        ox, oy, oz, rot = _placement_for(building, spec)
        base_y = _floor_y(city, building, spec)
        rooms_by_floor = {}
        for room in graph.get("rooms") or ():
            if not isinstance(room, dict):
                continue
            floor = int(room.get("floor", 0) or 0)
            rooms_by_floor.setdefault(floor, []).append(room)

        for room in graph.get("rooms") or ():
            if not isinstance(room, dict):
                continue
            kind = str(room.get("kind") or "").strip().lower()
            rid = str(room.get("id") or "")
            floor = int(room.get("floor", 0) or 0)
            if kind == "stair" or rid.endswith("_stair") or floor < 0 or floor >= floors:
                continue
            names = _dictionary_names(spec, room, building)
            room_def = dicts.lookup(kind, names)
            if not isinstance(room_def, dict):
                continue
            if not room_def.get("props") and not room_def.get("clutter"):
                continue
            fkey = (plan_key, floor)
            spec_here = tall.at(spec, floor)          # P370: a tall building steps in on its way up
            if fkey not in floor_ctx_cache:
                here = shell if spec_here["footprint"] == spec["footprint"] else I.Shell(spec_here["footprint"], spec["wall_t"])
                floor_ctx_cache[fkey] = _floor_context(floor, graph, openings, spec_here, here)
            context = floor_ctx_cache[fkey]
            seed_text = f"{spec.get('seed', 0)}:{bid}:{rid}:{kind}"
            seed_int = int.from_bytes(hashlib.sha256(seed_text.encode("utf-8")).digest()[:8], "big")
            rng = random.Random(seed_int)
            placed = _place_room(spec_here, building, room, graph, openings, context, room_def, cat, rng, floor)
            if not placed:
                continue
            y_base_floor = base_y + I.floor_base(spec, floor)
            for p in placed:
                wx, wz = _lot_to_city(ox, oy, oz, rot, p["x"], p["y"])
                items_out.append({
                    "model": p["model"],
                    "at": [_r(wx), _r(y_base_floor + p.get("z0", 0.0)), _r(wz)],
                    "yaw": _world_yaw(rot, p["local_yaw"]),
                    "building": bid,
                    "room": rid,
                    "loot": p["loot"],
                })
    return items_out


def _value(v):
    return v


def main(argv=None):
    ap = argparse.ArgumentParser(description="Place room furniture in a city JSON")
    ap.add_argument("--json", required=True, help="city JSON path")
    ap.add_argument("--out", required=True, help="output flat item list JSON path")
    args = ap.parse_args(argv)
    city = json.loads(Path(args.json).read_text(encoding="utf-8-sig"))
    items = populate_city(city)
    out = Path(args.out)
    if out.parent and not out.parent.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(items, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"populate: {len(items)} items -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
