"""S132: Barkhead, the city (Wave 2 buildings, Wave 3 provisions). Plain Python, no bpy.

    python tools/P242_City_WaveFour/buildings/city_layout.py --seed 2611 --write models/city/city.json

The town of work/gated/new_city/ref_map_barkhead.jpg (736 x 604 px), at 1.50 m a pixel, anchored at
px (370, 392) -> (x 0, z 0): x = (px - 370) * 1.5 (+X east), z = (py - 392) * 1.5 (+Z south, the bay), Y up.
The map was traced by hand into the tables below (the build never reads library/): the bay's shore, the town's
outline, the farm belt, and the five tiers of roads.

What city.json holds:
  archetypes   22 building specs from spec.make_spec (a seed search on sector, use, size, floors, lot and shape; no
               geometry is ever changed by hand), ids c<seed>_a01..a22. archetype_roles says what each is for.
  buildings    72-82 lots, each a copy of its archetype with only "placement" set; lot, footprint, core, doors,
               shopfronts and sign blanks come from spec.street_point / spec.street_fronts, so they match the
               archetype's glb exactly. buildings[0] stands on Main Street West (x = -8.5, facing +X) by the spawn.
               Civic and military lots carry "provision": {role, label, needs}.
  surfaces     base, roads (tier 1-5 segments), plazas, water (the bay), seawalls, piers, military_walls, farms
  wave3_lots   220-280 parcels kept free in the town's blocks for Wave 3
  forest       2,200-2,800 S051 trees (assets/trees/trees.json species) on the cream land, plus park trees
  lamps, ground_water, rain_cover, spawn, urban_outline, farm_regions

Same seed, same city.json.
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

import spec as S  # noqa: E402
from openings import plan_openings  # noqa: E402

SCALE = 1.5
ORIGIN_PX = (370, 392)
FLOOR_Y = S.STREET_FLOOR_Y          # 0.42
PAVEMENT_Y = S.STREET_PAVEMENT_Y    # 0.12
ROAD_Y = 0.0
FARM_Y = -0.02
FOREST_Y = -0.05
WATER_Y = -1.60
PIER_Y = 0.35
FRONT_X = 8.5                        # the spine's lot line: half its road and one curb
ROAD_HALF = 5.0
BASE = {"min": [-555.0, -588.0], "max": [549.0, 318.0]}
CORE_CENTRE = (0.0, -125.0)
CORE_R, MID_R = 110.0, 230.0
SPECIES = ("spruce_tall", "pine_tall", "fir_dense", "oak_broad", "birch_slender", "pine_sapling")
CANOPY = {"spruce_tall": 3.9, "pine_tall": 3.4, "fir_dense": 3.6, "oak_broad": 4.6, "birch_slender": 2.6,
          "pine_sapling": 1.6}       # canopy radius in metres at scale 1 (for the plan)

# tier: (road width, curb or verge each side)
TIERS = {1: (10.0, 3.5), 2: (8.0, 2.5), 3: (6.0, 2.0), 4: (5.0, 1.5), 5: (4.0, 0.5)}
RURAL_CURB = 1.5


def _r(v: float) -> float:
    return round(float(v), 2) + 0.0


def P(px, py):
    """A map pixel in the city's metres (x, z)."""
    return (_r((px - ORIGIN_PX[0]) * SCALE), _r((py - ORIGIN_PX[1]) * SCALE))


# ------------------------------------------------------------------ traced from ref_map_barkhead.jpg (pixels)

# Barkhead Bay: the west shore up from the map's foot, the town's waterfront, the east shore down past Charforge
BAY_PX = [(150, 604), (158, 566), (178, 536), (198, 512), (220, 494), (240, 474), (260, 462), (280, 442),
          (300, 433), (320, 422), (340, 420), (352, 412), (362, 408), (380, 413), (400, 420), (420, 426),
          (440, 429), (460, 428), (476, 428), (484, 440), (487, 462), (492, 482), (505, 492), (525, 496),
          (545, 506), (560, 520), (572, 540), (582, 570), (590, 604)]
# the built-up town (brown on the map); its south side runs just into the bay
URBAN_PX = [(108, 418), (150, 393), (192, 368), (200, 300), (203, 240), (240, 212), (300, 198), (360, 186),
            (420, 176), (480, 160), (515, 128), (545, 140), (560, 228), (588, 278), (625, 345), (630, 412),
            (606, 452), (592, 500), (575, 524), (560, 526), (500, 498), (482, 432), (440, 434), (380, 418),
            (360, 413), (330, 424), (280, 448), (240, 478), (200, 515), (185, 518), (170, 470), (140, 440)]
# the farm belt (green hatched fields): north-west and west, north-central, north-east of The Star
FARM_REGIONS_PX = {
    "nw": [(0, 0), (330, 0), (334, 150), (300, 170), (255, 185), (215, 214), (204, 250), (198, 335),
           (172, 360), (110, 394), (0, 448)],
    "n": [(342, 0), (445, 0), (445, 150), (400, 156), (344, 150)],
    "ne": [(448, 66), (515, 100), (512, 150), (470, 165), (448, 152)],
}
# farm grid frames: (origin x, z, angle degrees, cell u, cell v)
FARM_GRIDS = {"nw": (-555.0, -588.0, -14.0, 60.0, 55.0), "n": (-45.0, -588.0, 0.0, 52.0, 50.0),
              "ne": (115.0, -490.0, 0.0, 42.0, 42.0)}

# roads: (name, tier, curb or None for the tier's, kind, points in metres)
ROADS = [
    ("Central Spine", 1, None, "asphalt", [(0, 10), (0, -245), (10, -300)]),
    ("Harbour Blvd", 1, None, "asphalt", [(-95, 14), (0, 12), (50, 10), (110, 16), (170, 22)]),
    ("The Star", 2, None, "asphalt", [(-247, -235), (-180, -272), (-105, -290), (10, -300), (120, -316), (225, -330)]),
    ("Privland's Road", 2, None, "asphalt", [(225, -330), (250, -280), (263, -245), (272, -222), (290, -160),
                                             (305, -90), (312, -20), (315, 70), (320, 150), (318, 185)]),
    ("West Ring", 2, None, "asphalt", [(-247, -235), (-255, -168), (-258, -93), (-262, -33), (-268, 40), (-270, 117)]),
    ("North Arterial", 2, None, "asphalt", [(-251, -185), (-120, -185), (0, -185), (140, -185), (285, -185)]),
    ("Market Arterial", 2, None, "asphalt", [(-258, -95), (-120, -95), (0, -95), (150, -95), (304, -95)]),
    ("NW Highway", 2, RURAL_CURB, "asphalt", [(-247, -235), (-330, -258), (-405, -303), (-480, -348), (-555, -372)]),
    ("N Highway", 2, RURAL_CURB, "asphalt", [(-45, -296), (-52, -363), (-60, -498), (-68, -588)]),
    ("NE Highway", 2, RURAL_CURB, "asphalt", [(225, -330), (330, -588)]),
    ("ENE Highway", 2, RURAL_CURB, "asphalt", [(263, -245), (330, -268), (420, -325), (549, -370)]),
    ("E Highway", 2, RURAL_CURB, "asphalt", [(312, -30), (382, -30), (457, -55), (549, -63)]),
    ("SE Highway", 2, RURAL_CURB, "asphalt", [(318, 185), (365, 250), (410, 318)]),
    ("Old Town Lane", 3, None, "asphalt", [(-165, -277), (-165, -140), (-165, 80)]),
    ("Castle Street", 3, None, "asphalt", [(-262, -62), (-165, -62), (0, -62)]),
    ("Old Town Cross", 3, None, "asphalt", [(-268, 35), (-165, 35), (-95, 14)]),
    ("Northway", 3, None, "asphalt", [(0, -245), (120, -245), (263, -245)]),
    ("Northway Avenue", 3, None, "asphalt", [(100, -313), (100, -185), (100, -95), (100, -30)]),
    ("Charforge Street", 3, None, "asphalt", [(150, -95), (200, -40), (240, 20), (262, 100), (270, 150)]),
    ("West District Lane", 4, None, "asphalt", [(-262, 0), (-330, 15), (-392, 35)]),
    ("SE Peninsula Lane", 4, None, "asphalt", [(318, 132), (270, 140)]),
    ("East Spur", 4, None, "asphalt", [(305, -120), (380, -130), (432, -150)]),
    ("Star Spur", 4, None, "asphalt", [(120, -316), (128, -352)]),
]
MILITARY = {"centre": (345.0, -370.0), "w": 95.0, "d": 80.0, "gate_w": 12.0}
GATE_LAMP_SIDE, GATE_LAMP_OUT = 5.0, 1.5  # the gate lamps: off the access road's centre line, in front of the wall
GREENSWARD = [(9.5, -48.0), (40.0, -48.0), (58.0, -66.0), (58.0, -87.5), (9.5, -87.5)]
PIERS_X = (-75.0, -48.0, -21.0, 40.0, 100.0, 162.0)

# ------------------------------------------------------------------ the 22 archetypes
# key, zone, make_spec arguments, floors (lo, hi), extra filters
ARCHETYPES = [
    ("tower_a", "core", dict(sector="centre", use="commercial", size=5), (9, 10), {"fp": (22.0, 20.0), "lot": (26.0, 26.0)}),
    ("tower_b", "core", dict(sector="centre", use="mixed", size=5), (9, 10), {"fp": (22.0, 20.0), "lot": (26.0, 26.0)}),
    ("hospital", "core", dict(sector="modern", use="commercial", size=4), (6, 7), {"lot": (30.0, 26.0)}),
    ("townhall", "core", dict(sector="centre", use="commercial", size=4), (6, 7), {"lot": (30.0, 25.0)}),
    ("slab", "core", dict(sector="centre", use="mixed", size=4), (6, 7), {"lot": (30.0, 26.0)}),
    ("school", "mid", dict(sector="modern", use="commercial", size=3), (4, 5), {"shape": "U", "lot": (28.0, 24.0)}),
    ("police", "mid", dict(sector="centre", use="commercial", size=3), (4, 5), {"lot": (26.0, 24.0)}),
    ("walkup_a", "mid", dict(sector="old_town", use="mixed", size=3), (4, 5), {"lot": (22.0, 24.0)}),
    ("walkup_b", "mid", dict(sector="old_town", use="residential", size=3), (4, 5), {"lot": (22.0, 24.0)}),
    ("walkup_c", "mid", dict(sector="centre", use="mixed", size=3), (4, 5), {"lot": (24.0, 24.0)}),
    ("walkup_d", "mid", dict(sector="modern", use="residential", size=3), (4, 5), {"lot": (26.0, 24.0)}),
    ("military_hq", "border", dict(sector="industrial", use="commercial", size=2), (3, 3), {"lot": (28.0, 30.0)}),
    ("warehouse", "mid", dict(sector="industrial", use="commercial", size=2), (3, 3), {"lot": (26.0, 19.5)}),
    ("fire_station", "mid", dict(sector="industrial", use="commercial", size=2), (3, 3), {"lot": (28.0, 26.0)}),
    ("supermarket", "mid", dict(sector="centre", use="commercial", size=2), (3, 3), {"lot": (24.0, 24.0)}),
    ("shop", "mid", dict(sector="old_town", use="mixed", size=2), (3, 3), {"lot": (20.0, 22.0)}),
    ("house_a", "border", dict(sector="suburb", use="residential", size=1), (1, 2), {"roof": "hip", "lot": (18.0, 20.0)}),
    ("house_b", "border", dict(sector="suburb", use="residential", size=1), (1, 2), {"roof": "hip", "lot": (18.0, 20.0)}),
    ("house_c", "border", dict(sector="suburb", use="residential", size=1), (1, 2), {"roof": "hip", "lot": (18.0, 20.0)}),
    ("barracks", "border", dict(sector="industrial", use="residential", size=1), (1, 2), {"lot": (24.0, 26.0)}),
    ("armory", "border", dict(sector="industrial", use="commercial", size=1), (1, 2), {"lot": (24.0, 26.0)}),
    ("barn", "border", dict(sector="industrial", use="commercial", size=1), (1, 2), {"roof": "hip", "lot": (24.0, 26.0)}),
]
POOLS = {"core": ("tower_a", "tower_b", "slab"),
         "mid": ("walkup_a", "walkup_b", "walkup_c", "walkup_d", "shop"),
         "border": ("house_a", "house_b", "house_c")}

