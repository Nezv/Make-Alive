"""S008 · windows and doors (library/references/buildings_contract.md).

plan_openings(spec) -> list[dict]      every hole in the outer wall (plain Python)
build_opening(opening, spec, coll)     frame, sill, lintel, bars, glass, door leaf (Blender)
opening_parts(opening, spec) -> Mesh   the same geometry as plain data, in the opening's own space
opening_bounds(opening)                the wall area an opening and its trim cover: (u0, u1, z0, z1)
passage_width(mesh, opening)           the widest clear way through a door, for the checks
inward_reach(opening, spec)            how far open leaves and recesses stand into the rooms

Opening space: x along the wall from the opening's left side (seen from outside), y into the building
(0 = the wall's outer face, wall_t = its inner face), z up from the opening's bottom.
Only build_opening imports bpy.
"""
import math
import random

import tall

SLAB = 0.30          # the floor slab's zone under the next floor level: no hole reaches into it
CORNER = 0.60        # no hole closer than this to a corner
EDGE_TRIM = 0.10     # trim (shutters, surrounds) stays this far from a corner
GAP = 0.05           # clear wall between the trim of two openings
# P340: facade slot language after the runtime's slot -> role mapping (MACityStreetFurniture.cpp, SfRoleOf):
#   wall_alt -> the LIGHT accent (painted joinery, pale stone trim, sills, lintels, cornices)
#   trim     -> the DARK matte accent (friezes, fascias, shadow bands, thresholds)
#   ground   -> neutral weathered stone / concrete (plinths, steps)
#   metal    -> black steel (railings, bars, curtain-wall mullions, louvres)
#   roof     -> dark slate / roofing (decks, hoods, tile)
LIGHT = "wall_alt"
DARK = "trim"
STONE = "ground"
STEEL = "metal"
CORE_CLEAR = 1.00    # a stair core closer than this behind the inner wall face blanks the wall there
CORE_PAD = 0.20      # and this much wider than the core on each side

# ------------------------------------------------------------------------------------------ families

# w and h are ranges; sill is above the floor; trim = (side, below, above) of the geometry outside the hole.
WINDOWS = {
    "sash_1x1":   dict(w=(0.85, 1.20), h=(1.45, 1.80), sill=0.80, trim=(0.12, 0.07, 0.20), pier=0.45),
    "sash_2x2":   dict(w=(0.80, 1.15), h=(1.55, 1.85), sill=0.75, trim=(0.17, 0.13, 0.30), pier=0.50),
    "casement":   dict(w=(0.95, 1.50), h=(1.25, 1.55), sill=0.90, trim=(0.09, 0.07, 0.11), pier=0.45),
    "arched":     dict(w=(0.80, 1.20), h=(1.60, 1.95), sill=0.65, trim=(0.17, 0.07, 0.22), pier=0.50),
    "segmental":  dict(w=(0.90, 1.25), h=(1.55, 1.85), sill=0.75, trim=(0.19, 0.07, 0.28), pier=0.55),
    "pivot":      dict(w=(1.20, 1.90), h=(1.30, 1.60), sill=0.85, trim=(0.07, 0.07, 0.07), pier=0.60),
    "ribbon":     dict(w=(1.50, 6.00), h=(1.15, 1.40), sill=0.95, trim=(0.04, 0.08, 0.08), pier=0.14),
    "curtain":    dict(w=(0.80, 1.90), h=(2.20, 4.40), sill=0.05, trim=(0.02, 0.00, 0.00), pier=0.10),
    "shuttered":  dict(w=(0.75, 1.10), h=(1.35, 1.65), sill=0.85, trim=(None, 0.07, 0.17), pier=0.45),
    "barred":     dict(w=(0.80, 1.20), h=(1.00, 1.35), sill=1.10, trim=(0.09, 0.07, 0.17), pier=0.50),
    "industrial_grid": dict(w=(1.50, 3.20), h=(1.60, 2.30), sill=0.65, trim=(0.10, 0.09, 0.22), pier=0.55),
    "bathroom":   dict(w=(0.55, 0.70), h=(0.55, 0.70), sill=1.50, trim=(0.07, 0.07, 0.11), pier=0.40),
    # not counted among the twelve: the shop display pane and the louvred vent
    "tower_pane": dict(w=(0.50, 6.00), h=(1.00, 4.00), sill=0.85, trim=(0.00, 0.00, 0.00), pier=0.10),   # P370: tall.py
    "display":    dict(w=(0.80, 3.60), h=(1.80, 2.40), sill=0.45, trim=(0.07, 0.45, 0.11), pier=0.30),
    "vent_louvre": dict(w=(0.55, 0.90), h=(0.35, 0.50), sill=2.00, trim=(0.06, 0.07, 0.09), pier=0.40),
}

DOORS = {  # S106: door and balcony_door widths +12% (SPECS 6.15)
    "panel_single":  dict(kind="door", w=(1.40, 1.50), h=(2.25, 2.65), trim=(0.21, 0.0, 0.31)),
    "panel_double":    dict(kind="door", w=(1.80, 2.25), h=(2.25, 2.70), trim=(0.23, 0.0, 0.46)),
    "shop_glazed":    dict(kind="door", w=(1.40, 1.70), h=(2.25, 2.65), trim=(0.08, 0.0, 0.15)),
    "service":   dict(kind="door", w=(1.40, 1.45), h=(2.25, 2.35), trim=(0.09, 0.0, 0.26)),
    "stoop":     dict(kind="door", w=(1.90, 2.05), h=(2.30, 2.50), trim=(0.21, 0.0, 0.36)),
    "recessed_steps": dict(kind="door", w=(2.25, 2.70), h=(2.45, 3.00), trim=(0.16, 0.0, 0.17)),
    "portal":   dict(kind="door", w=(1.75, 2.15), h=(2.40, 2.95), trim=(0.31, 0.0, 0.42)),
    "lobby":    dict(kind="door", w=(2.70, 4.05), h=(2.45, 3.20), trim=(0.16, 0.0, 0.20)),
    "shopfront_transom":   dict(kind="shopfront", w=(2.20, 4.40), h=(2.40, 3.20), trim=(0.11, 0.0, 0.37)),
    "roll_shutter":   dict(kind="garage", w=(1.80, 3.40), h=(2.45, 2.90), trim=(0.03, 0.0, 0.05)),
    "garage":         dict(kind="garage", w=(2.50, 3.00), h=(2.40, 2.65), trim=(0.13, 0.0, 0.21)),
    "french": dict(kind="balcony_door", w=(1.70, 2.15), h=(2.22, 2.55), trim=(0.11, 0.0, 0.17)),
}

FAMILIES = {**WINDOWS, **DOORS}
WINDOW_FAMILIES = [f for f in WINDOWS if f not in ("display", "vent_louvre", "tower_pane")]
DOOR_FAMILIES = list(DOORS)


def kind_of(style: str) -> str:
    if style in DOORS:
        return DOORS[style]["kind"]
    return "vent" if style == "vent_louvre" else "window"


def trim_of(style: str, w: float, sill: float = 0.0) -> tuple[float, float, float]:
    """(side, below, above) reach of an opening's trim beyond its hole."""
    side, below, above = FAMILIES.get(style, {}).get("trim", (0.1, 0.1, 0.2))
    if style == "shuttered":
        side = w / 2 + 0.03
    if style == "display":
        below = min(sill, below)
    return side, below, above


def opening_bounds(o: dict) -> tuple[float, float, float, float]:
    """(u0, u1, z0, z1): the wall area the opening and its trim cover, z above the floor's level."""
    side, below, above = trim_of(o["style"], o["w"], o["sill"])
    return o["u"] - side, o["u"] + o["w"] + side, o["sill"] - below, o["sill"] + o["h"] + above


# ------------------------------------------------------------------------------------------ geometry

def floor_base(spec: dict, floor: int) -> float:
    return 0.0 if floor == 0 else spec["ground_h"] + (floor - 1) * spec["floor_h"]


def floor_height(spec: dict, floor: int) -> float:
    return spec["ground_h"] if floor == 0 else spec["floor_h"]


def edge_count(spec: dict) -> int:
    return len(spec["footprint"])


def edge_frame(spec: dict, e: int):
    """Start point, direction, inward normal and length of edge e."""
    pts = spec["footprint"]
    a, b = pts[e], pts[(e + 1) % len(pts)]
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    d = (dx / length, dy / length)
    return (a[0], a[1]), d, (-d[1], d[0]), length


def core_blocks(spec: dict, e: int) -> list[tuple[float, float]]:
    """Stretches of edge e (in u) where the stair core stands right behind the wall."""
    core = spec.get("core")
    if not core:
        return []
    a, d, n, length = edge_frame(spec, e)
    corners = [(core["x"] + i * core["w"], core["y"] + j * core["d"]) for i in (0, 1) for j in (0, 1)]
    s = [(x - a[0]) * d[0] + (y - a[1]) * d[1] for x, y in corners]
    t = [(x - a[0]) * n[0] + (y - a[1]) * n[1] for x, y in corners]
    if max(t) <= 0 or max(s) <= 0 or min(s) >= length:
        return []
    if min(t) < -0.1 or min(t) >= spec.get("wall_t", 0.3) + CORE_CLEAR:
        return []
    return [(min(s) - CORE_PAD, max(s) + CORE_PAD)]


def _outside_room(spec: dict, e: int) -> float:
    """How far it is from the middle of edge e, straight out, to the lot's boundary."""
    lot = spec.get("lot")
    if not lot:
        return 0.0
    a, d, n, length = edge_frame(spec, e)
    px, py = a[0] + d[0] * length / 2, a[1] + d[1] * length / 2
    out = (-n[0], -n[1])
    reach = []
    for p, v, hi in ((px, out[0], lot["w"]), (py, out[1], lot["d"])):
        if v > 1e-6:
            reach.append((hi - p) / v)
        elif v < -1e-6:
            reach.append(p / -v)
    return min(reach) if reach else 0.0


# ------------------------------------------------------------------------------------------ planning

class _Wall:
    def __init__(self, spec, e):
        self.spec, self.e = spec, e
        self.length = edge_frame(spec, e)[3]
        self.blocks = core_blocks(spec, e)
        self.taken: dict[int, list[tuple[float, float]]] = {}

    def try_place(self, floor, u, w, sill, h, style):
        """The opening dict if it fits here, else None."""
        u, w, sill, h = round(u, 3), round(w, 3), round(sill, 3), round(h, 3)
        side, below, above = trim_of(style, w, sill)
        height = floor_height(self.spec, floor)
        if u < CORNER - 1e-6 or u + w > self.length - CORNER + 1e-6:
            return None
        if sill < 0 or sill + h > height - SLAB + 1e-6 or sill + h + above > height - 0.01 + 1e-6:
            return None
        if sill - below < -1e-6:
            return None
        x0, x1 = u - side, u + w + side
        if x0 < EDGE_TRIM - 1e-6 or x1 > self.length - EDGE_TRIM + 1e-6:
            return None
        if any(u < b1 - 1e-6 and u + w > b0 + 1e-6 for b0, b1 in self.blocks):
            return None
        if any(x0 < t1 + GAP - 1e-6 and x1 > t0 - GAP + 1e-6 for t0, t1 in self.taken.get(floor, [])):
            return None
        self.taken.setdefault(floor, []).append((x0, x1))
        return {"kind": kind_of(style), "edge": self.e, "floor": floor, "u": u, "sill": sill,
                "w": w, "h": h, "style": style}

    def free_runs(self, floor, trim=0.12):
        """Stretches [a, b] where a new hole (with `trim` beside it) could still go on this floor."""
        runs = [(CORNER, self.length - CORNER)]
        cuts = list(self.blocks) + [(t0 - GAP - trim, t1 + GAP + trim) for t0, t1 in self.taken.get(floor, [])]
        for c0, c1 in cuts:
            nxt = []
            for a, b in runs:
                if c1 <= a or c0 >= b:
                    nxt.append((a, b))
                    continue
                if c0 > a:
                    nxt.append((a, c0))
                if c1 < b:
                    nxt.append((c1, b))
            runs = nxt
        return sorted(r for r in runs if r[1] - r[0] > 0.4)


def _pick(rng, table):
    """Weighted choice from [(value, weight), ...]."""
    total = sum(w for _, w in table)
    r = rng.random() * total
    for value, w in table:
        r -= w
        if r <= 0:
            return value
    return table[-1][0]


