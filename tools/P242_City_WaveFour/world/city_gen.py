"""Full city generator: world roll -> playable city.json for the Unreal build pipeline.

    python tools/P242_City_WaveFour/world/city_gen.py --seed 1 --write models/city/city.json
    python tools/P242_City_WaveFour/world/city_gen.py --seed 1 --check
    python tools/P242_City_WaveFour/world/city_gen.py --seeds 1-10 --check
    python tools/P242_City_WaveFour/world/city_gen.py --seed 2611 --legacy --write /tmp/city.json

The generator consumes the unmodified Muse world roll (`world_roll.roll_world`
with `world_rules.json`) and expands the selected settlement (default: the
largest one) plus its hinterland into a complete `city.json` in the schema the
existing Unreal pipeline reads: archetypes from `spec.make_spec` via
`city_layout.make_archetypes`, provisions from the rolled POIs, roads with the
five legacy tiers, farms and farm tracks, forest trees, wave-3 parcels, lamps,
cover/clutter and per-building door/window slots (`world_slots`).

No Unreal, no Blender, plain Python 3.12.  Deterministic: every random draw is
from a `random.Random` stream keyed from the seed and subsystem, candidates are
walked in sorted order, and no decision depends on set/dict iteration order.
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
sys.path.insert(0, str(ROOT / "tools" / "P242_City_WaveFour" / "buildings"))
sys.dont_write_bytecode = True

import world_roll as WR          # noqa: E402
import city_weights as CW       # noqa: E402
import spec as S                # noqa: E402
import city_layout as CL        # noqa: E402


# ------------------------------------------------------------------ traced legacy constants
_W = CW.TRACE_SNAPSHOT["legacy_city"]["inline_weights_traced"]
FLOOR_Y = CL.FLOOR_Y
PAVEMENT_Y = CL.PAVEMENT_Y
ROAD_Y = CL.ROAD_Y
FARM_Y = CL.FARM_Y
FOREST_Y = CL.FOREST_Y
WATER_Y = CL.WATER_Y
PIER_Y = CL.PIER_Y
FRONT_X = CL.FRONT_X
ROAD_HALF = CL.ROAD_HALF
TIERS = {int(k): tuple(v) for k, v in CL.TIERS.items()}
RURAL_CURB = CL.RURAL_CURB
SPECIES = tuple(CL.SPECIES)
CANOPY = dict(CL.CANOPY)
TREE_FRINGE = dict(_W["tree_species_weights"]["fringe"])
TREE_INNER = dict(_W["tree_species_weights"]["inner"])
TREE_TARGET = int(_W["tree_target"])
TREE_CAP = int(_W["tree_cap"])
TREE_FRINGE_M = float(_W["tree_fringe_m"])
LAMP_CAP = int(_W["lamp_cap"])
SPAWN_KEEP = float(_W["spawn_keep_m"])
CLUTTER_KINDS = tuple((k, float(w)) for k, w in _W["clutter_kinds"])
COVER_SIZE = {k: tuple(v) for k, v in _W["cover_size"].items()}
PROVISION_NEEDS = {}
for _p in CL.PROVISIONS:
    PROVISION_NEEDS.setdefault(_p[5], []).append(_p[6])
FARM_NEEDS = ["barns", "silos", "crop rows", "tractors", "wooden fences (S059)"]
WORLD_TO_LEGACY_DISTRICT = {
    "downtown": "centre", "old_town": "old_town", "residential": "northway",
    "suburbs": "west_district", "industrial": "charforge", "harbour": "pear_harbour",
    "commercial_strip": "centre", "civic": "northway", "park": "the_star",
}
# Share of the filler lots per zone, the legacy caps (16 / 24 / 16 of 56).
ZONE_SHARE = {"core": 16.0 / 56.0, "mid": 24.0 / 56.0, "border": 16.0 / 56.0}

# The generator's own bounded tuning table (kept separate from Muse's world rules
# and the legacy inline numbers above so nothing is overwritten).
GEN_PARAMS = {
    "settlement_margin_min_m": 260.0,
    "settlement_margin_frac": 0.42,
    "settlement_margin_max_m": 650.0,
    "min_crop_cells": 24,
    "building_density_per_km2": 165.0,
    "building_min_target": 34,
    "building_cap_target": 240,
    "building_density_other": 110.0,
    "building_min_other": 6,
    "building_cap_other": 70,
    "total_building_cap": 420,
    "grid_spacing_m": {
        "port_city": 68.0, "river_town": 78.0, "industrial_town": 78.0,
        "market_town": 76.0, "mountain_village": 92.0, "coastal_village": 92.0,
        "suburb": 88.0,
    },
    "wave3_min": 24,
    "wave3_per_building": 2.0,
    "wave3_cap": 200,
    "tree_density_target_per_km2": 2600.0,
    "tree_density_cap": 4200,
    "tree_min": 300,
    "lamp_scale_per_building": LAMP_CAP / 78.0,
    "lamp_cap_min": 24,
    "lamp_cap_max": 160,
}


def _r(v):
    return round(float(v), 2) + 0.0


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def _grow_box(box, pad):
    return (box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad)


# ------------------------------------------------------------------ geometry helpers
def _clip_segment(a, b, bounds):
    """Liang-Barsky clip of segment a->b to (minx, minz, maxx, maxz)."""
    minx, minz, maxx, maxz = bounds
    dx, dz = b[0] - a[0], b[1] - a[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, a[0] - minx), (dx, maxx - a[0]), (-dz, a[1] - minz), (dz, maxz - a[1])):
        if abs(p) < 1e-12:
            if q < 0:
                return None
        else:
            r = q / p
            if p < 0:
                if r > t1:
                    return None
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return None
                if r < t1:
                    t1 = r
    if t0 > t1:
        return None
    return ((a[0] + dx * t0, a[1] + dz * t0), (a[0] + dx * t1, a[1] + dz * t1))


def _clip_poly(poly, bounds):
    """Sutherland-Hodgman clip of a convex polygon to a rectangle."""
    minx, minz, maxx, maxz = bounds

    def clip_edge(pts, inside, intersect):
        out = []
        for i, cur in enumerate(pts):
            prev = pts[i - 1]
            ci, pi = inside(cur), inside(prev)
            if ci:
                if not pi:
                    out.append(intersect(prev, cur))
                out.append(cur)
            elif pi:
                out.append(intersect(prev, cur))
        return out

    def ix(xval):
        def f(p, q):
            t = (xval - p[0]) / (q[0] - p[0]) if abs(q[0] - p[0]) > 1e-12 else 0.0
            return (xval, p[1] + (q[1] - p[1]) * t)
        return f

    def iz(zval):
        def f(p, q):
            t = (zval - p[1]) / (q[1] - p[1]) if abs(q[1] - p[1]) > 1e-12 else 0.0
            return (p[0] + (q[0] - p[0]) * t, zval)
        return f

    pts = [(float(p[0]), float(p[1])) for p in poly]
    for inside, fn in ((lambda p: p[0] >= minx, ix(minx)), (lambda p: p[0] <= maxx, ix(maxx)),
                       (lambda p: p[1] >= minz, iz(minz)), (lambda p: p[1] <= maxz, iz(maxz))):
        if not pts:
            break
        pts = clip_edge(pts, inside, fn)
    return pts


def _poly_area(pts):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) / 2.0


def _rect_polys(mask):
    """Merge horizontal runs of a boolean grid across identical rows into rectangles."""
    h = len(mask)
    w = len(mask[0]) if h else 0
    active = {}
    out = []
    for r in range(h):
        runs = []
        c = 0
        while c < w:
            if not mask[r][c]:
                c += 1
                continue
            s = c
            while c < w and mask[r][c]:
                c += 1
            runs.append((s, c - 1))
        nxt = {}
        for key in runs:
            if key in active:
                nxt[key] = active.pop(key)
                nxt[key][1] = r
            else:
                nxt[key] = [r, r]
        for (s, e), (r0, r1) in sorted(active.items()):
            out.append((s, r0, e, r1))
        active = nxt
    for (s, e), (r0, r1) in sorted(active.items()):
        out.append((s, r0, e, r1))
    out.sort(key=lambda q: (q[1], q[0], q[3], q[2]))
    return out


# ------------------------------------------------------------------ the generated city
class RollCity:
    def __init__(self, world, rules, seed, settlement_selector=None, config=None, scope="settlement"):
        self.world = world
        self.rules = rules
        self.seed = int(seed)
        self.scope = scope if scope in ("settlement", "world") else "settlement"
        self.config = dict(GEN_PARAMS)
        if config:
            self.config.update(config)
        self.rng = random.Random(f"citygen:{self.seed}")
        self.gaps = []
        self.notes = []
        self.meta = world.get("map", {})
        self.cols = int(self.meta.get("cols", 160))
        self.rows = int(self.meta.get("rows", 160))
        self.cell_m = int(self.meta.get("cell_m", rules.get("cell_m", 50)))
        self.water_rows = world["grid"]["water"]
        self.height_rows = world["grid"]["height_m"]
        self.forest_rows = world["grid"]["forest"]

        # archetypes exactly as the legacy city producer makes them (same weights, program map).
        # validate_programs (city_layout, 12-14) filters civic/military shells whose topology cannot fit;
        # if a topology module raises while checking, keep the unvalidated legacy choice and report the gap.
        try:
            self.archetypes, self.roles, self.ops = CL.make_archetypes(self.seed, validate_programs=True)
        except Exception as exc:
            self.gaps.append(f"topology program validation unavailable: {exc!r}")
            self.archetypes, self.roles, self.ops = CL.make_archetypes(self.seed)
        self.arch = {a["id"]: a for a in self.archetypes}
        self.role_of = {v: k for k, v in self.roles.items()}
        self._templates = {}

        # select settlement and crop window
        self.settlements = world.get("settlements", [])
        if not self.settlements:
            raise RuntimeError(f"world seed {seed} has no settlements; cannot build a city")
        self.target = self._select_settlement(settlement_selector)
        self._init_crop()

        # collections in the same shapes as city_layout.City
        self.roads, self.road_index = [], CL.Index()
        self.lots, self.lot_index = [], CL.Index()
        self.plazas, self.plaza_index = [], CL.Index()
        self.piers, self.walls = [], []
        self.block_index = CL.Index()
        self.farms = []
        self.farm_index = CL.Index()
        self.farm_polys = []
        self.farm_regions = {}
        self.farmsteads = []
        self.water_polys = []
        self.water_index = CL.Index()
        self.water_box = None
        self.water = []                # largest water rectangle, for legacy-shaped readers
        self.military_pad = None
        self.gate = {"at": [0.0, 0.0], "w": 12.0, "facing": [1.0, 0.0]}
        self._military_candidates = []
        self.cells = {}
        self.forest = []
        self.wave3 = []
        self.wave3_index = CL.Index()
        self.lamps = []
        self.spawn = {"at": [0.0, ROAD_Y, 0.0], "facing": [0.0, -1.0]}
        self._road_seq = 0
        self._grid_specs = []

    # ---- crop / coordinate frames
    def _select_settlement(self, selector):
        if selector is None:
            return max(self.settlements, key=lambda s: (float(s.get("area_km2", 0.0)), len(s.get("cells", [])), -int(s.get("centre_cell", 0))))
        sel = str(selector).lower()
        for s in self.settlements:
            if str(s.get("id", "")).lower() == sel or str(s.get("name", "")).lower() == sel:
                return s
        raise RuntimeError(f"settlement {selector!r} not found in world seed {self.seed}")

    def _init_crop(self):
        cols, rows, cell_m = self.cols, self.rows, self.cell_m
        cs = [c % cols for c in self.target["cells"]]
        rs = [c // cols for c in self.target["cells"]]
        radius_m = float(self.target.get("radius_m") or math.sqrt(max(len(cs), 1) * cell_m * cell_m / math.pi))
        margin_m = max(self.config["settlement_margin_min_m"],
                       min(self.config["settlement_margin_max_m"], radius_m * self.config["settlement_margin_frac"]))
        margin_c = int(math.ceil(margin_m / cell_m))
        if self.scope == "world":
            c0, c1, r0, r1 = 0, cols - 1, 0, rows - 1
        else:
            c0 = max(0, min(cs) - margin_c)
            c1 = min(cols - 1, max(cs) + margin_c)
            r0 = max(0, min(rs) - margin_c)
            r1 = min(rows - 1, max(rs) + margin_c)
            min_c = int(self.config["min_crop_cells"])
            while c1 - c0 + 1 < min_c:
                if c0 > 0:
                    c0 -= 1
                if c1 < cols - 1:
                    c1 += 1
            while r1 - r0 + 1 < min_c:
                if r0 > 0:
                    r0 -= 1
                if r1 < rows - 1:
                    r1 += 1
        self.crop_c0, self.crop_c1, self.crop_r0, self.crop_r1 = c0, c1, r0, r1
        self.crop_cols, self.crop_rows = c1 - c0 + 1, r1 - r0 + 1
        # local (x, z) metres: crop centre on the origin, matching the legacy city's compact frame
        self.ox = ((c0 + c1 + 1) * cell_m) / 2.0
        self.oz = ((r0 + r1 + 1) * cell_m) / 2.0
        self.minx, self.minz = c0 * cell_m - self.ox, r0 * cell_m - self.oz
        self.maxx, self.maxz = (c1 + 1) * cell_m - self.ox, (r1 + 1) * cell_m - self.oz
        self.bounds = (self.minx, self.minz, self.maxx, self.maxz)
        self.base = {"min": [_r(self.minx), _r(self.minz)], "max": [_r(self.maxx), _r(self.maxz)], "y": FOREST_Y}
        self.crop_area_km2 = (self.crop_cols * cell_m) * (self.crop_rows * cell_m) / 1e6
        # included settlements: target plus every settlement whose centre lands in the crop
        self.included = []
        for s in self.settlements:
            cx, cz = s["centre"]
            lx, lz = cx - self.ox, cz - self.oz
            if s is self.target or (self.minx <= lx <= self.maxx and self.minz <= lz <= self.maxz):
                self.included.append(s)
        self.settlement_by_id = {s["id"]: s for s in self.included}
        self.cell_owner = {}
        self.cell_district = {}
        self.cell_settlement = {}
        for s in self.included:
            for cell in s.get("cells", []):
                c, r = cell % cols, cell // cols
                if self.crop_c0 <= c <= self.crop_c1 and self.crop_r0 <= r <= self.crop_r1:
                    self.cell_owner[(c, r)] = s["id"]
            for d in s.get("districts", []):
                for cell in d.get("cells", []):
                    c, r = cell % cols, cell // cols
                    if self.crop_c0 <= c <= self.crop_c1 and self.crop_r0 <= r <= self.crop_r1:
                        self.cell_district[(c, r)] = d["type"]
        # local cell grids for water / forest
        self.water_char = []
        self.forest_mask = []
        self._crop_mask()

    def world_to_local(self, p):
        return (float(p[0]) - self.ox, float(p[1]) - self.oz)

    def local_to_world(self, p):
        return (float(p[0]) + self.ox, float(p[1]) + self.oz)

    def _cell_of_local(self, p):
        c = int(math.floor((p[0] + self.ox) / self.cell_m))
        r = int(math.floor((p[1] + self.oz) / self.cell_m))
        return c, r

    def _in_crop_cell(self, c, r):
        return self.crop_c0 <= c <= self.crop_c1 and self.crop_r0 <= r <= self.crop_r1

    def _local_cell(self, c, r):
        return c - self.crop_c0, r - self.crop_r0

    def water_char_at(self, p):
        c, r = self._cell_of_local(p)
        if not self._in_crop_cell(c, r):
            return "X"
        return self.water_char[r - self.crop_r0][c - self.crop_c0]

    def forest_at(self, p):
        c, r = self._cell_of_local(p)
        if not self._in_crop_cell(c, r):
            return False
        return self.forest_mask[r - self.crop_r0][c - self.crop_c0]

    def is_water_point(self, p):
        return self.water_char_at(p) in ("S", "L", "R")

    def _crop_mask(self):
        for r in range(self.crop_r0, self.crop_r1 + 1):
            wrow, frow = [], []
            for c in range(self.crop_c0, self.crop_c1 + 1):
                wrow.append(self.water_rows[r][c])
                frow.append(self.forest_rows[r][c] == "1")
            self.water_char.append(wrow)
            self.forest_mask.append(frow)

    def district_at(self, p):
        c, r = self._cell_of_local(p)
        if (c, r) in self.cell_district:
            return self.cell_district[(c, r)]
        return None

    def settlement_at(self, p):
        c, r = self._cell_of_local(p)
        return self.cell_owner.get((c, r))

    def in_urban_cell(self, p):
        c, r = self._cell_of_local(p)
        return (c, r) in self.cell_owner

    # ---- water / land polygons
    def build_land_water(self):
        cw, cr = self.crop_cols, self.crop_rows
        cm = self.cell_m
        x0 = self.crop_c0 * cm - self.ox
        z0 = self.crop_r0 * cm - self.oz
        land_mask = [[self.water_char[r][c] == "." for c in range(cw)] for r in range(cr)]
        kinds = {
            "sea": [[self.water_char[r][c] == "S" for c in range(cw)] for r in range(cr)],
            "lake": [[self.water_char[r][c] == "L" for c in range(cw)] for r in range(cr)],
            "river": [[self.water_char[r][c] == "R" for c in range(cw)] for r in range(cr)],
        }
        self.land_polygons = []
        for (c0, r0, c1, r1) in _rect_polys(land_mask):
            ax, az = x0 + c0 * cm, z0 + r0 * cm
            bx, bz = x0 + (c1 + 1) * cm, z0 + (r1 + 1) * cm
            self.land_polygons.append([[ax, az], [bx, az], [bx, bz], [ax, bz]])
        self.waters = []
        for kind in ("sea", "lake", "river"):
            polys = []
            for (c0, r0, c1, r1) in _rect_polys(kinds[kind]):
                ax, az = x0 + c0 * cm, z0 + r0 * cm
                bx, bz = x0 + (c1 + 1) * cm, z0 + (r1 + 1) * cm
                poly = [[ax, az], [bx, az], [bx, bz], [ax, bz]]
                polys.append(poly)
                self.water_polys.append(poly)
                self.water_index.add(poly, CL.bbox(poly))
            if polys:
                self.waters.append({"id": kind, "kind": kind, "y": WATER_Y, "polygons": polys})
        if self.water_polys:
            self.water = max(self.water_polys, key=lambda p: _poly_area(p))
            xs = [p[0] for poly in self.water_polys for p in poly]
            zs = [p[1] for poly in self.water_polys for p in poly]
            self.water_box = (min(xs), min(zs), max(xs), max(zs))
        else:
            self.water = []
            self.water_box = (self.minx, self.minz, self.minx, self.minz)

    def hits_water(self, poly, tol=1.0):
        if not self.water_polys:
            return any(self.is_water_point(p) for p in poly)
        box = CL.bbox(poly, 2.0)
        for wp in self.water_index.near(box):
            if CL.poly_poly_dist(poly, wp) < tol:
                return True
        return any(self.is_water_point(p) for p in poly)

    def _water_box_meet(self, box, pad=0.0):
        return CL.boxes_meet(box, self.water_box) if self.water_polys else False

    # ---- roads
    def add_road(self, name, tier, a, b, curb=None, kind="asphalt", extra=None):
        if math.dist(a, b) < 0.5:
            return None
        road_w, curb_w = TIERS[int(tier)]
        if curb is not None:
            curb_w = float(curb)
        self._road_seq += 1
        r = {"id": f"r_gen_{self._road_seq:04d}", "name": name, "tier": int(tier),
             "a": [_r(a[0]), _r(a[1])], "b": [_r(b[0]), _r(b[1])],
             "road_w": road_w, "curb_w": curb_w, "kind": kind}
        if extra:
            r.update(extra)
        hw = road_w / 2 + curb_w
        self.roads.append(r)
        self.road_index.add(r, CL.bbox([r["a"], r["b"]], hw))
        return r

    def roads_near(self, box):
        return self.road_index.near(box)

    def in_corridor(self, p, extra=0.0):
        for r in self.roads_near((p[0] - 1, p[1] - 1, p[0] + 1, p[1] + 1)):
            if S.point_segment(p, r["a"], r["b"]) <= r["road_w"] / 2 + r["curb_w"] + extra:
                return r
        return None

    def add_plaza(self, pid, kind, poly, block=True, y=PAVEMENT_Y):
        pl = {"id": pid, "kind": kind,
              "polygon": [[_r(p[0]), _r(p[1])] for p in poly], "y": y}
        self.plazas.append(pl)
        if block:
            self.plaza_index.add(pl, CL.bbox(poly))
        return pl

    def build_farms(self):
        bounds = self.bounds
        fid = 0
        for f in self.world.get("farms", []):
            poly_w = f.get("polygon")
            if not poly_w:
                continue
            poly = [self.world_to_local(p) for p in poly_w]
            clipped = _clip_poly(poly, bounds)
            if len(clipped) < 3 or _poly_area(clipped) < 80.0:
                continue
            angle = f.get("row_angle_deg")
            if isinstance(angle, bool) or not isinstance(angle, (int, float)) or not math.isfinite(angle):
                angle = 0.0
                best_len = -1.0
                for a, b in zip(clipped, clipped[1:] + clipped[:1]):
                    dx, dz = b[0] - a[0], b[1] - a[1]
                    length = dx * dx + dz * dz
                    if length > best_len:
                        best_len = length
                        angle = math.degrees(math.atan2(dz, dx))
            angle = float(angle) % 180.0
            if angle > 90.0:
                angle -= 180.0
            fid += 1
            rec = {"id": f"farm_{fid:02d}", "region": f.get("id", "world"),
                   "polygon": [[_r(p[0]), _r(p[1])] for p in clipped],
                   "kind": f.get("kind", "crop"), "y": FARM_Y,
                   "row_angle_deg": _r(angle)}
            self.farms.append(rec)
            self.farm_polys.append(rec["polygon"])
            self.farm_index.add(rec, CL.bbox(rec["polygon"]))
            self.farm_regions[rec["id"]] = rec["polygon"]
            fs = f.get("farmstead")
            if fs and fs.get("at"):
                lp = self.world_to_local(fs["at"])
                if self.minx <= lp[0] <= self.maxx and self.minz <= lp[1] <= self.maxz:
                    self.farmsteads.append({"id": rec["id"], "at": [_r(lp[0]), _r(lp[1])],
                                            "world_farm": f.get("id"), "polygon": rec["polygon"]})

    def build_world_roads(self):
        cm = self.cell_m
        added = []

        def overlaps_existing(a, b):
            la = math.dist(a, b)
            if la < 1e-6:
                return True
            ua = ((b[0] - a[0]) / la, (b[1] - a[1]) / la)
            for ea, eb in added:
                lb = math.dist(ea, eb)
                if lb < 1e-6:
                    continue
                ub = ((eb[0] - ea[0]) / lb, (eb[1] - ea[1]) / lb)
                if abs(ua[0] * ub[0] + ua[1] * ub[1]) < 0.995:
                    continue
                # both endpoints of the shorter segment lie on the other corridor's centre line
                if S.point_segment(a, ea, eb) < 1.0 and S.point_segment(b, ea, eb) < 1.0:
                    return True
                if S.point_segment(ea, a, b) < 1.0 and S.point_segment(eb, a, b) < 1.0:
                    return True
            return False

        order = sorted(self.world.get("roads", []),
                       key=lambda rd: ({"highway": 0, "main": 1, "local": 2}.get(rd.get("class", "main"), 3),
                                       rd.get("id", "")))
        for rd in order:
            cls = rd.get("class", "main")
            tier = 2 if cls in ("highway", "main") else 3
            width, curb = TIERS[tier]
            label = rd.get("label") or f"{cls} road"
            pts = rd.get("polyline") or []
            curb_use = curb if cls in ("highway", "main") else None
            for k, (p, q) in enumerate(zip(pts, pts[1:])):
                a, b = self.world_to_local(p), self.world_to_local(q)
                seg = _clip_segment(a, b, self.bounds)
                if seg is None or math.dist(seg[0], seg[1]) < 1.0:
                    continue
                if overlaps_existing(seg[0], seg[1]):
                    continue
                added.append((seg[0], seg[1]))
                self.add_road(label, tier, seg[0], seg[1], curb=curb_use, kind="asphalt",
                              extra={"world_road": rd["id"], "world_class": cls})

    def _promote_main_street(self):
        center = self.world_to_local(self.target["centre"])
        # choose the world road (preferably a local hint through the centre) nearest the centre
        by_road = {}
        for r in self.roads:
            if "world_road" in r:
                by_road.setdefault(r["world_road"], []).append(r)
        best = None
        for rid in sorted(by_road):
            segs = by_road[rid]
            cls = segs[0].get("world_class", "")
            if cls == "local":
                d = min(min(S.point_segment(center, s["a"], s["b"]) for s in segs), 1e9)
                inside = any(self.in_urban_cell(((s["a"][0] + s["b"][0]) / 2, (s["a"][1] + s["b"][1]) / 2)) for s in segs)
                length = sum(math.dist(s["a"], s["b"]) for s in segs)
                key = (0 if inside else 1, round(d, 2), -round(length, 2), rid)
                if best is None or key < best[0]:
                    best = (key, rid)
        if best is not None and best[0][1] <= max(120.0, float(self.target.get("radius_m", 500)) * 0.9):
            rid = best[1]
            for r in self.roads:
                if r.get("world_road") == rid:
                    r["tier"] = 1
                    r["road_w"], r["curb_w"] = TIERS[1]
                    r["name"] = "Central Spine"
                    r["main_street"] = True
            return True
        return False

    def build_streets(self):
        spacing_map = self.config["grid_spacing_m"]
        # include grid streets for each included settlement inside its own footprint
        for si, s in enumerate(self.included):
            rng = random.Random(f"streets:{self.seed}:{s['id']}:{si}")
            spacing = float(spacing_map.get(s.get("type"), 80.0))
            center = self.world_to_local(s["centre"])
            cells = []
            for cell in s.get("cells", []):
                c, r = cell % self.cols, cell // self.cols
                if self._in_crop_cell(c, r):
                    cells.append((c, r))
            if not cells:
                continue
            cell_set = set(cells)
            minc = min(c for c, _ in cells)
            maxc = max(c for c, _ in cells)
            minr = min(r for _, r in cells)
            maxr = max(r for _, r in cells)
            xlo = minc * self.cell_m - self.ox
            xhi = (maxc + 1) * self.cell_m - self.ox
            zlo = minr * self.cell_m - self.oz
            zhi = (maxr + 1) * self.cell_m - self.oz
            # grid anchored on the settlement centre so the centre is a street crossing
            def line_positions(lo, hi, ctr):
                start = ctr - math.floor((ctr - lo) / spacing) * spacing
                out = []
                p = start
                while p <= hi + 1e-6:
                    if p >= lo - 1e-6:
                        out.append(p)
                    p += spacing
                return out

            def district_of_run(points):
                counts = {}
                for p in points:
                    d = self.district_at(p)
                    if d:
                        counts[d] = counts.get(d, 0) + 1
                if not counts:
                    return None
                return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]

            def tier_for(district, idx):
                if district in ("downtown", "civic", "commercial_strip"):
                    return 2 if idx % 3 == 0 else 3
                if district in ("old_town", "industrial", "harbour"):
                    return 3
                if district in ("residential", "suburbs", "park"):
                    return 4
                return 4

            def add_grid_line(vertical, pos, idx, total_idx):
                start, end = (zlo, zhi) if vertical else (xlo, xhi)
                step = 10.0
                n = max(2, int(math.ceil((end - start) / step)))
                run_start = None
                runs = []
                for k in range(n + 1):
                    val = start + (end - start) * k / n
                    p = (pos, val) if vertical else (val, pos)
                    c, r = self._cell_of_local(p)
                    ok = (c, r) in cell_set and self.water_char_at(p) == "." and self.minx + 2 < p[0] < self.maxx - 2 and self.minz + 2 < p[1] < self.maxz - 2
                    if ok and run_start is None:
                        run_start = val
                    if (not ok or k == n) and run_start is not None:
                        run_end = start + (end - start) * ((k - 1) if not ok else k) / n
                        if run_end - run_start >= 28.0:
                            runs.append((run_start, run_end))
                        run_start = None
                for a_val, b_val in runs:
                    a = (pos, a_val) if vertical else (a_val, pos)
                    b = (pos, b_val) if vertical else (b_val, pos)
                    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                    d = district_of_run([(pos, a_val + (b_val - a_val) * t / 5.0) if vertical else (a_val + (b_val - a_val) * t / 5.0, pos) for t in range(6)])
                    if d is None:
                        continue
                    # avoid duplicating a nearly parallel road already there
                    dup = False
                    for r0 in self.roads_near(CL.bbox([a, b], 4.0)):
                        da = (r0["b"][0] - r0["a"][0], r0["b"][1] - r0["a"][1])
                        L = math.hypot(*da) or 1.0
                        axis = (0.0, 1.0) if vertical else (1.0, 0.0)
                        dot = abs((da[0] * axis[0] + da[1] * axis[1]) / L)
                        if dot > 0.94 and S.point_segment(mid, r0["a"], r0["b"]) < max(16.0, r0["road_w"] / 2 + r0["curb_w"] + 4.0):
                            if S.point_segment(a, r0["a"], r0["b"]) < 25.0 and S.point_segment(b, r0["a"], r0["b"]) < 25.0:
                                dup = True
                                break
                    if dup:
                        continue
                    tier = tier_for(d, idx)
                    names = {2: "Avenue", 3: "Street", 4: "Lane"}
                    nm = f"{s['name']} {names.get(tier, 'Lane')}"
                    self.add_road(nm, tier, a, b, kind="asphalt",
                                  extra={"settlement": s["id"], "world_district": d})

            xs_lines = line_positions(xlo, xhi, center[0])
            zs_lines = line_positions(zlo, zhi, center[1])
            for i, x in enumerate(xs_lines):
                add_grid_line(True, x, i, len(xs_lines))
            for i, z in enumerate(zs_lines):
                add_grid_line(False, z, i, len(zs_lines))

    def _ensure_main_street(self):
        if any(r.get("main_street") for r in self.roads):
            return
        center = self.world_to_local(self.target["centre"])
        # promote the nearest existing street through the settlement centre to Central Spine
        best = None
        for r in self.roads:
            if r["tier"] > 4 or r.get("military_access") or r.get("military_parade") or r["kind"] != "asphalt":
                continue
            a, b = r["a"], r["b"]
            L = math.dist(a, b)
            if L < 30.0:
                continue
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if not self.in_urban_cell(mid):
                continue
            d = S.point_segment(center, a, b)
            key = (round(d, 2), -round(L, 2), r["id"])
            if best is None or key < best[0]:
                best = (key, r)
        if best is not None:
            r = best[1]
            r["tier"] = 1
            r["road_w"], r["curb_w"] = TIERS[1]
            r["name"] = "Central Spine"
            r["main_street"] = True
            return
        # fallback: a short dry cardinal street through the centre
        for vertical in (True, False):
            pos = center[0] if vertical else center[1]
            for off in (0.0, 25.0, -25.0, 50.0, -50.0):
                p0 = (pos + off, center[1]) if vertical else (center[0], pos + off)
                if self.water_char_at(p0) != "." or not self.in_urban_cell(p0):
                    continue
                pos += off
                lo = (center[1] - 100.0) if vertical else (center[0] - 100.0)
                hi = (center[1] + 100.0) if vertical else (center[0] + 100.0)
                a = (pos, lo) if vertical else (lo, pos)
                b = (pos, hi) if vertical else (hi, pos)
                self.add_road("Central Spine", 1, a, b, kind="asphalt",
                              extra={"main_street": True, "settlement": self.target["id"]})
                return
        raise RuntimeError(f"city seed {self.seed}: could not lay a main street near {center}")

    def build_farm_tracks(self):
        # connect each farmstead in the crop to the nearest existing road with a dirt track
        for fs in self.farmsteads:
            p = fs["at"]
            poly = [tuple(q) for q in fs["polygon"]]
            near = self.roads_near(CL.bbox([p], 260.0))
            best = None
            for r in near:
                if r["tier"] > 4:
                    continue
                L2 = math.dist(r["a"], r["b"]) ** 2
                if L2 < 1e-6:
                    continue
                t = max(0.0, min(1.0, ((p[0] - r["a"][0]) * (r["b"][0] - r["a"][0])
                                       + (p[1] - r["a"][1]) * (r["b"][1] - r["a"][1])) / L2))
                q = (r["a"][0] + (r["b"][0] - r["a"][0]) * t, r["a"][1] + (r["b"][1] - r["a"][1]) * t)
                d = math.dist(p, q)
                if best is None or d < best[0]:
                    best = (d, q)
            added = False
            if best is not None and best[0] >= 3.0:
                d, q = best
                wet = False
                for k in range(1, 10):
                    t = k / 10.0
                    sp = (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
                    if self.water_char_at(sp) in ("S", "L", "R"):
                        wet = True
                        break
                if not wet and d <= 400.0:
                    self.add_road("Farm Track", 5, p, q, kind="dirt",
                                  extra={"farm_track": True, "settlement": self.target["id"]})
                    added = True
            if not added:
                # internal dirt track through the farmstead inside its own field
                xs, zs = [q[0] for q in poly], [q[1] for q in poly]
                if (max(xs) - min(xs)) >= (max(zs) - min(zs)):
                    half = min((max(xs) - min(xs)) * 0.35, 40.0)
                    a, b = (p[0] - half, p[1]), (p[0] + half, p[1])
                else:
                    half = min((max(zs) - min(zs)) * 0.35, 40.0)
                    a, b = (p[0], p[1] - half), (p[0], p[1] + half)
                if S.inside(a, poly) and S.inside(b, poly) and not self.hits_water([a, (b[0], a[1]), b, (a[0], b[1])], 0.5):
                    self.add_road("Farm Track", 5, a, b, kind="dirt",
                                  extra={"farm_track": True, "settlement": self.target["id"]})

    # ---- placement helpers
    def zone_of(self, c):
        # target settlement first, then any included settlement cell
        sid = self.settlement_at(c)
        s = self.settlement_by_id.get(sid) if sid else None
        if s is None:
            best = None
            for cand in self.included:
                cc = self.world_to_local(cand["centre"])
                d = math.dist(c, cc)
                if best is None or d < best[0]:
                    best = (d, cand)
            if best is None:
                return "border"
            s = best[1]
        center = self.world_to_local(s["centre"])
        radius = max(80.0, float(s.get("radius_m") or 300.0))
        dist = math.dist(c, center)
        d = self.district_at(c)
        if d == "downtown" or dist <= 0.25 * radius:
            return "core"
        if d in ("civic", "commercial_strip") and dist <= 0.50 * radius:
            return "core"
        if d in ("old_town", "residential", "industrial", "harbour", "commercial_strip", "civic", "park") or dist <= 0.72 * radius:
            return "mid"
        return "border"

    def district_legacy(self, c):
        if self.military_pad and S.inside(c, self.military_pad):
            return "military_outpost"
        for rec in self.farm_index.near((c[0] - 1, c[1] - 1, c[0] + 1, c[1] + 1)):
            if S.inside(c, rec["polygon"]):
                return "farm_belt"
        d = self.district_at(c)
        if d:
            return WORLD_TO_LEGACY_DISTRICT.get(d, "centre")
        if self.forest_at(c):
            return "forest"
        sid = self.settlement_at(c)
        return "west_district" if sid is None else "centre"

    def candidate(self, arch_id, road, t, side):
        sp = self.arch[arch_id]
        w, d = sp["lot"]["w"], sp["lot"]["d"]
        a, b = road["a"], road["b"]
        L = math.dist(a, b)
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        m = (-u[1] * side, u[0] * side)
        n = (-m[0], -m[1])
        rot = _r(math.degrees(math.atan2(n[0], n[1])))
        if rot <= -180.0:
            rot = _r(rot + 360.0)
        hw = road["road_w"] / 2 + road["curb_w"]
        rr = math.radians(rot)
        tl = (math.cos(rr), -math.sin(rr))
        f = (a[0] + u[0] * t + m[0] * hw, a[1] + u[1] * t + m[1] * hw)
        o = (f[0] - tl[0] * w / 2, f[1] - tl[1] * w / 2)
        return self.geometry(arch_id, {"x": _r(o[0]), "y": _r(-o[1]), "rot": rot}, road)

    def geometry(self, arch_id, pl, road):
        sp = self.arch[arch_id]
        w, d = sp["lot"]["w"], sp["lot"]["d"]
        lot = [CL.local_xz(pl, x, y) for x, y in S.rect_points(0, 0, w, d)]
        fp = [CL.local_xz(pl, x, y) for x, y in sp["footprint"]]
        spc = dict(sp, placement=pl)
        fronts = S.street_fronts(spc, self.ops[arch_id])
        return {"arch": arch_id, "placement": pl, "lot_poly": lot, "fp_poly": fp, "fronts": fronts,
                "road": road, "centre": CL.City._centre(lot)}

    def fits(self, g, military=False, within=None, zone=None, extra_lots=()):
        lot, fp = g["lot_poly"], g["fp_poly"]
        box = CL.bbox(lot)
        if box[0] < self.minx + 5 or box[1] < self.minz + 5 or box[2] > self.maxx - 5 or box[3] > self.maxz - 5:
            return False
        if zone is not None and self.zone_of(g["centre"]) != zone:
            return False
        if within is not None and not all(S.inside(p, within) for p in lot):
            return False
        for r in self.roads_near(CL.bbox(lot, 10)):
            if CL.poly_seg_dist(lot, r["a"], r["b"]) < r["road_w"] / 2 + r["curb_w"] - 0.03:
                return False
        if self.hits_water(lot, 1.0):
            return False
        for kind, obj in self.block_index.near(CL.bbox(lot, 2)):
            if kind == "pier" and CL.poly_poly_dist(lot, obj["polygon"]) < 0.5:
                return False
            if kind == "wall" and CL.poly_seg_dist(lot, obj["a"], obj["b"]) < 1.2:
                return False
        for pl in self.plaza_index.near(box):
            if CL.overlaps(lot, pl["polygon"]):
                return False
        if self.military_pad is not None:
            inside_pad = all(S.inside(p, self.military_pad) for p in lot)
            if military != inside_pad:
                return False
            if not military and CL.poly_poly_dist(lot, self.military_pad) < 1.0:
                return False
        elif military:
            return False
        if within is None:
            for f in self.farm_index.near(CL.bbox(lot, 1)):
                if CL.poly_poly_dist(lot, f["polygon"]) <= 0.0:
                    return False
        others = self.lot_index.near(CL.bbox(lot, 2))
        for o in others:
            if CL.overlaps(lot, o["lot_poly"]) or CL.poly_poly_dist(fp, o["fp_poly"]) < S.MIN_GAP:
                return False
        for e in extra_lots:
            for o in others:
                if CL.overlaps(e, o["lot_poly"]):
                    return False
        return CL.door_clear(self, g, others)

    def place(self, g, lot_id, extra=None):
        g = dict(g, id=lot_id, **(extra or {}))
        self.lots.append(g)
        self.lot_index.add(g, CL.bbox(g["lot_poly"]))
        return g

    def yard_for(self, g):
        lot = g["lot_poly"]
        tl = (lot[1][0] - lot[0][0], lot[1][1] - lot[0][1])
        w = math.hypot(*tl)
        if w < 1e-6:
            return None
        tl = (tl[0] / w, tl[1] / w)
        dv = (lot[3][0] - lot[0][0], lot[3][1] - lot[0][1])
        for sgn in (1, -1):
            yw = 26.0
            if sgn > 0:
                base = lot[1]
            else:
                base = (lot[0][0] - tl[0] * yw, lot[0][1] - tl[1] * yw)
            poly = [base, (base[0] + tl[0] * yw, base[1] + tl[1] * yw),
                    (base[0] + tl[0] * yw + dv[0], base[1] + tl[1] * yw + dv[1]),
                    (base[0] + dv[0], base[1] + dv[1])]
            poly = CL.shrink(poly, 0.3)
            if not self.area_free(poly):
                continue
            return poly
        return None

    def area_free(self, poly, road_extra=0.0):
        box = CL.bbox(poly)
        for r in self.roads_near(CL.bbox(poly, 10)):
            if CL.poly_seg_dist(poly, r["a"], r["b"]) < r["road_w"] / 2 + r["curb_w"] - 0.03 + road_extra:
                return False
        if self.hits_water(poly, 1.0):
            return False
        for kind, obj in self.block_index.near(CL.bbox(poly, 2)):
            if kind == "pier" and CL.poly_poly_dist(poly, obj["polygon"]) < 0.5:
                return False
            if kind == "wall" and CL.poly_seg_dist(poly, obj["a"], obj["b"]) < 1.2:
                return False
        for pl in self.plaza_index.near(box):
            if CL.overlaps(poly, pl["polygon"]):
                return False
        for o in self.lot_index.near(CL.bbox(poly, 1)):
            if CL.overlaps(poly, o["lot_poly"]):
                return False
        if self.military_pad is not None and CL.poly_poly_dist(poly, self.military_pad) < 1.0:
            return False
        for f in self.farm_index.near(CL.bbox(poly, 1)):
            if CL.poly_poly_dist(poly, f["polygon"]) <= 0.0:
                return False
        return True

    def search(self, arch_id, target, roads, lot_id, extra=None, military=False, within=None, yard=False,
               max_off=120.0, strict=False, zone=None):
        best = None
        ranked = sorted(roads, key=lambda r: S.point_segment(target, r["a"], r["b"]))[:6]
        for r in ranked:
            a, b = r["a"], r["b"]
            L = math.dist(a, b)
            if L < 1e-6:
                continue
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
                        if self.fits(g, military=military, within=within, zone=zone,
                                     extra_lots=[ylot] if ylot else ()):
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
        if yard and best[2] is not None:
            self.add_plaza(f"yard_{lot_id}", "school_yard", best[2])
        return g

    # ---- military compound
    def build_military(self):
        poi = next((p for p in self.world.get("pois", []) if p.get("type") == "military_outpost"
                    and self.minx + 60 < self.world_to_local(p["at"])[0] < self.maxx - 60
                    and self.minz + 60 < self.world_to_local(p["at"])[1] < self.maxz - 60), None)
        if poi is None:
            return
        tx, tz = self.world_to_local(poi["at"])
        hw, hd = 47.5, 40.0
        best = None
        offsets = [(0, 0), (12, 0), (-12, 0), (0, 12), (0, -12), (24, 0), (-24, 0), (0, 24), (0, -24),
                   (20, 20), (-20, 20), (20, -20), (-20, -20), (40, 0), (0, 40)]
        for dx, dz in offsets:
            cx, cz = tx + dx, tz + dz
            pad = [(cx - hw, cz - hd), (cx + hw, cz - hd), (cx + hw, cz + hd), (cx - hw, cz + hd)]
            if pad[0][0] < self.minx + 8 or pad[1][0] > self.maxx - 8 or pad[1][1] < self.minz + 8 or pad[2][1] > self.maxz - 8:
                continue
            # no water in/too close to the compound
            if self.hits_water(pad, 3.0):
                continue
            wet_cell = False
            for x in range(int(cx - hw - 2), int(cx + hw + 2), 10):
                for z in range(int(cz - hd - 2), int(cz + hd + 2), 10):
                    if self.is_water_point((x, z)):
                        wet_cell = True
                        break
                if wet_cell:
                    break
            if wet_cell:
                continue
            if any(CL.poly_poly_dist(pad, f["polygon"]) < 1.5 for f in self.farm_index.near(CL.bbox(pad, 3))):
                continue
            if any(CL.poly_seg_dist(pad, r["a"], r["b"]) < r["road_w"] / 2 + r["curb_w"] + 2.0
                   for r in self.roads_near(CL.bbox(pad, 6))):
                continue
            if any(CL.overlaps(pad, pl["polygon"]) for pl in self.plaza_index.near(CL.bbox(pad, 2))):
                continue
            best = (cx, cz, pad)
            break
        if best is None:
            self.gaps.append("military outpost POI present but no free 95x80 m compound site in the crop")
            return
        cx, cz, pad = best
        x0, x1, z0, z1 = cx - hw, cx + hw, cz - hd, cz + hd
        self.military_pad = pad
        self.add_plaza("military_pad", "military_pad", pad, block=False)
        # gate faces the nearest road; prefer the west side like the reference outpost
        sides = [("west", (x0, cz), (-1.0, 0.0)), ("east", (x1, cz), (1.0, 0.0)),
                 ("north", (cx, z0), (0.0, -1.0)), ("south", (cx, z1), (0.0, 1.0))]
        best_side = None
        for nm, gp, fac in sides:
            near = self.roads_near(CL.bbox([gp], 400.0))
            if not near:
                continue
            d = min(S.point_segment(gp, r["a"], r["b"]) for r in near)
            d += 0.0 if nm == "west" else 15.0
            if best_side is None or d < best_side[0]:
                best_side = (d, nm, gp, fac)
        if best_side is None:
            self.gaps.append("military compound has no nearby road to join")
            return
        _d, gate_side, (gx, gz), (fx, fz) = best_side
        g_half = 6.0
        walls = []
        if gate_side == "west":
            segs = [((x0, z0), (x1, z0)), ((x1, z0), (x1, z1)), ((x1, z1), (x0, z1)),
                    ((x0, z1), (x0, cz + g_half)), ((x0, cz - g_half), (x0, z0))]
        elif gate_side == "east":
            segs = [((x0, z0), (x1, z0)), ((x1, z0), (x1, cz - g_half)), ((x1, cz + g_half), (x1, z1)),
                    ((x1, z1), (x0, z1)), ((x0, z1), (x0, z0))]
        elif gate_side == "north":
            segs = [((x0, z0), (cx - g_half, z0)), ((cx + g_half, z0), (x1, z0)), ((x1, z0), (x1, z1)),
                    ((x1, z1), (x0, z1)), ((x0, z1), (x0, z0))]
        else:
            segs = [((x0, z0), (x1, z0)), ((x1, z0), (x1, z1)), ((x1, z1), (cx + g_half, z1)),
                    ((cx - g_half, z1), (x0, z1)), ((x0, z1), (x0, z0))]
        for k, (a, b) in enumerate(segs):
            w = {"id": f"mw_{k}", "a": [_r(a[0]), _r(a[1])], "b": [_r(b[0]), _r(b[1])], "h": 3.2, "t": 0.4}
            self.walls.append(w)
            self.block_index.add(("wall", w), CL.bbox([a, b], 0.2))
        self.gate = {"at": [_r(gx), _r(gz)], "w": 12.0, "facing": [_r(fx), _r(fz)]}
        # access road from gate to nearest road
        near = sorted(self.roads_near(CL.bbox([(gx, gz)], 500.0)), key=lambda r: S.point_segment((gx, gz), r["a"], r["b"]))
        if near:
            r = near[0]
            a, b = r["a"], r["b"]
            ux, uz = b[0] - a[0], b[1] - a[1]
            L2 = ux * ux + uz * uz or 1.0
            t = max(0.0, min(1.0, ((gx - a[0]) * ux + (gz - a[1]) * uz) / L2))
            q = (a[0] + ux * t, a[1] + uz * t)
            out_pt = (gx + fx * 8.0, gz + fz * 8.0)
            self.add_road("Military Access", 5, q, out_pt, kind="asphalt",
                          extra={"military_access": True, "settlement": self.target["id"]})
            # parade road across the pad from the gate
            inward = (-fx, -fz)
            p0 = (gx + fx * 3.0, gz + fz * 3.0)
            if gate_side in ("west", "east"):
                p1 = (cx - inward[0] * (hw - 14.0), cz)
            else:
                p1 = (cx, cz - inward[1] * (hd - 14.0))
            self.add_road("Military Parade", 5, p0, p1, kind="asphalt",
                          extra={"military_parade": True, "settlement": self.target["id"]})
            self._military_candidates = [(cx - 17.0, cz - 22.0), (cx + 27.0, cz - 22.0),
                                         (cx - 20.0, cz + 20.0), (cx + 23.0, cz + 20.0)]

    def build_square(self):
        # one small town square in the core of the target settlement, clear of roads/water/farms
        center = self.world_to_local(self.target["centre"])
        cands = []
        for half in (12.0, 9.0, 7.0):
            for radius in (0.0, 25.0, 45.0, 65.0, 85.0, 120.0, 160.0):
                for dx, dz in ((radius, 0), (-radius, 0), (0, radius), (0, -radius),
                               (radius * 0.71, radius * 0.71), (-radius * 0.71, radius * 0.71),
                               (radius * 0.71, -radius * 0.71), (-radius * 0.71, -radius * 0.71)):
                    p = (center[0] + dx, center[1] + dz)
                    if self.military_pad and S.inside(p, self.military_pad):
                        continue
                    if self.is_water_point(p) or not self.in_urban_cell(p):
                        continue
                    poly = [(p[0] - half, p[1] - half), (p[0] + half, p[1] - half),
                            (p[0] + half, p[1] + half), (p[0] - half, p[1] + half)]
                    if self.area_free(poly):
                        cands.append((-half, radius, abs(dx) + abs(dz), p, poly))
        if cands:
            cands.sort(key=lambda q: (q[0], q[1], q[2], q[3][0], q[3][1]))
            p, poly = cands[0][3], cands[0][4]
            self.add_plaza("town_square", "greensward", poly)

    # ---- building record
    def building_record(self, g):
        arch = self.arch[g["arch"]]
        s = copy.deepcopy(arch)
        s["placement"] = dict(g["placement"])
        pl = s["placement"]
        lot = s["lot"]
        fronts = S.street_fronts(s, self.ops[g["arch"]])
        key = self.role_of[g["arch"]]
        centre = g["centre"]
        out = {
            "id": g["id"], "archetype": arch["id"], "role": key, "seed": arch["seed"],
            "glb": f"{arch['id']}.glb", "zone": self.zone_of(centre),
            "district": self.district_legacy(centre),
            "world_district": self.district_at(centre) or "",
            "settlement_id": self.settlement_at(centre) or self.target["id"],
            "road": g["road"]["id"], "sector": s["sector"], "use": s["use"],
            "size": s["size"], "floors": s["floors"], "corner": s["corner"],
            "shape": s["shape"], "height": _r(S.height(s)), "top": _r(S.top_height(s)),
            "roof": s["roof"]["kind"], "placement": pl,
            "placed": {"origin": [pl["x"], FLOOR_Y, _r(-pl["y"])], "rot_y": pl["rot"]},
            "lot": [[p[0], p[2]] for p in (S.street_point(s, x, y, 0) for x, y in S.rect_points(0, 0, lot["w"], lot["d"]))],
            "footprint": [[p[0], p[2]] for p in (S.street_point(s, x, y, 0) for x, y in s["footprint"])],
            "core": [[p[0], p[2]] for p in (S.street_point(s, x, y, 0) for x, y in S.rect_points(
                s["core"]["x"], s["core"]["y"], s["core"]["w"], s["core"]["d"]))],
            **fronts,
            "main_street": bool(g.get("main_street")),
        }
        out["world_physics"] = CL.world_slots(self, s, g["arch"], fronts)
        if g.get("provision"):
            out["provision"] = g["provision"]
        out["spec"] = s
        return out

    # ---- provisions and buildings
    def _provision_extra(self, role, label):
        needs = None
        for p in CL.PROVISIONS:
            if p[5] == role:
                needs = list(p[6])
                break
        return {"provision": {"role": role, "label": label, "needs": needs or []}}

    def _unique_id(self, base):
        if not hasattr(self, "_used_ids"):
            self._used_ids = set()
        if base not in self._used_ids:
            self._used_ids.add(base)
            return base
        k = 2
        while f"{base}_{k}" in self._used_ids:
            k += 1
        out = f"{base}_{k}"
        self._used_ids.add(out)
        return out

    def build_lots(self):
        self._used_ids = set()
        roles = self.roles
        spine = [r for r in self.roads if r.get("main_street")] or [r for r in self.roads if r["name"] == "Central Spine"]
        if not spine:
            raise RuntimeError(f"city {self.seed}: no Central Spine road")
        # spawn near the centre on the main street, facing along it
        center = self.world_to_local(self.target["centre"])
        best_seg = None
        for r in spine:
            a, b = r["a"], r["b"]
            L = math.dist(a, b)
            if L < 1e-6:
                continue
            u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
            t_m = max(0.15 * L, min(0.85 * L, (center[0] - a[0]) * u[0] + (center[1] - a[1]) * u[1]))
            p = (a[0] + u[0] * t_m, a[1] + u[1] * t_m)
            # pick a dry point near the projected centre
            if self.water_char_at(p) != ".":
                continue
            score = math.dist(p, center)
            if best_seg is None or score < best_seg[0]:
                best_seg = (score, r, t_m, p, u)
        if best_seg is None:
            best_seg = (0.0, spine[0], math.dist(spine[0]["a"], spine[0]["b"]) * 0.5, spine[0]["a"], (1.0, 0.0))
        _sc, main_r, main_t, main_p, main_u = best_seg
        self.spawn = {"at": [_r(main_p[0]), ROAD_Y, _r(main_p[1])],
                      "facing": [_r(main_u[0]), _r(main_u[1])]}
        # buildings[0] on the main street beside the spawn
        rng0 = random.Random(f"citygen:{self.seed}:b0")
        arch0 = roles[rng0.choice(_W["builder_0_choice"])]
        g0 = None
        for dt, side in ((0.0, 1), (0.0, -1), (8.0, 1), (-8.0, 1), (8.0, -1), (-8.0, -1)):
            t = main_t + dt
            if t < 0 or t > math.dist(main_r["a"], main_r["b"]):
                continue
            g_try = self.candidate(arch0, main_r, t, side)
            if self.fits(g_try):
                g0 = g_try
                break
        if g0 is None:
            # A junction can occupy both frontages. Move the start and lot together.
            options = []
            for road in spine:
                a, b = road["a"], road["b"]
                length = math.dist(a, b)
                if length < 2:
                    continue
                direction = [(b[i] - a[i]) / length for i in range(2)]
                for t in range(1, int(length), 4):
                    point = [a[i] + t * direction[i] for i in range(2)]
                    if self.water_char_at(point) == ".":
                        options.append((math.dist(point, center), road, t, point, direction))
            for _, road, t, point, direction in sorted(options, key=lambda o: o[0]):
                for side in (1, -1):
                    trial = self.candidate(arch0, road, t, side)
                    if self.fits(trial):
                        g0 = trial
                        main_r, main_t, main_p, main_u = road, t, point, direction
                        self.spawn = {"at": [_r(point[0]), ROAD_Y, _r(point[1])],
                                      "facing": list(map(_r, direction))}
                        break
                if g0 is not None:
                    break
        if g0 is None:
            raise RuntimeError(f"city {self.seed}: buildings[0] does not fit beside the spawn")
        if g0.get("id") != f"c{self.seed}_l000":
            self.place(g0, f"c{self.seed}_l000", {"main_street": True})
        else:
            g0["main_street"] = True
        self._used_ids.add(f"c{self.seed}_l000")
        self._lot_seq = 1

        def road_touches_settlement(r, s):
            a, b = r["a"], r["b"]
            for t in (0.0, 0.33, 0.66, 1.0):
                p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                if self.cell_owner.get(self._cell_of_local(p)) == s["id"]:
                    return True
            return False

        urban_roads = [r for r in self.roads if r["tier"] <= 4 and not r.get("military_access")
                       and not r.get("military_parade")
                       and any(road_touches_settlement(r, s) for s in self.included)]
        tier2 = [r for r in self.roads if r["tier"] == 2]

        # rolled POIs -> provisions in the crop
        poi_specs = {
            "hospital": ("hospital", "hospital", "HOSPITAL", False, False),
            "police_station": ("police", "police", None, False, True),
            "fire_station": ("fire_station", "fire_station", "FIRE STATION", False, False),
            "school": ("school", "school", None, True, False),
            "supermarket": ("supermarket", "supermarket", "SUPERMARKET", False, False),
            "pharmacy": ("shop", "pharmacy", "PHARMACY", False, False),
            "gas_station": ("armory", "gas_station", "GAS", False, False),
            "mall": ("supermarket", "mall", "MALL", False, False),
            "church": ("townhall", "church", "CHURCH", False, False),
            "harbour_port": ("warehouse", "harbour_warehouse", None, False, False),
        }
        counters = {}
        placed_pois = {p.get("type"): [] for p in self.world.get("pois", [])}
        # military first so its walls/pad are in place before ordinary provisions
        if self.military_pad is not None:
            mil_roles = [("MILITARY HQ", "military_hq", "military"),
                         ("ARMORY", "armory", "military"),
                         ("BARRACKS 1", "barracks", "military"),
                         ("BARRACKS 2", "barracks", "military")]
            mil_roads = [r for r in self.roads if r["name"] in ("Military Access", "Military Parade")]
            for k, (label, key, role) in enumerate(mil_roles):
                target = self._military_candidates[k] if k < len(self._military_candidates) else self.world_to_local(self.target["centre"])
                lot_id = self._unique_id(f"prov_military_{key}_{k + 1}" if key == "barracks" else f"prov_military_{key}")
                try:
                    self.search(roles[key], target, mil_roads, lot_id,
                                self._provision_extra(role, label), military=True, max_off=80.0)
                    placed_pois.setdefault("military_outpost", []).append(lot_id)
                except RuntimeError:
                    self.gaps.append(f"military provision {label} could not be placed inside the compound")
        for p in self.world.get("pois", []):
            ptype = p.get("type")
            if ptype == "military_outpost" or ptype not in poi_specs:
                continue
            lx, lz = self.world_to_local(p["at"])
            if not (self.minx <= lx <= self.maxx and self.minz <= lz <= self.maxz):
                continue
            key, role, label, yard, strict = poi_specs[ptype]
            counters[ptype] = counters.get(ptype, 0) + 1
            if label is None:
                if ptype == "police_station":
                    label = f"POLICE {counters[ptype]}"
                elif ptype == "school":
                    label = f"SCHOOL {counters[ptype]}"
                elif ptype == "harbour_port":
                    label = f"HARBOUR {counters[ptype]}"
                else:
                    label = ptype.replace("_", " ").upper()
            extra = self._provision_extra(role, label)
            if ptype == "school":
                extra["provision"]["needs"] = ["classrooms", "gym", "lockers", "fenced yard and playground", "backpack loot"]
            roads_allowed = tier2 if ptype == "gas_station" and tier2 else urban_roads
            base_id = f"prov_{ptype}" if ptype in ("hospital", "fire_station", "supermarket") and counters[ptype] == 1 \
                else f"prov_{ptype}_{counters[ptype]}"
            lot_id = self._unique_id(base_id)
            try:
                self.search(roles[key], (lx, lz), roads_allowed, lot_id, extra,
                            yard=yard, strict=strict and ptype in ("harbour_port", "church"),
                            max_off=180.0)
                placed_pois.setdefault(ptype, []).append(lot_id)
            except RuntimeError:
                # near POIs often sit in a cell centre; try the other road set before giving up
                try:
                    self.search(roles[key], (lx, lz), urban_roads, lot_id, extra,
                                yard=yard, strict=False, max_off=220.0)
                    placed_pois.setdefault(ptype, []).append(lot_id)
                except RuntimeError:
                    self.gaps.append(f"POI {p.get('id')} ({ptype}) could not place its provision building")

        # farmsteads from the rolled farm fields
        farm_n = 0
        for fs in sorted(self.farmsteads, key=lambda q: (q["id"], q["at"][0], q["at"][1])):
            farm_n += 1
            key = "barn" if farm_n % 2 == 1 else "house_c"
            lot_id = self._unique_id(f"prov_farmstead_{farm_n}")
            target = tuple(fs["at"])
            near = [r for r in self.roads_near(CL.bbox([target], 180.0))
                    if r["tier"] <= 5 and S.point_segment(target, r["a"], r["b"]) < 180.0]
            if not near:
                near = [r for r in self.roads if r.get("farm_track")]
            if not near:
                self.gaps.append(f"farmstead {lot_id}: no road/farm track found")
                continue
            within = CL.inset_poly([tuple(p) for p in fs["polygon"]], 2.5)
            extra = {"provision": {"role": "farmstead", "label": f"FARM {farm_n}", "needs": FARM_NEEDS}}
            try:
                self.search(roles[key], target, near, lot_id, extra, within=within, max_off=80.0)
            except RuntimeError:
                try:
                    self.search(roles["house_c"], target, near, lot_id, extra, within=within, max_off=120.0)
                except RuntimeError:
                    self.gaps.append(f"farmstead {lot_id}: no room inside its field")

        # civic/military/warehouse archetypes that the zone pools never pick get one site each
        # before the filler blocks the remaining ground; the pools cover the ordinary roles.
        pool_roles = {key for zone_pool in CL.POOLS.values() for key in zone_pool}
        used_roles = {self.role_of[g["arch"]] for g in self.lots}
        center_target = self.world_to_local(self.target["centre"])
        fallback_targets = [center_target]
        for r in sorted(urban_roads, key=lambda q: (-math.dist(q["a"], q["b"]), q["id"]))[:8]:
            a, b = r["a"], r["b"]
            fallback_targets.append(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
        for key, _zone, _args, _floors, _filt in CL.ARCHETYPES:
            if key in used_roles or key in pool_roles:
                continue
            placed_one = False
            for tt in fallback_targets:
                try:
                    self.search(roles[key], tt, urban_roads or self.roads,
                                self._unique_id(f"c{self.seed}_l{self._lot_seq:03d}"),
                                {"main_street": False}, max_off=140.0)
                    self._lot_seq += 1
                    self.notes.append(f"archetype role {key} placed as an extra copy to keep all 22 archetypes in use")
                    placed_one = True
                    break
                except RuntimeError:
                    continue
            if not placed_one:
                self.gaps.append(f"archetype role {key} has no free site in the crop")
            used_roles = {self.role_of[g["arch"]] for g in self.lots}

        # fill the rest along the streets, tallest in the centre
        total_cap = int(self.config["total_building_cap"])
        budgets = {}
        for s in self.included:
            area_vis = sum(1 for cell in s.get("cells", [])
                           if self._in_crop_cell(cell % self.cols, cell // self.cols)) * self.cell_m * self.cell_m / 1e6
            if s is self.target:
                want = _clamp(int(round(area_vis * self.config["building_density_per_km2"])),
                              int(self.config["building_min_target"]), int(self.config["building_cap_target"]))
            else:
                want = _clamp(int(round(area_vis * self.config["building_density_other"])),
                              int(self.config["building_min_other"]), int(self.config["building_cap_other"]))
            budgets[s["id"]] = max(0, want - sum(1 for g in self.lots
                                                if (self.settlement_at(g["centre"]) or s["id"]) == s["id"]))
        # zone order and road order as the legacy builder (spine first, then shuffled others)
        other_roads = [r for r in urban_roads if not r.get("main_street")]
        self.rng.shuffle(other_roads)
        road_order = {"core": spine + other_roads, "mid": spine + other_roads, "border": spine + other_roads}
        pool_by_zone = {z: [roles[p] for p in CL.POOLS[z]] for z in ("core", "mid", "border")}
        prev = None
        for s in sorted(self.included, key=lambda q: (q is not self.target, q["id"])):
            budget = min(budgets.get(s["id"], 0), total_cap - len(self.lots))
            if budget <= 0:
                continue
            extra_total = int(self.config["total_building_cap"]) - len(self.lots)
            if extra_total <= 0:
                break
            shares = [ZONE_SHARE["core"], ZONE_SHARE["mid"]]
            shares.append(max(0.0, 1.0 - sum(shares)))
            caps = {"core": int(round(budget * shares[0])), "mid": int(round(budget * shares[1]))}
            caps["border"] = max(0, budget - caps["core"] - caps["mid"])
            for zone in ("core", "mid", "border"):
                if caps[zone] <= 0:
                    continue
                placed_zone = 0
                for r in road_order[zone]:
                    if placed_zone >= caps[zone]:
                        break
                    L = math.dist(r["a"], r["b"])
                    if L < 8.0:
                        continue
                    for side in (-1, 1):
                        t = 2.0
                        while t < L - 2.0 and placed_zone < caps[zone] and len(self.lots) < total_cap:
                            choice = pool_by_zone[zone][:]
                            self.rng.shuffle(choice)
                            choice.sort(key=lambda a: a == prev)
                            done = False
                            for arch_id in choice:
                                w = self.arch[arch_id]["lot"]["w"]
                                if t + w / 2 > L + 2.0:
                                    continue
                                g = self.candidate(arch_id, r, t + w / 2, side)
                                # keep the building inside this settlement (not out along its highways)
                                sid = self.settlement_at(g["centre"])
                                if sid != s["id"]:
                                    continue
                                if self.fits(g, zone=zone):
                                    self.place(g, self._unique_id(f"c{self.seed}_l{self._lot_seq:03d}"),
                                               {"main_street": bool(r.get("main_street")),
                                                "settlement": s["id"]})
                                    self._lot_seq += 1
                                    placed_zone += 1
                                    prev = arch_id
                                    t += w + 0.2
                                    done = True
                                    break
                            if not done:
                                t += 3.0

        # any archetype still missing gets one fallback copy along the streets
        used_roles = {self.role_of[g["arch"]] for g in self.lots}
        for key, _zone, _args, _floors, _filt in CL.ARCHETYPES:
            if key in used_roles:
                continue
            placed_one = False
            for tt in fallback_targets:
                try:
                    self.search(roles[key], tt, urban_roads or self.roads,
                                self._unique_id(f"c{self.seed}_l{self._lot_seq:03d}"),
                                {"main_street": False}, max_off=180.0)
                    self._lot_seq += 1
                    self.notes.append(f"archetype role {key} placed as an extra copy to keep all 22 archetypes in use")
                    placed_one = True
                    break
                except RuntimeError:
                    continue
            if not placed_one:
                self.gaps.append(f"archetype role {key} has no free site in the crop")
            used_roles = {self.role_of[g["arch"]] for g in self.lots}

    # ---- wave 3 parcels
    def build_wave3(self):
        rng = random.Random(f"wave3:{self.seed}")
        dims = {1: ((12, 16), (14, 18)), 2: ((14, 18), (16, 20)), 3: ((16, 20), (18, 22)),
                4: ((19, 23), (20, 24)), 5: ((22, 26), (22, 26))}
        parcels, index = [], CL.Index()
        roads = [r for r in self.roads if r["tier"] <= 4 and not r.get("military_access")
                 and not r.get("military_parade")]
        target_n = _clamp(int(len(self.lots) * self.config["wave3_per_building"]),
                          int(self.config["wave3_min"]), int(self.config["wave3_cap"]))
        if not self.included:
            return

        def ok(poly):
            if not all(self.minx + 3 < p[0] < self.maxx - 3 and self.minz + 3 < p[1] < self.maxz - 3 for p in poly):
                return False
            if not all(self.in_urban_cell(p) for p in poly):
                return False
            if not self.area_free(poly):
                return False
            for o in self.lot_index.near(CL.bbox(poly, 2)):
                if CL.poly_poly_dist(poly, o["lot_poly"]) < 0.5:
                    return False
            for o in index.near(CL.bbox(poly, 1)):
                if CL.poly_poly_dist(poly, o["poly"]) < 0.3:
                    return False
            return True

        def size_for(c):
            z = self.zone_of(c)
            if z == "core":
                return rng.choice((4, 5, 4))
            if z == "mid":
                return rng.choice((2, 3))
            return 1

        def add(c, u, w, d, ts, road, side=1):
            # rectangle centred c, u along road
            hw, hd = w / 2, d / 2
            vx, vz = -u[1], u[0]
            poly = [[_r(c[0] - u[0] * hw - vx * hd), _r(c[1] - u[1] * hw - vz * hd)],
                    [_r(c[0] + u[0] * hw - vx * hd), _r(c[1] + u[1] * hw - vz * hd)],
                    [_r(c[0] + u[0] * hw + vx * hd), _r(c[1] + u[1] * hw + vz * hd)],
                    [_r(c[0] - u[0] * hw + vx * hd), _r(c[1] - u[1] * hw + vz * hd)]]
            if not ok(poly):
                return None
            rec = {"poly": poly, "c": c, "u": u, "w": w, "d": d, "ts": ts, "road": road, "side": side}
            parcels.append(rec)
            index.add(rec, CL.bbox(poly))
            return rec

        for r in roads:
            if len(parcels) >= target_n:
                break
            a, b = r["a"], r["b"]
            L = math.dist(a, b)
            if L < 12.0:
                continue
            u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
            hw = r["road_w"] / 2 + r["curb_w"]
            for side in (-1, 1):
                m = (-u[1] * side, u[0] * side)
                t = 1.0
                while t < L - 6 and len(parcels) < target_n:
                    f = (a[0] + u[0] * t + m[0] * hw, a[1] + u[1] * t + m[1] * hw)
                    ts = size_for(f)
                    (wl, wh), (dl, dh) = dims[ts]
                    w, d = _r(rng.uniform(wl, wh)), _r(rng.uniform(dl, dh))
                    c = (f[0] + u[0] * w / 2 + m[0] * (d / 2 + 0.05), f[1] + u[1] * w / 2 + m[1] * (d / 2 + 0.05))
                    p = add(c, u, w, d, ts, r, side) if t + w <= L else None
                    if p is not None:
                        t += w + 0.6
                    else:
                        t += 3.0
        front = list(parcels)
        for p in front:
            if len(parcels) >= target_n:
                break
            side = p["side"]
            u = p["u"]
            m = (-u[1] * side, u[0] * side)
            d2 = p["d"]
            c = (p["c"][0] + m[0] * (p["d"] / 2 + 1.0 + d2 / 2), p["c"][1] + m[1] * (p["d"] / 2 + 1.0 + d2 / 2))
            add(c, u, p["w"], d2, max(1, p["ts"] - 1), p["road"], side)
        out = []
        for k, p in enumerate(parcels):
            u = p["u"]
            side = p["side"]
            n = (u[1] * side, -u[0] * side)
            rot = _r(math.degrees(math.atan2(n[0], n[1])))
            if rot <= -180.0:
                rot = _r(rot + 360.0)
            c = p["c"]
            out.append({"id": f"c{self.seed}_w3_{k:03d}", "center": [_r(c[0]), _r(c[1])],
                        "w": p["w"], "d": p["d"], "rot_y": rot,
                        "district": self.district_legacy(c), "world_district": self.district_at(c) or "",
                        "settlement_id": self.settlement_at(c) or self.target["id"],
                        "target_size": p["ts"], "sector": CL.DISTRICT_SECTOR.get(self.district_legacy(c), "centre"),
                        "road": p["road"]["id"], "polygon": p["poly"]})
        self.wave3 = out
        self.wave3_index = CL.Index()
        for p in out:
            self.wave3_index.add(p, CL.bbox(p["polygon"]))

    # ---- forest and lamps
    def tree_free(self, p):
        x, z = p
        if not (self.minx + 4 < x < self.maxx - 4 and self.minz + 4 < z < self.maxz - 4):
            return False
        if self.is_water_point(p):
            return False
        if self.in_corridor(p, 2.0):
            return False
        if self.military_pad and (S.inside(p, self.military_pad) or CL.point_poly_dist(p, self.military_pad) < 2.0):
            return False
        for o in self.lot_index.near((x - 4, z - 4, x + 4, z + 4)):
            if S.inside(p, o["lot_poly"]) or CL.point_poly_dist(p, o["lot_poly"]) < 2.5:
                return False
        for o in self.wave3_index.near((x - 2, z - 2, x + 2, z + 2)):
            if S.inside(p, o["polygon"]) or CL.point_poly_dist(p, o["polygon"]) < 1.0:
                return False
        for f in self.farm_index.near((x - 2, z - 2, x + 2, z + 2)):
            if S.inside(p, f["polygon"]) or CL.point_poly_dist(p, f["polygon"]) < 1.5:
                return False
        for pl in self.plaza_index.near((x - 1, z - 1, x + 1, z + 1)):
            if S.inside(p, pl["polygon"]):
                return False
        for kind, obj in self.block_index.near((x - 3, z - 3, x + 3, z + 3)):
            if kind == "pier" and (S.inside(p, obj["polygon"]) or CL.point_poly_dist(p, obj["polygon"]) < 2.0):
                return False
            if kind == "wall" and S.point_segment(p, obj["a"], obj["b"]) < 2.0:
                return False
        return True

    def build_forest(self):
        rng = random.Random(f"forest:{self.seed}")
        fcells = [(r, c) for r in range(self.crop_rows) for c in range(self.crop_cols)
                  if self.forest_mask[r][c] and self.water_char[r][c] == "."]
        forest_area_km2 = len(fcells) * self.cell_m * self.cell_m / 1e6
        target = _clamp(int(round(self.crop_area_km2 * self.config["tree_density_target_per_km2"] * 0.45)),
                        int(self.config["tree_min"]), int(self.config["tree_density_cap"]))
        if forest_area_km2 <= 1e-6:
            target = 0
        pts = []
        if target > 0:
            attempts = 0
            while len(pts) < target and attempts < 3:
                attempts += 1
                spacing = max(4.0, math.sqrt(max(forest_area_km2 * 1e6 / max(target, 1), 1.0)) * (0.9 ** (attempts - 1)))
                spacing = min(spacing, 40.0)
                nx = int((self.maxx - self.minx) / spacing) + 1
                nz = int((self.maxz - self.minz) / spacing) + 1
                ph = rng.uniform(0.0, 6.28)
                pts = []
                for j in range(nz):
                    for i in range(nx):
                        x = self.minx + (i + 0.5 + rng.uniform(-0.42, 0.42)) * spacing
                        z = self.minz + (j + 0.5 + rng.uniform(-0.42, 0.42)) * spacing
                        if not self.forest_at((x, z)):
                            continue
                        keep = 0.72 + 0.28 * math.sin(x / 47.0 + ph) * math.cos(z / 39.0 - ph)
                        if rng.random() > keep:
                            continue
                        if self.tree_free((x, z)):
                            pts.append((x, z))
                if len(pts) >= target * 0.8:
                    break
        if not pts:
            # outlying woods may sit outside the crop: keep a sparse tree belt so the forest layer is never empty
            fallback_spacing = max(18.0, math.sqrt((self.maxx - self.minx) * (self.maxz - self.minz) / 320.0))
            x = self.minx + fallback_spacing * 0.5
            while x < self.maxx - 3 and len(pts) < 320:
                z = self.minz + fallback_spacing * 0.5
                while z < self.maxz - 3 and len(pts) < 320:
                    p = (x + rng.uniform(-0.3, 0.3) * fallback_spacing, z + rng.uniform(-0.3, 0.3) * fallback_spacing)
                    if self.tree_free(p) and not self.in_urban_cell(p):
                        pts.append(p)
                    z += fallback_spacing
                x += fallback_spacing
            rng.shuffle(pts)
            pts = sorted(pts[:320])
        if len(pts) > TREE_CAP:
            rng.shuffle(pts)
            pts = sorted(pts[:TREE_CAP])
        trees = []
        for x, z in pts:
            # fringe: near a non-forest cell (within two cells), like the legacy city's fringe bonus
            c, r = self._cell_of_local((x, z))
            fringe = False
            for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0), (0, 2), (0, -2)):
                cc, rr = c - self.crop_c0 + dc, r - self.crop_r0 + dr
                if not (0 <= cc < self.crop_cols and 0 <= rr < self.crop_rows) or not self.forest_mask[rr][cc]:
                    fringe = True
                    break
            w = TREE_FRINGE if fringe else TREE_INNER
            sp = rng.choices(SPECIES, [w[s] for s in SPECIES])[0]
            trees.append({"species": sp, "at": [_r(x), FOREST_Y, _r(z)],
                          "yaw": _r(rng.uniform(0, 360)), "scale": _r(rng.uniform(*_W["tree_scale"]))})
        parks = [pl for pl in self.plazas if pl["kind"] in ("school_yard", "greensward", "military_pad")]
        accents = []
        for pl in parks:
            poly = [tuple(p) for p in pl["polygon"]]
            x0, z0, x1, z1 = CL.bbox(poly)
            want = 8 if pl["kind"] == "school_yard" else (14 if pl["kind"] == "greensward" else 4)
            tries = 0
            got = 0
            while got < want and tries < 300:
                tries += 1
                p = (rng.uniform(x0, x1), rng.uniform(z0, z1))
                if not S.inside(p, poly) or CL.point_poly_dist(p, poly) < 3.0 or self.in_corridor(p, 1.0):
                    continue
                if any(math.dist(p, a[1]) < 6.0 for a in accents):
                    continue
                accents.append((pl["id"], p))
                got += 1
        for pid, (x, z) in accents:
            sp = rng.choice(("oak_broad", "birch_slender", "pine_sapling", "oak_broad"))
            trees.append({"species": sp, "at": [_r(x), PAVEMENT_Y, _r(z)],
                          "yaw": _r(rng.uniform(0, 360)),
                          "scale": _r(rng.uniform(*_W["park_tree_scale"])), "park": pid})
        self.forest = trees

    def build_lamps(self):
        spots = []

        def along(roads_sel, step, both, start=0.0):
            for r in roads_sel:
                a, b = r["a"], r["b"]
                L = math.dist(a, b)
                if L < 8.0:
                    continue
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

        along([r for r in self.roads if r.get("main_street")], _W["lamp_spine_step_m"], True)
        along([r for r in self.roads if r["name"] == "Harbour Blvd"], _W["lamp_blvd_step_m"], True)
        along([r for r in self.roads if r["tier"] in (2, 3) and not r.get("military_access") and not r.get("military_parade")],
              46.0, False, 6.0)
        for pl in self.plazas:
            if pl["kind"] == "greensward":
                poly = [tuple(p) for p in pl["polygon"]]
                c = (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
                for p in poly:
                    v = (c[0] - p[0], c[1] - p[1])
                    n = math.hypot(*v) or 1.0
                    spots.append(((p[0] + v[0] / n * 2.0, p[1] + v[1] / n * 2.0), (v[0] / n, v[1] / n)))
        lamps = []
        for p, d in spots:
            if any(S.inside(p, o["lot_poly"]) for o in self.lot_index.near((p[0] - 1, p[1] - 1, p[0] + 1, p[1] + 1))):
                continue
            if self.is_water_point(p):
                continue
            if any(S.inside(p, f["polygon"]) for f in self.farm_index.near((p[0] - 1, p[1] - 1, p[0] + 1, p[1] + 1))):
                continue
            if any(math.dist(p, (l["at"][0], l["at"][2])) < 8.0 for l in lamps):
                continue
            lamps.append({"at": [_r(p[0]), PAVEMENT_Y, _r(p[1])],
                          "yaw": _r(math.degrees(math.atan2(d[0], d[1])))})
        rng = random.Random(f"lamps:{self.seed}")
        cap = _clamp(int(round(len(self.lots) * self.config["lamp_scale_per_building"])),
                     int(self.config["lamp_cap_min"]), int(self.config["lamp_cap_max"]))
        while len(lamps) > cap:
            lamps.pop(rng.randrange(len(lamps)))
        if self.military_pad is not None:
            gx, gz = self.gate["at"]
            fx, fz = self.gate["facing"]
            for side in (1, -1):
                p = (gx + fx * _W["gate_lamp_out_m"] - fz * side * _W["gate_lamp_side_m"],
                     gz + fz * _W["gate_lamp_out_m"] + fx * side * _W["gate_lamp_side_m"])
                d = (gx + fx * _W["gate_lamp_out_m"] - p[0], gz + fz * _W["gate_lamp_out_m"] - p[1])
                if not self.is_water_point(p) and not any(S.inside(p, o["lot_poly"]) for o in self.lot_index.near(
                        (p[0] - 1, p[1] - 1, p[0] + 1, p[1] + 1))):
                    lamps.append({"at": [_r(p[0]), PAVEMENT_Y, _r(p[1])],
                                  "yaw": _r(math.degrees(math.atan2(d[0], d[1])))})
        self.lamps = lamps

    # ---- P031 cover and clutter in the schema place_world_physics.py reads
    def _sites_free(self, p, radius, placed, road=None):
        box = (p[0] - radius, p[1] - radius, p[0] + radius, p[1] + radius)
        for o in self.lot_index.near(_grow_box(box, 1)):
            if S.inside(p, o["lot_poly"]) or CL.point_poly_dist(p, o["lot_poly"]) < radius + 0.5:
                return False
        if self.hits_water([(p[0] - radius, p[1] - radius), (p[0] + radius, p[1] - radius),
                            (p[0] + radius, p[1] + radius), (p[0] - radius, p[1] + radius)], 1.0):
            return False
        for pl in self.plaza_index.near(_grow_box(box, 1)):
            if S.inside(p, pl["polygon"]) or CL.point_poly_dist(p, pl["polygon"]) < radius + 0.4:
                return False
        for kind, obj in self.block_index.near(_grow_box(box, 2)):
            if kind == "wall" and S.point_segment(p, obj["a"], obj["b"]) < radius + 0.6:
                return False
            if kind == "pier" and (S.inside(p, obj["polygon"]) or CL.point_poly_dist(p, obj["polygon"]) < radius + 0.6):
                return False
        for f in self.farm_index.near(_grow_box(box, 1)):
            if S.inside(p, f["polygon"]) or CL.point_poly_dist(p, f["polygon"]) < radius:
                return False
        if road is not None:
            ra, rb = road["a"], road["b"]
            L2 = math.dist(ra, rb) ** 2 or 1.0
            tt = max(0.0, min(1.0, ((p[0] - ra[0]) * (rb[0] - ra[0]) + (p[1] - ra[1]) * (rb[1] - ra[1])) / L2))
            center_p = (ra[0] + (rb[0] - ra[0]) * tt, ra[1] + (rb[1] - ra[1]) * tt)
            da = (rb[0] - ra[0], rb[1] - ra[1])
            la = math.hypot(*da) or 1.0
            da = (da[0] / la, da[1] / la)
            for r in self.roads_near(CL.bbox([p], radius + 16.0)):
                same = (r["id"] == road["id"]
                        or (road.get("world_road") and r.get("world_road") == road.get("world_road"))
                        or (road.get("main_street") and r.get("main_street")))
                if not same:
                    db = (r["b"][0] - r["a"][0], r["b"][1] - r["a"][1])
                    lb = math.hypot(*db) or 1.0
                    dot = abs((da[0] * db[0] + da[1] * db[1]) / lb)
                    if dot > 0.94 and S.point_segment(center_p, r["a"], r["b"]) < 1.0:
                        same = True
                if not same and S.point_segment(p, r["a"], r["b"]) < r["road_w"] / 2 + r["curb_w"] + radius + 3.0:
                    return False
        if math.dist(p, (self.spawn["at"][0], self.spawn["at"][2])) < SPAWN_KEEP:
            return False
        return all(math.dist(p, q["_p"]) >= radius + q["_r"] for q in placed)

    def _add_site(self, placed, model, p, direction, y, radius, site):
        item = {"model": model, "at": [_r(p[0]), _r(y), _r(p[1])],
                "dir": [_r(direction[0]), _r(direction[1])], "site": site}
        placed.append({**item, "_p": p, "_r": radius})
        return item

    def build_world_cover(self, buildings):
        rng = random.Random(f"worldphys:{self.seed}")
        placed = []

        def along_poly(roads_sel, step, start):
            for r in roads_sel:
                a, b = r["a"], r["b"]
                L = math.dist(a, b)
                if L < start + 4:
                    continue
                u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
                t = start
                while t <= L - 4.0:
                    yield r, (a[0] + u[0] * t, a[1] + u[1] * t), u
                    t += step

        # main street: wrecks, dumpsters, barriers alternating sides
        cycle = ["sedan_wreck", "dumpster_closed", "pickup_wreck", "jersey_barrier",
                 "sedan_wreck", "dumpster_open", "pickup_wreck"]
        spine = [r for r in self.roads if r.get("main_street")]
        for k, (r, p, u) in enumerate(along_poly(spine, _W["spine_cover_step_m"], _W["spine_cover_start_m"])):
            if not self.in_urban_cell(p):
                continue
            model = cycle[k % len(cycle)]
            side = 1 if k % 2 == 0 else -1
            hw = r["road_w"] / 2
            if model.startswith("dumpster"):
                lat, jitter, site = side * (hw - 0.2), 6.0, "main_spine"
            elif model == "jersey_barrier":
                lat, jitter, site = side * (hw - 1.1), 3.0, "main_spine"
            else:
                lat, jitter, site = side * (hw - 2.4), 14.0, "main_spine"
            q = (p[0] - u[1] * lat, p[1] + u[0] * lat)
            w, ln = COVER_SIZE[model]
            rad = max(w, ln) * 0.5
            ang = math.radians(rng.uniform(-jitter, jitter))
            c, sn = math.cos(ang), math.sin(ang)
            d = (u[0] * c - u[1] * sn, u[0] * sn + u[1] * c)
            if self._sites_free(q, rad, placed, road=r):
                self._add_site(placed, model, q, d, ROAD_Y if abs(lat) < hw else PAVEMENT_Y, rad, site)

        # harbour: containers and dumpsters on tier <= 3 roads touching harbour cells
        for k, (r, p, u) in enumerate(along_poly([r for r in self.roads if r["tier"] in (2, 3)][:8],
                                                 58.0, 18.0)):
            if not self.in_urban_cell(p):
                continue
            model = ("shipping_container", "dumpster_closed", "sedan_wreck", "pickup_wreck")[k % 4]
            lat = (1 if k % 2 == 0 else -1) * (r["road_w"] / 2 - 1.8)
            q = (p[0] - u[1] * lat, p[1] + u[0] * lat)
            w, ln = COVER_SIZE[model]
            rad = max(w, ln) * 0.5
            if self._sites_free(q, rad, placed, road=r):
                self._add_site(placed, model, q, u, ROAD_Y, rad, "street_cover")

        # police roadblocks in front of each police station
        for b in buildings:
            if b.get("provision", {}).get("role") != "police":
                continue
            r = next((q for q in self.roads if q["id"] == b["road"]), None)
            door = next((d for d in b["doors"] if d["front"]), None)
            if r is None or door is None:
                continue
            a, c = r["a"], r["b"]
            L = math.dist(a, c)
            if L < 4:
                continue
            u = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
            dp = (door["at"][0], door["at"][2])
            t0 = (dp[0] - a[0]) * u[0] + (dp[1] - a[1]) * u[1]
            hw = r["road_w"] / 2
            n_bar = int((r["road_w"] - 2.8) // 3.2)
            for dt in (16.0, -16.0, 24.0, -24.0, 32.0, -32.0):
                t = min(max(t0 + dt, 3.0), L - 3.0)
                centre = (a[0] + u[0] * t, a[1] + u[1] * t)
                cross = [(centre, -hw + 1.6 + 3.2 * i) for i in range(max(n_bar, 1))]
                ok = True
                for cp, lat in cross:
                    q = (cp[0] - u[1] * lat, cp[1] + u[0] * lat)
                    if not self._sites_free(q, 1.6, placed, road=r):
                        ok = False
                        break
                if ok:
                    for cp, lat in cross:
                        q = (cp[0] - u[1] * lat, cp[1] + u[0] * lat)
                        self._add_site(placed, "jersey_barrier", q, (-u[1], u[0]), ROAD_Y, 1.6, "police_roadblock")
                    behind = (centre[0] + u[0] * 5.0, centre[1] + u[1] * 5.0)
                    wreck = (behind[0] - u[1] * (hw - 1.6), behind[1] + u[0] * (hw - 1.6))
                    if self._sites_free(wreck, 2.8, placed, road=r):
                        c2, s2 = math.cos(math.radians(35)), math.sin(math.radians(35))
                        self._add_site(placed, "sedan_wreck", wreck,
                                       (u[0] * c2 - u[1] * s2, u[0] * s2 + u[1] * c2), ROAD_Y, 2.8, "police_roadblock")
                    break

        # military gate sandbags and chicane
        if self.military_pad is not None:
            gx, gz = self.gate["at"]
            fx, fz = self.gate["facing"]
            gl = (-fz, fx)
            half = self.gate["w"] / 2.0

            def out_pt(d_out, d_side):
                return (gx + fx * d_out + gl[0] * d_side, gz + fz * d_out + gl[1] * d_side)

            for side in (1, -1):
                for off in (half + 1.4, half + 4.6):
                    q = out_pt(1.9, side * off)
                    if self._sites_free(q, 1.6, placed):
                        self._add_site(placed, "sandbag_wall", q, gl, PAVEMENT_Y, 1.6, "military_gate")
            for d_out, d_side in ((9.0, 2.35), (9.0, -2.35), (12.4, 2.35), (12.4, -2.35)):
                q = out_pt(d_out, d_side)
                if self._sites_free(q, 1.6, placed):
                    self._add_site(placed, "jersey_barrier", q, (-fx, -fz), ROAD_Y, 1.6, "military_gate")
            for model, d_out, d_side, turn, y in (("pickup_wreck", 19.0, 5.2, 28.0, PAVEMENT_Y),
                                                  ("shipping_container", 6.5, -14.0, 0.0, FOREST_Y),
                                                  ("sedan_wreck", 27.0, -3.4, -20.0, ROAD_Y)):
                q = out_pt(d_out, d_side)
                ang = math.radians(turn)
                base = (-fx, -fz)
                d = (base[0] * math.cos(ang) - base[1] * math.sin(ang),
                     base[0] * math.sin(ang) + base[1] * math.cos(ang)) if turn else (gl if model == "shipping_container" else base)
                w, ln = COVER_SIZE[model]
                rad = max(w, ln) * 0.5
                if self._sites_free(q, rad, placed):
                    self._add_site(placed, model, q, d, y, rad, "military_gate")

        cover = [{k: v for k, v in it.items() if not k.startswith("_")} for it in placed]

        # clutter: alleys and back rooms (legacy clutter weights)
        clutter = []
        kinds = [k for k, _ in CLUTTER_KINDS]
        weights = [w for _, w in CLUTTER_KINDS]
        for b in buildings:
            if b["zone"] == "border" and not b.get("provision") and rng.random() < 0.4:
                continue
            fp = [tuple(p) for p in b["footprint"]]
            lot = [tuple(p) for p in b["lot"]]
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
                if not S.inside(p, lot) or S.inside(p, fp) or min(
                        S.point_segment(p, e0, e1) for e0, e1 in S.edges_of(fp)) < 0.45:
                    continue
                if any(math.dist(p, q["at"][::2]) < 0.8 for q in clutter):
                    continue
                kind = rng.choices(kinds, weights)[0]
                clutter.append({"kind": kind, "at": [_r(p[0]), PAVEMENT_Y, _r(p[1])],
                                "yaw": _r(rng.uniform(0, 360)), "where": "alley", "building": b["id"]})
                got += 1
            try:
                tpl = CL._templates(self, b["archetype"])
            except Exception:
                tpl = {"rooms": []}
            s = b["spec"]
            doors = [(d["at"][0], d["at"][2]) for d in b["world_physics"]["doors"]]
            spots = list(tpl.get("rooms", []))
            rng.shuffle(spots)
            for room in spots[:rng.choice((0, 1, 1, 2))]:
                x0, y0, x1, y1 = room["rect"]
                lx, ly = rng.uniform(x0 + 0.7, x1 - 0.7), rng.uniform(y0 + 0.7, y1 - 0.7)
                at = S.street_point(s, lx, ly, 0.0)
                if any(math.dist((at[0], at[2]), d) < 1.4 for d in doors):
                    continue
                kind = "CardboardBox" if room["kind"] == "storage" else rng.choices(kinds, weights)[0]
                clutter.append({"kind": kind, "at": at, "yaw": _r(rng.uniform(0, 360)),
                                "where": "room", "building": b["id"]})
        return {"cover": cover, "clutter": clutter}

    # ---- export
    def make(self):
        self.build_land_water()
        self.build_farms()
        self.build_world_roads()
        self._promote_main_street()
        self.build_streets()
        self._ensure_main_street()
        self.build_farm_tracks()
        self.build_military()
        self.build_square()
        self.build_lots()
        self.build_wave3()
        self.build_forest()
        self.build_lamps()
        import storefronts
        storefronts.assign(self)
        buildings = [self.building_record(g) for g in self.lots]
        world_physics = self.build_world_cover(buildings)
        # check_door flags for the route walk
        seen = set()
        for b in buildings:
            first = b["archetype"] not in seen
            seen.add(b["archetype"])
            civic = b.get("provision", {}).get("role") in ("hospital", "school", "police", "castle_townhall")
            near_spawn = b["main_street"] and math.dist((b["placed"]["origin"][0], b["placed"]["origin"][2]),
                                                        (self.spawn["at"][0], self.spawn["at"][2])) <= 110.0
            b["check_door"] = bool(first or civic or near_spawn or b is buildings[0])
        # urban polygons = merged settlement cells in the crop, for the generic build_street pad
        urban_mask = [[False] * self.crop_cols for _ in range(self.crop_rows)]
        for (c, r) in sorted(self.cell_owner):
            urban_mask[r - self.crop_r0][c - self.crop_c0] = True
        x0 = self.crop_c0 * self.cell_m - self.ox
        z0 = self.crop_r0 * self.cell_m - self.oz
        cm = self.cell_m
        urban_polygons = []
        for (c0, r0, c1, r1) in _rect_polys(urban_mask):
            ax, az = x0 + c0 * cm, z0 + r0 * cm
            bx, bz = x0 + (c1 + 1) * cm, z0 + (r1 + 1) * cm
            urban_polygons.append([[_r(ax), _r(az)], [_r(bx), _r(az)], [_r(bx), _r(bz)], [_r(ax), _r(bz)]])
        # conservative fallback outline (bbox of target settlement cells)
        scs = [cell % self.cols for cell in self.target["cells"]]
        srs = [cell // self.cols for cell in self.target["cells"]]
        urban_outline = [
            [_r(min(scs) * cm - self.ox), _r(min(srs) * cm - self.oz)],
            [_r((max(scs) + 1) * cm - self.ox), _r(min(srs) * cm - self.oz)],
            [_r((max(scs) + 1) * cm - self.ox), _r((max(srs) + 1) * cm - self.oz)],
            [_r(min(scs) * cm - self.ox), _r((max(srs) + 1) * cm - self.oz)],
        ]
        # legacy surfaces shape + generated extensions
        waters_out = []
        for w in self.waters:
            waters_out.append({"id": w["id"], "kind": w["kind"], "y": w["y"],
                               "polygons": [[[_r(p[0]), _r(p[1])] for p in poly] for poly in w["polygons"]]})
        surfaces = {
            "base": {"min": [_r(self.minx), _r(self.minz)], "max": [_r(self.maxx), _r(self.maxz)], "y": FOREST_Y},
            "roads": self.roads,
            "plazas": self.plazas,
            "water": {"id": "water", "polygon": [[_r(p[0]), _r(p[1])] for p in self.water] if self.water else [],
                      "y": WATER_Y, "polygons": [[[_r(p[0]), _r(p[1])] for p in poly] for poly in self.water_polys],
                      "waters": waters_out},
            "seawalls": [],
            "piers": self.piers,
            "military_walls": self.walls,
            "military_gate": dict(self.gate),
            "farms": self.farms,
            "land_polygons": [[[_r(p[0]), _r(p[1])] for p in poly] for poly in self.land_polygons],
            "waters": waters_out,
            "urban_polygons": urban_polygons,
            "horizon": {"generic": True},
        }
        # metadata for the runtime subsystem and the preview
        settlements_meta = []
        for s in self.included:
            sc = self.world_to_local(s["centre"])
            districts = []
            for d in s.get("districts", []):
                dcells = [cell for cell in d.get("cells", [])
                          if self._in_crop_cell(cell % self.cols, cell // self.cols)]
                if not dcells:
                    continue
                # centre of district cells in local metres
                pts = [((cell % self.cols + 0.5) * cm - self.ox, (cell // self.cols + 0.5) * cm - self.oz)
                       for cell in dcells]
                cx = sum(p[0] for p in pts) / len(pts)
                cz = sum(p[1] for p in pts) / len(pts)
                districts.append({"type": d["type"], "legacy_id": WORLD_TO_LEGACY_DISTRICT.get(d["type"], "centre"),
                                  "centre": [_r(cx), _r(cz)], "cells": len(dcells),
                                  "share_pct": d.get("share_pct", 0.0)})
            settlements_meta.append({"id": s["id"], "name": s["name"], "type": s["type"],
                                     "centre": [_r(sc[0]), _r(sc[1])],
                                     "area_km2": s.get("area_km2"), "radius_m": s.get("radius_m"),
                                     "is_largest": bool(s.get("is_largest")),
                                     "districts": districts})
        pois_meta = []
        for p in self.world.get("pois", []):
            lx, lz = self.world_to_local(p["at"])
            if self.minx <= lx <= self.maxx and self.minz <= lz <= self.maxz:
                pois_meta.append({"id": p.get("id"), "type": p.get("type"), "label": p.get("label"),
                                  "name": p.get("name"), "at": [_r(lx), _r(lz)],
                                  "settlement_id": p.get("settlement_id")})
        world_meta = {
            "region_name": self.world.get("region_name"),
            "world_seed": self.world.get("seed", self.seed),
            "target_settlement": self.target["id"],
            "target_name": self.target["name"],
            "target_type": self.target["type"],
            "scope": "region" if self.scope == "world" else "settlement_with_hinterland",
            "crop_world_m": [[_r(self.minx + self.ox), _r(self.minz + self.oz)],
                             [_r(self.maxx + self.ox), _r(self.maxz + self.oz)]],
            "local_origin_world": [_r(self.ox), _r(self.oz)],
            "settlements": settlements_meta,
            "pois": pois_meta,
            "terrain": {"heights": "flattened; world_roll height grid kept in world seed metadata",
                        "max_height_m": self.world.get("terrain", {}).get("max_height_m")},
            "gaps": self.gaps,
            "notes": self.notes,
            "weights_provenance": CW.trace()["provenance"],
            "generator": "tools/P242_City_WaveFour/world/city_gen.py",
        }
        # farms/farm_regions for legacy readers
        farm_regions = {f["id"]: f["polygon"] for f in self.farms}
        sc = self.world_to_local(self.target["centre"])
        result = {
            "layout_type": "city", "name": self.target["name"], "seed": self.seed,
            "generated_by": "tools/P242_City_WaveFour/world/city_gen.py",
            "source_world_seed": self.world.get("seed", self.seed),
            "source_region": self.world.get("region_name"),
            "target_settlement": self.target["id"],
            "scale_m_per_px": CL.SCALE, "origin_px": list(CL.ORIGIN_PX),
            "axes": "Y up, x east, z south; a glb is placed at placed.origin turned placed.rot_y degrees about Y",
            "floor_y": FLOOR_Y, "pavement_y": PAVEMENT_Y, "road_y": ROAD_Y,
            "road_half": ROAD_HALF, "front_x": FRONT_X,
            "spawn": self.spawn,
            "archetypes": self.archetypes,
            "archetype_roles": self.roles,
            "surfaces": surfaces,
            "buildings": buildings,
            "world_physics": world_physics,
            "wave3_lots": self.wave3,
            "forest": self.forest,
            "lamps": self.lamps,
            "ground_water": {"min_m": [_r(sc[0] - 120.0), _r(sc[1] - 160.0)],
                             "max_m": [_r(sc[0] + 120.0), _r(sc[1] + 160.0)], "cell_cm": 50.0},
            "rain_cover": {"min_m": [_r(self.minx), _r(self.minz)], "max_m": [_r(self.maxx), _r(self.maxz)]},
            "urban_outline": urban_outline,
            "urban_polygons": urban_polygons,
            "farm_regions": farm_regions,
            "farm_region_polygons": [f["polygon"] for f in self.farms],
            "city_gen": world_meta,
        }
        import barricades
        result["barricades"] = barricades.build_barricades_for_city(result, existing=result["world_physics"])
        return result


# ------------------------------------------------------------------ legacy passthrough
def legacy_city(seed):
    return CL.make_city(seed)


# ------------------------------------------------------------------ checks
def check_city(js, world=None, rules=None):
    """Structural and geometric checks on a generated city dict. -> [failure strings]."""
    bad = []
    if js.get("layout_type") != "city":
        bad.append("layout_type is not city")
    for key in ("seed", "archetypes", "surfaces", "buildings", "wave3_lots", "forest", "lamps",
                "ground_water", "rain_cover", "world_physics", "spawn"):
        if key not in js:
            bad.append(f"missing key {key}")
    surf = js.get("surfaces", {})
    for key in ("base", "roads", "plazas", "water", "farms", "land_polygons", "waters", "urban_polygons"):
        if key not in surf:
            bad.append(f"missing surfaces.{key}")
    bs = js.get("buildings", [])
    if len(bs) < 20:
        bad.append(f"only {len(bs)} buildings")
    if len(bs) > int(GEN_PARAMS["total_building_cap"]) + 25:
        bad.append(f"{len(bs)} buildings exceeds cap")
    arch_ids = {a["id"] for a in js.get("archetypes", [])}
    ids = [b["id"] for b in bs]
    if len(ids) != len(set(ids)):
        bad.append("building ids repeat")
    for b in bs:
        if b.get("archetype") not in arch_ids:
            bad.append(f"{b.get('id')}: unknown archetype")
        if b.get("glb") != f"{b.get('archetype')}.glb":
            bad.append(f"{b.get('id')}: glb mismatch")
        if "placed" not in b or len(b.get("lot", [])) != 4:
            bad.append(f"{b.get('id')}: no placement/lot")
        if "world_physics" not in b or not b["world_physics"].get("doors"):
            bad.append(f"{b.get('id')}: no doors in world_physics")
        if not any(d.get("front") for d in b.get("doors", [])):
            bad.append(f"{b.get('id')}: no front door")
    # archetypes used
    used = {b.get("archetype") for b in bs}
    missing = sorted(arch_ids - used)
    if missing:
        bad.append(f"archetypes never placed: {missing}")
    # spawn on dry ground
    sx, sy, sz = js["spawn"]["at"]
    # geometry: lots clear of roads, water, each other
    roads = surf.get("roads", [])
    rindex = CL.Index(40.0)
    for r in roads:
        rindex.add(r, CL.bbox([r["a"], r["b"]], r["road_w"] / 2 + r["curb_w"]))
    water_polys = []
    if surf.get("waters"):
        water_polys = [p for w in surf["waters"] for p in w.get("polygons", [])]
    elif surf.get("water", {}).get("polygons"):
        water_polys = list(surf["water"]["polygons"])
    elif surf.get("water", {}).get("polygon"):
        water_polys = [surf["water"]["polygon"]]
    windex = CL.Index(50.0)
    for p in water_polys:
        windex.add(p, CL.bbox(p))
    lot_index = CL.Index(40.0)
    for b in bs:
        lot = [tuple(p) for p in b["lot"]]
        fp = [tuple(p) for p in b["footprint"]]
        if not all(math.isfinite(c) for p in lot for c in p):
            bad.append(f"{b['id']}: non-finite lot")
            continue
        for r in rindex.near(CL.bbox(lot, 10)):
            if CL.poly_seg_dist(lot, r["a"], r["b"]) < r["road_w"] / 2 + r["curb_w"] - 0.05:
                bad.append(f"{b['id']}: lot in corridor of {r['id']}")
                break
        if any(CL.poly_poly_dist(lot, wp) < 0.5 for wp in windex.near(CL.bbox(lot, 2))):
            bad.append(f"{b['id']}: lot in water")
        for o in lot_index.near(CL.bbox(lot, 2)):
            if CL.overlaps(lot, o["lot"]):
                bad.append(f"{b['id']} and {o['id']}: lots overlap")
                break
            if CL.poly_poly_dist(fp, o["footprint"]) < S.MIN_GAP - 1e-6:
                bad.append(f"{b['id']} and {o['id']}: footprints too close")
                break
        lot_index.add({"id": b["id"], "lot": lot, "footprint": fp}, CL.bbox(lot))
    # door reach and clear (front door opens onto road corridor or plaza)
    plaza_index = CL.Index(40.0)
    for pl in surf.get("plazas", []):
        plaza_index.add(pl, CL.bbox(pl["polygon"]))
    for b in bs:
        for d in b.get("doors", []):
            if not d.get("front"):
                continue
            p = (d["at"][0], d["at"][2])
            n = d["normal"]
            ok = False
            s = 0.25
            while s <= 14.0:
                q = (p[0] + n[0] * s, p[1] + n[1] * s)
                if any(S.point_segment(q, r["a"], r["b"]) <= r["road_w"] / 2 + r["curb_w"] for r in rindex.near((q[0], q[1], q[0], q[1]))):
                    ok = True
                    break
                if any(S.inside(q, pl["polygon"]) for pl in plaza_index.near((q[0], q[1], q[0], q[1]))):
                    ok = True
                    break
                s += 0.25
            if not ok:
                bad.append(f"{b['id']}: front door reaches no road or plaza")
                break
        if len(bad) > 40:
            break
    # forest out of water/roads/lots/farms
    farm_index = CL.Index(40.0)
    for f in surf.get("farms", []):
        farm_index.add(f, CL.bbox(f["polygon"]))
    for t in js.get("forest", []):
        x, _, z = t["at"]
        p = (x, z)
        if t.get("species") not in SPECIES:
            bad.append(f"forest: unknown species {t.get('species')}")
            break
        if any(S.point_segment(p, r["a"], r["b"]) < r["road_w"] / 2 + r["curb_w"] for r in rindex.near((x, z, x, z))):
            bad.append(f"tree in road at {p}")
            break
        if any(S.inside(p, b["lot"]) for b in bs if CL.boxes_meet(CL.bbox(b["lot"]), (x, z, x, z))):
            bad.append(f"tree in lot at {p}")
            break
        if any(S.inside(p, f["polygon"]) for f in farm_index.near((x, z, x, z))):
            bad.append(f"tree in farm at {p}")
            break
        if any(S.inside(p, wp) for wp in windex.near((x, z, x, z))):
            bad.append(f"tree in water at {p}")
            break
    # lamps
    if not js.get("lamps"):
        bad.append("no lamps")
    # wave3 parcels clear of lots/roads/water
    w3_index = CL.Index(40.0)
    for p in js.get("wave3_lots", []):
        poly = [tuple(q) for q in p["polygon"]]
        for b in bs:
            if CL.boxes_meet(CL.bbox(b["lot"]), CL.bbox(poly)) and CL.overlaps(poly, b["lot"]):
                bad.append(f"{p['id']}: wave3 parcel on {b['id']}")
                break
        for r in rindex.near(CL.bbox(poly, 2)):
            if CL.poly_seg_dist(poly, r["a"], r["b"]) < r["road_w"] / 2 + r["curb_w"] - 0.05:
                bad.append(f"{p['id']}: wave3 parcel in {r['id']}")
                break
        for o in w3_index.near(CL.bbox(poly, 1)):
            if CL.overlaps(poly, o["poly"]):
                bad.append(f"{p['id']}: wave3 parcels overlap")
                break
        w3_index.add({"poly": poly, "id": p["id"]}, CL.bbox(poly))
    # height gradient and provisions
    zones = {}
    for b in bs:
        zones.setdefault(b["zone"], []).append(b["height"])
    means = {z: sum(v) / len(v) for z, v in zones.items() if v}
    if any(z not in means for z in ("core", "mid", "border")):
        bad.append(f"missing zone in height gradient: {sorted(means)}")
    elif not (means["core"] >= means["mid"] - 1e-6 and means["mid"] >= means["border"] - 1e-6):
        bad.append(f"height gradient broken: { {k: round(v, 1) for k, v in means.items()} }")
    # buildings[0] near spawn and on main street
    if bs:
        b0 = bs[0]
        if not b0.get("main_street"):
            bad.append("buildings[0] is not on main street")
        d = math.dist((b0["placed"]["origin"][0], b0["placed"]["origin"][2]), (sx, sz))
        if d > 80.0:
            bad.append(f"buildings[0] is {d:.1f} m from spawn")
    # world_physics top level
    wp = js.get("world_physics", {})
    if not isinstance(wp.get("cover"), list) or not isinstance(wp.get("clutter"), list):
        bad.append("world_physics missing cover/clutter arrays")
    # provenance
    cg = js.get("city_gen", {})
    if not cg.get("weights_provenance"):
        bad.append("city_gen weights provenance missing")
    return bad


def summary(js):
    bs = js["buildings"]
    zones = {}
    for b in bs:
        zones.setdefault(b["zone"], []).append(b["height"])
    mean = {z: sum(v) / len(v) for z, v in zones.items() if v}
    prov = {}
    for b in bs:
        if "provision" in b:
            prov[b["provision"]["role"]] = prov.get(b["provision"]["role"], 0) + 1
    return (f"city seed {js['seed']} ({js.get('name')}, {js.get('source_region')}): "
            f"{len(js['archetypes'])} archetypes, {len(bs)} buildings, {len(js['wave3_lots'])} wave3 lots, "
            f"{len(js['surfaces']['farms'])} farms, {len(js['forest'])} trees, {len(js['lamps'])} lamps, "
            f"{len(js['surfaces']['roads'])} road segments, {len(js['surfaces']['plazas'])} plazas, "
            f"{len(js.get('world_physics', {}).get('cover', []))} cover; provisions {prov}; mean height "
            + ", ".join(f"{z} {mean[z]:.1f} m ({len(zones[z])})" for z in ("core", "mid", "border") if z in mean)
            + (f"; gaps {len(js['city_gen'].get('gaps', []))}" if js.get("city_gen", {}).get("gaps") else ""))


def make_city(seed, rules_path=None, world=None, settlement=None, config=None, scope="settlement"):
    rules_path = Path(rules_path or (HERE / "world_rules.json"))
    rules = json.loads(rules_path.read_text(encoding="utf-8"))
    if world is None:
        world = WR.roll_world(seed, rules)
    return RollCity(world, rules, seed, settlement_selector=settlement, config=config, scope=scope).make()


def parse_seeds(spec):
    seeds = []
    for part in str(spec).split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            lo, hi = int(a), int(b)
            step = 1 if hi >= lo else -1
            seq = range(lo, hi + step, step)
        else:
            seq = [int(part)]
        for s in seq:
            if s not in seeds:
                seeds.append(s)
    return seeds


def main(argv=None):
    ap = argparse.ArgumentParser(description="Full city generator from the Muse world roll")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--seeds", default=None, help="e.g. 1-10 or 1,3,5")
    ap.add_argument("--rules", default=str(HERE / "world_rules.json"))
    ap.add_argument("--world", default=None, help="pre-rolled world_<seed>.json instead of rolling")
    ap.add_argument("--settlement", default=None, help="settlement id or name (default: largest)")
    ap.add_argument("--scope", choices=("settlement", "world"), default="settlement",
                    help="settlement: largest settlement + hinterland crop; world: the whole 8x8 km region")
    ap.add_argument("--write", default=None, help="write city.json here (single seed)")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--legacy", action="store_true", help="emit legacy Barkhead city_layout city instead")
    ap.add_argument("--trace-weights", action="store_true")
    a = ap.parse_args(argv)
    if a.trace_weights:
        print(json.dumps(CW.trace(a.rules), indent=1, ensure_ascii=True))
        return 0
    seeds = parse_seeds(a.seeds) if a.seeds else [a.seed]
    rules = json.loads(Path(a.rules).read_text(encoding="utf-8"))
    failures = 0
    if a.legacy:
        for seed in seeds:
            js = legacy_city(seed)
            print(summary(js))
            if a.write and len(seeds) == 1:
                Path(a.write).write_text(json.dumps(js, indent=1), encoding="utf-8")
                print("wrote", a.write)
        return 0
    for seed in seeds:
        try:
            if a.world:
                world = json.loads(Path(a.world).read_text(encoding="utf-8"))
            else:
                world = WR.roll_world(seed, rules)
            if a.check:
                wfail = WR.check_world(world, rules)
                for f in wfail:
                    print(f"WORLD FAIL seed {seed}: {f}")
                js = RollCity(world, rules, seed, settlement_selector=a.settlement, scope=a.scope).make()
            else:
                js = make_city(seed, a.rules, world=world, settlement=a.settlement, scope=a.scope)
        except Exception as exc:
            failures += 1
            print(f"seed {seed}: ERROR {exc!r}")
            continue
        print(summary(js))
        for g in js.get("city_gen", {}).get("gaps", []):
            print("  gap:", g)
        for n in js.get("city_gen", {}).get("notes", []):
            print("  note:", n)
        if a.check:
            bad = check_city(js, world, rules)
            for b in bad:
                print(f"seed {seed}: CHECK FAIL: {b}")
            failures += 1 if bad else 0
            if not bad:
                print(f"seed {seed}: check OK")
        if a.write and len(seeds) == 1:
            path = Path(a.write)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(js, indent=1), encoding="utf-8")
            print("wrote", path)
    if len(seeds) > 1:
        print(f"{len(seeds) - failures} of {len(seeds)} cities pass")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