# lot id, archetype, label, target (x, z), roads allowed (names or None: tiers 1-4), needs
PROVISIONS = [
    ("prov_military_hq", "military_hq", "MILITARY HQ", (328, -392), ["Military Parade"], "military",
     ["command room", "radio mast", "map tables", "officer quarters", "high-tier weapons and ammo"]),
    ("prov_military_armory", "armory", "ARMORY", (372, -392), ["Military Parade"], "military",
     ["weapon racks", "ammo crates", "reinforced door", "high-tier weapons and ammo"]),
    ("prov_military_barracks_1", "barracks", "BARRACKS 1", (325, -350), ["Military Parade"], "military",
     ["bunk rooms", "lockers", "mess hall", "military clothing loot"]),
    ("prov_military_barracks_2", "barracks", "BARRACKS 2", (368, -350), ["Military Parade"], "military",
     ["bunk rooms", "showers", "kit lockers", "military clothing loot"]),
    ("prov_harbour_warehouse_1", "warehouse", "HARBOUR 1", (70, 36), ["Harbour Blvd"], "harbour_warehouse",
     ["boathouse doors", "cranes", "shipping containers", "boats (S058)"]),
    ("prov_harbour_warehouse_2", "warehouse", "HARBOUR 2", (135, 40), ["Harbour Blvd"], "harbour_warehouse",
     ["loading bays", "cranes", "shipping containers", "boats (S058)"]),
    ("prov_castle_townhall", "townhall", "CASTLE", (-20, -28), ["Central Spine"], "castle_townhall",
     ["clock and bell portico", "civic hall", "stone masonry trim"]),
    ("prov_police_central", "police", "POLICE 1", (26, -28), ["Central Spine"], "police",
     ["booking lobby", "holding cells", "armory and evidence room", "patrol lot"]),
    ("prov_school_west", "school", "SCHOOL W", (-185, -140), None, "school",
     ["classrooms", "gym", "lockers", "fenced yard and playground", "backpack loot"]),
    ("prov_school_east", "school", "SCHOOL E", (205, -75), None, "school",
     ["classrooms", "cafeteria", "fenced sports court", "school bus props"]),
    ("prov_hospital", "hospital", "HOSPITAL", (125, -175), None, "hospital",
     ["covered ambulance bay", "ER sliding doors", "ward and OR interiors", "helipad", "medical loot"]),
    ("prov_police_west", "police", "POLICE 2", (-235, 15), None, "police",
     ["precinct garage", "dispatch desk", "weapons lockers"]),
    ("prov_police_east", "police", "POLICE 3", (265, -155), None, "police",
     ["precinct yard", "cells", "armory loot"]),
    ("prov_fire_station", "fire_station", "FIRE STATION", (140, 0), None, "fire_station",
     ["twin apparatus bays", "hose tower", "melee tools (S080)"]),
    ("prov_supermarket", "supermarket", "SUPERMARKET", (35, -145), None, "supermarket",
     ["wide open aisles", "checkouts", "cold storage", "food loot"]),
    ("prov_gas_west", "armory", "GAS W", (-210, -210), "tier2", "gas_station",
     ["fuel canopy", "pumps", "convenience store", "fuel loot"]),
    ("prov_gas_east", "armory", "GAS E", (245, -245), "tier2", "gas_station",
     ["fuel canopy", "pumps", "convenience store", "fuel loot"]),
]
FARMSTEADS = [("prov_farmstead_1", "barn", "FARM 1"), ("prov_farmstead_2", "house_c", "FARM 2"),
              ("prov_farmstead_3", "barn", "FARM 3"), ("prov_farmstead_4", "house_c", "FARM 4")]
FARM_NEEDS = ["barns", "silos", "crop rows", "tractors", "wooden fences (S059)"]


# ------------------------------------------------------------------ geometry (x, z)

def bbox(pts, pad=0.0):
    xs, zs = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs) - pad, min(zs) - pad, max(xs) + pad, max(zs) + pad)


def boxes_meet(a, b):
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def poly_seg_dist(poly, a, b):
    if S.inside(a, poly) or S.inside(b, poly):
        return 0.0
    return min(S.segment_distance(p, q, a, b) for p, q in S.edges_of(poly))


def poly_poly_dist(pa, pb):
    if S.inside(pa[0], pb) or S.inside(pb[0], pa):
        return 0.0
    return min(S.segment_distance(p, q, r, s) for p, q in S.edges_of(pa) for r, s in S.edges_of(pb))


def point_poly_dist(p, poly):
    return min(S.point_segment(p, a, b) for a, b in S.edges_of(poly))


def shrink(poly, by):
    """A convex polygon moved in toward its centre by `by` metres (for 'touching is fine' tests)."""
    cx = sum(p[0] for p in poly) / len(poly)
    cz = sum(p[1] for p in poly) / len(poly)
    out = []
    for x, z in poly:
        dx, dz = x - cx, z - cz
        n = math.hypot(dx, dz) or 1.0
        out.append((x - dx / n * by, z - dz / n * by))
    return out


def inset_poly(poly, d):
    """A convex polygon with every edge moved inward by d metres."""
    sign = -1.0 if S.area(poly) > 0 else 1.0
    out = []
    k = len(poly)
    for i in range(k):
        a, b, c = poly[i - 1], poly[i], poly[(i + 1) % k]
        n1 = S.outward(a, b)
        n2 = S.outward(b, c)
        # inward normals (outward() points out of a counter-clockwise polygon)
        i1 = (n1[0] * sign, n1[1] * sign)
        i2 = (n2[0] * sign, n2[1] * sign)
        f = 1.0 + i1[0] * i2[0] + i1[1] * i2[1]
        out.append((b[0] + (i1[0] + i2[0]) / f * d, b[1] + (i1[1] + i2[1]) / f * d))
    return out


def overlaps(pa, pb, tol=0.05):
    return poly_poly_dist(shrink(pa, tol), shrink(pb, tol)) <= 0.0


def rect(c, u, w, d):
    """A rectangle centred at c, w along unit u, d across it."""
    vx, vz = -u[1], u[0]
    hw, hd = w / 2, d / 2
    return [(c[0] - u[0] * hw - vx * hd, c[1] - u[1] * hw - vz * hd), (c[0] + u[0] * hw - vx * hd, c[1] + u[1] * hw - vz * hd),
            (c[0] + u[0] * hw + vx * hd, c[1] + u[1] * hw + vz * hd), (c[0] - u[0] * hw + vx * hd, c[1] - u[1] * hw + vz * hd)]


def shore_z(water, x):
    """The north-most point of the bay at this x."""
    best = None
    for a, b in S.edges_of(water):
        if (a[0] - x) * (b[0] - x) <= 0 and a[0] != b[0]:
            z = a[1] + (x - a[0]) / (b[0] - a[0]) * (b[1] - a[1])
            best = z if best is None else min(best, z)
    return best


def local_xz(pl, lx, ly):
    """A lot-space point in the city's (x, z) for placement pl (spec.world_points, then z = -y)."""
    c, s = math.cos(math.radians(pl["rot"])), math.sin(math.radians(pl["rot"]))
    return (pl["x"] + lx * c - ly * s, -(pl["y"] + lx * s + ly * c))


def zone_of(c):
    r = math.dist(c, CORE_CENTRE)
    return "core" if r < CORE_R else ("mid" if r < MID_R else "border")


class Index:
    """A uniform grid over the map: items found by their bounding boxes."""

    def __init__(self, cell=40.0):
        self.cell, self.grid, self.items = cell, {}, []

    def _cells(self, box):
        c = self.cell
        for i in range(math.floor(box[0] / c), math.floor(box[2] / c) + 1):
            for j in range(math.floor(box[1] / c), math.floor(box[3] / c) + 1):
                yield (i, j)

    def add(self, item, box):
        k = len(self.items)
        self.items.append((item, box))
        for key in self._cells(box):
            self.grid.setdefault(key, []).append(k)

    def near(self, box):
        seen, out = set(), []
        for key in self._cells(box):
            for k in self.grid.get(key, ()):
                if k not in seen:
                    seen.add(k)
                    item, b = self.items[k]
                    if boxes_meet(b, box):
                        out.append(item)
        return out


# ------------------------------------------------------------------ archetypes

def _dims(sp):
    xs, ys = [p[0] for p in sp["footprint"]], [p[1] for p in sp["footprint"]]
    return max(xs) - min(xs), max(ys) - min(ys)


def _front_door(sp, ops):
    return any(d["front"] for d in S.street_fronts(sp, ops)["doors"])


# The archetypes with a floor plan of their own (tools/P242_City_WaveFour/buildings/topology/, Nez 12-14): spec["program"].
PROGRAM = {"hospital": "hospital", "school": "school", "police": "police",
           "military_hq": "military", "barracks": "military", "armory": "military"}


def _fits_program(role, spec, openings):
    """Reject shells that lose their defining spaces after the shared wall and door pass."""
    import interior
    try:
        graph = interior.plan_rooms(spec, openings)
    except RuntimeError as exc:
        if "floor plan failed" in str(exc):
            return False
        raise
    floors = [[] for _ in range(spec["floors"])]
    for room in graph["rooms"]:
        if room["kind"] == "stair":  # includes the extra landing on the roof
            continue
        floors[room["floor"]].append(room["kind"])
    ground = set(floors[0])
    kinds = set().union(*floors)
    if role == "school":
        return ({"reception", "canteen", "kitchen", "nurse", "staff_room", "classroom", "storage"} <= ground
                and bool(ground & {"gym", "assembly_hall"})
                and {"science_lab", "library", "computer_room"} <= kinds
                and all({"toilet_boys", "toilet_girls", "classroom"} <= set(f) for f in floors))
    if role == "hospital":
        return ({"triage", "waiting", "bathroom"} <= ground
                and {"operating_room", "scrub_room", "icu"} <= set(floors[1])
                and all(f.count("ward") >= 2 for f in floors[2:-1])
                and "office" in floors[-1])
    if role == "police":
        return {"booking", "holding_corridor", "evidence", "reception"} <= ground and floors[0].count("cell") >= 3
    if role == "barracks":
        return ({"kitchen", "mess_hall", "locker_room", "shower_block"} <= kinds
                and sum(f.count("dormitory") for f in floors) >= 2)
    if role == "armory":
        return {"weapons_vault", "ammo_store", "issue_counter"} <= kinds
    return {"guard_room", "operations_room", "radio_room"} <= kinds


