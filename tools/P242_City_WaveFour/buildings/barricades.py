"""P275: seeded barricades along Barkhead's streets. Plain Python, no bpy, no Unreal.

    python tools/P242_City_WaveFour/buildings/barricades.py --seed 2611 [--json models/city/city.json]
    python tools/P242_City_WaveFour/buildings/barricades.py --sheet          # work/gated/barricades/barricades_3x2.png

`build_barricades(city, buildings=None, *, seed=None, existing=None)` is what city_layout.py calls. `city` may be
the live City object (with `buildings` the building_json list and `existing` the world_physics of P031) or a finished
city dict; both give the same result. The returned dict is stored as the city json's "barricades" key:

    {"seed": ..., "version": 1,
     "counts": {"clusters_by_kind": {...}, "items_by_kind": {...},
                "vehicles_by_model": {...}, "vehicles_by_state": {...}},
     "clusters": [{"id": "b0001", "kind": "car_jam", "story": "evacuation_jam", "district": ...,
                   "road": ..., "road_name": ..., "at": [x, y, z], "yaw_deg": ..., "gap_m": ...,
                   "blocks_walk": false, "items": [item, ...]}, ...],
     "items": [the same items, flat]}

An item is {"id", "cluster", "kind", "model", "at", "dir", "yaw_deg", "size_m", "road", "road_uid", ...}: `at` is
[x, y, z] in the street's metres (Y up), `dir` the unit direction of the item's long axis on the ground ([x, z]),
`size_m` [width across dir, length along dir, height]. `road` is the city road id and `road_uid` the same segment
made unique (the farm tracks all share the city id "r_farm_track"). Vehicles carry "model" like "sedan_crashed"
and "state"; a fallen tree carries "species". tools/unreal/place_barricades.py places them.

Rules (all enforced while placing, and rechecked by tools/P242_City_WaveFour/buildings/test_barricades.py):
- the road graph stays connected for a walker: a cluster leaves at least `min_gap_m` of the road corridor free at
  its cross-section, or, when it fully blocks a segment, the segment is not a bridge (checked on the split graph);
- nothing within `spawn_keepout_m` of the spawn, nothing on a front door (a 4.5 m apron in front of it) or within
  1.8 m of a fire-escape edge, nothing through a building footprint, the water, a pier or a military wall;
- cars follow their lane (a few are skewed, pile-up leads more), densities follow the district/tier tables below.

Rolled city_gen cities use their generated `world_district` labels (mapped to the legacy district ids) and
settlement zone rules; the fixed Barkhead coordinate polygons stay only as the fallback for legacy cities.
A military line accepted in place of a checkpoint is tagged `military_barricade`, never `military_checkpoint`.

Same seed, same barricades, on any PC: every choice comes from a `random.Random` seeded from the city seed,
candidates are enumerated in sorted order, and no set/dict iteration order decides anything.
"""
import argparse
import copy
import json
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

# ------------------------------------------------------------------ counts and densities (Nez tunes here)

COUNTS = {
    # gaps and keep-outs, metres
    "min_gap_m": 1.3,              # narrowest squeeze a survivor gets past any cluster, across the road corridor
    "spawn_keepout_m": 25.0,       # nothing this close to the spawn (item polygon, not just its centre)
    "door_apron_m": 4.5,           # clear ground in front of every front door
    "fire_escape_keepout_m": 1.8,  # clear ground along a fire-escape edge's foot
    "cluster_min_separation_m": 20.0,
    "junction_keepout_m": 11.0,    # random placements stay this far from a junction (pile-ups excepted)
    # cluster targets per city, drawn as (lo, hi) from the city seed
    "fallen_tree_clusters": (10, 16),
    "single_car_clusters": (20, 30),
    "pile_up_clusters": (4, 7),
    "car_jam_clusters": (3, 5),
    "main_road_military_clusters": (1, 3),   # military lines on 1-3 main roads into the centre
    "outpost_military_clusters": (2, 3),     # military lines on the roads near the outpost
    "civilian_barricade_clusters": (5, 8),
    "civilian_bus_clusters": (2, 3),         # a bus across the street by a defended building
    # pieces per cluster, drawn as (lo, hi)
    "checkpoint_trucks": (1, 2),
    "pile_up_vehicles": (2, 5),
    "car_jam_vehicles": (3, 6),
    # candidate sampling steps along a road, metres
    "single_car_step_m": 12.0,
    "fallen_tree_step_m": 16.0,
    "civilian_step_m": 16.0,
    "jam_step_m": 20.0,
    "military_step_m": 18.0,
    "falls_near_forest_m": 55.0,   # a fallen tree's road point is at most this far from the nearest standing tree
    # density multipliers: downtown and civic sites dense, suburbs sparse, farm roads rare
    "district_density": {
        "centre": 1.6, "the_star": 1.4, "military_outpost": 1.2, "old_town": 1.0, "charforge": 1.0,
        "pear_harbour": 0.9, "northway": 0.9, "glassfield": 0.9, "privlands": 0.45, "west_district": 0.35,
        "se_peninsula": 0.3, "farm_belt": 0.12,
    },
    "zone_density": {"core": 1.5, "mid": 1.0, "border": 0.45},
    "tier_density": {1: 1.4, 2: 1.2, 3: 1.0, 4: 0.55, 5: 0.08},
    "civic_boost": 1.8,            # candidates within 70 m of a provision building (hospital, police, ...)
    # vehicle state mix by story profile, as weights for (intact, crashed, burned)
    "vehicle_state_weights": {
        "single": (35, 45, 20),
        "evacuation": (45, 35, 20),
        "crash": (15, 65, 20),
        "checkpoint": (25, 35, 40),
        "military": (30, 30, 40),
        "civilian_bus": (20, 50, 30),
    },
}

CORE_CENTRE = (0.0, -125.0)
CORE_R, MID_R = 110.0, 230.0
STATES = ("intact", "crashed", "burned")

# the ten vehicle models of assets/vehicles (P202): (width, length, height) metres, the intact sizes
VEHICLE_SIZE = {
    "ambulance": (2.38, 6.05, 2.69), "bus": (3.07, 12.03, 3.09), "firetruck": (2.99, 8.72, 3.24),
    "military_truck": (2.75, 7.52, 3.02), "pickup": (2.52, 5.36, 1.80), "police": (2.45, 5.57, 1.55),
    "sedan": (2.45, 5.45, 1.40), "suv4x4": (2.26, 4.74, 1.85), "taxi": (2.45, 5.45, 1.52),
    "van": (2.43, 5.15, 2.08),
}
VEHICLE_MODELS = sorted(VEHICLE_SIZE)
VEHICLE_WEIGHT = {"sedan": 18, "taxi": 8, "police": 4, "pickup": 14, "suv4x4": 12, "van": 12,
                  "ambulance": 3, "bus": 4, "firetruck": 1, "military_truck": 2}
# what turns up near which civic site (multipliers on the base weights)
CIVIC_VEHICLE_BOOST = {
    "police": {"police": 8}, "hospital": {"ambulance": 10}, "fire_station": {"firetruck": 12},
    "military": {"military_truck": 14}, "school": {"bus": 6, "van": 4}, "castle_townhall": {"sedan": 2},
}
# piece sizes (width across the item's dir, length along it, height), metres
JERSEY_SIZE = (0.61, 3.07, 0.81)       # assets/props/street_cover's jersey_barrier
SANDBAG_SIZE = (0.69, 3.0, 1.1)        # its sandbag_wall, turned along the road at a flank
RAZOR_SIZE = (0.9, 2.2, 0.9)           # a razor-wire coil, axis across the road
BOOTH_SIZE = (2.4, 2.4, 2.6)
FURNITURE_SIZE = {
    "furniture_sofa": (0.95, 2.2, 0.9), "furniture_table": (0.9, 1.6, 0.75),
    "furniture_wardrobe": (0.6, 1.8, 2.0), "furniture_shelf": (0.4, 1.4, 1.8),
    "furniture_mattress": (1.4, 2.0, 0.25), "furniture_cabinet": (0.55, 1.2, 1.4),
}
CRATE_SIZES = ((0.9, 0.9, 0.9), (1.2, 1.2, 1.0), (0.7, 0.7, 0.7))
# P031's cover models and their sizes (so a barricade never lands on one of them)
COVER_SIZE = {"sedan_wreck": (1.94, 4.8), "pickup_wreck": (2.174, 5.62), "jersey_barrier": (0.61, 3.07),
              "dumpster_closed": (1.98, 1.25), "dumpster_open": (1.98, 1.562), "shipping_container": (2.64, 6.26),
              "sandbag_wall": (2.994, 0.689)}
DEFENDED_ROLES = ("police", "hospital", "castle_townhall", "military")
STORY_TAGS = ("storm_fall", "abandoned", "breakdown", "crash", "evacuation_jam", "checkpoint",
              "checkpoint_overrun", "roadblock", "makeshift_barricade", "defended_barricade")
# city_gen's rolled world districts -> the legacy district ids used by COUNTS["district_density"] and the output
WORLD_TO_LEGACY_DISTRICT = {
    "downtown": "centre", "old_town": "old_town", "residential": "northway",
    "suburbs": "west_district", "industrial": "charforge", "harbour": "pear_harbour",
    "commercial_strip": "centre", "civic": "northway", "park": "the_star",
}
CITY_GEN_MID_DISTRICTS = frozenset(("old_town", "residential", "industrial", "harbour",
                                    "commercial_strip", "civic", "park"))


# ------------------------------------------------------------------ small geometry (x, z) on the ground

def _r(v):
    return round(float(v), 2) + 0.0


def _r4(v):
    return round(float(v), 4) + 0.0


def _unit(v):
    n = math.hypot(v[0], v[1])
    return (v[0] / n, v[1] / n) if n > 1e-12 else (1.0, 0.0)


def _perp(u):
    return (-u[1], u[0])


def _rotate(u, degrees):
    a = math.radians(degrees)
    c, s = math.cos(a), math.sin(a)
    return (u[0] * c - u[1] * s, u[0] * s + u[1] * c)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def _edges(poly):
    return [(poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))]


def _inside(p, poly):
    hit = False
    for a, b in _edges(poly):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            hit = not hit
    return hit


def _point_segment(p, a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / (dx * dx + dz * dz or 1.0)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dz)


def _segments_cross(a, b, c, d):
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


def _segment_distance(a, b, c, d):
    if _segments_cross(a, b, c, d):
        return 0.0
    return min(_point_segment(a, c, d), _point_segment(b, c, d),
               _point_segment(c, a, b), _point_segment(d, a, b))