_MAIN = {
    "old_town": [("sash_2x2", 30), ("segmental", 20), ("shuttered", 22), ("arched", 14), ("casement", 8), ("sash_1x1", 8)],
    "centre": [("sash_1x1", 24), ("segmental", 20), ("arched", 14), ("sash_2x2", 14), ("casement", 8), ("pivot", 12), ("ribbon", 8)],
    "modern": [("casement", 26), ("pivot", 28), ("ribbon", 28), ("sash_1x1", 12), ("curtain", 6)],
    "suburb": [("casement", 32), ("sash_1x1", 26), ("shuttered", 24), ("sash_2x2", 12), ("segmental", 6)],
    "industrial": [("industrial_grid", 55), ("barred", 20), ("ribbon", 14), ("pivot", 11)],
}
_ACCENT = {
    "sash_1x1": [("segmental", 40), ("arched", 30), ("sash_2x2", 30)],
    "sash_2x2": [("arched", 40), ("segmental", 40), ("shuttered", 20)],
    "casement": [("arched", 30), ("shuttered", 30), ("pivot", 40)],
    "arched": [("sash_2x2", 40), ("sash_1x1", 35), ("segmental", 25)],
    "segmental": [("sash_1x1", 35), ("sash_2x2", 35), ("arched", 30)],
    "pivot": [("ribbon", 50), ("casement", 30), ("curtain", 20)],
    "ribbon": [("pivot", 50), ("casement", 30), ("curtain", 20)],
    "curtain": [("ribbon", 60), ("pivot", 40)],
    "shuttered": [("sash_2x2", 35), ("arched", 35), ("casement", 30)],
    "barred": [("industrial_grid", 60), ("casement", 40)],
    "industrial_grid": [("barred", 40), ("pivot", 30), ("segmental", 30)],
    "bathroom": [("casement", 100)],
}
_BAY = {"old_town": (1.95, 2.45), "centre": (2.35, 2.95), "modern": (2.9, 3.7),
        "suburb": (2.7, 3.4), "industrial": (3.0, 4.2)}
_SHOP_GROUNDS = ("shopfront", "shutters", "lobby", "arcade", "loading", "garage")