def make_archetypes(seed: int, *, validate_programs=False):
    out, roles, ops = [], {}, {}
    for i, (key, zone, args, (f_lo, f_hi), filt) in enumerate(ARCHETYPES):
        arch_id = f"c{seed}_a{i + 1:02d}"
        found = None
        for k in range(4000):
            s = seed * 100000 + i * 4000 + k
            if args["size"] == 5:  # cheap pre-filter on spec's even spread of fronts and depths (towers are slow)
                if S._spread(s, 0) > 0.25 or S._spread(s, 1) > 0.28:
                    continue
            sp = S.make_spec(s, **args)
            if key in PROGRAM:
                sp["program"] = PROGRAM[key]
            if not f_lo <= sp["floors"] <= f_hi:
                continue
            if "shape" in filt and sp["shape"] != filt["shape"]:
                continue
            if "roof" in filt and sp["roof"]["kind"] != filt["roof"]:
                continue
            if "fp" in filt:
                fw, fd = _dims(sp)
                if fw > filt["fp"][0] or fd > filt["fp"][1]:
                    continue
            if "lot" in filt and (sp["lot"]["w"] > filt["lot"][0] or sp["lot"]["d"] > filt["lot"][1]):
                continue
            if any(S.looks_alike(sp, o) for o in out):
                continue
            sp["id"] = arch_id  # the openings' doors depend on the id
            o = plan_openings(sp)
            if not _front_door(sp, o):
                continue
            if validate_programs and key in PROGRAM and not _fits_program(key, sp, o):
                continue
            found, ops[arch_id] = sp, o
            break
        if found is None:
            raise RuntimeError(f"city {seed}: no spec for archetype {key}")
        found["id"], found["seed"] = arch_id, found["seed"]
        out.append(found)
        roles[key] = arch_id
    return out, roles, ops


# ------------------------------------------------------------------ the city