def _bbox(poly):
    xs, zs = [p[0] for p in poly], [p[1] for p in poly]
    return (min(xs), min(zs), max(xs), max(zs))


def _bbox_meet(a, b, pad=0.0):
    return a[0] - pad <= b[2] and b[0] - pad <= a[2] and a[1] - pad <= b[3] and b[1] - pad <= a[3]


def _polys_intersect(pa, pb):
    for a, b in _edges(pa):
        for c, d in _edges(pb):
            if _segments_cross(a, b, c, d):
                return True
    return _inside(pa[0], pb) or _inside(pb[0], pa)


def _poly_distance(pa, pb):
    if _polys_intersect(pa, pb):
        return 0.0
    return min(_segment_distance(a, b, c, d) for a, b in _edges(pa) for c, d in _edges(pb))


def _point_poly_distance(p, poly):
    if _inside(p, poly):
        return 0.0
    return min(_point_segment(p, a, b) for a, b in _edges(poly))


def _rect_poly(centre, direction, length, width):
    u = _unit(direction)
    v = _perp(u)
    hl, hw = length / 2.0, width / 2.0
    return [(centre[0] + u[0] * hl * sx + v[0] * hw * sy,
             centre[1] + u[1] * hl * sx + v[1] * hw * sy)
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def _seg_intersection_point(a, b, c, d):
    """The crossing point of segments a-b and c-d, or None (proper or touching crossings)."""
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    den = r[0] * s[1] - r[1] * s[0]
    if abs(den) < 1e-12:
        return None
    qp = (c[0] - a[0], c[1] - a[1])
    t = (qp[0] * s[1] - qp[1] * s[0]) / den
    u = (qp[0] * r[1] - qp[1] * r[0]) / den
    if -1e-9 <= t <= 1.0 + 1e-9 and -1e-9 <= u <= 1.0 + 1e-9:
        t = max(0.0, min(1.0, t))
        return (a[0] + r[0] * t, a[1] + r[1] * t)
    return None


def _angle_deg(d):
    return _r(math.degrees(math.atan2(d[1], d[0])))


def _legacy_district_name(value):
    """A rolled city_gen district type as the legacy district id (or the legacy id itself)."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    return WORLD_TO_LEGACY_DISTRICT.get(text, text)


def _water_polygons(water):
    """Every water polygon in either the legacy {'polygon': ...} or city_gen {'polygons'/'waters'} shape."""
    out = []

    def add(poly):
        pts = _poly2(poly) if poly else []
        if len(pts) >= 3:
            key = tuple((round(p[0], 4), round(p[1], 4)) for p in pts)
            if key not in seen:
                seen.add(key)
                out.append(pts)

    seen = set()
    if isinstance(water, dict):
        add(water.get("polygon", []))
        for poly in water.get("polygons", []) or []:
            add(poly)
        for item in water.get("waters", []) or []:
            if isinstance(item, dict):
                for poly in item.get("polygons", []) or []:
                    add(poly)
    elif water:
        add(water)
    return out


# ------------------------------------------------------------------ the city, normalised

def _xz2(p):
    return (float(p[0]), float(p[1]))


def _xz3(p):
    return (float(p[0]), float(p[2]))


def _poly2(pts):
    return [_xz2(p) for p in pts]


class _Ctx:
    pass


def _legacy_coordinate_district(p):
    """city_layout.district_of's fixed Barkhead polygons, the fallback for cities without rolled data."""
    x, z = p
    if x < -250:
        return "west_district"
    if x > 230 and z > 20:
        return "se_peninsula"
    if x > 280:
        return "privlands"
    if z < -260:
        return "the_star"
    if x < -130:
        return "glassfield" if z < -150 else "old_town"
    if x < -30:
        return "old_town"
    if x <= 30:
        return "centre"
    if z > -40 and x < 180:
        return "pear_harbour"
    if z < -150:
        return "northway"
    return "charforge"


def _rolled_district_entry(ctx, p, road=None):
    """(legacy district, raw world type) from a rolled city's generated labels, or None."""
    if road is not None and road.get("_district"):
        return road["_district"], (road.get("world_district") or None)
    best = None
    for kind, a, b, label, raw, ident in ctx.district_features:
        d = _point_segment(p, a, b) if kind == 0 else math.dist(p, a)
        key = (_r4(d), kind, ident, label)
        if best is None or key < best[0]:
            best = (key, label, raw)
    if best is not None:
        return best[1], best[2]
    for label, raw, centre in ctx.district_centres:
        d = math.dist(p, centre)
        key = (_r4(d), 2, f"{label}:{_r4(centre[0])},{_r4(centre[1])}")
        if best is None or key < best[0]:
            best = (key, label, raw)
    if best is not None:
        return best[1], best[2]
    return None


def _district_of(ctx, p, road=None):
    """The district id at p: rolled city_gen labels first, legacy Barkhead polygons as fallback."""
    if ctx.military_pad and _inside(p, ctx.military_pad):
        return "military_outpost"
    for key in sorted(ctx.farm_regions):
        if _inside(p, ctx.farm_regions[key]):
            return "farm_belt"
    if getattr(ctx, "rolled_districts", False):
        entry = _rolled_district_entry(ctx, p, road)
        if entry is not None and entry[0]:
            return entry[0]
    return _legacy_coordinate_district(p)


def _zone_of(p):
    r = math.dist(p, CORE_CENTRE)
    return "core" if r < CORE_R else ("mid" if r < MID_R else "border")


def _zone_for(ctx, p, road=None):
    """Zone for a point: city_gen's rolled settlement/zone rules when available, legacy rings otherwise."""
    centre = getattr(ctx, "rolled_zone_centre", None)
    if getattr(ctx, "rolled_districts", False) and centre is not None:
        entry = _rolled_district_entry(ctx, p, road)
        raw = entry[1] if entry else None
        radius = ctx.rolled_zone_radius
        dist = math.dist(p, centre)
        if raw == "downtown" or dist <= 0.25 * radius:
            return "core"
        if raw in ("civic", "commercial_strip") and dist <= 0.50 * radius:
            return "core"
        if raw in CITY_GEN_MID_DISTRICTS or dist <= 0.72 * radius:
            return "mid"
        return "border"
    return _zone_of(p)


def _build_context(city, buildings, seed, existing):
    ctx = _Ctx()
    meta = {}
    live_district_at = live_district_legacy = None
    if isinstance(city, dict):
        surf = city.get("surfaces", {})
        roads_raw = surf.get("roads", [])
        buildings_raw = list(buildings) if buildings is not None else list(city.get("buildings", []))
        forest_raw = city.get("forest", [])
        ctx.plazas = [{"id": p.get("id", ""), "kind": p.get("kind", ""), "polygon": _poly2(p["polygon"])}
                      for p in surf.get("plazas", [])]
        ctx.water_polys = _water_polygons(surf.get("water", {}))
        ctx.water = _poly2(surf.get("water", {}).get("polygon", []))
        ctx.walls = [(_xz2(w["a"]), _xz2(w["b"])) for w in surf.get("military_walls", [])]
        ctx.piers = [_poly2(p["polygon"]) for p in surf.get("piers", []) if "polygon" in p]
        ctx.gate = dict(surf.get("military_gate", {}) or {})
        ctx.farm_regions = {k: _poly2(v) for k, v in city.get("farm_regions", {}).items()}
        ctx.spawn = _xz3(city.get("spawn", {}).get("at", [0.0, 0.0, -2.0]))
        ctx.road_y = float(city.get("road_y", 0.0))
        ctx.pavement_y = float(city.get("pavement_y", 0.12))
        if existing is None:
            existing = city.get("world_physics", {})
        ctx.seed = int(city.get("seed", 0)) if seed is None else int(seed)
        if isinstance(city.get("city_gen"), dict):
            meta = city["city_gen"]
        rolled_hint = bool(meta or city.get("generated_by") == "tools/P242_City_WaveFour/world/city_gen.py"
                           or city.get("target_settlement"))
    else:
        roads_raw = list(getattr(city, "roads", []))
        if buildings is None:
            buildings_raw = _live_buildings(city)
        else:
            buildings_raw = list(buildings)
        forest_raw = list(getattr(city, "forest", []))
        ctx.plazas = [{"id": p.get("id", ""), "kind": p.get("kind", ""), "polygon": _poly2(p["polygon"])}
                      for p in getattr(city, "plazas", [])]
        water_attr = getattr(city, "water", [])
        water_polys = getattr(city, "water_polys", None)
        if water_polys is not None:
            ctx.water_polys = _water_polygons({"polygon": water_attr, "polygons": list(water_polys)})
        else:
            ctx.water_polys = _water_polygons(water_attr)
        ctx.water = _poly2(water_attr) if water_attr else []
        ctx.walls = [(_xz2(w["a"]), _xz2(w["b"])) for w in getattr(city, "walls", [])]
        ctx.piers = [_poly2(p["polygon"]) for p in getattr(city, "piers", []) if "polygon" in p]
        ctx.gate = dict(getattr(city, "gate", {}) or {})
        ctx.farm_regions = {k: _poly2(v) for k, v in getattr(city, "farm_regions", {}).items()}
        spawn_raw = getattr(city, "spawn", None)
        if isinstance(spawn_raw, dict) and spawn_raw.get("at") is not None:
            ctx.spawn = _xz3(spawn_raw["at"])
        elif spawn_raw:
            ctx.spawn = _xz2(spawn_raw)
        else:
            ctx.spawn = (0.0, -2.0)
        ctx.road_y = float(getattr(city, "road_y", 0.0))
        ctx.pavement_y = float(getattr(city, "pavement_y", 0.12))
        ctx.seed = int(getattr(city, "seed", 0)) if seed is None else int(seed)
        live_district_at = getattr(city, "district_at", None)
        live_district_legacy = getattr(city, "district_legacy", None)
        rolled_hint = bool(getattr(city, "cell_district", None) or callable(live_district_at)
                           or callable(live_district_legacy))
    ctx.roads = []
    for r in roads_raw:
        rd_world = r.get("world_district") or ""
        rd_label = _legacy_district_name(rd_world) or _legacy_district_name(r.get("district") or "")
        ctx.roads.append({"id": r["id"], "name": r.get("name", ""), "tier": int(r.get("tier", 5)),
                          "a": _xz2(r["a"]), "b": _xz2(r["b"]), "road_w": float(r.get("road_w", 5.0)),
                          "curb_w": float(r.get("curb_w", 1.0)), "kind": r.get("kind", "asphalt"),
                          "world_district": str(rd_world), "_district": rd_label})
    ctx.roads.sort(key=lambda r: (r["id"], r["a"], r["b"], r["name"]))
    _assign_uids(ctx.roads)
    ctx.road_by_id = {r["_uid"]: r for r in ctx.roads}
    ctx.road_by_orig = {}
    for r in ctx.roads:
        r["u"] = _unit((r["b"][0] - r["a"][0], r["b"][1] - r["a"][1]))
        r["perp"] = _perp(r["u"])
        r["len"] = math.dist(r["a"], r["b"])
        r["corr_hw"] = r["road_w"] / 2.0 + r["curb_w"]
        ctx.road_by_orig.setdefault(r["id"], r)
    ctx.buildings = []
    for b in buildings_raw:
        doors = []
        for d in b.get("doors", []):
            at = d.get("at")
            if at is None:
                continue
            doors.append({"at": _xz3(at), "normal": _unit(_xz2(d.get("normal", [1.0, 0.0]))),
                          "front": bool(d.get("front")), "w": float(d.get("w", 1.2))})
        style = {}
        spec = b.get("spec") or {}
        if isinstance(spec, dict):
            style = spec.get("style", {}) or {}
        ctx.buildings.append({
            "id": b.get("id", ""), "footprint": _poly2(b.get("footprint", [])),
            "lot": _poly2(b.get("lot", [])), "doors": doors, "road": b.get("road", ""),
            "provision": b.get("provision"), "district": b.get("district") or "",
            "world_district": b.get("world_district") or "", "zone": b.get("zone") or "",
            "fire_edges": list(style.get("fire_escape_edges") or []),
        })
    ctx.buildings.sort(key=lambda b: b["id"])
    for b in ctx.buildings:
        b["centre"] = (sum(p[0] for p in b["footprint"]) / len(b["footprint"]),
                       sum(p[1] for p in b["footprint"]) / len(b["footprint"])) if b["footprint"] else (0.0, 0.0)
        b["bbox"] = _bbox(b["footprint"]) if b["footprint"] else (0, 0, 0, 0)
    # rolled city_gen district labels: roads carry world_district, buildings world_district/district
    has_rolled_labels = any(r["_district"] for r in ctx.roads) or any(b["world_district"] for b in ctx.buildings)
    ctx.rolled_districts = bool(rolled_hint or has_rolled_labels)
    ctx.district_features = []
    if ctx.rolled_districts:
        for r in ctx.roads:
            if r["_district"]:
                raw = r["world_district"] if r["world_district"] in WORLD_TO_LEGACY_DISTRICT else None
                ctx.district_features.append((0, r["a"], r["b"], r["_district"], raw, r["_uid"]))
        for b in ctx.buildings:
            if b["world_district"]:
                label = _legacy_district_name(b["world_district"])
                raw = b["world_district"] if b["world_district"] in WORLD_TO_LEGACY_DISTRICT else None
            elif b["district"]:
                label = _legacy_district_name(b["district"])
                raw = b["district"] if b["district"] in WORLD_TO_LEGACY_DISTRICT else None
            else:
                continue
            if label:
                ctx.district_features.append((1, b["centre"], b["centre"], label, raw, b["id"]))
        ctx.district_features.sort(key=lambda e: (e[0], e[5], e[3]))
    ctx.district_centres = []
    if ctx.rolled_districts and meta:
        centres = []
        for s in meta.get("settlements", []) or []:
            for d in s.get("districts", []) or []:
                centre = d.get("centre")
                if not centre:
                    continue
                label = _legacy_district_name(d.get("legacy_id") or d.get("type"))
                raw = d.get("type") if d.get("type") in WORLD_TO_LEGACY_DISTRICT else None
                if label:
                    centres.append((label, raw, _xz2(centre)))
        centres.sort(key=lambda q: (q[0], _r4(q[2][0]), _r4(q[2][1]), q[1] or ""))
        ctx.district_centres = centres
    ctx.rolled_zone_centre = None
    ctx.rolled_zone_radius = 300.0
    if ctx.rolled_districts:
        if isinstance(city, dict):
            settlements = (meta.get("settlements", []) or []) if meta else []
            target = next((s for s in settlements if s.get("id") == city.get("target_settlement")), None)
            if target is None:
                target = next((s for s in settlements if s.get("is_largest")), None)
            if target is None and settlements:
                target = settlements[0]
            if target and target.get("centre"):
                ctx.rolled_zone_centre = _xz2(target["centre"])
                ctx.rolled_zone_radius = max(80.0, float(target.get("radius_m") or 300.0))
        else:
            target = getattr(city, "target", None)
            if isinstance(target, dict) and target.get("centre") is not None:
                centre = target["centre"]
                to_local = getattr(city, "world_to_local", None)
                if callable(to_local):
                    centre = to_local(centre)
                ctx.rolled_zone_centre = (_r(centre[0]), _r(centre[1]))
                ctx.rolled_zone_radius = max(80.0, float(target.get("radius_m") or 300.0))
    ctx.forest = [{"species": t.get("species", "oak_broad"), "at": _xz3(t["at"]), "park": t.get("park")}
                  for t in forest_raw if "at" in t]
    ctx.forest.sort(key=lambda t: (t["at"][0], t["at"][1], t["species"]))
    ctx.military_pad = None
    for p in ctx.plazas:
        if p["kind"] == "military_pad":
            ctx.military_pad = p["polygon"]
    if ctx.military_pad is None and not isinstance(city, dict) and hasattr(city, "military_pad"):
        ctx.military_pad = _poly2(city.military_pad)
    # keep-out geometry
    ctx.door_zones = []
    apron = COUNTS["door_apron_m"]
    for b in ctx.buildings:
        for d in b["doors"]:
            if not d["front"]:
                continue
            n = d["normal"]
            t = (-n[1], n[0])
            hw = d["w"] / 2.0 + 0.9
            p = d["at"]
            zone = [(p[0] - n[0] * 0.3 - t[0] * hw, p[1] - n[1] * 0.3 - t[1] * hw),
                    (p[0] - n[0] * 0.3 + t[0] * hw, p[1] - n[1] * 0.3 + t[1] * hw),
                    (p[0] + n[0] * apron + t[0] * hw, p[1] + n[1] * apron + t[1] * hw),
                    (p[0] + n[0] * apron - t[0] * hw, p[1] + n[1] * apron - t[1] * hw)]
            ctx.door_zones.append((zone, _bbox(zone)))
    ctx.fire_segments = []
    for b in ctx.buildings:
        fp = b["footprint"]
        if not fp:
            continue
        for i in b["fire_edges"]:
            if 0 <= int(i) < len(fp):
                a, bb = fp[int(i)], fp[(int(i) + 1) % len(fp)]
                ctx.fire_segments.append((a, bb, _bbox([a, bb])))
    ctx.provisions = sorted(
        ((b["provision"]["role"], b["centre"], b["id"]) for b in ctx.buildings if b.get("provision")),
        key=lambda q: q[2])
    ctx.defended = [b for b in ctx.buildings
                    if b.get("provision") and b["provision"].get("role") in DEFENDED_ROLES
                    and not (b["provision"].get("role") == "military" and b["provision"].get("label") != "MILITARY HQ")]
    # P031 cover already standing (military roadblocks and spine wrecks): barricades keep off them
    ctx.existing_rects = []
    cover = []
    if isinstance(existing, dict):
        cover = existing.get("cover", []) or []
    for c in cover:
        w, ln = COVER_SIZE.get(c.get("model", ""), (2.0, 4.5))
        centre = _xz3(c["at"])
        ctx.existing_rects.append((_rect_poly(centre, _xz2(c.get("dir", [1.0, 0.0])), ln, w), centre))
    _build_graph(ctx)
    _forest_grid(ctx)
    return ctx


def _live_buildings(city):
    """Minimal building dicts from a live City's lots, if build_barricades is called without `buildings`."""
    out = []
    arch = getattr(city, "arch", {})
    district_at = getattr(city, "district_at", None)
    district_legacy = getattr(city, "district_legacy", None)
    zone_of = getattr(city, "zone_of", None)
    for g in getattr(city, "lots", []):
        a = arch.get(g.get("arch", ""), {})
        style = (a.get("style", {}) if isinstance(a, dict) else {}) or {}
        centre = g.get("centre")
        if centre is None and g.get("fp_poly"):
            fp = g["fp_poly"]
            centre = (sum(p[0] for p in fp) / len(fp), sum(p[1] for p in fp) / len(fp))
        world_district = g.get("world_district")
        if world_district is None and centre is not None and callable(district_at):
            world_district = district_at(centre) or ""
        district = g.get("district")
        if district is None and centre is not None and callable(district_legacy):
            district = district_legacy(centre)
        zone = g.get("zone")
        if zone is None and centre is not None and callable(zone_of):
            zone = zone_of(centre)
        out.append({"id": g.get("id", ""), "footprint": [list(p) for p in g.get("fp_poly", [])],
                    "lot": [list(p) for p in g.get("lot_poly", [])],
                    "doors": g.get("fronts", {}).get("doors", []),
                    "road": (g.get("road") or {}).get("id", ""), "provision": g.get("provision"),
                    "world_district": world_district or "", "district": district or "", "zone": zone or "",
                    "spec": {"style": {"fire_escape_edges": style.get("fire_escape_edges", [])}}})
    return out


# ------------------------------------------------------------------ the road graph, split at every junction

def _build_graph(ctx):
    nodes = {}
    coords = []

    def add(p):
        key = (_r(p[0]), _r(p[1]))
        if key not in nodes:
            nodes[key] = len(coords)
            coords.append(key)
        return nodes[key]

    for r in ctx.roads:
        add(r["a"])
        add(r["b"])
    for i, ra in enumerate(ctx.roads):
        for rb in ctx.roads[i + 1:]:
            # cheap reach test before the exact crossing
            if not _bbox_meet(_bbox([ra["a"], ra["b"]]), _bbox([rb["a"], rb["b"]]), 0.05):
                continue
            p = _seg_intersection_point(ra["a"], ra["b"], rb["a"], rb["b"])
            if p is not None:
                add(p)
    ctx.node_coords = coords
    subedges = []
    for r in ctx.roads:
        on = []
        for idx, p in enumerate(coords):
            if _point_segment(p, r["a"], r["b"]) < 0.02 and _point_segment(p, r["a"], r["b"]) == _point_segment(p, r["a"], r["b"]):
                t = _dot((p[0] - r["a"][0], p[1] - r["a"][1]), r["u"])
                if -0.02 <= t <= r["len"] + 0.02:
                    on.append((t, idx))
        on.sort(key=lambda q: (q[0], q[1]))
        seen = []
        for t, idx in on:
            if seen and seen[-1][1] == idx:
                continue
            seen.append((t, idx))
        for (t0, i0), (t1, i1) in zip(seen, seen[1:]):
            if t1 - t0 > 0.4:
                subedges.append({"a": i0, "b": i1, "road": r.get("_uid", r["id"]), "t0": t0, "t1": t1})
    ctx.subedges = subedges
    adjacency = [[] for _ in coords]
    for k, e in enumerate(subedges):
        adjacency[e["a"]].append(k)
        adjacency[e["b"]].append(k)
    ctx.adjacency = adjacency
    ctx.junction_nodes = [i for i in range(len(coords)) if len(adjacency[i]) >= 3]
    # original connected components (nodes touched by at least one subedge)
    ctx.components = []
    seen = [False] * len(coords)
    for start in range(len(coords)):
        if seen[start] or not adjacency[start]:
            continue
        comp, stack = [], [start]
        seen[start] = True
        while stack:
            n = stack.pop()
            comp.append(n)
            for k in adjacency[n]:
                e = subedges[k]
                m = e["b"] if e["a"] == n else e["a"]
                if not seen[m]:
                    seen[m] = True
                    stack.append(m)
        ctx.components.append(sorted(comp))
    # legs out of each junction, for pile-ups: (road, station of the node, sign along the road, away length)
    ctx.legs = {i: [] for i in ctx.junction_nodes}
    for i in ctx.junction_nodes:
        p = coords[i]
        legs = {}
        for k in adjacency[i]:
            e = subedges[k]
            r = ctx.road_by_id[e["road"]]
            other = coords[e["b"] if e["a"] == i else e["a"]]
            away = _unit((other[0] - p[0], other[1] - p[1]))
            sign = 1 if _dot(away, r["u"]) >= 0 else -1
            t_node = _dot((p[0] - r["a"][0], p[1] - r["a"][1]), r["u"])
            end_dist = (r["len"] - t_node) if sign > 0 else t_node
            key = (r.get("_uid", r["id"]), sign)
            if key not in legs or end_dist > legs[key][3]:
                legs[key] = (r, t_node, sign, end_dist)
        ctx.legs[i] = [legs[k] for k in sorted(legs)]


def _graph_connected(ctx, blocked):
    """True if removing `blocked` subedges keeps every original component in one piece."""
    for comp in ctx.components:
        start = comp[0]
        visited = {start}
        stack = [start]
        while stack:
            n = stack.pop()
            for k in ctx.adjacency[n]:
                if k in blocked:
                    continue
                e = ctx.subedges[k]
                m = e["b"] if e["a"] == n else e["a"]
                if m not in visited:
                    visited.add(m)
                    stack.append(m)
        if len(visited) != len(comp):
            return False
    return True


def _forest_grid(ctx):
    cell = 25.0
    grid = {}
    for t in ctx.forest:
        key = (math.floor(t["at"][0] / cell), math.floor(t["at"][1] / cell))
        grid.setdefault(key, []).append(t)
    ctx.forest_grid = grid
    ctx.forest_cell = cell


def _nearest_tree(ctx, p, max_r):
    cell = ctx.forest_cell
    reach = int(math.ceil(max_r / cell))
    ci, cj = math.floor(p[0] / cell), math.floor(p[1] / cell)
    best = None
    for i in range(ci - reach, ci + reach + 1):
        for j in range(cj - reach, cj + reach + 1):
            for t in ctx.forest_grid.get((i, j), ()):  # grid lists are in sorted-forest order
                d = math.dist(p, t["at"])
                if d <= max_r and (best is None or (d, t["species"], t["at"]) < (best[0], best[1]["species"], best[1]["at"])):
                    best = (d, t)
    return best


# ------------------------------------------------------------------ placing

def _road_point(road, t, lateral):
    return (road["a"][0] + road["u"][0] * t + road["perp"][0] * lateral,
            road["a"][1] + road["u"][1] * t + road["perp"][1] * lateral)


def _y_for(ctx, road, lateral):
    return ctx.pavement_y if abs(lateral) > road["road_w"] / 2.0 else ctx.road_y


def _assign_uids(roads):
    """A unique internal id per segment: the farm tracks all share the city id 'r_farm_track' in city.json."""
    counts = {}
    for r in roads:
        counts[r["id"]] = counts.get(r["id"], 0) + 1
    seen = {}
    for r in roads:
        if counts[r["id"]] == 1:
            r["_uid"] = r["id"]
        else:
            k = seen.get(r["id"], 0)
            seen[r["id"]] = k + 1
            r["_uid"] = f"{r['id']}#{k}"


def _make_item(kind, model, centre, direction, size, road_id, y, state=None, species=None, uid=None):
    w, ln, h = size
    d = _unit(direction)
    item = {"kind": kind, "model": model, "at": [_r(centre[0]), _r(y), _r(centre[1])],
            "dir": [_r4(d[0]), _r4(d[1])], "yaw_deg": _angle_deg(d),
            "size_m": [_r(w), _r(ln), _r(h)], "road": road_id,
            "_centre": (float(centre[0]), float(centre[1])), "_poly": _rect_poly(centre, d, ln, w),
            "_bbox": None, "_road": uid or road_id, "_uid": uid or road_id}
    item["_bbox"] = _bbox(item["_poly"])
    if state is not None:
        item["state"] = state
    if species is not None:
        item["species"] = species
    return item


def _item_valid(ctx, item):
    poly, centre, bb = item["_poly"], item["_centre"], item["_bbox"]
    if _point_poly_distance(ctx.spawn, poly) < COUNTS["spawn_keepout_m"]:
        return False
    for water in ctx.water_polys:
        if _bbox_meet(bb, _bbox(water), 1.0) and _poly_distance(poly, water) < 1.0:
            return False
    for b in ctx.buildings:
        if not b["footprint"] or not _bbox_meet(bb, b["bbox"], 0.6):
            continue
        if _poly_distance(poly, b["footprint"]) < 0.6:
            return False
    for zone, zb in ctx.door_zones:
        if _bbox_meet(bb, zb, 0.25) and _poly_distance(poly, zone) < 0.25:
            return False
    keep = COUNTS["fire_escape_keepout_m"]
    for a, b, sb in ctx.fire_segments:
        if not _bbox_meet(bb, sb, keep):
            continue
        if min(_segment_distance(a, b, c, d) for c, d in _edges(poly)) < keep:
            return False
    for a, b in ctx.walls:
        if _bbox_meet(bb, _bbox([a, b]), 0.8) and min(_segment_distance(a, b, c, d) for c, d in _edges(poly)) < 0.8:
            return False
    for pier in ctx.piers:
        if _bbox_meet(bb, _bbox(pier), 0.8) and _poly_distance(poly, pier) < 0.8:
            return False
    for pl in ctx.plazas:
        if pl["kind"] == "military_pad":
            continue
        if pl["polygon"] and _bbox_meet(bb, _bbox(pl["polygon"]), 0.0) and _polys_intersect(poly, pl["polygon"]):
            return False
    for epoly, _ecentre in ctx.existing_rects:
        if _bbox_meet(bb, _bbox(epoly), 0.5) and _poly_distance(poly, epoly) < 0.5:
            return False
    return True


def _cross_section(ctx, items):
    """(smallest remaining gap across the corridor, blocked subedges) for a cluster's items, per road used.

    The gap is sampled along the road: at each station the items whose footprint covers that station contribute
    their lateral interval, and the smallest free interval over all stations is the cluster's squeeze gap. A
    staggered second row (sandbags, razor wire) therefore does not hide the jersey row in front of it."""
    groups = {}
    for it in items:
        groups.setdefault(it["_road"], []).append(it)
    gap_min, blocked = math.inf, set()
    for road_id in sorted(groups):
        road = ctx.road_by_id.get(road_id)
        if road is None:
            continue
        grp = groups[road_id]
        spans = []
        for it in grp:
            proj = [_dot((p[0] - road["a"][0], p[1] - road["a"][1]), road["u"]) for p in it["_poly"]]
            lat = [_dot((p[0] - road["a"][0], p[1] - road["a"][1]), road["perp"]) for p in it["_poly"]]
            spans.append((min(proj), max(proj), min(lat), max(lat),
                          _dot((it["_centre"][0] - road["a"][0], it["_centre"][1] - road["a"][1]), road["u"])))
        lo_t, hi_t = min(s[0] for s in spans), max(s[1] for s in spans)
        hw = road["corr_hw"]
        stations = set()
        t = lo_t
        while t <= hi_t:
            stations.add(round(t, 3))
            t += 0.5
        stations.add(round(hi_t, 3))
        for s in spans:
            stations.add(round(s[4], 3))
            stations.add(round((s[0] + s[1]) / 2.0, 3))
        gap = 2.0 * hw
        for station in sorted(stations):
            intervals = []
            for t0, t1, l0, l1, _tc in spans:
                if t0 - 1e-9 <= station <= t1 + 1e-9:
                    lo, hi = max(l0, -hw), min(l1, hw)
                    if hi > lo:
                        intervals.append((lo, hi))
            intervals.sort()
            best, prev = 0.0, -hw
            for lo, hi in intervals:
                if lo > prev:
                    # merge on the fly: `prev` is the merged interval's right end so far
                    if prev == -hw or lo <= prev:
                        best = max(best, lo - prev) if lo > prev else best
                    else:
                        best = max(best, lo - prev)
                prev = max(prev, hi)
            best = max(best, hw - prev)
            gap = min(gap, best)
        gap_min = min(gap_min, gap)
        if gap < COUNTS["min_gap_m"]:
            for k, e in enumerate(ctx.subedges):
                if e["road"] == road_id and e["t1"] > lo_t + 0.3 and e["t0"] < hi_t - 0.3:
                    blocked.add(k)
    return (gap_min if gap_min != math.inf else 0.0), blocked


def _output_item(item, cluster_id, item_id):
    out = {"id": item_id, "cluster": cluster_id, "kind": item["kind"], "model": item["model"]}
    if "state" in item:
        out["state"] = item["state"]
    if "species" in item:
        out["species"] = item["species"]
    out.update({"at": item["at"], "dir": item["dir"], "yaw_deg": item["yaw_deg"],
                "size_m": item["size_m"], "road": item["road"], "road_uid": item.get("_uid", item["road"])})
    return out


def _pick_vehicle(rng, profile="single", boost=None):
    weights = [(VEHICLE_WEIGHT[m] * (boost or {}).get(m, 1.0)) for m in VEHICLE_MODELS]
    model = rng.choices(VEHICLE_MODELS, weights=weights, k=1)[0]
    state = rng.choices(STATES, weights=COUNTS["vehicle_state_weights"][profile], k=1)[0]
    return model, state


def _vehicle_item(ctx, model, state, road, t, lateral, direction):
    w, ln, h = VEHICLE_SIZE[model]
    centre = _road_point(road, t, lateral)
    return _make_item("vehicle", f"{model}_{state}", centre, direction, (w, ln, h),
                      road["id"], _y_for(ctx, road, lateral), state=state, uid=road.get("_uid", road["id"]))


def _piece_item(ctx, kind, model, road, t, lateral, direction, size):
    centre = _road_point(road, t, lateral)
    return _make_item(kind, model, centre, direction, size, road["id"], _y_for(ctx, road, lateral),
                      uid=road.get("_uid", road["id"]))


def _pick_weighted(rng, pool):
    """One weighted pick from a list of dicts with '_weight', removed from the list (list order is the tie order)."""
    total = sum(it["_weight"] for it in pool)
    if total <= 0 or not pool:
        return None
    r = rng.random() * total
    acc = 0.0
    for i, it in enumerate(pool):
        acc += it["_weight"]
        if r <= acc:
            return pool.pop(i)
    return pool.pop()


def _candidate_points(ctx, step, min_len, keep):
    """Points along the roads `keep(road)` allows, every `step` m, in (road id, station) order.

    Each point knows its district, zone, civic neighbour and nearest junction, so the waves only weigh and pick."""
    out = []
    junction_pts = [ctx.node_coords[i] for i in ctx.junction_nodes]
    for road in ctx.roads:
        if road["len"] < min_len or not keep(road):
            continue
        margin = min(14.0, road["len"] * 0.2)
        t = margin
        while t <= road["len"] - margin:
            p = _road_point(road, t, 0.0)
            if math.dist(p, ctx.spawn) >= COUNTS["spawn_keepout_m"] + 8.0:
                civic_role = None
                civic_d = math.inf
                for role, centre, _bid in ctx.provisions:
                    d = math.dist(p, centre)
                    if d < civic_d:
                        civic_d, civic_role = d, role
                if civic_d > 70.0:
                    civic_role = None
                jdist = min((math.dist(p, q) for q in junction_pts), default=math.inf)
                district = _district_of(ctx, p, road)
                zone = _zone_for(ctx, p, road)
                weight = (COUNTS["district_density"].get(district, 0.5)
                          * COUNTS["zone_density"][zone]
                          * COUNTS["tier_density"][road["tier"]])
                if civic_role:
                    weight *= COUNTS["civic_boost"]
                out.append({"road": road, "t": t, "at": p, "district": district, "zone": zone,
                            "civic_role": civic_role, "junction_dist": jdist, "_weight": weight})
            t += step
    return out


def build_barricades(city, buildings=None, *, seed=None, existing=None):
    """The barricades of the city (see the module docstring for the shape), deterministic from its seed."""
    ctx = _build_context(city, buildings, seed, existing)
    seed = ctx.seed
    rng_counts = random.Random(f"barricades:{seed}:counts")
    targets = {}
    for key in ("fallen_tree_clusters", "single_car_clusters", "pile_up_clusters", "car_jam_clusters",
                "main_road_military_clusters", "outpost_military_clusters", "civilian_barricade_clusters",
                "civilian_bus_clusters"):
        lo, hi = COUNTS[key]
        targets[key] = rng_counts.randint(lo, hi)
    state = {"clusters": [], "items": [], "blocked": set(), "centres": []}

    def accept(kind, story, hero_road, items):
        if not items:
            return False
        for it in items:
            if not _item_valid(ctx, it):
                return False
        for i, a in enumerate(items):
            for b in items[i + 1:]:
                # only exact duplicates: a gate arm legitimately passes over the jersey row under it
                if math.dist(a["_centre"], b["_centre"]) < 0.25:
                    return False
        placed = state["items"]
        for it in items:
            for other in placed:
                if _bbox_meet(it["_bbox"], other["_bbox"], 0.0) and _polys_intersect(it["_poly"], other["_poly"]):
                    return False
        centre = (sum(it["_centre"][0] for it in items) / len(items),
                  sum(it["_centre"][1] for it in items) / len(items))
        sep = COUNTS["cluster_min_separation_m"]
        if any(math.dist(centre, c) < sep for c in state["centres"]):
            return False
        gap, blocked = _cross_section(ctx, items)
        new_blocked = state["blocked"] | blocked
        if blocked and not _graph_connected(ctx, new_blocked):
            return False
        state["clusters"].append({"kind": kind, "story": story, "hero": hero_road, "items": items,
                                  "centre": centre, "gap": gap, "blocks_walk": bool(blocked)})
        state["items"].extend(items)
        state["blocked"] = new_blocked
        state["centres"].append(centre)
        return True

    # ------------------------------------------------------------ piece builders (each returns items or [])

    def line_span(road, rng):
        """(gap_desired, gap_side, covered_lo, covered_hi) in lateral metres across the corridor."""
        gap = rng.uniform(1.5, 2.4)
        side = rng.choice((-1, 1))
        hw = road["corr_hw"]
        if side > 0:
            return gap, side, -hw, hw - gap
        return gap, side, -hw + gap, hw

    def jersey_row(rng, road, t, lo, hi, jitter=0.3):
        items = []
        cursor = lo
        while cursor + JERSEY_SIZE[1] <= hi + 0.01:
            s = cursor + JERSEY_SIZE[1] / 2.0
            items.append(_piece_item(ctx, "jersey_block", "jersey_barrier", road,
                                     t + rng.uniform(-jitter, jitter), s,
                                     _rotate(road["perp"], rng.uniform(-3.0, 3.0)), JERSEY_SIZE))
            cursor += JERSEY_SIZE[1] + 0.18
        return items

    def sandbag_row(rng, road, t, lo, hi):
        """Sandbag walls as a second row just behind the jersey line, inside the corridor (on the covered side)."""
        items = []
        centres = [lo + 1.6, hi - 1.6] if hi - lo >= 6.5 else [(lo + hi) / 2.0]
        for s in centres:
            items.append(_piece_item(ctx, "sandbag_wall", "sandbag_wall", road, t - 1.8, s,
                                     _rotate(road["perp"], rng.uniform(-4.0, 4.0)), SANDBAG_SIZE))
        return items

    def razor_front(rng, road, t, lo, hi):
        items = []
        s = lo + 1.4
        while s < hi - 0.6:
            items.append(_piece_item(ctx, "razor_wire", "razor_wire", road,
                                     t + rng.uniform(1.1, 1.7), s,
                                     _rotate(road["perp"], rng.uniform(-5.0, 5.0)), RAZOR_SIZE))
            s += 3.2
        return items

    def military_truck(rng, road, t, lo, hi, gap_side, profile, mode):
        """One checkpoint truck: across the covered side on a wide road (a short footprint along it, so it can
        sit between front doors), or along the covered lane on a narrow one (the outpost access road)."""
        model = "military_truck"
        st = rng.choices(STATES, weights=COUNTS["vehicle_state_weights"][profile], k=1)[0]
        w, ln, _h = VEHICLE_SIZE[model]
        if mode == "across":
            if gap_side > 0:
                lat = lo + ln / 2.0 + 0.4
            else:
                lat = hi - ln / 2.0 - 0.4
            direction = _rotate(road["perp"], rng.uniform(-8.0, 8.0))
        else:
            # hard against the covered corridor edge, so the rest of the narrow road stays a squeeze gap
            lat = -gap_side * max(0.0, road["corr_hw"] - w / 2.0 - 0.15)
            direction = _rotate(road["u"] if rng.random() < 0.5 else (-road["u"][0], -road["u"][1]),
                                rng.uniform(-6.0, 6.0))
        return _vehicle_item(ctx, model, st, road, t, lat, direction)

    def military_line(rng, road, t, with_truck=True):
        _gap, _side, lo, hi = line_span(road, rng)
        items = jersey_row(rng, road, t, lo, hi)
        items += sandbag_row(rng, road, t, lo, hi)
        items += razor_front(rng, road, t, lo, hi)
        if with_truck and t > 12.0:
            mode = "across" if 2.0 * road["corr_hw"] >= 9.0 else "along"
            items.append(military_truck(rng, road, t - 5.0 if mode == "across" else t - 7.5,
                                        lo, hi, _side, "military", mode))
        return items

    def checkpoint(rng, road, t):
        gap, gap_side, lo, hi = line_span(road, rng)
        items = jersey_row(rng, road, t, lo, hi)
        gate_len = hi - lo
        gate_centre_s = (lo + hi) / 2.0
        items.append(_piece_item(ctx, "checkpoint_gate", "checkpoint_gate", road, t + 0.6, gate_centre_s,
                                 road["perp"], (0.35, gate_len, 1.0)))
        booth_lat = gap_side * (road["road_w"] / 2.0 + 1.3)
        items.append(_piece_item(ctx, "checkpoint_booth", "checkpoint_booth", road, t + 4.5, booth_lat,
                                 road["u"], BOOTH_SIZE))
        items += sandbag_row(rng, road, t, lo, hi)
        items += razor_front(rng, road, t, lo, hi)
        n_trucks = rng.randint(*COUNTS["checkpoint_trucks"])
        wide = 2.0 * road["corr_hw"] >= 9.0
        for k in range(n_trucks):
            if wide:
                # the second truck sits well past the booth, so the two never seal the gap side between them
                tt = t - 5.0 if k == 0 else t + 8.5
                items.append(military_truck(rng, road, tt, lo, hi, gap_side, "checkpoint", "across"))
            else:
                tt = t - 7.5 if k == 0 else t + 8.0
                items.append(military_truck(rng, road, tt, lo, hi, gap_side, "checkpoint", "along"))
        story = "checkpoint_overrun" if any(it.get("state") in ("crashed", "burned") for it in items) else "checkpoint"
        return items, story

    def civilian_line(rng, road, t):
        _gap, _side, lo, hi = line_span(road, rng)
        items = []
        cursor = lo
        guard = 0
        while cursor + 1.2 <= hi and guard < 14:
            guard += 1
            pick = rng.choices(("furniture", "crate"), weights=(55, 45), k=1)[0]
            if pick == "crate":
                model, size = "crate", rng.choice(CRATE_SIZES)
            else:
                model = rng.choice(sorted(FURNITURE_SIZE))
                size = FURNITURE_SIZE[model]
            ln = size[1]
            if cursor + ln > hi + 0.4:
                break
            s = cursor + ln / 2.0
            kind = "crate" if model == "crate" else "furniture"
            items.append(_piece_item(ctx, kind, model, road, t + rng.uniform(-0.6, 0.6), s,
                                     _rotate(road["perp"], rng.uniform(-20.0, 20.0)), size))
            cursor += ln + 0.25
        return items

    def bus_barricade(rng, road, t, lateral, angle_deg):
        model, st = "bus", rng.choices(STATES, weights=COUNTS["vehicle_state_weights"]["civilian_bus"], k=1)[0]
        direction = _rotate(road["u"], angle_deg)
        items = [_vehicle_item(ctx, model, st, road, t, lateral, direction)]
        # crates spilled on the road behind the bus (past its ends is the buildings' frontage, never clear)
        for lat_off in (-2.2, 2.6):
            items.append(_piece_item(ctx, "crate", "crate", road, t - 3.4, lateral + lat_off,
                                     _rotate(road["perp"], rng.uniform(-25.0, 25.0)), CRATE_SIZES[0]))
        return items

    def fallen_tree(rng, cand):
        road = cand["road"]
        t = cand["t"] + rng.uniform(-4.0, 4.0)
        if t < 8.0 or t > road["len"] - 8.0:
            return []
        root_side = cand["root_side"]
        gap_desired = rng.uniform(1.8, 3.0)
        dev = rng.uniform(-16.0, 16.0)
        axis = _rotate((-root_side * road["perp"][0], -root_side * road["perp"][1]), dev)
        span = 2.0 * road["corr_hw"] + 2.0 - gap_desired
        cos_dev = max(0.5, abs(_dot(axis, road["perp"])))
        length = span / cos_dev
        root_lat = root_side * (road["corr_hw"] + 2.0)
        tip_lat = root_lat - root_side * span
        centre_lat = (root_lat + tip_lat) / 2.0
        centre = _road_point(road, t, centre_lat)
        width = min(2.6, 1.6 + length * 0.06)
        item = _make_item("fallen_tree", "fallen_tree", centre, axis, (width, length, 0.8),
                          road["id"], ctx.road_y, species=cand["species"], uid=road.get("_uid", road["id"]))
        return [item]

    def single_car(rng, cand):
        road = cand["road"]
        boost = CIVIC_VEHICLE_BOOST.get(cand.get("civic_role") or "", {})
        model, st = _pick_vehicle(rng, "single", boost)
        w = VEHICLE_SIZE[model][0]
        side = rng.choice((-1, 1))
        lat = side * max(0.0, road["road_w"] / 2.0 - w / 2.0 - rng.uniform(0.2, 1.0))
        base = road["u"] if rng.random() < 0.5 else (-road["u"][0], -road["u"][1])
        if rng.random() < 0.82:
            skew = rng.uniform(-8.0, 8.0)
        else:
            skew = rng.uniform(18.0, 38.0) * rng.choice((-1, 1))
        t = cand["t"] + rng.uniform(-3.0, 3.0)
        return [_vehicle_item(ctx, model, st, road, t, lat, _rotate(base, skew))]

    def car_jam(rng, cand):
        road = cand["road"]
        n = rng.randint(*COUNTS["car_jam_vehicles"])
        specs = [_pick_vehicle(rng, "evacuation") for _ in range(n)]
        along_sign = 1 if rng.random() < 0.5 else -1
        side = rng.choice((-1, 1))
        gaps = [rng.uniform(0.6, 1.8) for _ in range(n - 1)]
        total = sum(VEHICLE_SIZE[m][1] for m, _s in specs) + sum(gaps)
        t_centre = cand["t"]
        if t_centre - total / 2.0 < 8.0 or t_centre + total / 2.0 > road["len"] - 8.0:
            return []
        items = []
        cursor = -total / 2.0
        skewed = rng.randrange(n)
        for i, (model, st) in enumerate(specs):
            w, ln, _h = VEHICLE_SIZE[model]
            along = cursor + ln / 2.0
            t = t_centre + along_sign * along
            lat = side * max(0.0, road["road_w"] / 2.0 - w / 2.0 - rng.uniform(0.15, 0.9)) + rng.uniform(-0.25, 0.25)
            base = (along_sign * road["u"][0], along_sign * road["u"][1])
            skew = rng.uniform(-10.0, 10.0) if i != skewed else rng.uniform(14.0, 24.0) * rng.choice((-1, 1))
            items.append(_vehicle_item(ctx, model, st, road, t, lat, _rotate(base, skew)))
            cursor += ln + (gaps[i] if i < len(gaps) else 0.0)
        return items

    def pile_up(rng, node_idx):
        legs = [leg for leg in ctx.legs.get(node_idx, []) if leg[3] >= 30.0]
        if len(legs) < 2:
            return [], None
        hero = rng.choice(legs)
        n = rng.randint(*COUNTS["pile_up_vehicles"])
        specs = [_pick_vehicle(rng, "crash") for _ in range(n)]
        items = []
        away = rng.uniform(10.0, 15.0)
        for i, (model, st) in enumerate(specs):
            road, t_node, sign, _end = hero
            w, ln, _h = VEHICLE_SIZE[model]
            t = t_node + sign * away
            if t < 5.0 or t > road["len"] - 5.0:
                return [], None
            lat = rng.choice((-1, 1)) * max(0.0, road["road_w"] / 2.0 - w / 2.0 - rng.uniform(0.2, 1.2))
            away_dir = (sign * road["u"][0], sign * road["u"][1])
            if rng.random() < 0.3:
                away_dir = (-away_dir[0], -away_dir[1])
            skew = rng.uniform(25.0, 55.0) * rng.choice((-1, 1)) if i == 0 else rng.uniform(-18.0, 18.0)
            items.append(_vehicle_item(ctx, model, st, road, t, lat, _rotate(away_dir, skew)))
            away += ln + rng.uniform(0.4, 1.6)
        if rng.random() < 0.45:
            others = [leg for leg in legs if leg is not hero]
            if others:
                road, t_node, sign, _end = rng.choice(others)
                model, st = _pick_vehicle(rng, "crash")
                w, ln, _h = VEHICLE_SIZE[model]
                t = t_node + sign * rng.uniform(9.0, 14.0)
                if 4.0 <= t <= road["len"] - 4.0:
                    lat = rng.choice((-1, 1)) * max(0.0, road["road_w"] / 2.0 - w / 2.0 - 0.3)
                    away_dir = (sign * road["u"][0], sign * road["u"][1])
                    items.append(_vehicle_item(ctx, model, st, road, t, lat,
                                               _rotate(away_dir, rng.uniform(-20.0, 20.0))))
        return items, hero[0]

    # ------------------------------------------------------------ anchored waves

    rng_checkpoint = random.Random(f"barricades:{seed}:checkpoint")

    def road_named(name):
        return [r for r in ctx.roads if r["name"] == name]

    def door_station(building):
        road = ctx.road_by_orig.get(building["road"])
        if road is None:
            return None, None
        front = next((d for d in building["doors"] if d["front"]), None)
        p = front["at"] if front else building["centre"]
        return road, _dot((p[0] - road["a"][0], p[1] - road["a"][1]), road["u"])

    def anchored_checkpoint(road, stations, rng):
        """A real checkpoint (gate and booth) at any of the stations first; a plain military line only as fallback.

        The fallback is a military_barricade (roadblock/checkpoint_overrun), never counted as a military_checkpoint."""
        for _round in range(2):
            for t in stations:
                items, story = checkpoint(rng, road, t)
                if accept("military_checkpoint", story, road, items):
                    return "checkpoint"
        for t in stations:
            items = military_line(rng, road, t, with_truck=True)
            story = "checkpoint_overrun" if any(
                it.get("state") in ("crashed", "burned") for it in items) else "roadblock"
            if accept("military_barricade", story, road, items):
                return "fallback"
        return None

    # the outpost gate, the hospital and the three police stations get a checkpoint
    access = road_named("Military Access")
    if access:
        road = access[0]
        stations = [t for t in (road["len"] - 12.0, road["len"] - 20.0, road["len"] - 28.0, road["len"] - 36.0,
                                road["len"] - 8.0, 16.0, 22.0) if t >= 14.0]
        anchored_checkpoint(road, stations, rng_checkpoint)
    for b in sorted((b for b in ctx.buildings if b.get("provision") and
                     b["provision"].get("role") in ("hospital", "police")), key=lambda b: b["id"]):
        road, t0 = door_station(b)
        if road is None:
            continue
        dts = [12.0, -12.0, 16.0, -16.0, 20.0, -20.0, 24.0, -24.0, 28.0, -28.0,
               32.0, -32.0, 36.0, -36.0, 42.0, -42.0, 48.0, -48.0]
        rng_checkpoint.shuffle(dts)
        stations = [max(16.0, min(road["len"] - 16.0, t0 + dt)) for dt in dts]
        anchored_checkpoint(road, stations, rng_checkpoint)

    rng_military = random.Random(f"barricades:{seed}:military")
    gate_pt = _xz2(ctx.gate.get("at", [297.5, -370.0])) if ctx.gate else (297.5, -370.0)

    def military_wave(target, keep, used_names, point_ok=lambda c: True):
        pool = _candidate_points(ctx, COUNTS["military_step_m"], 45.0, keep)
        pool = [c for c in pool if c["junction_dist"] >= COUNTS["junction_keepout_m"] and point_ok(c)]
        got, tries = 0, 0
        while got < target and pool and tries < target * 8 + 8:
            tries += 1
            cand = _pick_weighted(rng_military, pool)
            if cand is None or cand["road"]["name"] in used_names:
                continue
            t = cand["t"] + rng_military.uniform(-4.0, 4.0)
            items = military_line(rng_military, cand["road"], t, with_truck=True)
            story = "checkpoint_overrun" if any(it.get("state") in ("crashed", "burned") for it in items) else "roadblock"
            if accept("military_barricade", story, cand["road"], items):
                used_names.add(cand["road"]["name"])
                got += 1

    used_main = set()
    # main roads into the centre: tier 1-2 asphalt, on the stretch heading in (80-320 m from the core centre)
    military_wave(targets["main_road_military_clusters"],
                  lambda r: r["tier"] in (1, 2) and r["kind"] == "asphalt"
                  and not r["name"].startswith("Pier Spur"),
                  used_main,
                  lambda c: 80.0 <= math.dist(c["at"], CORE_CENTRE) <= 320.0)
    # around the outpost: the highways by its gate, clear of the checkpoint itself
    military_wave(targets["outpost_military_clusters"],
                  lambda r: r["tier"] <= 3 and r["name"] not in ("Military Access", "Military Parade")
                  and not r["name"].startswith("Pier Spur"),
                  set(),
                  lambda c: 30.0 <= math.dist(c["at"], gate_pt) <= 140.0)

    rng_bus = random.Random(f"barricades:{seed}:bus")

    def bus_wave():
        defended = sorted(ctx.defended, key=lambda b: b["id"])
        if not defended:
            return
        want = min(len(defended), targets["civilian_bus_clusters"])
        # a bus needs a wide street: try every defended building on a tier 1-2 road (in seeded order)
        # until the target number of buses stands; furniture lines top up what is left
        eligible = [b for b in defended
                    if (ctx.road_by_orig.get(b["road"]) or {}).get("tier", 5) <= 2]
        rng_bus.shuffle(eligible)
        got = 0
        for b in eligible:
            if got >= want:
                break
            road, t0 = door_station(b)
            if road is None:
                continue
            combos = [(dt, lat, ang) for dt in (14.0, -14.0, 20.0, -20.0, 26.0, -26.0, 34.0, -34.0, 44.0, -44.0, 54.0, -54.0)
                      for lat in (0.8, -0.8, 0.0) for ang in (90.0, 75.0, -75.0)]
            rng_bus.shuffle(combos)
            for dt, lat, ang in combos:
                t = max(14.0, min(road["len"] - 14.0, t0 + dt))
                if accept("civilian_barricade", "defended_barricade", road, bus_barricade(rng_bus, road, t, lat, ang)):
                    got += 1
                    break
        if got < want:
            rest = rng_bus.sample(defended, len(defended))
            for b in rest:
                if got >= want:
                    break
                road, t0 = door_station(b)
                if road is None:
                    continue
                for dt in (18.0, -18.0, 26.0, -26.0, 34.0, -34.0):
                    t = max(12.0, min(road["len"] - 12.0, t0 + dt))
                    if accept("civilian_barricade", "defended_barricade", road, civilian_line(rng_bus, road, t)):
                        got += 1
                        break

    bus_wave()

    # ------------------------------------------------------------ junction pile-ups

    rng_pileup = random.Random(f"barricades:{seed}:pileup")
    jp = []
    for node in sorted(ctx.junction_nodes, key=lambda i: (ctx.node_coords[i][0], ctx.node_coords[i][1])):
        legs = [leg for leg in ctx.legs.get(node, []) if leg[3] >= 30.0]
        if len(legs) < 2:
            continue
        p = ctx.node_coords[node]
        if math.dist(p, CORE_CENTRE) > 300.0 or math.dist(p, ctx.spawn) < 40.0:
            continue
        jp.append({"node": node, "at": p,
                   "_weight": COUNTS["zone_density"][_zone_for(ctx, p)] * COUNTS["district_density"].get(_district_of(ctx, p), 0.5)
                   * len(legs)})
    got, tries = 0, 0
    while got < targets["pile_up_clusters"] and jp and tries < targets["pile_up_clusters"] * 6 + 6:
        tries += 1
        cand = _pick_weighted(rng_pileup, jp)
        if cand is None:
            break
        for attempt in range(2):
            items, hero = pile_up(rng_pileup, cand["node"])
            if items and accept("pile_up", "crash", hero, items):
                got += 1
                break

    # ------------------------------------------------------------ main-road car jams

    rng_jam = random.Random(f"barricades:{seed}:jam")
    pool = _candidate_points(ctx, COUNTS["jam_step_m"], 70.0,
                             lambda r: r["tier"] in (1, 2) and r["kind"] == "asphalt")
    pool = [c for c in pool if c["junction_dist"] >= COUNTS["junction_keepout_m"]
            and c["district"] != "farm_belt" and math.dist(c["at"], CORE_CENTRE) < 340.0]
    got, tries, used_jam = 0, 0, set()
    while got < targets["car_jam_clusters"] and pool and tries < targets["car_jam_clusters"] * 8 + 8:
        tries += 1
        cand = _pick_weighted(rng_jam, pool)
        if cand is None or cand["road"]["name"] in used_jam:
            continue
        if accept("car_jam", "evacuation_jam", cand["road"], car_jam(rng_jam, cand)):
            used_jam.add(cand["road"]["name"])
            got += 1

    # ------------------------------------------------------------ fallen trees by the forest and the parks

    rng_tree = random.Random(f"barricades:{seed}:tree")
    pool = []
    for road in ctx.roads:
        if road["len"] < 20.0 or road["name"] in ("Military Parade",) or road["name"].startswith("Pier Spur"):
            continue
        t = 12.0
        while t <= road["len"] - 12.0:
            p = _road_point(road, t, 0.0)
            near = _nearest_tree(ctx, p, COUNTS["falls_near_forest_m"])
            if near is not None and math.dist(p, ctx.spawn) >= COUNTS["spawn_keepout_m"] + 8.0:
                d, tree = near
                root_side = 1 if _dot((tree["at"][0] - p[0], tree["at"][1] - p[1]), road["perp"]) >= 0 else -1
                weight = max(0.05, 1.2 - d / 60.0) * COUNTS["tier_density"][road["tier"]] \
                    * COUNTS["district_density"].get(_district_of(ctx, p, road), 0.5)
                pool.append({"road": road, "t": t, "at": p, "species": tree["species"],
                             "root_side": root_side, "_weight": weight})
            t += COUNTS["fallen_tree_step_m"]
    got, tries = 0, 0
    while got < targets["fallen_tree_clusters"] and pool and tries < targets["fallen_tree_clusters"] * 8 + 8:
        tries += 1
        cand = _pick_weighted(rng_tree, pool)
        if cand is None:
            continue
        items = fallen_tree(rng_tree, cand)
        if items and accept("fallen_tree", "storm_fall", cand["road"], items):
            got += 1

    # ------------------------------------------------------------ civilian barricades

    rng_civilian = random.Random(f"barricades:{seed}:civilian")
    pool = _candidate_points(ctx, COUNTS["civilian_step_m"], 35.0,
                             lambda r: r["tier"] in (2, 3, 4) and r["kind"] == "asphalt")
    pool = [c for c in pool if c["junction_dist"] >= COUNTS["junction_keepout_m"]
            and c["zone"] in ("core", "mid") and c["district"] != "farm_belt"]
    for c in pool:
        if any(math.dist(c["at"], b["centre"]) < 45.0 for b in ctx.defended):
            c["_weight"] *= 1.6
    got, tries = 0, 0
    while got < targets["civilian_barricade_clusters"] and pool and tries < targets["civilian_barricade_clusters"] * 8 + 8:
        tries += 1
        cand = _pick_weighted(rng_civilian, pool)
        if cand is None:
            continue
        t = cand["t"] + rng_civilian.uniform(-4.0, 4.0)
        if accept("civilian_barricade", "makeshift_barricade", cand["road"],
                  civilian_line(rng_civilian, cand["road"], t)):
            got += 1

    # ------------------------------------------------------------ single abandoned cars

    rng_single = random.Random(f"barricades:{seed}:single")
    pool = _candidate_points(ctx, COUNTS["single_car_step_m"], 18.0,
                             lambda r: r["name"] not in ("Military Access", "Military Parade")
                             and not r["name"].startswith("Pier Spur"))
    pool = [c for c in pool if c["junction_dist"] >= COUNTS["junction_keepout_m"]]
    got, tries = 0, 0
    while got < targets["single_car_clusters"] and pool and tries < targets["single_car_clusters"] * 6 + 6:
        tries += 1
        cand = _pick_weighted(rng_single, pool)
        if cand is None:
            break
        items = single_car(rng_single, cand)
        story = "crash" if items and items[0].get("state") == "crashed" else "abandoned"
        if items and accept("abandoned_car", story, cand["road"], items):
            got += 1

    # ------------------------------------------------------------ out (same json from the live City or a dict)

    clusters_out, items_flat = [], []
    for idx, cl in enumerate(state["clusters"]):
        cid = f"b{idx + 1:04d}"
        hero = cl["hero"]
        citems = []
        for j, it in enumerate(cl["items"]):
            out_item = _output_item(it, cid, f"{cid}_{j:02d}")
            citems.append(out_item)
            items_flat.append(out_item)
        centre = cl["centre"]
        clusters_out.append({
            "id": cid, "kind": cl["kind"], "story": cl["story"],
            "district": _district_of(ctx, centre), "zone": _zone_for(ctx, centre),
            "road": hero["id"] if hero else "", "road_name": hero["name"] if hero else "",
            "at": [_r(centre[0]), ctx.road_y, _r(centre[1])],
            "yaw_deg": _angle_deg(hero["u"]) if hero else 0.0,
            "gap_m": _r(cl["gap"]), "blocks_walk": bool(cl["blocks_walk"]), "items": citems,
        })
    counts = {"clusters_by_kind": {}, "items_by_kind": {}, "vehicles_by_model": {}, "vehicles_by_state": {}}
    for cl in clusters_out:
        counts["clusters_by_kind"][cl["kind"]] = counts["clusters_by_kind"].get(cl["kind"], 0) + 1
    for it in items_flat:
        counts["items_by_kind"][it["kind"]] = counts["items_by_kind"].get(it["kind"], 0) + 1
        if it["kind"] == "vehicle":
            counts["vehicles_by_model"][it["model"]] = counts["vehicles_by_model"].get(it["model"], 0) + 1
            counts["vehicles_by_state"][it["state"]] = counts["vehicles_by_state"].get(it["state"], 0) + 1
    for sub in counts.values():
        sub_items = sorted(sub.items())
        sub.clear()
        sub.update(sub_items)
    return {"seed": seed, "version": 1, "counts": counts, "clusters": clusters_out, "items": items_flat}


# ------------------------------------------------------------------ checking a finished barricades dict

def _output_items_internal(barricades, ctx=None):
    """Cluster -> internal items rebuilt from a finished barricades dict (for the graph and gap checks).

    With a context, each item's road is resolved to its segment _uid (by road_uid, else the nearest segment
    carrying the city id - the farm tracks share one id)."""
    flat = barricades.get("items")
    if flat is None:
        flat = [it for cl in barricades.get("clusters", []) for it in cl.get("items", [])]
    by_cluster = {}
    for it in flat:
        by_cluster.setdefault(it.get("cluster", ""), []).append(it)

    def resolve(it, cl, centre):
        orig = it.get("road") or cl.get("road", "")
        if ctx is None:
            return orig
        uid = it.get("road_uid")
        if uid is not None and uid in ctx.road_by_id:
            return uid
        cands = [r for r in ctx.roads if r["id"] == orig]
        if not cands:
            return orig
        return min(cands, key=lambda r: _point_segment(centre, r["a"], r["b"])).get("_uid", orig)

    clusters = []
    for cl in barricades.get("clusters", []):
        items = []
        for it in by_cluster.get(cl.get("id", ""), []):
            centre = _xz3(it["at"])
            w, ln, _h = (list(it["size_m"]) + [0, 0, 0])[:3]
            poly = _rect_poly(centre, _xz2(it["dir"]), ln, w)
            items.append({"_centre": centre, "_poly": poly, "_bbox": _bbox(poly),
                          "_road": resolve(it, cl, centre), "kind": it.get("kind", ""),
                          "state": it.get("state")})
        clusters.append({"id": cl.get("id", ""), "items": items})
    return clusters


def _roads_context(roads_raw):
    ctx = _Ctx()
    ctx.roads = []
    for r in roads_raw:
        rr = {"id": r["id"], "name": r.get("name", ""), "tier": int(r.get("tier", 5)),
              "a": _xz2(r["a"]), "b": _xz2(r["b"]), "road_w": float(r.get("road_w", 5.0)),
              "curb_w": float(r.get("curb_w", 1.0)), "kind": r.get("kind", "asphalt")}
        rr["u"] = _unit((rr["b"][0] - rr["a"][0], rr["b"][1] - rr["a"][1]))
        rr["perp"] = _perp(rr["u"])
        rr["len"] = math.dist(rr["a"], rr["b"])
        rr["corr_hw"] = rr["road_w"] / 2.0 + rr["curb_w"]
        ctx.roads.append(rr)
    ctx.roads.sort(key=lambda r: (r["id"], r["a"], r["b"], r["name"]))
    _assign_uids(ctx.roads)
    ctx.road_by_id = {r["_uid"]: r for r in ctx.roads}
    ctx.road_by_orig = {}
    for r in ctx.roads:
        ctx.road_by_orig.setdefault(r["id"], r)
    _build_graph(ctx)
    return ctx


def walk_connected(roads, barricades):
    """True if a walker can still reach every road node the roads' graph reached, barricades included.

    A cluster blocks the subedges under it only when its cross-section leaves less than `min_gap_m`."""
    ctx = _roads_context(roads)
    blocked = set()
    for cl in _output_items_internal(barricades, ctx):
        _gap, bl = _cross_section(ctx, cl["items"])
        blocked |= bl
    return _graph_connected(ctx, blocked)


def validate_barricades(city, barricades, buildings=None):
    """Problems with a finished barricades dict against a city (dict or live City): keep-outs and the gaps."""
    ctx = _build_context(city, buildings, barricades.get("seed") if isinstance(barricades, dict) else None, None)
    problems = []
    blocked_so_far = set()
    for cl in _output_items_internal(barricades, ctx):
        for it in cl["items"]:
            if not _item_valid(ctx, it):
                problems.append(f"{cl['id']}: item at {_r(it['_centre'][0])},{_r(it['_centre'][1])} breaks a keep-out")
                break
        gap, blocked = _cross_section(ctx, cl["items"])
        if cl["items"] and gap < COUNTS["min_gap_m"] - 1e-9:
            # full blocks are cumulative: each one must keep every original road component connected
            blocked_so_far |= blocked
            if not _graph_connected(ctx, blocked_so_far):
                problems.append(f"{cl['id']}: full block with no way round (gap {_r(gap)} m)")
    return problems


def build_barricades_for_city(js, *, seed=None, existing=None):
    return build_barricades(js, seed=seed, existing=existing)


# ------------------------------------------------------------------ the 3x2 sheet

SHEET_SEEDS = (2611, 7, 42, 1234, 2026, 31415)
ITEM_COLOURS = {
    "vehicle": (190, 40, 30), "fallen_tree": (80, 140, 60), "jersey_block": (70, 110, 180),
    "sandbag_wall": (180, 140, 80), "razor_wire": (150, 80, 180), "checkpoint_booth": (30, 30, 30),
    "checkpoint_gate": (30, 30, 30), "crate": (220, 150, 60), "furniture": (200, 110, 50),
}


def _font(size, bold=False):
    from PIL import ImageFont
    names = ("arialbd.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf") if bold else ("arial.ttf", "segoeui.ttf", "DejaVuSans.ttf")
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _panel(js, bar, width=900, height=760):
    from PIL import Image, ImageDraw
    base = js["surfaces"]["base"]
    # cropped to the town and its highways (the full base is mostly empty forest edge at this scale)
    x0, z0 = max(base["min"][0], -380.0), max(base["min"][1], -470.0)
    x1, z1 = min(base["max"][0], 470.0), min(base["max"][1], 330.0)
    top, left = 52, 18
    plot_w, plot_h = width - 2 * left, height - top - 96
    scale = min(plot_w / (x1 - x0), plot_h / (z1 - z0))

    def P(x, z):
        return ((x - x0) * scale, (z - z0) * scale)

    img = Image.new("RGB", (width, height), (250, 248, 242))
    # the map on its own layer, pasted in, so roads leaving the crop cannot scribble over the title
    map_img = Image.new("RGB", (plot_w, plot_h), (238, 230, 204))
    d = ImageDraw.Draw(map_img)
    f_t, f_b, f_s = _font(21, True), _font(14, True), _font(12)

    def poly(pts, **kw):
        d.polygon([P(p[0], p[1]) for p in pts], **kw)
    water = js["surfaces"].get("water", {}).get("polygon", [])
    if water:
        poly(water, fill=(104, 146, 132))
    for i, t in enumerate(js.get("forest", [])):
        if i % 4:
            continue
        x, _y, z = t["at"]
        cx, cz = P(x, z)
        d.ellipse([cx - 2, cz - 2, cx + 2, cz + 2], fill=(120, 160, 110))
    for r in sorted(js["surfaces"]["roads"], key=lambda r: -r["tier"]):
        wpx = max(1, int(round((r["road_w"] + 2 * r["curb_w"]) * scale * 0.55)))
        col = (150, 140, 110) if r["kind"] == "dirt" else (96, 98, 106)
        d.line([P(*r["a"]), P(*r["b"])], fill=col, width=wpx)
    for b in js.get("buildings", []):
        poly(b["footprint"], fill=(214, 180, 132), outline=(90, 70, 50))
    for it in bar["items"]:
        centre = _xz3(it["at"])
        w, ln, _h = it["size_m"]
        pts = _rect_poly(centre, _xz2(it["dir"]), ln, w)
        # exaggerate small pieces to a readable minimum (a 3 m jersey is 3 px at full-city scale)
        grow = max(1.0, min(3.0, 10.0 / max(1.0, ln * scale)))
        pts = [(centre[0] + (p[0] - centre[0]) * grow, centre[1] + (p[1] - centre[1]) * grow) for p in pts]
        poly(pts, fill=ITEM_COLOURS.get(it["kind"], (200, 200, 200)), outline=(20, 20, 20))
    for cl in bar["clusters"]:
        cx, cz = P(cl["at"][0], cl["at"][2])
        d.ellipse([cx - 4, cz - 4, cx + 4, cz + 4], fill=(255, 255, 255), outline=(0, 0, 0))
    sx, _sy, sz = js["spawn"]["at"]
    px, pz = P(sx, sz)
    d.ellipse([px - 6, pz - 6, px + 6, pz + 6], fill=(30, 170, 60), outline=(255, 255, 255), width=2)
    img.paste(map_img, (left, top))
    d = ImageDraw.Draw(img)
    counts = bar["counts"]["clusters_by_kind"]
    title = f"seed {js['seed']}: {sum(counts.values())} clusters, {len(bar['items'])} items"
    d.text((left, 14), title, fill=(20, 20, 20), font=f_t)
    ly = top + plot_h + 14
    d.text((left, ly), "items by kind:", fill=(20, 20, 20), font=f_b)
    lx = left + 130
    for kind in sorted(ITEM_COLOURS):
        n = bar["counts"]["items_by_kind"].get(kind, 0)
        d.rectangle([lx, ly + 2, lx + 14, ly + 16], fill=ITEM_COLOURS[kind], outline=(20, 20, 20))
        lab = f"{kind} {n}"
        d.text((lx + 18, ly), lab, fill=(20, 20, 20), font=f_s)
        lx += 18 + int(d.textlength(lab, font=f_s)) + 12
        if lx > width - 140:
            lx = left
            ly += 20
    return img


def draw_sheet(seeds=SHEET_SEEDS, out=None, base_json=None):
    """The 3x2 sheet of six city seeds with their barricades by kind (city_plan.py's style, simplified)."""
    from PIL import Image
    out = Path(out) if out else ROOT / "work" / "gated" / "barricades" / "barricades_3x2.png"
    base_json = Path(base_json) if base_json else ROOT / "models" / "city" / "city.json"
    base_js = None
    panels = []
    for seed in seeds:
        if int(seed) == 2611 and base_json.exists():
            if base_js is None:
                base_js = json.loads(base_json.read_text(encoding="utf-8"))
            js = base_js
            bar = js.get("barricades") or build_barricades(js)
        else:
            import city_layout
            js = city_layout.make_city(int(seed))
            bar = js.get("barricades") or build_barricades(js)
        panels.append(_panel(js, bar))
    cols, rows = 3, (len(panels) + 2) // 3
    pw, ph = panels[0].size
    sheet = Image.new("RGB", (cols * pw, rows * ph), (250, 248, 242))
    for i, panel in enumerate(panels):
        sheet.paste(panel, ((i % cols) * pw, (i // cols) * ph))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def summary(bar):
    c = bar["counts"]
    parts = [f"{k} {v}" for k, v in sorted(c["clusters_by_kind"].items())]
    return (f"barricades seed {bar['seed']}: {len(bar['clusters'])} clusters, {len(bar['items'])} items; "
            + ", ".join(parts))


def main(argv=None):
    ap = argparse.ArgumentParser(description="P275: seeded barricades for a Barkhead city")
    ap.add_argument("--seed", type=int, help="city seed (default: the json's own)")
    ap.add_argument("--json", default=str(ROOT / "models" / "city" / "city.json"))
    ap.add_argument("--write", help="write the barricades dict to this json path")
    ap.add_argument("--sheet", action="store_true", help="draw barricades_3x2.png from six city seeds")
    ap.add_argument("--out", default=str(ROOT / "work" / "gated" / "barricades" / "barricades_3x2.png"))
    a = ap.parse_args(argv)
    if a.sheet:
        print("wrote", draw_sheet(out=Path(a.out)))
        return 0
    js = json.loads(Path(a.json).read_text(encoding="utf-8"))
    if a.seed is not None:
        js = copy.deepcopy(js)
        js["seed"] = a.seed
    bar = build_barricades(js)
    if a.write:
        path = Path(a.write)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(bar, indent=1), encoding="utf-8")
        print(f"wrote {path}")
    print(summary(bar))
    return 0


if __name__ == "__main__":
    main(sys.argv[1:])