class _Planner:
    def __init__(self, spec):
        self.spec = spec
        # Storefront variants share the original street doors and window locations.
        shell_id = spec.get("id", "").split("__store_", 1)[0]
        rng = self.rng = random.Random(f"openings:{spec.get('seed', 0)}:{shell_id}")
        self.use = spec.get("use", "residential")
        self.sector = spec.get("sector", "centre")
        if self.sector not in _BAY:
            self.sector = "centre"
        self.size = int(spec.get("size", 2))
        self.floors = int(spec.get("floors", 1))
        style = self.style = spec.get("style") or {}
        self.n = edge_count(spec)
        self.walls = [_Wall(spec, e) for e in range(self.n)]
        self.street = [e for e in spec.get("street_edges", [0]) if 0 <= e < self.n] or [0]
        self.front = self.street[0]
        self.out: list[dict] = []
        self.shops = self.use in ("commercial", "mixed")
        self.industrial = self.sector == "industrial"
        self.house = self.use == "residential" and self.size <= 2 and not self.industrial

        def family(key, fallback):
            value = style.get(key)
            return value if value in WINDOW_FAMILIES else fallback

        self.main = family("window", _pick(rng, _MAIN[self.sector]))
        if self.use == "commercial" and self.size >= 5 and "window" not in style:
            self.main = "curtain"
        self.tower = self.main == "curtain"
        self.accent = family("window_accent", _pick(rng, _ACCENT[self.main]))
        # which floors or columns take the second family, so a front has an order to it
        self.scheme = _pick(rng, [("uniform", 28), ("piano", 24), ("attic", 26), ("centre", 12), ("paired", 10)])
        if self.main in ("curtain", "ribbon", "industrial_grid"):    # wide glass: small accents look lost
            self.scheme = _pick(rng, [("uniform", 75), ("centre", 25)]) if self.main == "ribbon" else "uniform"

        # ground, side and back walls: the spec's own families, used often enough to be seen
        self.ground_family = family("window_ground", self.accent) if rng.random() < 0.55 else self.main
        self.side_family = family("window_side", self.main) if rng.random() < 0.45 else self.main
        self.small = family("window_small", "bathroom")
        if self.tower:
            self.side_family = "curtain"

        base = style.get("base")
        self.base_floors = 0
        if self.tower:
            if isinstance(base, dict):
                self.base_floors = max(1, int(base.get("floors", 1)))
            elif base:
                self.base_floors = 2
            self.base_floors = min(self.base_floors, max(0, self.floors - 1))
        self.base_family = family("window_ground", "arched")
        if self.base_family in ("curtain", "ribbon"):
            self.base_family = "segmental"

        # shuttered windows on the street where the spec says shutters
        self.upper = self.main
        if style.get("shutters") and self.main in ("sash_1x1", "sash_2x2", "casement", "segmental"):
            self.upper = "shuttered"

        # one width and one height per family for the whole building, so the facade reads as designed
        self.wh = {}
        for name in FAMILIES:
            r = random.Random(f"{spec.get('seed', 0)}:{name}")
            f = FAMILIES[name]
            self.wh[name] = (r.uniform(*f["w"]), r.uniform(*f["h"]))

        lo, hi = _BAY[self.sector]
        self.bay_target = style.get("bay_w") or rng.uniform(lo, hi)
        if self.main == "curtain" and not style.get("bay_w"):
            self.bay_target = rng.uniform(1.35, 1.85)
        elif self.main == "industrial_grid":
            self.bay_target = max(self.bay_target, 2.8)
        if self.upper == "shuttered":
            self.bay_target = max(self.bay_target, 2 * self.wh["shuttered"][0] + 0.3)

        self.ground = self._ground()
        self.shop_family = self._shop_family()
        self.entry = self._entry_family()
        self.balcony_edges, self.balcony = self._balconies()

        self.party = set(style.get("party_edges") or ())
        self.ends = set(style.get("end_edges") or ())
        self.escapes = set(style.get("fire_escape_edges") or ())
        self.clear = style.get("edge_clear") or [_outside_room(spec, e) for e in range(self.n)]

    # -------------------------------------------------------------- choices

    def _ground(self):
        """What the ground floor is: the spec's word, or one that suits the use."""
        asked = self.style.get("ground")
        if asked in ("shopfront", "shutters", "stoop", "house", "garage", "lobby", "arcade", "loading"):
            return asked
        rng = self.rng
        if self.shops:
            if self.industrial:
                return rng.choice(("loading", "loading", "shutters"))
            if self.use == "commercial" and self.size >= 4:
                return "lobby"
            return _pick(rng, [("shopfront", 70), ("shutters", 30)])
        if self.house:
            return _pick(rng, [("house", 60), ("garage", 40)])
        return _pick(rng, [("stoop", 50), ("lobby", 50)])

    def _shop_family(self):
        asked = self.style.get("shopfront")
        if asked in ("shopfront_transom", "shop_glazed", "roll_shutter", "garage"):
            return asked
        return _pick(self.rng, [("shopfront_transom", 60), ("shop_glazed", 40)])

    def _entry_family(self):
        """The main street door. The spec's wish, varied within its kind so streets do not repeat."""
        rng = self.rng
        asked = self.style.get("door")
        if self.shops:
            if self.floors == 1 and self.size == 1:
                return self.shop_family if self.shop_family.startswith("shop") else "shop_glazed"
            if self.tower and asked in (None, "shop_glazed", "panel_double") and rng.random() < 0.7:
                return "lobby"
            # shops below always get a set-back entrance; which of the three follows the spec's door
            table = {
                "shop_glazed": [("recessed_steps", 28), ("portal", 22), ("lobby", 50)],
                "panel_double": [("portal", 45), ("recessed_steps", 30), ("lobby", 25)],
                "panel_single": [("portal", 55), ("recessed_steps", 45)],
                "roll_shutter": [("recessed_steps", 35), ("lobby", 45), ("portal", 20)],
            }.get(asked, [("recessed_steps", 35), ("portal", 35), ("lobby", 30)])
        elif self.house:
            table = {
                "panel_single": [("stoop", 55), ("panel_single", 45)],
                "panel_double": [("panel_double", 50), ("stoop", 50)],
                "recessed_steps": [("recessed_steps", 75), ("stoop", 25)],
                "shop_glazed": [("stoop", 100)],
            }.get(asked, [("stoop", 55), ("panel_single", 35), ("recessed_steps", 10)])
        else:
            table = {
                "panel_single": [("panel_single", 50), ("portal", 50)],
                "panel_double": [("panel_double", 45), ("portal", 55)],
                "recessed_steps": [("recessed_steps", 65), ("portal", 35)],
                "shop_glazed": [("lobby", 60), ("shop_glazed", 40)],
            }.get(asked, [("recessed_steps", 30), ("portal", 35), ("panel_double", 35)])
        return _pick(rng, table)

    def _balconies(self):
        """(edges that get balcony doors, rhythm)."""
        want = self.style.get("balcony", self.style.get("balconies"))
        if not want or str(want).lower() in ("none", "no", "false") or self.floors < 2:
            return set(), None
        edges = self.style.get("balcony_edges")
        edges = set(self.street if edges is None else edges)
        rhythm = self.style.get("balcony_rhythm") or self.style.get("balcony_pattern")
        if rhythm not in ("all", "alternate", "centre", "ends"):
            rhythm = _pick(self.rng, [("all", 30), ("alternate", 35), ("centre", 20), ("ends", 15)])
        return edges, rhythm

    # -------------------------------------------------------------- helpers

    def add(self, o):
        if o is not None:
            self.out.append(o)
        return o

    def columns(self, e, target, odd=False):
        """[(centre u, bay width)] on edge e, the same on every floor."""
        usable = self.walls[e].length - 2 * CORNER
        if usable < 0.55:
            return []
        n = max(1, int(usable / target + 0.5))
        if odd and n % 2 == 0:                       # an odd count has a middle bay for the door
            fewer, more = n - 1, n + 1               # whichever bay is nearer the one wanted
            n = more if usable / more >= 1.85 and target / (usable / more) <= (usable / fewer) / target else fewer
        bay = usable / n
        return [(CORNER + (i + 0.5) * bay, bay) for i in range(n)]

    def window_dims(self, family, floor, bay, taller=0.0):
        """(w, h, sill) of this family in a bay of that width on that floor, or None."""
        f = WINDOWS[family]
        w, h = self.wh[family]
        if family in ("ribbon", "curtain"):
            w = min(bay - f["pier"], f["w"][1])
        elif family == "shuttered":
            w = min(w, (bay - 0.18) / 2)
        elif self.sector == "modern" and family in ("pivot", "casement"):
            w = min(max(w, bay * 0.62), f["w"][1], bay - f["pier"])      # wide modern bays, wide glass
        else:
            w = min(w, bay - f["pier"])
        if w < f["w"][0] - 1e-6:
            return None
        sill = f["sill"]
        height = floor_height(self.spec, floor)
        above = f["trim"][2]
        if family == "curtain":
            return w, height - SLAB - sill, sill
        h += taller
        if self.sector == "modern" and family in ("pivot", "casement"):
            h, sill = h + 0.2, sill - 0.15
        room = min(height - SLAB, height - 0.01 - above) - sill
        low = f["h"][0]
        if room < low:
            sill = max(0.5, sill - (low - room))
            room = min(height - SLAB, height - 0.01 - above) - sill
        h = min(h, room)
        if h < min(low, 1.0) - 1e-6 and family not in ("bathroom", "vent_louvre"):
            return None
        if h < 0.35:
            return None
        if family == "arched":
            w = min(w, 2 * (h - 0.75))
            if w < f["w"][0]:
                return None
        return w, h, sill

    def window(self, e, floor, centre, bay, family, taller=0.0):
        """The family asked for, or the nearest that fits the bay."""
        chain = [family]
        for fallback in (self.main, "sash_1x1", "casement", "bathroom"):
            if fallback not in chain and fallback not in ("curtain", "ribbon", "industrial_grid"):
                chain.append(fallback)
        for fam in chain:
            dims = self.window_dims(fam, floor, bay, taller)
            if dims is None:
                continue
            w, h, sill = dims
            o = self.walls[e].try_place(floor, centre - w / 2, w, sill, h, fam)
            if o:
                return self.add(o)
            if self.walls[e].blocks or fam == "curtain":
                break                          # taken or blanked: leave the wall, do not fill it with something else
        return None

    def door(self, e, centre, family, floor=0, width=None, slide=False):
        """Places a door family centred at `centre`; narrower if the wall is short."""
        wall = self.walls[e]
        f = DOORS[family]
        w, h = self.wh[family]
        if width is not None:
            w = width
        side, _, above = f["trim"]
        w = min(w, f["w"][1], wall.length - 2 * CORNER, wall.length - 2 * (side + EDGE_TRIM))
        if w < f["w"][0] - 1e-6:
            return None
        height = floor_height(self.spec, floor)
        if family in ("shopfront_transom", "lobby"):
            h = max(h, min(f["h"][1], height - 1.0))       # a tall ground floor gets a tall front
        h = min(h, height - SLAB, height - 0.011 - above)
        if h < f["h"][0] - 1e-6:
            return None
        u = centre - w / 2
        if slide:
            lo = max(CORNER, side + EDGE_TRIM)
            hi = wall.length - w - lo
            u = min(max(u, lo), hi)
        return self.add(wall.try_place(floor, u, w, 0.0, h, family))

    # -------------------------------------------------------------- ground floor

    def main_entrance(self):
        """The street door: centred on the front, or the nearest free place to the centre."""
        spare = ("portal", "recessed_steps") if self.shops and self.floors > 1 else ()
        families = list(dict.fromkeys((self.entry, *spare, "panel_single", "shop_glazed", "service")))
        for family in families:
            for e in self.street:
                length = self.walls[e].length
                centres = [length / 2]
                if self.house and self.rng.random() < 0.5:
                    cols = self.columns(e, self.bay_target, odd=True)
                    if len(cols) > 1:
                        centres.insert(0, cols[self.rng.choice((0, -1))][0])
                for k in range(1, int(length / 0.2) + 1):
                    centres += [length / 2 + k * 0.1, length / 2 - k * 0.1]
                for i, c in enumerate(centres):
                    if 0 < c < length and self.door(e, c, family, slide=i == 0):
                        return True
        return False

    def unit_spans(self, e, target):
        """What is left of a ground floor wall, cut into units about `target` wide."""
        for a, b in self.walls[e].free_runs(0, trim=0.11):
            span = b - a
            if span < 0.8:
                continue
            k = max(1, int(span / target + 0.5))
            unit = span / k
            for i in range(k):
                yield a + i * unit + (0.14 if i else 0.0), a + (i + 1) * unit - (0.14 if i < k - 1 else 0.0)

    def shop_row(self, e):
        """Fills what is left of a street edge's ground floor with shop units."""
        target = self.rng.uniform(2.6, 3.9)
        for index, (x0, x1) in enumerate(self.unit_spans(e, target)):
            self.shop_unit(e, x0, x1, index)

    def shop_unit(self, e, x0, x1, index):
        rng = self.rng
        width = x1 - x0
        centre = (x0 + x1) / 2
        ground, shop = self.ground, self.shop_family
        if ground == "loading":
            if width >= 1.8 and rng.random() < 0.65 and self.door(e, centre, "roll_shutter", width=width):
                return
            self.window(e, 0, centre, width + 0.3, "barred" if self.ground_family == "barred" else self.ground_family)
            return
        if ground == "garage" or shop == "garage":
            if index % 2 == 0 and width >= 2.55 and self.door(e, centre, "garage", width=min(width, 3.0)):
                return
        if ground == "lobby":
            self.display(e, x0, x1)
            return
        if (ground == "shutters" or shop == "roll_shutter") and (index % 2 == 0 or rng.random() < 0.3):
            if width >= 1.8 and self.door(e, centre, "roll_shutter", width=width):
                return
        glazed = shop == "shop_glazed" or (shop in ("roll_shutter", "garage") and index % 4 == 1)
        if not glazed and width >= 2.2:
            if self.door(e, centre, "shopfront_transom", width=min(width, 4.4)):
                return
        # a glazed shop door beside its display window
        if width >= 1.25 + 0.2 + 0.9 and (index % 2 == 0 or rng.random() < 0.3):
            door_w = 1.3
            left = rng.random() < 0.5
            door_c = x0 + door_w / 2 + 0.09 if left else x1 - door_w / 2 - 0.09
            if self.door(e, door_c, "shop_glazed", width=door_w):
                rest = (door_c + door_w / 2 + 0.26, x1) if left else (x0, door_c - door_w / 2 - 0.26)
                self.display(e, *rest)
                return
        self.display(e, x0, x1)

    def display(self, e, x0, x1):
        width = min(x1 - x0 - 0.04, 3.6)
        if width < 0.8:
            return None
        height = floor_height(self.spec, 0)
        sill = 0.45
        h = max(self.wh["display"][1] + 0.2, min(3.1, height - 1.45))
        h = min(h, height - SLAB - sill, height - 0.13 - sill)
        return self.add(self.walls[e].try_place(0, (x0 + x1 - width) / 2, width, sill, h, "display"))

    def ground_windows(self, e, family, odd=True):
        for centre, bay in self.columns(e, self.bay_target, odd=odd):
            self.window(e, 0, centre, bay, family)

    def garage_at(self, e, prefer_end):
        length = self.walls[e].length
        spots = [0.0, 0.25, 0.5, 0.75, 1.0]
        if prefer_end:
            spots.reverse()
        for t in spots:
            w = min(self.wh["garage"][0], length - 2 * CORNER - 0.1)
            if w < DOORS["garage"]["w"][0]:
                return None
            c = CORNER + w / 2 + t * max(0.0, length - 2 * CORNER - w)
            o = self.door(e, c, "garage", width=w, slide=True)
            if o:
                return o
        return None

    def ground_street(self):
        rng = self.rng
        self.main_entrance()
        if self.tower and self.base_floors > 1:
            if self.shops:
                for e in self.street:
                    self.shop_row(e)
            return
        if self.shops:
            for e in self.street:
                self.shop_row(e)
            return
        if self.ground == "garage" or (self.house and "ground" not in self.style and rng.random() < 0.3):
            self.garage_at(self.front, rng.random() < 0.5)
        family = self.ground_family
        if self.tower:
            family = "curtain"
        elif self.industrial or (not self.house and rng.random() < 0.15):
            family = "barred"
        elif family in ("ribbon", "curtain", "bathroom"):
            family = "casement"
        for e in self.street:
            self.ground_windows(e, family)

    # -------------------------------------------------------------- upper floors

    def balcony_columns(self, e, n):
        if self.balcony is None or n == 0 or e not in self.balcony_edges:
            return set()
        if self.balcony == "all":
            return set(range(n))
        if self.balcony == "alternate":
            return set(range(n % 2 == 1 and n > 1, n, 2))
        if self.balcony == "centre":
            return {n // 2} if n % 2 else {n // 2 - 1, n // 2}
        return {0, n - 1}

    def facade_family(self, floor, i, n):
        """The family and extra height of column i of n on an upper floor of a front."""
        if self.tower:
            return (self.base_family, 0.0) if floor < self.base_floors else ("curtain", 0.0)
        if self.scheme == "piano" and floor == 1 and self.floors >= 3:
            return self.accent, 0.12
        if self.scheme == "attic" and floor == self.floors - 1 and self.floors >= 3:
            return self.accent, -0.2
        if self.scheme == "centre" and n >= 3 and i == n // 2:
            return self.accent, 0.0
        return self.upper, 0.0

    def balcony_door(self, e, floor, centre, bay):
        if bay - 0.35 < DOORS["french"]["w"][0]:
            return None
        return self.door(e, centre, "french", floor=floor, width=min(self.wh["french"][0], bay - 0.35))

    def paired(self, e, floor, centre, bay, family):
        """Two narrow windows in one bay."""
        half = (bay - 0.3) / 2
        dims = self.window_dims(family, floor, half + WINDOWS[family]["pier"])
        if dims is None:
            return False
        w = min(dims[0], half - 0.36)
        if w < WINDOWS[family]["w"][0] - 0.05:
            return False
        offset = 0.2 + w / 2
        placed = False
        for c in (centre - offset, centre + offset):
            placed = bool(self.add(self.walls[e].try_place(floor, c - w / 2, w, dims[2], dims[1], family))) or placed
        return placed

    def upper_street(self):
        for e in self.street:
            cols = self.columns(e, self.bay_target, odd=self.main != "curtain")
            balconies = self.balcony_columns(e, len(cols))
            for floor in range(1, self.floors):
                for i, (centre, bay) in enumerate(cols):
                    if i in balconies and self.balcony_door(e, floor, centre, bay):
                        continue
                    family, taller = self.facade_family(floor, i, len(cols))
                    if (self.scheme == "paired" and family == self.main and bay >= 2.6
                            and family in ("sash_1x1", "sash_2x2", "segmental", "arched", "casement")
                            and self.paired(e, floor, centre, bay, family)):
                        continue
                    self.window(e, floor, centre, bay, family, taller)

    # -------------------------------------------------------------- sides and back

    def roles(self):
        """edge -> 'side' | 'back' for the edges away from the street."""
        front_in = edge_frame(self.spec, self.front)[2]
        out = {}
        for e in range(self.n):
            if e in self.street:
                continue
            n = edge_frame(self.spec, e)[2]
            out[e] = "back" if n[0] * front_in[0] + n[1] * front_in[1] < -0.7 else "side"
        return out

    def other_walls(self):
        rng = self.rng
        roles = self.roles()
        if not roles:
            return
        order = sorted(roles, key=lambda e: (roles[e] != "side", -self.walls[e].length))
        dense = self.sector in ("old_town", "centre") and not self.tower
        party = set(self.party)
        if "party_edges" not in self.style:
            party |= {e for e, r in roles.items() if r == "side" and dense and rng.random() < 0.62}
        elif dense:
            party |= {e for e, r in roles.items() if r == "side" and e not in self.escapes and rng.random() < 0.3}

        # garage and service door first, they need the room
        garage_chance = 0.45 if self.house else (0.55 if self.industrial and self.shops else 0.0)
        if rng.random() < garage_chance and not self.spec.get("doors") and not any(o["style"] == "garage" for o in self.out):
            for e in order:
                if e not in party and self.clear[e] >= 2.5 and self.garage_at(e, rng.random() < 0.5):
                    break
        want_service = 0.55 if self.industrial else (0.34 if self.shops else (0.18 if self.house else 0.25))
        if rng.random() < want_service and not self.spec.get("doors"):
            for e in sorted(order, key=lambda e: e in party):
                if self.clear[e] < 0.9:
                    continue
                length = self.walls[e].length
                if any(self.door(e, length * t, "service", slide=True) for t in (0.3, 0.7, 0.5, 0.12, 0.88)):
                    break

        bathroom_edge = None
        if self.use != "commercial" and not self.industrial and not self.tower and rng.random() < 0.45:
            choices = [e for e in order if e not in party]
            if choices:
                bathroom_edge = rng.choice(choices)

        ground_side = self.side_family
        if not self.tower and rng.random() < 0.16:
            ground_side = "barred"
        vents = (self.industrial and rng.random() < 0.6) or (self.shops and rng.random() < 0.12)
        presence = 1.0 if self.tower or self.use == "commercial" else rng.uniform(0.55, 1.0)

        for e in order:
            plain = self.tower or e in party
            cols = self.columns(e, self.bay_target if plain else self.bay_target * rng.uniform(1.0, 1.35))
            if not cols:
                continue
            # corner returns: the first bays after a street corner carry the front's windows
            from_start = (e - 1) % self.n in self.street
            from_end = (e + 1) % self.n in self.street
            depth = rng.choice((1, 1, 2))
            returns = set()
            if from_start:
                returns |= set(range(min(depth, len(cols))))
            if from_end:
                returns |= set(range(max(0, len(cols) - depth), len(cols)))
            share = presence
            if e in self.escapes:
                share = 1.0
            elif e in self.ends and not self.tower:
                share = 0.0                                  # an end wall: one column and the returns
            used = {i for i in range(len(cols)) if rng.random() < share}
            if not used and (e in self.ends or e not in party):
                used = {len(cols) // 2}
            bath_col = rng.randrange(len(cols)) if e == bathroom_edge else None
            balconies = self.balcony_columns(e, len(cols))
            for floor in range(self.floors):
                if self.fill_of(e) == "none" or (floor == 0 and self.fill_of(e) in ("display", "tall", "high")):
                    continue
                for i, (centre, bay) in enumerate(cols):
                    if e in party and i not in returns:
                        continue
                    if i not in returns and i not in used and i != bath_col and i not in balconies:
                        continue
                    if floor and i in balconies and self.balcony_door(e, floor, centre, bay):
                        continue
                    if self.tower and floor < max(1, self.base_floors):
                        self.window(e, floor, centre, bay, self.base_family if self.base_floors else "curtain")
                    elif floor == 0:
                        if vents and i not in returns and rng.random() < 0.5:
                            self.window(e, 0, centre, bay, "vent_louvre")
                        else:
                            self.window(e, 0, centre, bay, ground_side)
                    elif i == bath_col:
                        self.window(e, floor, centre, bay, self.small)
                    elif i in returns:
                        family, taller = self.facade_family(floor, -1, len(cols))
                        self.window(e, floor, centre, bay, family, taller)
                    else:
                        self.window(e, floor, centre, bay, self.side_family)

    def tower_ground(self):
        """A glazed floor wherever the tower's street walls are still free."""
        for e in self.street:
            for centre, bay in self.columns(e, self.bay_target):
                self.window(e, 0, centre, bay, self.base_family if self.base_floors else "curtain")

    def authored(self):
        """P370: the ground floor doors the spec writes out, `doors`: [[edge, centre, family, width or None], ...] with the
        centre in metres along the edge, the street's main door first; then each street wall is filled as `fill` says."""
        for e, centre, family, width in self.spec["doors"]:
            if self.door(e, centre, family, width=width, slide=True) is None:
                raise ValueError(f"{self.spec.get('id')}: no room for the {family} at {centre} of edge {e}")
        for e, centre, bay, family in self.spec.get("windows") or ():          # ground floor windows with a place of their own
            self.window(e, 0, centre, bay, family)
        for e in range(self.n):
            how = self.fill_of(e)
            if e in self.street or how in ("display", "tall", "high"):
                self.fill(e, how or ("display" if self.shops else "windows"))

    def fill_of(self, e):
        return (self.spec.get("fill") or {}).get(str(e))

    def fill(self, e, how):
        if how == "display":
            for x0, x1 in self.unit_spans(e, 3.0):
                self.display(e, x0, x1)
        elif how == "windows":
            family = self.ground_family if self.ground_family not in ("ribbon", "curtain", "bathroom") else "casement"
            self.ground_windows(e, family if self.house or self.shops else self.main, odd=False)
        elif how in ("tall", "high"):
            height, family = floor_height(self.spec, 0), "arched" if how == "tall" else self.main
            for centre, bay in self.columns(e, 3.4 if how == "tall" else 3.0):
                w = 1.3 if how == "tall" else min(2.4, bay - 0.8)
                sill, h = (1.5, min(4.2, height - 2.6)) if how == "tall" else (height - 1.75, 1.05)
                self.add(self.walls[e].try_place(0, centre - w / 2, w, sill, h, family))

    def run(self):
        if self.spec.get("doors"):
            self.authored()
        else:
            self.ground_street()
        self.upper_street()
        self.other_walls()
        if self.tower and (self.base_floors or not self.shops):
            self.tower_ground()
        counts: dict[tuple[int, int], int] = {}
        for o in self.out:
            key = (o["edge"], o["floor"])
            o["id"] = f"o{o['edge']}_{o['floor']}_{counts.get(key, 0)}"
            counts[key] = counts.get(key, 0) + 1
        keys = ("id", "kind", "edge", "floor", "u", "sill", "w", "h", "style")
        return [{k: o[k] for k in keys} for o in self.out]


def plan_openings(spec: dict) -> list[dict]:
    """Every hole in the outer wall, in the contract's format. The first entry is the main street door."""
    return tall.plan_openings(spec, lambda s: _Planner(s).run())


# ------------------------------------------------------------------------------------------ meshes

class Mesh:
    """Closed solids in opening space: (verts, faces, material slot, group 'frame' or 'glass')."""

    def __init__(self):
        self.solids = []

    def prism(self, loop, vec, mat=LIGHT, group="frame"):
        """A planar polygon swept by vec, faces turned outwards."""
        n = len(loop)
        verts = [tuple(p) for p in loop] + [(p[0] + vec[0], p[1] + vec[1], p[2] + vec[2]) for p in loop]
        faces = [list(range(n)), list(range(2 * n - 1, n - 1, -1))]
        for i in range(n):
            j = (i + 1) % n
            faces.append([j, i, i + n, j + n])
        if signed_volume(verts, faces) < 0:
            faces = [f[::-1] for f in faces]
        self.solids.append((verts, faces, mat, group))

    def box(self, x0, x1, y0, y1, z0, z1, mat=LIGHT, group="frame"):
        if x1 - x0 < 1e-4 or y1 - y0 < 1e-4 or z1 - z0 < 1e-4:
            return
        self.prism([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, y1 - y0, 0), mat, group)

    def xz(self, poly, y0, y1, mat=LIGHT, group="frame"):
        self.prism([(x, y0, z) for x, z in poly], (0, y1 - y0, 0), mat, group)

    def yz(self, poly, x0, x1, mat=LIGHT, group="frame"):
        self.prism([(x0, y, z) for y, z in poly], (x1 - x0, 0, 0), mat, group)

    def mark(self):
        return len(self.solids)

    def turn_z(self, mark, px, py, angle):
        """Rotates the solids added since mark about the vertical axis through (px, py)."""
        c, s = math.cos(angle), math.sin(angle)
        for k in range(mark, len(self.solids)):
            verts, faces, mat, group = self.solids[k]
            verts = [(px + (x - px) * c - (y - py) * s, py + (x - px) * s + (y - py) * c, z) for x, y, z in verts]
            self.solids[k] = (verts, faces, mat, group)

    def turn_x(self, mark, py, pz, angle):
        """Rotates about the horizontal axis along x through (py, pz); positive swings the bottom outwards."""
        c, s = math.cos(angle), math.sin(angle)
        for k in range(mark, len(self.solids)):
            verts, faces, mat, group = self.solids[k]
            verts = [(x, py + (y - py) * c + (z - pz) * s, pz - (y - py) * s + (z - pz) * c) for x, y, z in verts]
            self.solids[k] = (verts, faces, mat, group)

    def bounds(self):
        pts = [v for s in self.solids for v in s[0]]
        return tuple((min(p[i] for p in pts), max(p[i] for p in pts)) for i in range(3))


def signed_volume(verts, faces):
    total = 0.0
    for f in faces:
        ax, ay, az = verts[f[0]]
        for i in range(1, len(f) - 1):
            bx, by, bz = verts[f[i]]
            cx, cy, cz = verts[f[i + 1]]
            total += ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
    return total / 6.0


def frame_depth(wall_t):
    """Where the frame's outer face sits inside the reveal."""
    return max(0.07, min(0.17, wall_t - 0.13))


# ---- shared pieces

def _sill(m, w, yf, ov=0.08, proj=0.10, corbels=False):
    m.yz([(-proj, -0.068), (0.0, -0.068), (0.0, 0.055), (-proj, 0.025)], -ov, w + ov, LIGHT)
    m.box(0, w, 0, yf + 0.02, 0, 0.055, LIGHT)
    if corbels:
        for x in (0.02, w - 0.10):
            m.yz([(-0.015, -0.13), (0.0, -0.13), (0.0, -0.068), (-0.06, -0.068)], x, x + 0.08, LIGHT)


def _frame(m, w, h, yf, fw=0.08, fd=0.08, z0=0.05, mat=LIGHT, x0=0.0, bottom=True):
    """A rectangular frame from x0 to w, z0 to h. Returns the inner rectangle."""
    m.box(x0, x0 + fw, yf, yf + fd, z0, h, mat)
    m.box(w - fw, w, yf, yf + fd, z0, h, mat)
    m.box(x0 + fw, w - fw, yf, yf + fd, h - fw, h, mat)
    if bottom:
        m.box(x0 + fw, w - fw, yf, yf + fd, z0, z0 + fw, mat)
    return x0 + fw, w - fw, z0 + (fw if bottom else 0.0), h - fw


def _pane(m, x0, x1, z0, z1, y):
    m.box(x0, x1, y, y + 0.008, z0, z1, "glass", "glass")


def _sash(m, x0, x1, z0, z1, y, prof=0.058, d=0.04, nv=0, nh=0, mat=LIGHT, bar=0.032):
    """A glazed sash: stiles, rails, nv upright and nh level glazing bars, and its glass."""
    m.box(x0, x0 + prof, y, y + d, z0, z1, mat)
    m.box(x1 - prof, x1, y, y + d, z0, z1, mat)
    m.box(x0 + prof, x1 - prof, y, y + d, z0, z0 + prof, mat)
    m.box(x0 + prof, x1 - prof, y, y + d, z1 - prof, z1, mat)
    ix0, ix1, iz0, iz1 = x0 + prof, x1 - prof, z0 + prof, z1 - prof
    for i in range(1, nv + 1):
        x = ix0 + (ix1 - ix0) * i / (nv + 1)
        m.box(x - bar / 2, x + bar / 2, y + 0.004, y + d - 0.004, iz0, iz1, mat)
    for i in range(1, nh + 1):
        z = iz0 + (iz1 - iz0) * i / (nh + 1)
        m.box(ix0, ix1, y + 0.006, y + d - 0.006, z - bar / 2, z + bar / 2, mat)
    _pane(m, ix0, ix1, iz0, iz1, y + d / 2 - 0.004)


def _keystone(m, cx, z0, z1, bottom, top, proj):
    m.xz([(cx - bottom / 2, z0), (cx + bottom / 2, z0), (cx + top / 2, z1), (cx - top / 2, z1)], -proj, 0.0, LIGHT)
    m.xz([(cx - top / 2 - 0.02, z1), (cx + top / 2 + 0.02, z1), (cx + top / 2 + 0.02, z1 + 0.03),
          (cx - top / 2 - 0.02, z1 + 0.03)], -proj - 0.025, 0.0, LIGHT)


def _arc(cx, zc, r, t):
    return cx + r * math.sin(t), zc + r * math.cos(t)


def _arched_head(m, w, h, rise, wall_t, yf, ring, key, fw=0.06, segments=7):
    """The curved top of an arched or segmental window: infill, voussoirs, frame. Returns its geometry."""
    a = w / 2
    radius = (a * a + rise * rise) / (2 * rise)
    zc = h - radius
    sweep = math.asin(min(1.0, a / radius))
    steps = 8
    left = [_arc(a, zc, radius, -sweep + sweep * i / steps) for i in range(steps + 1)]
    right = [_arc(a, zc, radius, sweep * i / steps) for i in range(steps + 1)]
    left[0], right[-1] = (0.0, h - rise), (w, h - rise)
    m.xz(left + [(0.0, h)], 0.0, wall_t, "wall")
    m.xz(right + [(w, h)], 0.0, wall_t, "wall")
    # voussoirs on the wall face
    gap = 0.006 / radius
    span = 2 * sweep / segments
    for i in range(segments):
        t0, t1 = -sweep + i * span + gap, -sweep + (i + 1) * span - gap
        is_key = i == segments // 2
        depth = ring + (key if is_key else 0.0)
        proj = 0.085 if is_key else 0.06
        m.xz([_arc(a, zc, radius, t0), _arc(a, zc, radius + depth, t0),
              _arc(a, zc, radius + depth, t1), _arc(a, zc, radius, t1)], -proj, 0.0, LIGHT)
    # the frame follows the curve
    n = 12
    for i in range(n):
        t0, t1 = -sweep + 2 * sweep * i / n, -sweep + 2 * sweep * (i + 1) / n
        m.xz([_arc(a, zc, radius - fw, t0), _arc(a, zc, radius, t0),
              _arc(a, zc, radius, t1), _arc(a, zc, radius - fw, t1)], yf, yf + 0.08, LIGHT)
    inner = radius - fw
    sweep_in = math.asin(min(1.0, (a - fw) / inner))
    curve = [_arc(a, zc, inner, sweep_in - 2 * sweep_in * i / 14) for i in range(15)]
    return dict(a=a, radius=radius, zc=zc, spring=h - rise, curve=curve)


# ---- windows

def _w_sash(m, w, h, wall_t, v, panes):
    yf = frame_depth(wall_t)
    _sill(m, w, yf, corbels=panes == 2)
    ix0, ix1, iz0, iz1 = _frame(m, w, h, yf)
    mid = (iz0 + iz1) / 2
    lift = (iz1 - iz0) * 0.18 if v == 1 else 0.0       # the lower sash pushed up
    _sash(m, ix0, ix1, mid - 0.025, iz1, yf + 0.005, nv=panes - 1)
    _sash(m, ix0, ix1, iz0 + lift, mid + 0.025 + lift, yf + 0.047, nv=panes - 1)
    if panes == 1:
        m.box(-0.10, w + 0.10, -0.075, 0.0, h, h + 0.15, LIGHT)                 # stone lintel
        m.box(-0.115, w + 0.115, -0.11, 0.0, h + 0.15, h + 0.20, LIGHT)          # projecting drip cap
        for x in (-0.12, w + 0.02):
            m.box(x, x + 0.10, -0.085, -0.075, h, h + 0.19, LIGHT)               # consoles
    else:
        m.box(-0.12, w + 0.12, -0.06, 0.0, h, h + 0.19, LIGHT)
        m.yz([(-0.16, h + 0.25), (0.0, h + 0.19), (0.0, h + 0.28), (-0.16, h + 0.28)], -0.165, w + 0.165, LIGHT)
        m.yz([(-0.10, h + 0.19), (0.0, h + 0.19), (0.0, h + 0.25), (-0.16, h + 0.25)], -0.145, w + 0.145, LIGHT)
        _keystone(m, w / 2, h, h + 0.19, 0.12, 0.18, 0.10)


def _w_casement(m, w, h, wall_t, v):
    yf = frame_depth(wall_t)
    _sill(m, w, yf)
    ix0, ix1, iz0, iz1 = _frame(m, w, h, yf)
    transom = iz1 - min(0.36, h * 0.26)
    m.box(ix0, ix1, yf - 0.012, yf + 0.08, transom - 0.025, transom + 0.025)
    cx = w / 2
    m.box(cx - 0.025, cx + 0.025, yf, yf + 0.08, iz0, transom - 0.025)
    _sash(m, ix0, ix1, transom + 0.025, iz1, yf + 0.02, nv=2)
    _sash(m, ix0, cx - 0.025, iz0, transom - 0.025, yf + 0.012)
    mark = m.mark()
    _sash(m, cx + 0.025, ix1, iz0, transom - 0.025, yf + 0.012)
    m.box(cx + 0.04, cx + 0.055, yf - 0.005, yf + 0.012, iz0 + 0.45, iz0 + 0.57, "metal")
    if v == 1:
        m.turn_z(mark, ix1, yf + 0.012, math.radians(24))   # one leaf ajar, swung out
    m.box(-0.085, w + 0.085, -0.05, 0.0, h, h + 0.065, LIGHT)                # stone lintel + drip
    m.box(-0.09, w + 0.09, -0.085, 0.0, h + 0.065, h + 0.11, LIGHT)


def _w_arched(m, w, h, wall_t, v):
    yf = frame_depth(wall_t)
    fw = 0.06
    rise = w / 2
    _sill(m, w, yf)
    g = _arched_head(m, w, h, rise, wall_t, yf, ring=0.15, key=0.06, fw=fw, segments=9)
    spring, a = g["spring"], g["a"]
    m.box(0, fw, yf, yf + 0.08, 0.05, spring)
    m.box(w - fw, w, yf, yf + 0.08, 0.05, spring)
    m.box(fw, w - fw, yf, yf + 0.08, 0.05, 0.05 + fw)
    m.xz([(fw, 0.05 + fw), (w - fw, 0.05 + fw)] + g["curve"], yf + 0.036, yf + 0.044, "glass", "glass")
    m.box(fw, w - fw, yf - 0.008, yf + 0.07, spring - 0.025, spring + 0.025)
    m.box(a - 0.018, a + 0.018, yf + 0.01, yf + 0.06, 0.05 + fw, spring - 0.025)
    zm = (0.05 + fw + spring) / 2
    m.box(fw, w - fw, yf + 0.018, yf + 0.058, zm - 0.014, zm + 0.014)
    for ang in (-50, 0, 50):                                 # the fan
        t = math.radians(ang)
        r = a - fw
        px, pz = 0.013 * math.cos(t), -0.013 * math.sin(t)
        ex, ez = a + r * math.sin(t), spring + r * math.cos(t)
        m.xz([(a - px, spring - pz), (a + px, spring + pz), (ex + px, ez + pz), (ex - px, ez - pz)],
             yf + 0.018, yf + 0.058, LIGHT)
    for x0 in (-0.15, w - 0.01):                             # impost blocks
        m.box(x0, x0 + 0.16, -0.075, 0.0, spring - 0.10, spring, LIGHT)


def _w_segmental(m, w, h, wall_t, v):
    yf = frame_depth(wall_t)
    fw = 0.06
    rise = min(0.17, w * 0.15)
    _sill(m, w, yf)
    g = _arched_head(m, w, h, rise, wall_t, yf, ring=0.21, key=0.06, fw=fw, segments=7)
    spring, a = g["spring"], g["a"]
    m.box(0, fw, yf, yf + 0.08, 0.05, spring + 0.01)
    m.box(w - fw, w, yf, yf + 0.08, 0.05, spring + 0.01)
    m.box(fw, w - fw, yf, yf + 0.08, 0.05, 0.05 + fw)
    m.xz([(fw, 0.05 + fw), (w - fw, 0.05 + fw)] + g["curve"], yf + 0.036, yf + 0.044, "glass", "glass")
    transom = spring - 0.30
    m.box(fw, w - fw, yf - 0.008, yf + 0.07, transom - 0.025, transom + 0.025)
    m.box(a - 0.022, a + 0.022, yf + 0.008, yf + 0.065, 0.05 + fw, h - fw - 0.002)
    for i in (1, 2):
        z = 0.05 + fw + (transom - 0.05 - fw) * i / 3
        m.box(fw, w - fw, yf + 0.018, yf + 0.058, z - 0.012, z + 0.012)


def _w_pivot(m, w, h, wall_t, v):
    yf = frame_depth(wall_t)
    # a pale stone / painted surround standing proud of the wall, steel frame inside
    m.box(-0.065, 0.0, -0.115, 0.0, -0.065, h + 0.065, LIGHT)
    m.box(w, w + 0.065, -0.115, 0.0, -0.065, h + 0.065, LIGHT)
    m.box(-0.01, w + 0.01, -0.135, 0.0, h + 0.045, h + 0.065, LIGHT)
    m.box(0.0, w, -0.10, 0.0, h, h + 0.045, LIGHT)
    m.box(0.0, w, -0.115, 0.0, -0.065, 0.0, LIGHT)
    m.box(0, w, 0, yf, 0, 0.025, LIGHT)
    ix0, ix1, iz0, iz1 = _frame(m, w, h, yf, fw=0.05, z0=0.025, mat=STEEL)
    split = ix0 + (ix1 - ix0) * 0.30
    m.box(split - 0.025, split + 0.025, yf, yf + 0.08, iz0, iz1, STEEL)
    _sash(m, ix0, split - 0.025, iz0, iz1, yf + 0.025, prof=0.03, nh=1, mat=STEEL)
    mark = m.mark()
    _sash(m, split + 0.03, ix1 - 0.005, iz0 + 0.005, iz1 - 0.005, yf + 0.02, prof=0.05, d=0.045, mat=STEEL)
    angle = math.radians((10, 17, 0)[v])
    m.turn_x(mark, yf + 0.042, (iz0 + iz1) / 2, angle)


def _w_ribbon(m, w, h, wall_t, v):
    yf = frame_depth(wall_t)
    m.yz([(-0.10, -0.078), (0.0, -0.078), (0.0, 0.03), (-0.10, 0.012)], -0.035, w + 0.035, LIGHT)   # pale stone sill
    m.box(0, w, 0, yf + 0.02, 0, 0.03, LIGHT)
    ix0, ix1, iz0, iz1 = _frame(m, w, h, yf, fw=0.045, z0=0.03, mat=STEEL)
    n = max(2, int((ix1 - ix0) / 0.8 + 0.5))
    step = (ix1 - ix0) / n
    for i in range(n):
        x0, x1 = ix0 + i * step, ix0 + (i + 1) * step
        if i:
            m.box(x0 - 0.022, x0 + 0.022, yf - 0.03, yf + 0.08, iz0, iz1, "metal")
        a, b = x0 + (0.022 if i else 0), x1 - (0.022 if i < n - 1 else 0)
        if i % 3 == 1:
            _sash(m, a, b, iz0, iz1, yf + 0.012, prof=0.045, mat=STEEL)      # the opening lights
        else:
            _pane(m, a, b, iz0, iz1, yf + 0.035)
            m.box(a, b, yf + 0.015, yf + 0.055, iz1 - 0.30, iz1 - 0.275, STEEL)
    m.box(-0.035, w + 0.035, -0.09, -0.055, h, h + 0.075, LIGHT)             # stone head + drip
    m.box(-0.04, w + 0.04, -0.11, 0.0, h, h + 0.035, LIGHT)


def _w_curtain(m, w, h, wall_t, v):
    yf = 0.05
    ix0, ix1, iz0, iz1 = _frame(m, w, h, yf, fw=0.035, fd=0.09, z0=0.0, mat="metal")
    low, high = iz0 + 0.85, iz1 - 0.42
    for z in (low, high):
        m.box(ix0, ix1, yf - 0.01, yf + 0.09, z - 0.022, z + 0.022, "metal")
    _pane(m, ix0, ix1, iz0, low - 0.022, yf + 0.04)
    _pane(m, ix0, ix1, low + 0.022, high - 0.022, yf + 0.04)
    if v == 1:
        mark = m.mark()
        _sash(m, ix0 + 0.004, ix1 - 0.004, high + 0.025, iz1 - 0.004, yf + 0.02, prof=0.03, mat="metal")
        m.turn_x(mark, yf + 0.04, iz1 - 0.004, math.radians(18))  # a top-hung vent pushed out
    else:
        _pane(m, ix0, ix1, high + 0.022, iz1, yf + 0.04)
    for x0 in (0.0, w - 0.035):                              # deep fins
        m.box(x0, x0 + 0.035, -0.13, yf, 0.0, h, "metal")
    m.box(0.035, w - 0.035, -0.055, 0.0, low - 0.02, low + 0.015, "metal")


def _shutter_leaf(m, x0, x1, h, y0):
    """A louvred shutter leaf from x0 to x1, its back at y0, standing 4 cm forward (pale painted timber)."""
    z0, z1, stile = 0.06, h - 0.01, 0.055
    m.box(x0, x0 + stile, y0 - 0.04, y0, z0, z1, LIGHT)
    m.box(x1 - stile, x1, y0 - 0.04, y0, z0, z1, LIGHT)
    mid = z0 + (z1 - z0) * 0.45
    for a, b in ((z0, z0 + 0.09), (mid - 0.04, mid + 0.04), (z1 - 0.09, z1)):
        m.box(x0 + stile, x1 - stile, y0 - 0.04, y0, a, b, LIGHT)
    for a, b in ((z0 + 0.09, mid - 0.04), (mid + 0.04, z1 - 0.09)):
        n = max(2, int((b - a) / 0.075))
        for i in range(n):
            z = a + (b - a) * i / n
            step = (b - a) / n
            m.yz([(y0 - 0.036, z + 0.004), (y0 - 0.020, z), (y0 - 0.006, z + step * 0.72),
                  (y0 - 0.022, z + step * 0.76)], x0 + stile, x1 - stile, LIGHT)


def _w_shuttered(m, w, h, wall_t, v):
    yf = frame_depth(wall_t)
    _sill(m, w, yf)
    ix0, ix1, iz0, iz1 = _frame(m, w, h, yf)
    cx = w / 2
    _sash(m, ix0, cx - 0.004, iz0, iz1, yf + 0.015, nh=2)
    _sash(m, cx + 0.004, ix1, iz0, iz1, yf + 0.015, nh=2)
    leaf = w / 2
    mark = m.mark()
    _shutter_leaf(m, -leaf, -0.008, h, -0.008)
    if v == 1:
        m.turn_z(mark, -0.008, -0.048, math.radians(16))      # standing a little off the wall
    mark = m.mark()
    _shutter_leaf(m, w + 0.008, w + leaf, h, -0.008)
    if v == 2:
        m.turn_z(mark, w + 0.008, -0.048, math.radians(-115))  # swinging shut
    for x in (-0.012, w - 0.004):
        for z in (0.2, h - 0.2):
            m.box(x, x + 0.016, -0.055, 0.0, z, z + 0.07, "metal")
    m.box(-0.09, w + 0.09, -0.045, 0.0, h, h + 0.10, LIGHT)
    m.box(-0.09, w + 0.09, -0.07, 0.0, h + 0.10, h + 0.15, LIGHT)


def _w_barred(m, w, h, wall_t, v):
    yf = frame_depth(wall_t)
    _sill(m, w, yf)
    ix0, ix1, iz0, iz1 = _frame(m, w, h, yf)
    _sash(m, ix0, ix1, iz0, iz1, yf + 0.02, nv=1, nh=1)
    n = max(4, int(w / 0.14))
    for i in range(n + 1):
        x = 0.02 + (w - 0.04) * i / n
        m.box(x - 0.011, x + 0.011, -0.065, -0.043, 0.07, h - 0.02, "metal")
    for z in (0.12, h * 0.52, h - 0.09):
        m.box(-0.02, w + 0.02, -0.068, -0.040, z - 0.014, z + 0.014, "metal")
        for x in (-0.02, w - 0.006):
            m.box(x, x + 0.026, -0.040, 0.0, z - 0.014, z + 0.014, "metal")
    m.box(-0.08, w + 0.08, -0.045, 0.0, h, h + 0.09, LIGHT)
    m.box(-0.085, w + 0.085, -0.075, 0.0, h + 0.09, h + 0.15, LIGHT)


def _w_industrial_grid(m, w, h, wall_t, v):
    yf = frame_depth(wall_t)
    m.yz([(-0.10, -0.085), (0.0, -0.085), (0.0, 0.06), (-0.10, 0.04)], -0.07, w + 0.07, LIGHT)   # pale stone sill
    m.box(0, w, 0, yf + 0.02, 0, 0.06, LIGHT)
    m.box(-0.10, w + 0.10, -0.06, 0.0, h, h + 0.22, LIGHT)                                        # stone lintel
    ix0, ix1, iz0, iz1 = _frame(m, w, h, yf, fw=0.05, fd=0.06, z0=0.06, mat="metal")
    nx = max(3, int((ix1 - ix0) / 0.42 + 0.5))
    nz = max(3, int((iz1 - iz0) / 0.46 + 0.5))
    sx, sz = (ix1 - ix0) / nx, (iz1 - iz0) / nz
    for i in range(1, nx):
        t = 0.034 if i % 3 == 0 else 0.018
        m.box(ix0 + i * sx - t / 2, ix0 + i * sx + t / 2, yf + 0.008, yf + 0.052, iz0, iz1, "metal")
    for j in range(1, nz):
        m.box(ix0, ix1, yf + 0.012, yf + 0.048, iz0 + j * sz - 0.009, iz0 + j * sz + 0.009, "metal")
    hole = None
    if v == 1:                                               # one light tipped open
        i, j = nx // 2, nz - 2
        hole = (ix0 + i * sx, ix0 + (i + 1) * sx, iz0 + j * sz, iz0 + (j + 1) * sz)
    gy = yf + 0.028
    if hole is None:
        _pane(m, ix0, ix1, iz0, iz1, gy)
    else:
        a, b, c, d = hole
        _pane(m, ix0, a, iz0, iz1, gy)
        _pane(m, b, ix1, iz0, iz1, gy)
        _pane(m, a, b, iz0, c, gy)
        _pane(m, a, b, d, iz1, gy)
        mark = m.mark()
        _sash(m, a + 0.014, b - 0.014, c + 0.014, d - 0.014, yf + 0.01, prof=0.022, mat="metal")
        m.turn_x(mark, yf + 0.03, d - 0.014, math.radians(26))


def _w_bathroom(m, w, h, wall_t, v):
    yf = frame_depth(wall_t) + 0.02
    _sill(m, w, yf, ov=0.05, proj=0.05)
    ix0, ix1, iz0, iz1 = _frame(m, w, h, yf, fw=0.055, fd=0.07)
    mark = m.mark()
    _sash(m, ix0 + 0.003, ix1 - 0.003, iz0 + 0.003, iz1 - 0.003, yf + 0.012, prof=0.04, nv=1)
    if v != 2:
        m.turn_x(mark, yf + 0.03, iz1 - 0.003, math.radians(22))  # top hung, pushed open
    m.box(-0.06, w + 0.06, -0.04, 0.0, h, h + 0.10, LIGHT)


def _w_display(m, w, h, wall_t, v, sill):
    yf = frame_depth(wall_t) - 0.03
    m.yz([(-0.10, -0.05), (0.0, -0.05), (0.0, 0.05), (-0.10, 0.03)], -0.065, w + 0.065, LIGHT)
    m.box(0, w, 0, yf + 0.02, 0, 0.05, LIGHT)
    ix0, ix1, iz0, iz1 = _frame(m, w, h, yf, fw=0.06, fd=0.09)
    transom = iz1 - 0.34
    m.box(ix0, ix1, yf - 0.01, yf + 0.09, transom - 0.025, transom + 0.025)
    n = max(1, int((ix1 - ix0) / 1.4 + 0.5))
    step = (ix1 - ix0) / n
    for i in range(1, n):
        m.box(ix0 + i * step - 0.02, ix0 + i * step + 0.02, yf + 0.01, yf + 0.07, iz0, transom - 0.025)
    _pane(m, ix0, ix1, iz0, transom - 0.025, yf + 0.04)
    _sash(m, ix0, ix1, transom + 0.025, iz1, yf + 0.025, prof=0.03, nv=max(1, int((ix1 - ix0) / 0.35) - 1))
    low = -min(sill, 0.45)
    if low < -0.2:                                           # panelled stall board under the pane
        m.box(0.0, w, -0.025, 0.0, low, -0.05, "wall_alt")
        n = max(1, int(w / 0.8 + 0.5))
        for i in range(n):
            a, b = w * i / n + 0.08, w * (i + 1) / n - 0.08
            m.box(a, b, -0.045, -0.025, low + 0.08, -0.12, "wall_alt")
    m.box(-0.06, w + 0.06, -0.04, 0.0, h, h + 0.10, LIGHT)


def _w_vent(m, w, h, wall_t, v):
    yf = 0.05
    ix0, ix1, iz0, iz1 = _frame(m, w, h, yf, fw=0.04, fd=0.06, z0=0.0, mat="metal")
    n = max(3, int((iz1 - iz0) / 0.07))
    step = (iz1 - iz0) / n
    for i in range(n):
        z = iz0 + i * step
        m.yz([(yf, z), (yf + 0.012, z), (yf + 0.05, z + step * 0.8), (yf + 0.038, z + step * 0.8)],
             ix0, ix1, "metal")
    m.box(-0.05, w + 0.05, -0.045, 0.0, -0.07, 0.0, LIGHT)
    m.box(-0.05, w + 0.05, -0.05, 0.0, h, h + 0.09, LIGHT)


# ---- door pieces

def _leaf(m, style, lw, lh, hx, hy, side, opened=True):
    """A door leaf hinged at (hx, hy), swung 90 degrees into the building. side: 'L' or 'R' jamb."""
    if not opened:
        for z in (0.25, lh - 0.35):
            m.box(hx - 0.01, hx + 0.01, hy - 0.02, hy + 0.01, z, z + 0.1, "metal")
        return
    x0, x1 = (hx, hx + lw) if side == "L" else (hx - lw, hx)
    free = x1 - 0.10 if side == "L" else x0 + 0.06
    y0, y1 = hy - 0.05, hy
    z0, z1 = 0.015, lh
    mark = m.mark()
    if style == "panel":
        m.box(x0, x1, y0, y1, z0, z1, DARK)
        cols = 2 if lw > 0.75 else 1
        rows = ((0.14, 0.62), (0.76, 1.50), (1.64, lh - 0.16))
        for c in range(cols):
            a = x0 + 0.09 + c * (lw - 0.09) / cols
            b = x0 + (c + 1) * (lw - 0.09) / cols
            for za, zb in rows:
                m.box(a, b, y0 - 0.012, y0, za, zb, DARK)
                m.box(a, b, y1, y1 + 0.012, za, zb, DARK)
    elif style == "flush":
        m.box(x0, x1, y0, y1, z0, z1, "metal")
        for i in range(5):
            z = 0.18 + i * 0.065
            m.box(x0 + 0.14, x1 - 0.14, y0 - 0.012, y0, z, z + 0.035, "metal")
        m.box(x0 + 0.03, x1 - 0.03, y0 - 0.008, y0, lh - 0.28, lh - 0.24, "metal")
    else:
        mat = "metal" if style == "glazed" else LIGHT
        stile = 0.075
        bottom = 0.26 if style == "glazed" else 0.16
        m.box(x0, x0 + stile, y0, y1, z0, z1, mat)
        m.box(x1 - stile, x1, y0, y1, z0, z1, mat)
        m.box(x0 + stile, x1 - stile, y0, y1, z0, z0 + bottom, mat)
        m.box(x0 + stile, x1 - stile, y0, y1, z1 - stile, z1, mat)
        if style == "french":
            for i in (1, 2, 3):
                z = z0 + bottom + (z1 - stile - z0 - bottom) * i / 4
                m.box(x0 + stile, x1 - stile, y0 + 0.012, y1 - 0.012, z - 0.013, z + 0.013, mat)
        _pane(m, x0 + stile, x1 - stile, z0 + bottom, z1 - stile, y0 + 0.022)
        if style == "glazed":
            m.box(x0 + 0.06, x1 - 0.06, y0 - 0.04, y0 - 0.02, 1.02, 1.06, "metal")
            for x in (x0 + 0.07, x1 - 0.09):
                m.box(x, x + 0.02, y0 - 0.02, y0, 1.02, 1.06, "metal")
    if style != "glazed":
        m.box(free, free + 0.04, y0 - 0.038, y0, 1.0, 1.045, "metal")
    m.turn_z(mark, hx, hy, math.radians(90 if side == "L" else -90))


def _doorway(m, x0, x1, h, y, leaf, double=False, opened=True, fw=0.07, mat=LIGHT, transom=True):
    """Jambs, head, a glazed light above 2.2 m when there is room, and the leaf or leaves."""
    m.box(x0, x0 + fw, y, y + 0.09, 0.0, h, mat)
    m.box(x1 - fw, x1, y, y + 0.09, 0.0, h, mat)
    m.box(x0 + fw, x1 - fw, y, y + 0.09, h - fw, h, mat)
    m.box(x0 + fw, x1 - fw, y - 0.02, y + 0.09, 0.0, 0.015, "metal")
    top = h - fw
    if transom and top >= 2.18 + 0.06 + 0.14:
        m.box(x0 + fw, x1 - fw, y - 0.01, y + 0.09, 2.18, 2.24, mat)
        inner = x1 - x0 - 2 * fw
        _sash(m, x0 + fw, x1 - fw, 2.24, top, y + 0.025, prof=0.03, nv=max(1, int(inner / 0.4) - 1), mat=mat)
        top = 2.18
    inner = x1 - x0 - 2 * fw
    hy = y + 0.07
    if double:
        _leaf(m, leaf, inner / 2 - 0.004, top - 0.01, x0 + fw, hy, "L", opened)
        _leaf(m, leaf, inner / 2 - 0.004, top - 0.01, x1 - fw, hy, "R", opened)
    else:
        _leaf(m, leaf, inner - 0.006, top - 0.01, x0 + fw, hy, "L", opened)


def _steps(m, x0, x1, y_in=0.0, reach=0.62):
    """Two shallow treads in front of a door; low enough to walk straight over."""
    m.box(x0, x1, -reach, y_in, 0.0, 0.05, LIGHT)
    m.box(x0 + 0.07, x1 - 0.07, -reach * 0.55, y_in, 0.05, 0.095, LIGHT)


def _recess(m, w, h, depth, wall_t, lining=0.1):
    """The lining of a set-back entrance: two side walls, a soffit and a floor."""
    for a, b in ((0.0, lining), (w - lining, w)):
        m.box(a, b, 0.002, depth + 0.09, 0.0, h, "wall_alt")
    m.box(lining, w - lining, 0.002, depth, h - 0.09, h, "wall_alt")
    m.box(lining, w - lining, 0.09, depth, h - 0.12, h - 0.09, "trim")
    for x0, x1 in ((lining, lining + 0.018), (w - lining - 0.018, w - lining)):
        m.box(x0, x1, 0.09, depth - 0.08, 0.14, 0.95, "trim")
        m.box(x0, x1, 0.09, depth - 0.08, 1.05, h - 0.2, "trim")
    return h - 0.12


# ---- doors

def _d_panelled(m, w, h, wall_t, v):
    yf = frame_depth(wall_t)
    _doorway(m, 0, w, h, yf, "panel", opened=v != 2)
    for a, b in ((-0.15, 0.0), (w, w + 0.15)):
        m.box(a, b, -0.075, 0.0, 0.0, h, LIGHT)               # pale stone / painted door case
        m.box(a - 0.02, b + 0.02, -0.095, 0.0, 0.0, 0.22, LIGHT)
    m.box(-0.17, w + 0.17, -0.085, 0.0, h, h + 0.20, LIGHT)
    m.box(-0.205, w + 0.205, -0.16, 0.0, h + 0.20, h + 0.27, LIGHT)
    m.box(-0.05, w + 0.05, -0.32, 0.0, 0.0, 0.06, "trim")


def _d_double(m, w, h, wall_t, v):
    yf = frame_depth(wall_t)
    _doorway(m, 0, w, h, yf, "panel", double=True, opened=v != 2)
    for a, b in ((-0.16, 0.0), (w, w + 0.16)):
        m.box(a, b, -0.08, 0.0, 0.0, h, LIGHT)
        m.box(a - 0.025, b + 0.025, -0.10, 0.0, 0.0, 0.26, LIGHT)
        m.box(a - 0.025, b + 0.025, -0.10, 0.0, h - 0.09, h, LIGHT)
    m.box(-0.19, w + 0.19, -0.09, 0.0, h, h + 0.16, LIGHT)
    m.box(-0.225, w + 0.225, -0.17, 0.0, h + 0.16, h + 0.21, LIGHT)
    if v == 1:
        m.box(-0.225, w + 0.225, -0.12, 0.0, h + 0.21, h + 0.30, LIGHT)
    else:                                                    # a pediment
        m.xz([(-0.215, h + 0.21), (w + 0.215, h + 0.21), (w / 2, h + 0.45)], -0.10, 0.0, LIGHT)
    _steps(m, -0.15, w + 0.15, reach=0.45)


def _d_glazed(m, w, h, wall_t, v):
    yf = frame_depth(wall_t)
    _doorway(m, 0, w, h, yf, "glazed", opened=v != 2, fw=0.055, mat="metal")
    for a, b in ((-0.075, 0.0), (w, w + 0.075)):
        m.box(a, b, -0.045, 0.0, 0.0, h, LIGHT)
    m.box(-0.08, w + 0.08, -0.06, 0.0, h, h + 0.115, LIGHT)
    m.box(-0.075, w + 0.075, -0.09, 0.0, h + 0.115, h + 0.15, LIGHT)


def _d_service(m, w, h, wall_t, v):
    yf = frame_depth(wall_t)
    _doorway(m, 0, w, h, yf, "flush", opened=v != 2, fw=0.065, mat="metal", transom=False)
    m.box(-0.085, w + 0.085, -0.05, 0.0, h, h + 0.12, LIGHT)
    m.box(-0.09, w + 0.09, -0.08, 0.0, h + 0.12, h + 0.16, LIGHT)
    m.box(w / 2 - 0.09, w / 2 + 0.09, -0.12, 0.0, h + 0.17, h + 0.26, "metal")   # the lamp box
    m.box(w / 2 - 0.06, w / 2 + 0.06, -0.10, -0.02, h + 0.15, h + 0.172, "glass", "glass")


def _d_stoop(m, w, h, wall_t, v):
    yf = frame_depth(wall_t)
    door_w = w - 0.46
    left = v != 1
    dx0, dx1 = (0.0, door_w) if left else (w - door_w, w)
    sx0, sx1 = (door_w, w) if left else (0.0, w - door_w)
    _doorway(m, dx0, dx1, h, yf, "panel", opened=v != 2)
    # the side light
    ix0, ix1, iz0, iz1 = _frame(m, sx1, h, yf, fw=0.05, fd=0.09, z0=0.0, x0=sx0)
    m.box(ix0, ix1, yf, yf + 0.07, 0.05, 0.62, "wall_alt")
    _sash(m, ix0, ix1, 0.62, iz1, yf + 0.025, prof=0.035, nh=3)
    # a pitched slate hood on pale brackets
    m.yz([(-0.62, h + 0.06), (0.0, h + 0.18), (0.0, h + 0.32), (-0.62, h + 0.13)], -0.18, w + 0.18, "roof")
    for x in (-0.14, w + 0.06):
        m.yz([(-0.42, h + 0.08), (0.0, h - 0.42), (0.0, h + 0.08)], x, x + 0.08, LIGHT)
    for a, b in ((-0.09, 0.0), (w, w + 0.09)):
        m.box(a, b, -0.055, 0.0, 0.0, h - 0.42, LIGHT)
    _steps(m, -0.2, w + 0.2, reach=0.75)


def _d_recessed(m, w, h, wall_t, v):
    depth = max(0.72, wall_t + 0.36)
    soffit = _recess(m, w, h, depth, wall_t)
    _doorway(m, 0.1, w - 0.1, soffit, depth - 0.01, "panel", double=True, opened=v != 2)
    m.box(-0.12, w + 0.12, -0.5, 0.0, h, h + 0.11, LIGHT)        # pale stone canopy slab
    m.box(-0.155, w + 0.155, -0.54, -0.5, h + 0.02, h + 0.16, LIGHT)
    for a, b in ((-0.11, 0.0), (w, w + 0.11)):
        m.box(a, b, -0.075, 0.0, 0.0, h, LIGHT)
    _steps(m, -0.12, w + 0.12, y_in=0.0, reach=0.66)
    m.box(0.1, w - 0.1, 0.0, depth - 0.12, 0.0, 0.095, "trim")


def _d_portal(m, w, h, wall_t, v):
    depth = max(0.52, wall_t + 0.2)
    soffit = _recess(m, w, h, depth, wall_t, lining=0.08)
    _doorway(m, 0.08, w - 0.08, soffit, depth - 0.01, "panel", double=w >= 1.6, opened=v != 2, fw=0.06)
    for a, b in ((-0.24, 0.0), (w, w + 0.24)):
        m.box(a, b, -0.11, 0.0, 0.0, h, LIGHT)
        m.box(a - 0.03, b + 0.03, -0.15, 0.0, 0.0, 0.34, LIGHT)
        m.box(a - 0.03, b + 0.03, -0.15, 0.0, h - 0.14, h - 0.06, LIGHT)
        m.box(a + 0.07, b - 0.07, -0.13, -0.11, 0.44, h - 0.24, LIGHT)      # sunk panel
    m.box(-0.27, w + 0.27, -0.13, 0.0, h, h + 0.26, LIGHT)
    n = int((w + 0.5) / 0.13)
    for i in range(n):
        x = -0.25 + i * (w + 0.5) / n
        m.box(x, x + 0.065, -0.17, -0.13, h + 0.2, h + 0.26, LIGHT)     # dentils
    m.box(-0.305, w + 0.305, -0.22, 0.0, h + 0.26, h + 0.34, LIGHT)
    if v == 1:
        m.xz([(-0.27, h + 0.34), (w + 0.27, h + 0.34), (w / 2, h + 0.41)], -0.14, 0.0, LIGHT)
    _steps(m, -0.2, w + 0.2, y_in=0.0, reach=0.55)
    m.box(0.08, w - 0.08, 0.0, depth - 0.12, 0.0, 0.095, "trim")


def _d_lobby(m, w, h, wall_t, v):
    depth = max(0.72, wall_t + 0.35)
    for a, b in ((0.0, 0.06), (w - 0.06, w)):
        m.box(a, b, 0.002, depth + 0.09, 0.0, h, "metal")
    m.box(0.06, w - 0.06, 0.002, depth, h - 0.08, h, "metal")
    top = h - 0.08
    door_w = min(1.9, w - 0.12)
    dx0, dx1 = (w - door_w) / 2, (w + door_w) / 2
    _doorway(m, dx0, dx1, top, depth - 0.01, "glazed", double=True, opened=v != 2, fw=0.05, mat="metal")
    for a, b in ((0.06, dx0), (dx1, w - 0.06)):
        if b - a > 0.12:
            _sash(m, a, b, 0.0, top, depth + 0.0, prof=0.04, d=0.06, nh=1, mat="metal")
    # a thin steel canopy on two ties
    m.box(-0.14, w + 0.14, -0.85, 0.0, h + 0.01, h + 0.07, "metal")
    m.box(-0.155, w + 0.155, -0.9, -0.85, h, h + 0.11, "metal")
    for x in (0.12, w - 0.15):
        m.yz([(-0.74, h + 0.07), (-0.70, h + 0.07), (0.0, h + 0.19), (0.0, h + 0.20)], x, x + 0.025, "metal")
    m.box(-0.1, w + 0.1, -0.4, 0.0, 0.0, 0.045, "trim")


def _d_shop(m, w, h, wall_t, v):
    yf = frame_depth(wall_t) - 0.02
    door_w = 1.3
    spot = v if w - door_w > 1.7 else (0 if v != 1 else 1)
    dx0 = {0: 0.0, 1: w - door_w, 2: (w - door_w) / 2}[spot]
    dx1 = dx0 + door_w
    top = h - 0.05
    transom = 2.28 if h >= 2.55 else h - 0.05
    # outer frame: pale painted timber around the dark glass
    m.box(0, 0.05, yf, yf + 0.1, 0, h, LIGHT)
    m.box(w - 0.05, w, yf, yf + 0.1, 0, h, LIGHT)
    m.box(0.05, w - 0.05, yf, yf + 0.1, top, h, LIGHT)
    for a, b in ((0.05, dx0), (dx1, w - 0.05)):
        if b - a < 0.3:
            m.box(a, b, yf, yf + 0.1, 0.0, transom, LIGHT)
            continue
        m.box(a, b, yf - 0.015, yf + 0.1, 0.0, 0.46, LIGHT)              # stall riser
        m.box(a + 0.08, b - 0.08, yf - 0.032, yf - 0.015, 0.09, 0.37, LIGHT)
        m.box(a, b, yf - 0.06, yf + 0.1, 0.46, 0.52, LIGHT)              # projecting sill
        n = max(1, int((b - a) / 1.15 + 0.5))
        step = (b - a) / n
        for i in range(n):
            x0, x1 = a + i * step, a + (i + 1) * step
            _sash(m, x0, x1, 0.52, transom, yf + 0.02, prof=0.028, d=0.05)
    # the door bay, standing open
    for x in (dx0, dx1 - 0.05):
        if 0.01 < x < w - 0.06:
            m.box(x, x + 0.05, yf - 0.01, yf + 0.1, 0.0, transom, LIGHT)
    _leaf(m, "glazed", door_w - 0.106, 2.18, dx0 + 0.05, yf + 0.08, "L", True)
    m.box(dx0 + 0.05, dx1 - 0.05, yf - 0.03, yf + 0.1, 0.0, 0.015, "metal")
    if transom < top:
        m.box(0.05, w - 0.05, yf - 0.02, yf + 0.1, transom, transom + 0.06, LIGHT)
        if top - transom - 0.06 > 0.1:
            n = max(3, int((w - 0.1) / 0.42 + 0.5))
            step = (w - 0.1) / n
            for i in range(n):
                _sash(m, 0.05 + i * step, 0.05 + (i + 1) * step, transom + 0.06, top, yf + 0.025,
                      prof=0.022, d=0.045)
    elif h - 2.2 > 0.12:
        m.box(dx0 + 0.05, dx1 - 0.05, yf, yf + 0.1, 2.2, top, LIGHT)
    # pilasters, fascia board and its cornice
    for a, b in ((-0.095, 0.0), (w, w + 0.095)):
        m.box(a, b, -0.05, 0.0, 0.0, h, "trim")
        m.box(a - 0.012, b + 0.012, -0.075, 0.0, 0.0, 0.46, "trim")
        m.box(a - 0.012, b + 0.012, -0.11, 0.0, h - 0.16, h, "trim")
    m.box(-0.105, w + 0.105, -0.075, 0.0, h, h + 0.28, "wall_alt")
    m.box(-0.11, w + 0.11, -0.14, 0.0, h + 0.28, h + 0.36, "trim")


def _d_shutter(m, w, h, wall_t, v):
    box_h = 0.30
    gap = h * (0.52, 0.48, 0.55)[v]                         # how far down the curtain has come
    for a, b in ((0.0, 0.065), (w - 0.065, w)):
        m.box(a, b, 0.015, 0.12, 0.0, h - box_h, "metal")
    m.box(-0.025, w + 0.025, -0.15, 0.0, h - box_h, h + 0.04, "metal")      # the roller box
    m.box(0.0, w, 0.0, 0.14, h - box_h, h, "metal")
    slats = max(3, int((h - box_h - gap) / 0.085))
    sh = (h - box_h - gap) / slats
    for i in range(slats):
        z = gap + i * sh
        m.yz([(0.075, z), (0.075, z + sh), (0.052, z + sh), (0.038, z + sh * 0.5), (0.052, z)],
             0.065, w - 0.065, "metal")
    m.box(0.05, w - 0.05, 0.03, 0.09, gap - 0.07, gap, "metal")
    for x in (w * 0.25, w * 0.72):
        m.box(x, x + 0.1, 0.015, 0.03, gap - 0.05, gap - 0.025, "metal")
    m.box(0.0, w, 0.0, 0.14, 0.0, 0.02, "metal")


def _d_garage(m, w, h, wall_t, v):
    yf = frame_depth(wall_t)
    for a, b in ((0.0, 0.09), (w - 0.09, w)):
        m.box(a, b, yf - 0.02, yf + 0.08, 0.0, h, "frame")
        inner = (a + 0.09, a + 0.13) if a == 0.0 else (a - 0.04, a)
        m.box(inner[0], inner[1], yf + 0.09, yf + 0.13, 0.0, h - 0.1, "metal")       # tracks
    m.box(0.09, w - 0.09, yf - 0.02, yf + 0.08, h - 0.1, h, "frame")
    # the sectional door, raised: the last panel hanging under the head, the rest laid back under the ceiling
    low = max(2.12, h - 0.48)                                # still clear to walk under
    m.box(0.13, w - 0.13, yf + 0.09, yf + 0.13, low, h - 0.09, "wall_alt")
    n = max(3, int((w - 0.4) / 0.55))
    step = (w - 0.4) / n
    for i in range(n):                                       # its raised fields
        m.box(0.2 + i * step + 0.05, 0.2 + (i + 1) * step - 0.05, yf + 0.072, yf + 0.09,
              low + 0.07, h - 0.15, "wall_alt")
    m.box(0.13, w - 0.13, yf + 0.06, yf + 0.09, low, low + 0.035, "metal")       # the bottom seal rail
    for i in range(3):
        y = yf + 0.16 + i * 0.52
        m.box(0.13, w - 0.13, y, y + 0.5, h - 0.11, h - 0.07, "wall_alt")
    for x in (0.09, w - 0.13):
        m.box(x, x + 0.04, yf + 0.13, yf + 1.75, h - 0.15, h - 0.11, "metal")
    for a, b in ((-0.12, 0.0), (w, w + 0.12)):
        m.box(a, b, -0.06, 0.0, 0.0, h, LIGHT)                                 # pale stone jambs
        m.box(a + 0.005, b - 0.005, -0.10, -0.06, 0.0, 0.5, "metal")          # corner guards
    m.box(-0.125, w + 0.125, -0.08, 0.0, h, h + 0.15, LIGHT)
    m.box(-0.12, w + 0.12, -0.12, 0.0, h + 0.15, h + 0.21, LIGHT)
    m.box(0.0, w, -0.45, yf - 0.02, 0.0, 0.025, "ground")


def _d_french(m, w, h, wall_t, v):
    yf = frame_depth(wall_t)
    if w >= 1.45:
        # one leaf stands open beside a fixed glazed light, so the door still reads from the street
        door_w = 1.2
        dx0, dx1 = (0.0, door_w) if v != 1 else (w - door_w, w)
        sx0, sx1 = (door_w, w) if v != 1 else (0.0, w - door_w)
        _doorway(m, dx0, dx1, h, yf, "french", opened=v != 2, fw=0.06)
        ix0, ix1, iz0, iz1 = _frame(m, sx1, h, yf, fw=0.05, fd=0.09, z0=0.0, x0=sx0)
        _sash(m, ix0, ix1, iz0, iz1, yf + 0.03, prof=0.04, nh=3)
    else:
        _doorway(m, 0, w, h, yf, "french", double=True, opened=v != 2, fw=0.06)
    m.box(-0.08, w + 0.08, -0.06, 0.0, h, h + 0.12, LIGHT)
    m.box(-0.105, w + 0.105, -0.11, 0.0, h + 0.12, h + 0.16, LIGHT)
    m.box(0.0, w, -0.06, 0.0, 0.0, 0.03, LIGHT)


def _w_tower(m, w, h, wall_t, v):
    """P370: the plain window of a tall building's shaft, the twin of the strips tall.skin() draws on shut floors."""
    y = 0.18
    ix0, ix1, iz0, iz1 = _frame(m, w, h, y - 0.05, fw=0.04, fd=0.07, z0=0.0, mat=STEEL)
    m.box(ix0, ix1, y, y + 0.012, iz0, iz1, "glass", "glass")
    n = 1 if w < 2.6 else (2 if w < 4.2 else 3)
    for i in range(1, n + 1):
        x = ix0 + (ix1 - ix0) * i / (n + 1)
        m.box(x - 0.025, x + 0.025, y - 0.04, y + 0.03, iz0, iz1, STEEL)
    if v:
        m.box(ix0, ix1, y + 0.03, y + 0.036, iz1 - (0.4 if v == 1 else 0.75) * (iz1 - iz0), iz1, LIGHT)     # a blind


_BUILDERS = {
    "tower_pane": lambda m, w, h, t, v, sill: _w_tower(m, w, h, t, v),
    "sash_1x1": lambda m, w, h, t, v, sill: _w_sash(m, w, h, t, v, 1),
    "sash_2x2": lambda m, w, h, t, v, sill: _w_sash(m, w, h, t, v, 2),
    "casement": lambda m, w, h, t, v, sill: _w_casement(m, w, h, t, v),
    "arched": lambda m, w, h, t, v, sill: _w_arched(m, w, h, t, v),
    "segmental": lambda m, w, h, t, v, sill: _w_segmental(m, w, h, t, v),
    "pivot": lambda m, w, h, t, v, sill: _w_pivot(m, w, h, t, v),
    "ribbon": lambda m, w, h, t, v, sill: _w_ribbon(m, w, h, t, v),
    "curtain": lambda m, w, h, t, v, sill: _w_curtain(m, w, h, t, v),
    "shuttered": lambda m, w, h, t, v, sill: _w_shuttered(m, w, h, t, v),
    "barred": lambda m, w, h, t, v, sill: _w_barred(m, w, h, t, v),
    "industrial_grid": lambda m, w, h, t, v, sill: _w_industrial_grid(m, w, h, t, v),
    "bathroom": lambda m, w, h, t, v, sill: _w_bathroom(m, w, h, t, v),
    "display": _w_display,
    "vent_louvre": lambda m, w, h, t, v, sill: _w_vent(m, w, h, t, v),
    "panel_single": lambda m, w, h, t, v, sill: _d_panelled(m, w, h, t, v),
    "panel_double": lambda m, w, h, t, v, sill: _d_double(m, w, h, t, v),
    "shop_glazed": lambda m, w, h, t, v, sill: _d_glazed(m, w, h, t, v),
    "service": lambda m, w, h, t, v, sill: _d_service(m, w, h, t, v),
    "stoop": lambda m, w, h, t, v, sill: _d_stoop(m, w, h, t, v),
    "recessed_steps": lambda m, w, h, t, v, sill: _d_recessed(m, w, h, t, v),
    "portal": lambda m, w, h, t, v, sill: _d_portal(m, w, h, t, v),
    "lobby": lambda m, w, h, t, v, sill: _d_lobby(m, w, h, t, v),
    "shopfront_transom": lambda m, w, h, t, v, sill: _d_shop(m, w, h, t, v),
    "roll_shutter": lambda m, w, h, t, v, sill: _d_shutter(m, w, h, t, v),
    "garage": lambda m, w, h, t, v, sill: _d_garage(m, w, h, t, v),
    "french": lambda m, w, h, t, v, sill: _d_french(m, w, h, t, v),
}


def variant_of(opening: dict, spec: dict) -> int:
    """0, 1 or 2: an open leaf, a lifted sash and such small differences, fixed by the seed."""
    if "variant" in opening:
        return int(opening["variant"]) % 3
    r = random.Random(f"{spec.get('seed', 0)}:{opening.get('id', '')}").random()
    return 0 if r < 0.68 else (1 if r < 0.9 else 2)


def opening_parts(opening: dict, spec: dict, variant: int | None = None) -> Mesh:
    """The opening's geometry in opening space. Unknown styles (the stub's 'plain') get a plain one."""
    style = opening.get("style")
    if style not in _BUILDERS:
        style = {"door": "panel_single", "shopfront": "shopfront_transom", "garage": "garage",
                 "balcony_door": "french", "vent": "vent_louvre"}.get(opening.get("kind"), "casement")
    m = Mesh()
    v = variant_of(opening, spec) if variant is None else variant
    _BUILDERS[style](m, opening["w"], opening["h"], spec.get("wall_t", 0.3), v, opening.get("sill", 0.0))
    if _on_alt_wall(opening, spec):
        # the light accent would vanish on a wall already wearing wall_alt: these openings take the dark accent
        m.solids = [(vs, fs, DARK if mat == LIGHT else mat, grp) for vs, fs, mat, grp in m.solids]
    return m


def _on_alt_wall(opening: dict, spec: dict) -> bool:
    """True when the opening sits on a wall_alt surface (curtain tower base floors, end_edges accent walls)."""
    st = spec.get("style") or {}
    if not st:
        return False
    try:
        floor = int(opening.get("floor", 0))
        edge = int(opening.get("edge", -1))
    except (TypeError, ValueError):
        return False
    if st.get("wall") == "curtain":
        base = st.get("base") or {}
        bf = max(1, min(int(spec.get("floors", 1)) - 1, int(base.get("floors", 1))))
        if floor < bf:
            return True
    return edge in [int(e) for e in (st.get("end_edges") or [])]


def inward_reach(opening: dict, spec: dict) -> float:
    """How far past the wall's inner face the model reaches into the building (open leaves, recesses), metres."""
    (_, _), (_, y1), (_, _) = opening_parts(opening, spec).bounds()
    return max(0.0, y1 - spec.get("wall_t", 0.3))


def passage_width(mesh: Mesh, opening: dict, z0=0.16, z1=2.1) -> float:
    """The widest straight way through the opening between heights z0 and z1, from the geometry alone."""
    spans = []
    for verts, _, _, _ in mesh.solids:
        xs, zs = [p[0] for p in verts], [p[2] for p in verts]
        if max(zs) <= z0 + 1e-4 or min(zs) >= z1 - 1e-4:
            continue
        spans.append((min(xs), max(xs)))
    best, at = 0.0, 0.0
    for a, b in sorted(spans):
        if a > at:
            best = max(best, min(a, opening["w"]) - at)
        at = max(at, b)
        if at >= opening["w"]:
            break
    return max(best, opening["w"] - max(at, 0.0))


# ------------------------------------------------------------------------------------------ Blender

CLAY = (0.62, 0.60, 0.57, 1.0)


def _material(name):
    import bpy
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name)
        mat.diffuse_color = CLAY
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = CLAY
            bsdf.inputs["Roughness"].default_value = 0.82
    return mat


def _blender_mesh(key, solids):
    """One mesh per distinct opening, shared by every object that looks like it."""
    import bpy
    mesh = bpy.data.meshes.get(key)
    if mesh is not None:
        return mesh
    verts, faces, slots, indices = [], [], [], []
    for sverts, sfaces, mat, _ in solids:
        if mat not in slots:
            slots.append(mat)
        base = len(verts)
        verts.extend(sverts)
        for f in sfaces:
            faces.append([base + i for i in f])
            indices.append(slots.index(mat))
    mesh = bpy.data.meshes.new(key)
    mesh.from_pydata(verts, [], faces)
    for name in slots:
        mesh.materials.append(_material(name))
    mesh.polygons.foreach_set("material_index", indices)
    mesh.update()
    return mesh


def placement_of(opening: dict, spec: dict):
    """(location in lot space, rotation about Z in radians) of the opening's own space."""
    a, d, _, _ = edge_frame(spec, opening["edge"])
    loc = (a[0] + d[0] * opening["u"], a[1] + d[1] * opening["u"],
           floor_base(spec, opening["floor"]) + opening["sill"])
    return loc, math.atan2(d[1], d[0])


def build_opening(opening: dict, spec: dict, collection) -> list:
    """Adds '<building>_<opening>_frame' (and '_glass') to the collection, in lot space."""
    import bpy
    spec = tall.at(spec, opening["floor"])
    v = variant_of(opening, spec)
    parts = opening_parts(opening, spec, v)
    loc, angle = placement_of(opening, spec)
    key = "op_{}_{:.3f}_{:.3f}_{:.3f}_{:.3f}_{}".format(
        opening.get("style"), opening["w"], opening["h"], opening.get("sill", 0.0), spec.get("wall_t", 0.3), v)
    made = []
    for group in ("frame", "glass"):
        solids = [s for s in parts.solids if s[3] == group]
        if not solids:
            continue
        mesh = _blender_mesh(f"{key}_{group}"[:63], solids)
        obj = bpy.data.objects.new(f"{spec['id']}_{opening['id']}_{group}", mesh)
        obj.location = loc
        obj.rotation_euler = (0.0, 0.0, angle)
        obj["opening_style"] = opening.get("style", "")
        collection.objects.link(obj)
        made.append(obj)
    return made


if __name__ == "__main__":
    from collections import Counter

    import stub

    for s in stub.fixtures():
        found = plan_openings(s)
        print(s["id"], len(found), "openings:", dict(Counter(o["style"] for o in found)))