class City:
    def __init__(self, seed: int, library=None):
        self.seed = seed
        self.rng = random.Random(f"city:{seed}")
        self.water = [P(*p) for p in BAY_PX]
        self.water_box = bbox(self.water)
        self.urban = [P(*p) for p in URBAN_PX]
        self.farm_regions = {k: [P(*p) for p in v] for k, v in FARM_REGIONS_PX.items()}
        self.roads, self.road_index = [], Index()
        self.lots, self.lot_index = [], Index()       # placed buildings (dicts with "lot_poly", "fp_poly")
        self.plazas, self.plaza_index = [], Index()
        self.piers, self.walls = [], []
        self.block_index = Index()                    # piers, walls: things no lot may touch
        self.library = None
        if library is not None:                       # P285: lots use the baked library, no new specs
            import library as _lib
            self.library = _lib.load_library(library) if isinstance(library, (str, Path)) else library
            self.archetypes, self.roles, self.ops = self.library.choose_for_city(seed)
        else:
            self.archetypes, self.roles, self.ops = make_archetypes(seed, validate_programs=True)
        self.arch = {a["id"]: a for a in self.archetypes}
        self.role_of = {v: k for k, v in self.roles.items()}
        self.cells = {}
        self.farmyards = []

    # ---- roads
    def add_road(self, name, tier, pts, curb=None, kind="asphalt"):
        road_w, curb_w = TIERS[tier]
        if curb is not None:
            curb_w = curb
        slug = "".join(ch if ch.isalnum() else "_" for ch in name.lower()).strip("_")
        while "__" in slug:
            slug = slug.replace("__", "_")
        made = []
        for k, (a, b) in enumerate(zip(pts, pts[1:])):
            if math.dist(a, b) < 0.5:
                continue
            r = {"id": f"r_{slug}_{k}" if len(pts) > 2 else f"r_{slug}", "name": name, "tier": tier,
                 "a": [_r(a[0]), _r(a[1])], "b": [_r(b[0]), _r(b[1])], "road_w": road_w, "curb_w": curb_w, "kind": kind}
            hw = road_w / 2 + curb_w
            self.roads.append(r)
            self.road_index.add(r, bbox([a, b], hw))
            made.append(r)
        return made

    def roads_near(self, box):
        return self.road_index.near(box)

    def in_corridor(self, p, extra=0.0):
        for r in self.roads_near((p[0] - 1, p[1] - 1, p[0] + 1, p[1] + 1)):
            if S.point_segment(p, r["a"], r["b"]) <= r["road_w"] / 2 + r["curb_w"] + extra:
                return r
        return None

    # ---- fixed surfaces
    def build_fixed(self):
        for name, tier, curb, kind, pts in ROADS:
            self.add_road(name, tier, pts, curb, kind)
        # the military outpost: a walled pad, a gate toward the NE highway, a parade road through it
        cx, cz = MILITARY["centre"]
        hw, hd = MILITARY["w"] / 2, MILITARY["d"] / 2
        x0, x1, z0, z1 = cx - hw, cx + hw, cz - hd, cz + hd
        pad = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
        self.add_plaza("military_pad", "military_pad", pad, block=False)
        hx = 225 + (330 - 225) * ((cz - -330) / (-588 - -330))  # the NE highway's x at the gate's z
        self.add_road("Military Access", 5, [(hx, cz), (x0, cz)], kind="asphalt")
        self.add_road("Military Parade", 5, [(x0, cz), (x1 - 14.0, cz)], kind="asphalt")
        g = MILITARY["gate_w"] / 2
        for k, (a, b) in enumerate([((x0, z0), (x1, z0)), ((x1, z0), (x1, z1)), ((x1, z1), (x0, z1)),
                                    ((x0, z1), (x0, cz + g)), ((x0, cz - g), (x0, z0))]):
            w = {"id": f"mw_{k}", "a": [_r(a[0]), _r(a[1])], "b": [_r(b[0]), _r(b[1])], "h": 3.2, "t": 0.4}
            self.walls.append(w)
            self.block_index.add(("wall", w), bbox([a, b], 0.2))
        self.military_pad = pad
        self.gate = {"at": [_r(x0), _r(cz)], "w": MILITARY["gate_w"], "facing": [-1.0, 0.0]}
        # the Greensward / Castle Plaza
        self.add_plaza("greensward", "greensward", GREENSWARD)
        # piers into the bay, with a spur from Harbour Blvd to each landing
        rng = random.Random(f"piers:{self.seed}")
        for k, x in enumerate(PIERS_X):
            zs = shore_z(self.water, x)
            length = _r(rng.uniform(24.0, 34.0))
            a, b = (x, _r(zs - 1.5)), (x, _r(zs + length))
            poly = rect(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), (0.0, 1.0), b[1] - a[1], 5.0)
            pier = {"id": f"pier_{k + 1}", "a": [a[0], a[1]], "b": [b[0], b[1]], "w": 5.0, "y": PIER_Y,
                    "polygon": [[_r(p[0]), _r(p[1])] for p in poly]}
            self.piers.append(pier)
            self.block_index.add(("pier", pier), bbox(poly, 0.1))
            hb = [r for r in self.roads if r["name"] == "Harbour Blvd"]
            top = min(hb, key=lambda r: S.point_segment((x, zs), r["a"], r["b"]))
            t = (x - top["a"][0]) / (top["b"][0] - top["a"][0])
            hz = top["a"][1] + t * (top["b"][1] - top["a"][1])
            self.add_road(f"Pier Spur {k + 1}", 5, [(x, hz + top["road_w"] / 2), (x, zs - 1.0)], kind="asphalt")

    def add_plaza(self, pid, kind, poly, block=True):
        pl = {"id": pid, "kind": kind, "polygon": [[_r(p[0]), _r(p[1])] for p in poly], "y": PAVEMENT_Y}
        self.plazas.append(pl)
        if block:
            self.plaza_index.add(pl, bbox(poly))
        return pl

    # ---- the farm belt: seeded road-aligned irregular fields
    def build_farm_grid(self):
        def convex_hull(points):
            pts = sorted(set((round(float(x), 6), round(float(y), 6)) for x, y in points))
            if len(pts) <= 1:
                return pts

            def cross(o, a, b):
                return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

            lo = []
            for p in pts:
                while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 1e-9:
                    lo.pop()
                lo.append(p)
            up = []
            for p in reversed(pts):
                while len(up) >= 2 and cross(up[-2], up[-1], p) <= 1e-9:
                    up.pop()
                up.append(p)
            return lo[:-1] + up[:-1]

        def offset_out(poly, d):
            out = []
            n = len(poly)
            for i in range(n):
                a, b, c = poly[i - 1], poly[i], poly[(i + 1) % n]
                n1, n2 = S.outward(a, b), S.outward(b, c)
                f = 1.0 + n1[0] * n2[0] + n1[1] * n2[1]
                out.append((b[0] + (n1[0] + n2[0]) / f * d, b[1] + (n1[1] + n2[1]) / f * d))
            return out

        def make_field_poly(cx, cz, area, ang_deg, rng):
            aspect = rng.uniform(1.5, 2.0)
            h = math.sqrt(area / aspect)
            w = aspect * h
            hw, hh = w / 2.0, h / 2.0
            jx, jy = hw * rng.uniform(0.04, 0.08), hh * rng.uniform(0.04, 0.08)
            corners = [
                (-hw + rng.uniform(-jx, jx), -hh + rng.uniform(-jy, jy)),
                (hw + rng.uniform(-jx, jx), -hh + rng.uniform(-jy, jy)),
                (hw + rng.uniform(-jx, jx), hh + rng.uniform(-jy, jy)),
                (-hw + rng.uniform(-jx, jx), hh + rng.uniform(-jy, jy)),
            ]
            pts = list(corners)
            sides = [0, 1, 2, 3]
            for _ in range(2):
                side = sides.pop(rng.randrange(len(sides)))
                a, b = corners[side], corners[(side + 1) % 4]
                t = rng.uniform(0.28, 0.72)
                mx, my = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                dx, dy = b[0] - a[0], b[1] - a[1]
                length = math.hypot(dx, dy) or 1.0
                out_mag = rng.uniform(0.06, 0.12) * min(w, h)
                pts.append((mx + dy / length * out_mag, my - dx / length * out_mag))
            hp = convex_hull(pts)
            guard = 0
            while len(hp) < 5 and guard < 4:
                guard += 1
                a, b = hp[0], hp[1]
                mx, my = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
                gx = sum(p[0] for p in hp) / len(hp)
                gy = sum(p[1] for p in hp) / len(hp)
                vx, vy = mx - gx, my - gy
                length = math.hypot(vx, vy) or 1.0
                hp = convex_hull(hp + [(mx + vx / length * min(w, h) * 0.15,
                                        my + vy / length * min(w, h) * 0.15)])
            a0 = abs(S.area(hp))
            sc = math.sqrt(area / max(a0, 1e-9))
            gx = sum(p[0] for p in hp) / len(hp)
            gy = sum(p[1] for p in hp) / len(hp)
            ca, sa = math.cos(math.radians(ang_deg)), math.sin(math.radians(ang_deg))
            return [(cx + (x - gx) * sc * ca - (y - gy) * sc * sa,
                     cz + (x - gx) * sc * sa + (y - gy) * sc * ca) for x, y in hp]

        base_roads = [r for r in self.roads if r["name"] != "Farm Track"]

        def nearest_heading(px, pz):
            best = None
            for r in base_roads:
                d = S.point_segment((px, pz), r["a"], r["b"])
                if best is None or d < best[0]:
                    a, b = r["a"], r["b"]
                    ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180.0
                    if ang > 90.0:
                        ang -= 180.0
                    best = (d, ang)
            return best[1] if best is not None else 0.0

        want_target = random.Random(f"plots:{self.seed}").randint(30, 34)
        total_cells = want_target + len(FARMSTEADS)
        ne_need = 2
        n_need = max(4, int(round(total_cells * 0.17)))
        nw_need = max(1, total_cells - ne_need - n_need)
        target_counts = {"nw": nw_need, "n": n_need, "ne": ne_need}
        base_area = {"nw": 4338.0, "n": 2505.0, "ne": 1331.0}
        area_scale = (30.0 / max(want_target, 1)) ** 0.85
        scales_seq = (1.0, 0.94, 0.88, 0.82, 0.76, 0.70, 0.64, 0.58, 0.52, 0.46, 0.40)
        urban_bb = bbox(self.urban)
        military_bb = bbox(self.military_pad)
        for reg, (ox, oz, ang0, cu, cv) in FARM_GRIDS.items():
            region = [tuple(p) for p in self.farm_regions[reg]]
            region_edges = S.edges_of(region)
            rng = random.Random(f"farm:{self.seed}:{reg}")
            x0, z0, x1, z1 = bbox(region)
            step = 15.0
            cands = []
            for i in range(int((x1 - x0) / step) + 2):
                for j in range(int((z1 - z0) / step) + 2):
                    px = x0 + (i + 0.5) * step + rng.uniform(-step * 0.4, step * 0.4)
                    pz = z0 + (j + 0.5) * step + rng.uniform(-step * 0.4, step * 0.4)
                    if S.inside((px, pz), region):
                        cands.append((px, pz, nearest_heading(px, pz)))
            rng.shuffle(cands)
            need = target_counts[reg]
            target_area = base_area[reg] * area_scale
            made = []
            while len(made) < need:
                placed = None
                for sf in scales_seq:
                    for cx, cz, base_ang in cands:
                        if any(S.inside((cx, cz), other_poly) for other_poly, _oa, _ob in made):
                            continue
                        ang = base_ang + rng.uniform(-6.0, 6.0)
                        poly = make_field_poly(cx, cz, target_area * sf * rng.uniform(0.96, 1.04), ang, rng)
                        if not all(S.inside(p, region) for p in poly):
                            continue
                        if any(S.segments_cross(a, b, e, f)
                               for a, b in S.edges_of(poly) for e, f in region_edges):
                            continue
                        pbb = bbox(poly)
                        if any(poly_seg_dist(poly, r["a"], r["b"]) < r["road_w"] / 2 + r["curb_w"] + 1.5
                               for r in self.roads_near(bbox(poly, 20))):
                            continue
                        if boxes_meet(pbb, self.water_box) and poly_poly_dist(poly, self.water) < 2.5:
                            continue
                        if boxes_meet(bbox(poly, 2.0), urban_bb) and poly_poly_dist(poly, self.urban) < 2.0:
                            continue
                        if boxes_meet(bbox(poly, 2.0), military_bb) and poly_poly_dist(poly, self.military_pad) < 2.0:
                            continue
                        bad_block = False
                        for kind, obj in self.block_index.near(bbox(poly, 3)):
                            if kind == "pier" and poly_poly_dist(poly, obj["polygon"]) < 0.5:
                                bad_block = True
                                break
                            if kind == "wall" and poly_seg_dist(poly, obj["a"], obj["b"]) < 1.5:
                                bad_block = True
                                break
                        if bad_block:
                            continue
                        ok = True
                        for other_poly, _other_ang, other_bb in made:
                            if boxes_meet(bbox(poly, 1.2), other_bb) and poly_poly_dist(poly, other_poly) < 1.2:
                                ok = False
                                break
                        if not ok:
                            continue
                        placed = (poly, ang, pbb)
                        break
                    if placed is not None:
                        break
                if placed is None:
                    break
                made.append(placed)
            for idx, (poly, ang, _pbb) in enumerate(made):
                poly = [(_r(x), _r(z)) for x, z in poly]
                if S.area(poly) < 0:
                    poly.reverse()
                quad = [(_r(x), _r(z)) for x, z in offset_out(poly, 3.5)]
                ang_n = float(ang) % 180.0
                if ang_n > 90.0:
                    ang_n -= 180.0
                self.cells[(reg, idx, 0)] = {"polygon": poly, "plot": poly, "quad": quad,
                                             "u": (0.0, 1.0), "angle": _r(ang_n)}
        # tracks follow field boundaries, but only along edges that stay clear
        # of every field plot; a farmstead cell keeps at least one such edge.
        keys = sorted(self.cells)
        plot_bb = {key: bbox(self.cells[key]["polygon"]) for key in keys}
        seen = set()
        cell_tracks = {key: 0 for key in keys}
        for key in keys:
            q = self.cells[key]["quad"]
            for k, (a, b) in enumerate(S.edges_of(q)):
                tag = (round(a[0] + b[0], 1), round(a[1] + b[1], 1))
                if tag in seen:
                    cell_tracks[key] += 1
                    continue
                if any(S.inside(p, self.water) for p in (a, b)):
                    continue
                seg_bb = bbox([a, b], 2.8)
                ok = True
                for okey in keys:
                    if boxes_meet(seg_bb, plot_bb[okey]) and poly_seg_dist(self.cells[okey]["polygon"], a, b) < 2.8:
                        ok = False
                        break
                if not ok:
                    continue
                seen.add(tag)
                self.add_road("Farm Track", 5, [a, b], kind="dirt")
                cell_tracks[key] += 1
        # farmyards: four cells spread over the belt, a farmstead stands in each
        usable = {key for key in keys if cell_tracks.get(key, 0) > 0}
        want = [("nw", lambda q: q[1] < -420), ("nw", lambda q: q[1] > -300), ("n", lambda q: True), ("ne", lambda q: True)]
        rng = random.Random(f"farmyards:{self.seed}")
        for reg, ok in want:
            cand = [k for k in keys if k[0] == reg and k not in self.farmyards and k in usable
                    and ok(self._centre(self.cells[k]["quad"]))]
            if not cand:
                cand = [k for k in keys if k not in self.farmyards and k in usable]
            if not cand:
                cand = [k for k in keys if k not in self.farmyards]
            self.farmyards.append(cand[rng.randrange(len(cand))])

    @staticmethod
    def _centre(poly):
        return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))

    # ---- one lot along a road
    def candidate(self, arch_id, road, t, side):
        """The archetype's lot with its front on `road`'s lot line, its middle t metres from road.a, on `side`."""
        sp = self.arch[arch_id]
        w, d = sp["lot"]["w"], sp["lot"]["d"]
        a, b = road["a"], road["b"]
        L = math.dist(a, b)
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        m = (-u[1] * side, u[0] * side)           # from the road toward the lot
        n = (-m[0], -m[1])                        # the building's front: toward the road
        rot = _r(math.degrees(math.atan2(n[0], n[1])))
        if rot <= -180.0:
            rot = _r(rot + 360.0)
        hw = road["road_w"] / 2 + road["curb_w"]
        rr = math.radians(rot)
        tl = (math.cos(rr), -math.sin(rr))        # the lot's +x in the city
        f = (a[0] + u[0] * t + m[0] * hw, a[1] + u[1] * t + m[1] * hw)
        o = (f[0] - tl[0] * w / 2, f[1] - tl[1] * w / 2)
        return self.geometry(arch_id, {"x": _r(o[0]), "y": _r(-o[1]), "rot": rot}, road)

    def geometry(self, arch_id, pl, road):
        sp = self.arch[arch_id]
        w, d = sp["lot"]["w"], sp["lot"]["d"]
        lot = [local_xz(pl, x, y) for x, y in S.rect_points(0, 0, w, d)]
        fp = [local_xz(pl, x, y) for x, y in sp["footprint"]]
        spc = dict(sp, placement=pl)
        fronts = S.street_fronts(spc, self.ops[arch_id])
        return {"arch": arch_id, "placement": pl, "lot_poly": lot, "fp_poly": fp, "fronts": fronts, "road": road,
                "centre": self._centre(lot)}

    def fits(self, g, military=False, within=None, zone=None, extra_lots=()):
        lot, fp = g["lot_poly"], g["fp_poly"]
        box = bbox(lot)
        if box[0] < BASE["min"][0] + 5 or box[1] < BASE["min"][1] + 5 or box[2] > BASE["max"][0] - 5 or box[3] > BASE["max"][1] - 5:
            return False
        if zone is not None and zone_of(g["centre"]) != zone:
            return False
        if within is not None and not all(S.inside(p, within) for p in lot):
            return False
        # roads: the lot stays out of every corridor
        for r in self.roads_near(bbox(lot, 10)):
            if poly_seg_dist(lot, r["a"], r["b"]) < r["road_w"] / 2 + r["curb_w"] - 0.03:
                return False
        # the bay, piers, walls, plazas
        if boxes_meet(box, self.water_box) and (poly_poly_dist(lot, self.water) < 1.0):
            return False
        for kind, obj in self.block_index.near(bbox(lot, 2)):
            if kind == "pier" and poly_poly_dist(lot, obj["polygon"]) < 0.5:
                return False
            if kind == "wall" and poly_seg_dist(lot, obj["a"], obj["b"]) < 1.2:
                return False
        for pl in self.plaza_index.near(box):
            if overlaps(lot, pl["polygon"]):
                return False
        inside_pad = all(S.inside(p, self.military_pad) for p in lot)
        if military != inside_pad or (not military and poly_poly_dist(lot, self.military_pad) < 1.0):
            return False
        if within is None:
            for region in self.farm_regions.values():
                if poly_poly_dist(lot, region) <= 0.0:
                    return False
        # other lots: no overlap, footprints at least 1.5 m apart
        others = self.lot_index.near(bbox(lot, 2))
        for o in others:
            if overlaps(lot, o["lot_poly"]) or poly_poly_dist(fp, o["fp_poly"]) < S.MIN_GAP:
                return False
        for e in extra_lots:
            for o in others:
                if overlaps(e, o["lot_poly"]):
                    return False
        # the front door opens onto the road (or a plaza), with nothing in the way
        return door_clear(self, g, others)

    def place(self, g, lot_id, extra=None):
        g = dict(g, id=lot_id, **(extra or {}))
        self.lots.append(g)
        self.lot_index.add(g, bbox(g["lot_poly"]))
        return g

    def search(self, arch_id, target, roads, lot_id, extra=None, military=False, within=None, yard=False,
               max_off=120.0, strict=False):
        """The valid spot nearest `target` on the given road segments."""
        best = None
        ranked = sorted(roads, key=lambda r: S.point_segment(target, r["a"], r["b"]))[:6]
        for r in ranked:
            a, b = r["a"], r["b"]
            L = math.dist(a, b)
            u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
            t0 = (target[0] - a[0]) * u[0] + (target[1] - a[1]) * u[1]
            cross = u[0] * (target[1] - a[1]) - u[1] * (target[0] - a[0])
            sides = (1, -1) if cross >= 0 else (-1, 1)
            if strict:
                sides = sides[:1]
            off = 0.0
            hit = None
            while off <= max_off and hit is None:
                for dt in ((off,) if off == 0 else (off, -off)):
                    t = t0 + dt
                    if t < -10 or t > L + 10:
                        continue
                    for side in sides:
                        g = self.candidate(arch_id, r, t, side)
                        ylot = self.yard_for(g) if yard else None
                        if yard and ylot is None:
                            continue
                        if self.fits(g, military=military, within=within, extra_lots=[ylot] if ylot else ()):
                            hit = (math.dist(g["centre"], target), g, ylot)
                            break
                    if hit:
                        break
                off += 2.0
            if hit and (best is None or hit[0] < best[0]):
                best = hit
        if best is None:
            raise RuntimeError(f"city {self.seed}: no room for {lot_id} near {target}")
        g = self.place(best[1], lot_id, extra)
        if yard:
            self.add_plaza(f"yard_{lot_id}", "school_yard", best[2])
        return g

    def yard_for(self, g):
        """A school yard beside the school's lot along the same road, as deep as the lot; None when none fits."""
        lot = g["lot_poly"]
        tl = (lot[1][0] - lot[0][0], lot[1][1] - lot[0][1])
        w = math.hypot(*tl)
        tl = (tl[0] / w, tl[1] / w)
        dv = (lot[3][0] - lot[0][0], lot[3][1] - lot[0][1])
        for sgn in (1, -1):
            yw = 26.0
            if sgn > 0:
                base = lot[1]
            else:
                base = (lot[0][0] - tl[0] * yw, lot[0][1] - tl[1] * yw)
            poly = [base, (base[0] + tl[0] * yw, base[1] + tl[1] * yw),
                    (base[0] + tl[0] * yw + dv[0], base[1] + tl[1] * yw + dv[1]), (base[0] + dv[0], base[1] + dv[1])]
            poly = shrink(poly, 0.3)
            if not self.area_free(poly):
                continue
            return poly
        return None

    def area_free(self, poly, road_extra=0.0):
        box = bbox(poly)
        for r in self.roads_near(bbox(poly, 10)):
            if poly_seg_dist(poly, r["a"], r["b"]) < r["road_w"] / 2 + r["curb_w"] - 0.03 + road_extra:
                return False
        if boxes_meet(box, self.water_box) and poly_poly_dist(poly, self.water) < 1.0:
            return False
        for kind, obj in self.block_index.near(bbox(poly, 2)):
            if kind == "pier" and poly_poly_dist(poly, obj["polygon"]) < 0.5:
                return False
            if kind == "wall" and poly_seg_dist(poly, obj["a"], obj["b"]) < 1.2:
                return False
        for pl in self.plaza_index.near(box):
            if overlaps(poly, pl["polygon"]):
                return False
        for o in self.lot_index.near(bbox(poly, 1)):
            if overlaps(poly, o["lot_poly"]):
                return False
        if poly_poly_dist(poly, self.military_pad) < 1.0:
            return False
        return True

    # ---- the Wave 2 buildings
    def build_lots(self):
        roles = self.roles
        spine = [r for r in self.roads if r["name"] == "Central Spine"]
        # buildings[0]: Main Street West by the spawn, its lot from z = -0.5 northward, facing +X
        arch0 = roles[self.rng.choice(("walkup_a", "walkup_c"))]
        g0 = self.geometry(arch0, {"x": -FRONT_X, "y": 0.5, "rot": 90.0}, spine[0])
        if not self.fits(g0):
            raise RuntimeError(f"city {self.seed}: buildings[0] does not fit")
        self.place(g0, f"c{self.seed}_l000", {"main_street": True})
        named = {}
        for r in self.roads:
            named.setdefault(r["name"], []).append(r)
        urban_roads = [r for r in self.roads if r["tier"] <= 4 and r["name"] not in
                       ("Military Access", "Military Parade") and not r["name"].startswith("Pier Spur")]
        tier2 = [r for r in self.roads if r["tier"] == 2]
        for lot_id, key, label, target, allowed, role, needs in PROVISIONS:
            if allowed is None:
                roads = urban_roads
            elif allowed == "tier2":
                roads = tier2
            else:
                roads = [r for n in allowed for r in named[n]]
            mil = role == "military"
            self.search(roles[key], target, roads, lot_id,
                        {"provision": {"role": role, "label": label, "needs": needs}, "main_street": allowed == ["Central Spine"]},
                        military=mil, yard=(role == "school"),
                        strict=role in ("harbour_warehouse", "castle_townhall") or lot_id == "prov_police_central")
        # farmsteads, one in each farmyard cell, facing one of its tracks
        tracks = [r for r in self.roads if r["name"] == "Farm Track"]
        for k, ((lot_id, key, label), cell) in enumerate(zip(FARMSTEADS, list(self.farmyards))):
            # the chosen cell first, then the nearest free cells of its region if the barn will not fit
            c0 = self._centre(self.cells[cell]["quad"])
            spare = sorted((x for x in self.cells if x not in self.farmyards),
                           key=lambda x: (x[0] != cell[0], math.dist(self._centre(self.cells[x]["quad"]), c0)))
            for cand in [cell] + spare:
                q = self.cells[cand]["quad"]
                c = self._centre(q)
                near = [r for r in tracks if min(S.point_segment(r["a"], a, b) + S.point_segment(r["b"], a, b)
                                                 for a, b in S.edges_of(q)) < 1.0]
                try:
                    self.search(roles[key], c, near, lot_id,
                                {"provision": {"role": "farmstead", "label": label, "needs": FARM_NEEDS}},
                                within=inset_poly(q, 2.5))
                except RuntimeError:
                    continue
                self.farmyards[k] = cand
                break
            else:
                raise RuntimeError(f"city {self.seed}: no farmyard takes {lot_id}")
        # the rest: tall in the core, walk-ups in the middle ring, houses at the edge
        total = self.rng.randint(76, 80)
        left = total - len(self.lots)
        caps = {"core": 16, "mid": 24, "border": left - 16 - 24}
        order = {"core": [], "mid": [], "border": []}
        others = [r for r in urban_roads if r["name"] != "Central Spine"]
        self.rng.shuffle(others)
        for z in order:
            order[z] = spine + others
        k = len(self.lots)
        for zone in ("core", "mid", "border"):
            pool = [roles[p] for p in POOLS[zone]]
            placed = 0
            prev = None
            for r in order[zone]:
                if placed >= caps[zone]:
                    break
                L = math.dist(r["a"], r["b"])
                for side in (-1, 1):
                    t = 2.0
                    while t < L - 2.0 and placed < caps[zone]:
                        choice = pool[:]
                        self.rng.shuffle(choice)
                        choice.sort(key=lambda a: a == prev)
                        done = False
                        for arch_id in choice:
                            w = self.arch[arch_id]["lot"]["w"]
                            if t + w / 2 > L + 2.0:
                                continue
                            g = self.candidate(arch_id, r, t + w / 2, side)
                            if self.fits(g, zone=zone):
                                self.place(g, f"c{self.seed}_l{k:03d}", {"main_street": r["name"] == "Central Spine"})
                                k += 1
                                placed += 1
                                prev = arch_id
                                t += w + 0.2
                                done = True
                                break
                        if not done:
                            t += 3.0

    # ---- the farm plots, once the farmsteads stand
    def build_plots(self):
        keys = [k for k in sorted(self.cells) if k not in self.farmyards]
        keys = [k for k in keys if all(poly_poly_dist(self.cells[k]["plot"], o["lot_poly"]) > 2.0
                                       for o in self.lot_index.near(bbox(self.cells[k]["plot"], 4)))]
        rng = random.Random(f"plots:{self.seed}")
        want = rng.randint(30, 34)
        if len(keys) > want:
            keys = keys[:want]
        plots = []
        for n, key in enumerate(keys):
            cell = self.cells[key]
            plot = cell["plot"]
            plots.append({"id": f"farm_{n + 1:02d}", "region": key[0],
                          "polygon": [[_r(p[0]), _r(p[1])] for p in plot],
                          "kind": "crop" if rng.random() < 0.65 else "pasture", "y": FARM_Y,
                          "row_angle_deg": _r(cell.get("angle", 0.0))})
        self.farms = plots
        self.farm_index = Index()
        for f in plots:
            self.farm_index.add(f, bbox(f["polygon"]))

    # ---- Wave 3: parcels kept free in the town's blocks
    def build_wave3(self):
        rng = random.Random(f"wave3:{self.seed}")
        dims = {1: ((12, 16), (14, 18)), 2: ((14, 18), (16, 20)), 3: ((16, 20), (18, 22)),
                4: ((19, 23), (20, 24)), 5: ((22, 26), (22, 26))}
        parcels, index = [], Index()
        roads = [r for r in self.roads if r["tier"] <= 4 and r["name"] not in ("Military Access", "Military Parade")
                 and not r["name"].startswith("Pier Spur")]

        def ok(poly):
            if not all(S.inside(p, self.urban) for p in poly):
                return False
            if not self.area_free(poly):
                return False
            for o in self.lot_index.near(bbox(poly, 2)):
                if poly_poly_dist(poly, o["lot_poly"]) < 0.5:
                    return False
            for o in index.near(bbox(poly, 1)):
                if poly_poly_dist(poly, o["poly"]) < 0.3:
                    return False
            return True

        def size_for(c):
            z = zone_of(c)
            return rng.choice((4, 5, 4)) if z == "core" else (rng.choice((2, 3)) if z == "mid" else 1)

        def add(c, u, w, d, ts, road):
            poly = rect(c, u, w, d)
            if not ok(poly):
                return None
            p = {"poly": poly, "c": c, "u": u, "w": w, "d": d, "ts": ts, "road": road}
            parcels.append(p)
            index.add(p, bbox(poly))
            return p

        for r in roads:
            a, b = r["a"], r["b"]
            L = math.dist(a, b)
            u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
            hw = r["road_w"] / 2 + r["curb_w"]
            for side in (-1, 1):
                m = (-u[1] * side, u[0] * side)
                t = 1.0
                while t < L - 6:
                    f = (a[0] + u[0] * t + m[0] * hw, a[1] + u[1] * t + m[1] * hw)
                    ts = size_for(f)
                    (wl, wh), (dl, dh) = dims[ts]
                    w, d = _r(rng.uniform(wl, wh)), _r(rng.uniform(dl, dh))
                    c = (f[0] + u[0] * w / 2 + m[0] * (d / 2 + 0.05), f[1] + u[1] * w / 2 + m[1] * (d / 2 + 0.05))
                    p = add(c, u, w, d, ts, r) if t + w <= L else None
                    if p is not None:
                        p["side"] = side
                        t += w + 0.6
                    else:
                        t += 3.0
        # a second row behind the first where the block is deep enough
        front = list(parcels)
        for p in front:
            if len(parcels) >= 275:
                break
            side = p["side"]
            u = p["u"]
            m = (-u[1] * side, u[0] * side)
            d2 = p["d"]
            c = (p["c"][0] + m[0] * (p["d"] / 2 + 1.0 + d2 / 2), p["c"][1] + m[1] * (p["d"] / 2 + 1.0 + d2 / 2))
            q = add(c, u, p["w"], d2, max(1, p["ts"] - 1), p["road"])
            if q is not None:
                q["side"] = side
        parcels = parcels[:278]
        out = []
        for k, p in enumerate(parcels):
            u = p["u"]
            side = p["side"]
            n = (u[1] * side, -u[0] * side)  # toward the road
            rot = _r(math.degrees(math.atan2(n[0], n[1])))
            dist = district_of(self, p["c"])
            out.append({"id": f"c{self.seed}_w3_{k:03d}", "center": [_r(p["c"][0]), _r(p["c"][1])],
                        "w": p["w"], "d": p["d"], "rot_y": rot, "district": dist, "target_size": p["ts"],
                        "sector": DISTRICT_SECTOR[dist], "road": p["road"]["id"],
                        "polygon": [[_r(x), _r(z)] for x, z in p["poly"]]})
        self.wave3 = out
        self.wave3_index = Index()
        for p in out:
            self.wave3_index.add(p, bbox(p["polygon"]))

    # ---- the forest on the cream land, and park trees
    def tree_free(self, p):
        x, z = p
        if not (BASE["min"][0] + 4 < x < BASE["max"][0] - 4 and BASE["min"][1] + 4 < z < BASE["max"][1] - 4):
            return False
        if S.inside(p, self.urban):
            return False
        for key in self.farmyards:
            if S.inside(p, self.cells[key]["quad"]):
                return False
        box = (x - 1, z - 1, x + 1, z + 1)
        if boxes_meet(box, self.water_box) and (S.inside(p, self.water) or point_poly_dist(p, self.water) < 3.0):
            return False
        if self.in_corridor(p, 2.0):
            return False
        if S.inside(p, self.military_pad) or point_poly_dist(p, self.military_pad) < 2.0:
            return False
        for o in self.lot_index.near((x - 4, z - 4, x + 4, z + 4)):
            if S.inside(p, o["lot_poly"]) or point_poly_dist(p, o["lot_poly"]) < 2.5:
                return False
        for o in self.wave3_index.near((x - 2, z - 2, x + 2, z + 2)):
            if S.inside(p, o["polygon"]) or point_poly_dist(p, o["polygon"]) < 1.0:
                return False
        for f in self.farm_index.near((x - 2, z - 2, x + 2, z + 2)):
            if S.inside(p, f["polygon"]) or point_poly_dist(p, f["polygon"]) < 1.5:
                return False
        for pl in self.plaza_index.near(box):
            if S.inside(p, pl["polygon"]):
                return False
        for kind, obj in self.block_index.near((x - 3, z - 3, x + 3, z + 3)):
            if kind == "pier" and (S.inside(p, obj["polygon"]) or point_poly_dist(p, obj["polygon"]) < 2.0):
                return False
            if kind == "wall" and S.point_segment(p, obj["a"], obj["b"]) < 2.0:
                return False
        return True

    def build_forest(self):
        def pass_(spacing, salt):
            rng = random.Random(f"forest:{self.seed}:{salt}")
            pts = []
            x0, z0 = BASE["min"]
            nx = int((BASE["max"][0] - x0) / spacing) + 1
            nz = int((BASE["max"][1] - z0) / spacing) + 1
            ph = rng.uniform(0, 6.28)
            for j in range(nz):
                for i in range(nx):
                    x = x0 + (i + 0.5 + rng.uniform(-0.42, 0.42)) * spacing
                    z = z0 + (j + 0.5 + rng.uniform(-0.42, 0.42)) * spacing
                    # glades: a slow pattern thins the forest here and there
                    keep = 0.72 + 0.28 * math.sin(x / 47.0 + ph) * math.cos(z / 39.0 - ph)
                    if rng.random() > keep:
                        continue
                    if self.tree_free((x, z)):
                        pts.append((x, z))
            return pts

        target = 2500
        pts = pass_(10.0, 0)
        spacing = 10.0 * math.sqrt(max(len(pts), 1) / target)
        pts = pass_(spacing, 1)
        rng = random.Random(f"trees:{self.seed}")
        if len(pts) > 2750:
            rng.shuffle(pts)
            pts = sorted(pts[:2750])
        edges = [e for poly in [self.urban] + list(self.farm_regions.values()) for e in S.edges_of(poly)]
        trees = []
        for x, z in pts:
            fringe = min(S.point_segment((x, z), a, b) for a, b in edges) < 60.0
            w = ({"oak_broad": 3, "birch_slender": 3, "pine_sapling": 2, "spruce_tall": 1, "pine_tall": 1, "fir_dense": 1}
                 if fringe else
                 {"spruce_tall": 3, "pine_tall": 3, "fir_dense": 3, "oak_broad": 0.6, "birch_slender": 0.6, "pine_sapling": 1})
            sp = rng.choices(SPECIES, [w[s] for s in SPECIES])[0]
            trees.append({"species": sp, "at": [_r(x), FOREST_Y, _r(z)], "yaw": _r(rng.uniform(0, 360)),
                          "scale": _r(rng.uniform(0.8, 1.25))})
        # park trees: the Greensward and the school yards
        parks = [pl for pl in self.plazas if pl["kind"] in ("greensward", "school_yard")]
        accents = []
        for pl in parks:
            poly = [tuple(p) for p in pl["polygon"]]
            x0, z0, x1, z1 = bbox(poly)
            want = 14 if pl["kind"] == "greensward" else 8
            tries = 0
            while sum(1 for a in accents if a[0] == pl["id"]) < want and tries < 400:
                tries += 1
                p = (rng.uniform(x0, x1), rng.uniform(z0, z1))
                if not S.inside(p, poly) or point_poly_dist(p, poly) < 3.0 or self.in_corridor(p, 1.0):
                    continue
                if any(math.dist(p, a[1]) < 6.0 for a in accents):
                    continue
                accents.append((pl["id"], p))
        for pid, (x, z) in accents:
            sp = rng.choice(("oak_broad", "birch_slender", "pine_sapling", "oak_broad"))
            trees.append({"species": sp, "at": [_r(x), PAVEMENT_Y, _r(z)], "yaw": _r(rng.uniform(0, 360)),
                          "scale": _r(rng.uniform(0.75, 1.05)), "park": pid})
        self.forest = trees

    # ---- street lamps
    def build_lamps(self):
        spots = []

        def along(name, step, both, start=0.0):
            for r in [r for r in self.roads if r["name"] == name]:
                a, b = r["a"], r["b"]
                L = math.dist(a, b)
                u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
                off = r["road_w"] / 2 + 0.7
                t, k = start + step / 2, 0
                while t < L - 4:
                    sides = (1, -1) if both else (1,)
                    side = sides[k % len(sides)]
                    m = (-u[1] * side, u[0] * side)
                    spots.append(((a[0] + u[0] * t + m[0] * off, a[1] + u[1] * t + m[1] * off), (-m[0], -m[1])))
                    t += step
                    k += 1

        along("Central Spine", 20.0, True)
        along("Harbour Blvd", 26.0, True)
        poly = [tuple(p) for p in GREENSWARD]
        for p in poly:
            c = self._centre(poly)
            v = (c[0] - p[0], c[1] - p[1])
            n = math.hypot(*v)
            spots.append(((p[0] + v[0] / n * 2.0, p[1] + v[1] / n * 2.0), (v[0] / n, v[1] / n)))
        # key junctions
        for name_a, name_b in (("The Star", "Central Spine"), ("The Star", "Privland's Road"), ("The Star", "West Ring"),
                               ("Market Arterial", "West Ring"), ("Market Arterial", "Privland's Road"),
                               ("North Arterial", "West Ring"), ("North Arterial", "Privland's Road"),
                               ("Northway", "Privland's Road"), ("Castle Street", "West Ring"),
                               ("Charforge Street", "Market Arterial")):
            ra = [r for r in self.roads if r["name"] == name_a]
            rb = [r for r in self.roads if r["name"] == name_b]
            best = min(((S.segment_distance(x["a"], x["b"], y["a"], y["b"]), x, y) for x in ra for y in rb),
                       key=lambda q: q[0])
            x, y = best[1], best[2]
            pt = min((x["a"], x["b"], y["a"], y["b"]), key=lambda p: S.point_segment(p, x["a"], x["b"]) + S.point_segment(p, y["a"], y["b"]))
            off = max(x["road_w"], y["road_w"]) / 2 + 2.2
            spots.append(((pt[0] + off, pt[1] + off), (-0.7071, -0.7071)))
        lamps = []
        for (p, d) in spots:
            if any(S.inside(p, o["lot_poly"]) for o in self.lot_index.near((p[0] - 1, p[1] - 1, p[0] + 1, p[1] + 1))):
                continue
            if boxes_meet((p[0], p[1], p[0], p[1]), self.water_box) and S.inside(p, self.water):
                continue
            if any(math.dist(p, (l["at"][0], l["at"][2])) < 8.0 for l in lamps):
                continue
            lamps.append({"at": [_r(p[0]), PAVEMENT_Y, _r(p[1])], "yaw": _r(math.degrees(math.atan2(d[0], d[1])))})
        rng = random.Random(f"lamps:{self.seed}")
        while len(lamps) > 44:
            lamps.pop(rng.randrange(len(lamps)))
        # S132: the military outpost's gate is lit, one lamp each side of the access road, just outside the wall and
        # facing the road; the farm belt stays dark (SPECS 6.29)
        gx, gz = self.gate["at"]
        fx, fz = self.gate["facing"]
        for side in (1, -1):
            p = (gx + fx * GATE_LAMP_OUT - fz * side * GATE_LAMP_SIDE, gz + fz * GATE_LAMP_OUT + fx * side * GATE_LAMP_SIDE)
            d = (gx + fx * GATE_LAMP_OUT - p[0], gz + fz * GATE_LAMP_OUT - p[1])
            lamps.append({"at": [_r(p[0]), PAVEMENT_Y, _r(p[1])], "yaw": _r(math.degrees(math.atan2(d[0], d[1])))})
        self.lamps = lamps


DISTRICT_SECTOR = {"old_town": "old_town", "glassfield": "old_town", "centre": "centre", "northway": "modern",
                   "charforge": "industrial", "pear_harbour": "industrial", "west_district": "suburb",
                   "se_peninsula": "suburb", "privlands": "suburb", "the_star": "centre", "farm_belt": "suburb",
                   "military_outpost": "industrial"}


def district_of(city, c):
    x, z = c
    if S.inside(c, city.military_pad):
        return "military_outpost"
    if any(S.inside(c, r) for r in city.farm_regions.values()):
        return "farm_belt"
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


def door_clear(city, g, others):
    """The front door opens onto a road corridor (or a plaza) with at least 2 m clear in front of it."""
    doors = [d for d in g["fronts"]["doors"] if d["front"]]
    if not doors:
        return False
    fps = [g["fp_poly"]] + [o["fp_poly"] for o in others]
    for d in doors:
        p = (d["at"][0], d["at"][2])
        n = d["normal"]
        reach = None
        s = 0.25
        while s <= 14.0:
            q = (p[0] + n[0] * s, p[1] + n[1] * s)
            if city.in_corridor(q) is not None or any(S.inside(q, pl["polygon"]) for pl in city.plaza_index.near((q[0], q[1], q[0], q[1]))):
                reach = s
                break
            s += 0.25
        if reach is None:
            return False
        q0 = (p[0] + n[0] * 0.05, p[1] + n[1] * 0.05)
        q1 = (p[0] + n[0] * max(reach + 0.3, 2.0), p[1] + n[1] * max(reach + 0.3, 2.0))
        for poly in fps:
            if S.inside(q0, poly) or any(S.segments_cross(q0, q1, a, b) for a, b in S.edges_of(poly)):
                return False
        for kind, obj in city.block_index.near(bbox([q0, q1], 0.5)):
            if kind == "wall" and S.segment_distance(q0, q1, obj["a"], obj["b"]) < 0.3:
                return False
    return True


# ------------------------------------------------------------------ P031: where the world's physics actors stand
# Doors (AMADoorActor), ground-floor window panes (AMABreakableWindowActor), loose clutter (AMAPhysicsClutterActor) and
# the street cover (assets/props/street_cover). Data only: tools/P015_Physics_WaveOne/physics/place_world_physics.py spawns them.
# Every point is [x, y, z] in the street's axes (metres, Y up); a direction is [x, z] on the ground.

DOOR_FRAME = 0.07        # the street doors' jambs (openings.py `fw`)
INNER_LINING = 0.05      # interior.LINING: the frame inside an inner doorway's hole
COVER_SIZE = {"sedan_wreck": (1.94, 4.8), "pickup_wreck": (2.174, 5.62), "jersey_barrier": (0.61, 3.07),
              "dumpster_closed": (1.98, 1.25), "dumpster_open": (1.98, 1.562), "shipping_container": (2.64, 6.26),
              "sandbag_wall": (2.994, 0.689)}   # width, length (assets/props/street_cover/street_cover.json)
CLUTTER_KINDS = (("TinCan", 0.46), ("CardboardBox", 0.26), ("PaintBucket", 0.16), ("Bottle", 0.12))
ROOM_CLUTTER_KINDS = ("storage", "back_room", "hall", "corridor")
SPAWN_KEEP = 26.0        # no cover this close to the spawn


def _templates(city, arch_id):
    """One archetype's ground-floor windows, inner doors and clutter rooms in lot space (cached): the same openings and
    room plan the building's glb is made from (the plan is deterministic)."""
    cache = city.__dict__.setdefault("_templates", {})
    if arch_id in cache:
        return cache[arch_id]
    import interior as I
    sp = city.arch[arch_id]
    ops = city.ops[arch_id]
    edges = S.edges_of(sp["footprint"])
    t = sp["wall_t"]
    windows = []
    for o in ops:
        if o["floor"] != 0 or o["kind"] != "window":
            continue
        a, b = edges[o["edge"]]
        length = math.dist(a, b)
        dx, dy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        nx, ny = S.outward(a, b)
        u = o["u"] + o["w"] / 2
        windows.append({"c": (a[0] + dx * u - nx * t / 2, a[1] + dy * u - ny * t / 2), "n": (nx, ny),
                        "z": o["sill"] + o["h"] / 2, "w": max(0.2, o["w"] - 0.06), "h": max(0.2, o["h"] - 0.06)})
    side = []
    for o in ops:
        if o["floor"] != 0 or o["kind"] not in ("door", "shopfront") or o["edge"] in sp["street_edges"]:
            continue
        a, b = edges[o["edge"]]
        length = math.dist(a, b)
        dx, dy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        nx, ny = S.outward(a, b)
        u = o["u"] + o["w"] / 2
        side.append({"c": (a[0] + dx * u - nx * t / 2, a[1] + dy * u - ny * t / 2), "along": (dx, dy),
                     "w": o["w"] - 2 * DOOR_FRAME, "h": o["h"] - 0.02})
    graph = I.plan_rooms(sp, ops)
    inner = []
    for d in graph["doors"]:
        if d["floor"] != 0:
            continue
        c = (d["c"], d["u"]) if d["axis"] == "x" else (d["u"], d["c"])
        along = (0.0, 1.0) if d["axis"] == "x" else (1.0, 0.0)
        inner.append({"c": c, "along": along, "w": d["hole_w"] - 2 * INNER_LINING, "h": d["hole_h"] - INNER_LINING})
    rooms = []
    for r in graph["rooms"]:
        if r["floor"] != 0 or r["kind"] not in ROOM_CLUTTER_KINDS or not r["rects"]:
            continue
        rect = max(r["rects"], key=lambda q: (q[2] - q[0]) * (q[3] - q[1]))
        if (rect[2] - rect[0]) < 1.6 or (rect[3] - rect[1]) < 1.6:
            continue
        rooms.append({"id": r["id"], "kind": r["kind"], "rect": tuple(rect)})
    cache[arch_id] = {"windows": windows, "inner": inner, "side": side, "rooms": rooms}
    return cache[arch_id]


def world_slots(city, s, arch_id, fronts):
    """The building's door and window slots, placed (s carries the placement). Street doors come from `fronts`.
    A door: `at` the middle of the doorway on the floor, `tan` the unit direction along the doorway, `w` and `h` the leaf."""
    tpl = _templates(city, arch_id)
    t = s["wall_t"]
    doors = []
    for d in fronts["doors"]:
        n = d["normal"]
        at = [_r(d["at"][0] - n[0] * t / 2), d["at"][1], _r(d["at"][2] - n[1] * t / 2)]
        doors.append({"kind": "front", "at": at, "tan": [_r(n[1]), _r(-n[0])], "w": _r(d["w"] - 2 * DOOR_FRAME),
                      "h": _r(d["h"] - 0.02), "front": bool(d["front"])})
    for d in tpl["side"]:
        doors.append({"kind": "side", "at": S.street_point(s, d["c"][0], d["c"][1], 0.0),
                      "tan": S.street_dir(s, d["along"][0], d["along"][1]), "w": _r(d["w"]), "h": _r(d["h"]), "front": False})
    for d in tpl["inner"]:
        doors.append({"kind": "inner", "at": S.street_point(s, d["c"][0], d["c"][1], 0.0),
                      "tan": S.street_dir(s, d["along"][0], d["along"][1]), "w": _r(d["w"]), "h": _r(d["h"]), "front": False})
    windows = []
    for w in tpl["windows"]:
        windows.append({"at": S.street_point(s, w["c"][0], w["c"][1], w["z"]), "n": S.street_dir(s, w["n"][0], w["n"][1]),
                        "w": _r(w["w"]), "h": _r(w["h"])})
    return {"doors": doors, "windows": windows}


class _Sites:
    """Places for cover and clutter: what is free ground and what is not."""

    def __init__(self, city, buildings):
        self.city = city
        self.items = []
        self.fps = [(b["id"], [tuple(p) for p in b["footprint"]], [tuple(p) for p in b["lot"]]) for b in buildings]
        self.index = Index()
        for bid, fp, lot in self.fps:
            self.index.add((fp, lot), bbox(lot, 1.0))

    def free(self, p, radius, road=None, off_road_extra=None):
        """True if a disc of `radius` at p touches no building lot, no water, no military wall, no other road's corridor
        (when `road` names the one it stands on), no pier and nothing placed before."""
        city = self.city
        box = (p[0] - radius, p[1] - radius, p[0] + radius, p[1] + radius)
        for fp, lot in self.index.near(box):
            if S.inside(p, lot) or min(S.point_segment(p, a, b) for a, b in S.edges_of(lot)) < radius + 0.5:
                return False
        if boxes_meet(box, city.water_box) and (S.inside(p, city.water) or min(S.point_segment(p, a, b) for a, b in S.edges_of(city.water)) < radius + 1.0):
            return False
        for kind, obj in city.block_index.near(bbox([p], radius + 1.5)):
            if kind == "wall" and S.point_segment(p, obj["a"], obj["b"]) < radius + 0.6:
                return False
            if kind == "pier" and (S.inside(p, [tuple(q) for q in obj["polygon"]])
                                   or min(S.point_segment(p, a, b) for a, b in S.edges_of([tuple(q) for q in obj["polygon"]])) < radius + 0.6):
                return False
        if road is not None:
            for r in city.roads_near(bbox([p], radius + 14.0)):
                if r["name"] != road and S.point_segment(p, r["a"], r["b"]) < r["road_w"] / 2 + r["curb_w"] + radius + 3.0:
                    return False
        if math.dist(p, (0.0, -2.0)) < SPAWN_KEEP:
            return False
        return all(math.dist(p, q["_p"]) >= radius + q["_r"] for q in self.items)

    def add(self, model, p, direction, y, radius, site, **extra):
        item = {"model": model, "at": [_r(p[0]), y, _r(p[1])], "dir": [_r(direction[0]), _r(direction[1])], "site": site, **extra}
        self.items.append({**item, "_p": p, "_r": radius})
        return item

    def out(self):
        return [{k: v for k, v in it.items() if not k.startswith("_")} for it in self.items]


def _polyline_points(roads, step, start):
    """Points every `step` m along a named road's segments: (point, unit direction, segment)."""
    done = 0.0
    nxt = start
    for r in roads:
        a, b = r["a"], r["b"]
        length = math.dist(a, b)
        u = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
        while nxt - done < length:
            t = nxt - done
            yield (a[0] + u[0] * t, a[1] + u[1] * t), u, r
            nxt += step
        done += length


def _across(p, u, lateral):
    """p moved sideways (to the left of direction u, looking along it) by `lateral` metres."""
    return (p[0] - u[1] * lateral, p[1] + u[0] * lateral)


def _turn(u, degrees):
    a = math.radians(degrees)
    c, sn = math.cos(a), math.sin(a)
    return (u[0] * c - u[1] * sn, u[0] * sn + u[1] * c)


def build_world_cover(city, buildings):
    """The cover wrecks and barriers and the loose clutter of the city, deterministic from the seed."""
    rng = random.Random(f"worldphys:{city.seed}")
    sites = _Sites(city, buildings)

    def road_pose(road, p, u, lateral, model, jitter, site, y=None):
        """A piece of cover on a road, its long axis along it (jittered); False if the place is not free."""
        w, length = COVER_SIZE[model]
        q = _across(p, u, lateral)
        radius = max(w, length) * 0.5
        d = _turn(u, rng.uniform(-jitter, jitter))
        if not sites.free(q, radius, road=road["name"]):
            return False
        on_road = abs(lateral) < road["road_w"] / 2
        sites.add(model, q, d, ROAD_Y if on_road else PAVEMENT_Y, radius, site)
        return True

    # Main Spine: a wreck, a dumpster or a barrier every ~34 m, alternating sides
    spine = [r for r in city.roads if r["name"] == "Central Spine"]
    cycle = ["sedan_wreck", "dumpster_closed", "pickup_wreck", "jersey_barrier", "sedan_wreck", "dumpster_open", "pickup_wreck"]
    for k, (p, u, r) in enumerate(_polyline_points(spine, 34.0, 30.0)):
        model = cycle[k % len(cycle)]
        side = 1 if k % 2 == 0 else -1
        hw = r["road_w"] / 2
        if model.startswith("dumpster"):
            road_pose(r, p, u, side * (hw - 0.2), model, 6.0, "main_spine")
        elif model == "jersey_barrier":
            for j in (0.0, 3.3):
                q = (p[0] + u[0] * j, p[1] + u[1] * j)
                road_pose(r, q, u, side * (hw - 1.1), model, 3.0, "main_spine")
        else:
            road_pose(r, p, u, side * (hw - 2.4), model, 14.0, "main_spine")

    # Pear Harbour: containers on the quay side of Harbour Blvd, dumpsters, a few wrecks
    blvd = [r for r in city.roads if r["name"] == "Harbour Blvd"]
    mix = ["shipping_container", "dumpster_closed", "pickup_wreck", "shipping_container", "sedan_wreck", "dumpster_open"]
    for k, (p, u, r) in enumerate(_polyline_points(blvd, 29.0, 14.0)):
        model = mix[k % len(mix)]
        hw = r["road_w"] / 2
        if model == "shipping_container":
            for side in (1, -1):
                if road_pose(r, p, u, side * (hw + 1.9), model, 5.0, "pear_harbour"):
                    break
        elif model.startswith("dumpster"):
            for side in (1, -1):
                if road_pose(r, p, u, side * (hw - 0.2), model, 5.0, "pear_harbour"):
                    break
        else:
            road_pose(r, p, u, (1 if k % 2 else -1) * (hw - 2.4), model, 18.0, "pear_harbour")

    # Police roadblocks: the road in front of each station is shut by barriers, leaving a gap, with a wreck behind
    roads_by_id = {r["id"]: r for r in city.roads}
    for b in buildings:
        if b.get("provision", {}).get("role") != "police":
            continue
        r = roads_by_id.get(b["road"])
        door = next((d for d in b["doors"] if d["front"]), None)
        if r is None or door is None:
            continue
        a, c = r["a"], r["b"]
        length = math.dist(a, c)
        u = ((c[0] - a[0]) / length, (c[1] - a[1]) / length)
        dp = (door["at"][0], door["at"][2])
        t0 = (dp[0] - a[0]) * u[0] + (dp[1] - a[1]) * u[1]
        hw = r["road_w"] / 2
        n_barriers = int((r["road_w"] - 2.8) // 3.2)
        for dt in (16.0, -16.0, 24.0, -24.0, 32.0, -32.0):
            t = min(max(t0 + dt, 3.0), length - 3.0)
            centre = (a[0] + u[0] * t, a[1] + u[1] * t)
            cross = [(centre, -hw + 1.6 + 3.2 * i) for i in range(n_barriers)]
            if all(sites.free(_across(cp, u, lat), 1.6, road=r["name"]) for cp, lat in cross):
                for cp, lat in cross:
                    sites.add("jersey_barrier", _across(cp, u, lat), _across((0, 0), u, 1.0), ROAD_Y, 1.6, "police_roadblock")
                behind = (centre[0] + u[0] * 5.0, centre[1] + u[1] * 5.0)
                wreck = _across(behind, u, hw - 1.6)
                if sites.free(wreck, 2.8, road=r["name"]):
                    sites.add("sedan_wreck", wreck, _turn(u, 35.0), ROAD_Y, 2.8, "police_roadblock")
                break

    # The military outpost's gate: sandbag wings and a chicane on the access road, a wreck and a container outside
    gx, gz = city.gate["at"]
    fx, fz = city.gate["facing"]            # outward: (-1, 0), toward the access road
    gl = (-fz, fx)                           # the wall's direction
    half = city.gate["w"] / 2
    out = lambda d_out, d_side: (gx + fx * d_out + gl[0] * d_side, gz + fz * d_out + gl[1] * d_side)
    for side in (1, -1):
        for k, off in enumerate((half + 1.4, half + 4.6)):
            q = out(1.9, side * off)
            if sites.free(q, 1.6):
                sites.add("sandbag_wall", q, gl, PAVEMENT_Y, 1.6, "military_gate")
    for k, (d_out, d_side) in enumerate(((9.0, 2.35), (9.0, -2.35), (12.4, 2.35), (12.4, -2.35))):
        q = out(d_out, d_side)
        if sites.free(q, 1.6):
            sites.add("jersey_barrier", q, (-fx, -fz), ROAD_Y, 1.6, "military_gate")
    for model, d_out, d_side, turn, y in (("pickup_wreck", 19.0, 5.2, 28.0, PAVEMENT_Y), ("shipping_container", 6.5, -14.0, 0.0, FOREST_Y),
                                          ("sedan_wreck", 27.0, -3.4, -20.0, ROAD_Y)):
        w, length = COVER_SIZE[model]
        q = out(d_out, d_side)
        d = _turn((-fx, -fz), turn) if turn else (gl if model == "shipping_container" else (-fx, -fz))
        if sites.free(q, max(w, length) * 0.5):
            sites.add(model, q, d, y, max(w, length) * 0.5, "military_gate")

    cover = sites.out()

    # Clutter: cans, boxes, buckets and bottles in the alleys (beside the walls inside each lot) and in the back rooms
    clutter = []
    kinds = [k for k, _ in CLUTTER_KINDS]
    weights = [w for _, w in CLUTTER_KINDS]
    for b in buildings:
        if b["zone"] == "border" and not b.get("provision") and rng.random() < 0.4:
            continue
        fp = [tuple(p) for p in b["footprint"]]
        lot = [tuple(p) for p in b["lot"]]
        # alleys: just outside the footprint's side and back walls, inside the lot
        want = rng.choice((0, 1, 1, 2, 2, 3))
        edges = list(S.edges_of(fp))
        rng.shuffle(edges)
        got = 0
        for a, c in edges:
            if got >= want:
                break
            length = math.dist(a, c)
            if length < 2.5:
                continue
            dx, dz = (c[0] - a[0]) / length, (c[1] - a[1]) / length
            nx, nz = dz, -dx
            mid = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
            if S.inside((mid[0] + nx * 0.3, mid[1] + nz * 0.3), fp):
                nx, nz = -nx, -nz
            t = rng.uniform(0.2, 0.8)
            off = rng.uniform(0.7, 1.6)
            p = (a[0] + (c[0] - a[0]) * t + nx * off, a[1] + (c[1] - a[1]) * t + nz * off)
            if not S.inside(p, lot) or S.inside(p, fp) or min(S.point_segment(p, e0, e1) for e0, e1 in S.edges_of(fp)) < 0.45:
                continue
            if any(math.dist(p, q["at"][::2]) < 0.8 for q in clutter):
                continue
            kind = rng.choices(kinds, weights)[0]
            clutter.append({"kind": kind, "at": [_r(p[0]), PAVEMENT_Y, _r(p[1])], "yaw": _r(rng.uniform(0, 360)), "where": "alley",
                            "building": b["id"]})
            got += 1
        # rooms: one thing in a back room or a hall, clear of the doorways
        tpl = _templates(city, b["archetype"])
        s = b["spec"]
        doors = [(d["at"][0], d["at"][2]) for d in b["world_physics"]["doors"]]
        spots = list(tpl["rooms"])
        rng.shuffle(spots)
        for room in spots[:rng.choice((0, 1, 1, 2))]:
            x0, y0, x1, y1 = room["rect"]
            lx, ly = rng.uniform(x0 + 0.7, x1 - 0.7), rng.uniform(y0 + 0.7, y1 - 0.7)
            at = S.street_point(s, lx, ly, 0.0)
            if any(math.dist((at[0], at[2]), d) < 1.4 for d in doors):
                continue
            kind = "CardboardBox" if room["kind"] == "storage" else rng.choices(kinds, weights)[0]
            clutter.append({"kind": kind, "at": at, "yaw": _r(rng.uniform(0, 360)), "where": "room", "building": b["id"]})
    return {"cover": cover, "clutter": clutter}


# ------------------------------------------------------------------ city.json

def building_json(city, g):
    arch = city.arch[g["arch"]]
    s = copy.deepcopy(arch)
    s["placement"] = dict(g["placement"])
    pl = s["placement"]
    lot = s["lot"]
    fronts = S.street_fronts(s, city.ops[g["arch"]])
    key = city.role_of[g["arch"]]
    out = {
        "id": g["id"], "archetype": arch["id"], "role": key, "seed": arch["seed"], "glb": f"{arch['id']}.glb",
        "zone": zone_of(g["centre"]), "district": district_of(city, g["centre"]), "road": g["road"]["id"],
        "sector": s["sector"], "use": s["use"], "size": s["size"], "floors": s["floors"], "corner": s["corner"],
        "shape": s["shape"], "height": _r(S.height(s)), "top": _r(S.top_height(s)), "roof": s["roof"]["kind"],
        "placement": pl, "placed": {"origin": [pl["x"], FLOOR_Y, _r(-pl["y"])], "rot_y": pl["rot"]},
        "lot": [[p[0], p[2]] for p in (S.street_point(s, x, y, 0) for x, y in S.rect_points(0, 0, lot["w"], lot["d"]))],
        "footprint": [[p[0], p[2]] for p in (S.street_point(s, x, y, 0) for x, y in s["footprint"])],
        "core": [[p[0], p[2]] for p in (S.street_point(s, x, y, 0) for x, y in S.rect_points(
            s["core"]["x"], s["core"]["y"], s["core"]["w"], s["core"]["d"]))],
        **fronts,
        "main_street": bool(g.get("main_street")),
    }
    if city.library is not None:
        out["library"] = arch["id"]
    out["world_physics"] = world_slots(city, s, g["arch"], fronts)
    if g.get("provision"):
        out["provision"] = g["provision"]
    out["spec"] = s
    return out


def make_city(seed: int, library=None) -> dict:
    c = City(seed, library=library)
    c.build_fixed()
    c.build_farm_grid()
    c.build_lots()
    c.build_plots()
    c.build_wave3()
    c.build_forest()
    c.build_lamps()
    import storefronts
    storefronts.assign(c)
    if c.library is not None:
        c.library.reconcile(c)
    buildings = [building_json(c, g) for g in c.lots]
    world_physics = build_world_cover(c, buildings)
    # door checks: Main Street, the first lot of every archetype, the civic lots
    seen = set()
    for b in buildings:
        first = b["archetype"] not in seen
        seen.add(b["archetype"])
        civic = b.get("provision", {}).get("role") in ("hospital", "school", "police", "castle_townhall")
        near_spawn = b["main_street"] and b["placed"]["origin"][2] > -110
        b["check_door"] = bool(first or civic or near_spawn or b is buildings[0])
    seawalls = []
    for k, (a, b) in enumerate(S.edges_of(c.water)):
        pa, pb = (a[0] / SCALE + ORIGIN_PX[0]), (b[0] / SCALE + ORIGIN_PX[0])
        if 198 <= pa <= 562 and 198 <= pb <= 562 and max(a[1], b[1]) < 230:
            seawalls.append({"id": f"sw_{len(seawalls)}", "a": [a[0], a[1]], "b": [b[0], b[1]], "top_y": PAVEMENT_Y,
                             "base_y": WATER_Y})
    return {
        "layout_type": "city", "name": "Barkhead", "seed": seed, "scale_m_per_px": SCALE, "origin_px": list(ORIGIN_PX),
        "axes": "Y up, x east, z south (the bay); a glb is placed at placed.origin turned placed.rot_y degrees about Y",
        "floor_y": FLOOR_Y, "pavement_y": PAVEMENT_Y, "road_y": ROAD_Y, "road_half": ROAD_HALF, "front_x": FRONT_X,
        "spawn": {"at": [0.0, ROAD_Y, -2.0], "facing": [0.0, -1.0]},
        "archetypes": c.archetypes,
        "archetype_roles": c.roles,
        **({"library_mode": True} if c.library is not None else {}),
        "surfaces": {
            "base": {"min": BASE["min"], "max": BASE["max"], "y": FOREST_Y},
            "roads": c.roads,
            "plazas": c.plazas,
            "water": {"id": "barkhead_bay", "polygon": [[p[0], p[1]] for p in c.water], "y": WATER_Y},
            "seawalls": seawalls,
            "piers": c.piers,
            "military_walls": c.walls,
            "military_gate": c.gate,
            "farms": c.farms,
        },
        "buildings": buildings,
        "world_physics": world_physics,
        "barricades": __import__("barricades").build_barricades(c, buildings, existing=world_physics),
        "wave3_lots": c.wave3,
        "forest": c.forest,
        "lamps": c.lamps,
        "ground_water": {"min_m": [-120.0, -220.0], "max_m": [120.0, 40.0], "cell_cm": 50.0},
        "rain_cover": {"min_m": [-360.0, -360.0], "max_m": [360.0, 160.0]},
        "urban_outline": [[p[0], p[1]] for p in c.urban],
        "farm_regions": {k: [[p[0], p[1]] for p in v] for k, v in c.farm_regions.items()},
    }


def summary(js: dict) -> str:
    bs = js["buildings"]
    zones = {}
    for b in bs:
        zones.setdefault(b["zone"], []).append(b["height"])
    mean = {z: sum(v) / len(v) for z, v in zones.items()}
    prov = [b["provision"]["role"] for b in bs if "provision" in b]
    return (f"city {js['seed']}: {len(js['archetypes'])} archetypes, {len(bs)} buildings, {len(js['wave3_lots'])} wave 3 lots, "
            f"{len(js['surfaces']['farms'])} farm plots, {len(js['forest'])} trees, {len(js['lamps'])} lamps, "
            f"{len(js['surfaces']['roads'])} road segments, {len(prov)} provisions; mean height "
            + ", ".join(f"{z} {mean[z]:.1f} m ({len(zones[z])})" for z in ("core", "mid", "border") if z in mean))


def main(argv):
    ap = argparse.ArgumentParser(description="Barkhead: city.json")
    ap.add_argument("--seed", type=int, default=2611)
    ap.add_argument("--write", help="where to write city.json (models/city/city.json)")
    ap.add_argument("--library", help="P285: take every lot's building from this library.json")
    a = ap.parse_args(argv)
    js = make_city(a.seed, library=a.library)
    if a.write:
        path = Path(a.write)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(js, indent=1), encoding="utf-8")
        print(f"wrote {path}")
    print(summary(js))


if __name__ == "__main__":
    main(sys.argv[1:])
