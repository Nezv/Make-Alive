"""P370 · Tall buildings: floors nobody can enter, setbacks, and facades cheap enough for forty floors.

A tall spec is a normal spec (spec.py) with `floors` = every floor up to the roof, and:
  "tower": {"from": 2,                 floors below this are built by the normal pipeline (doors, shops, windows)
            "tiers": [{"from": 2, "footprint": [...]}, ...]   the outline from that floor up (missing: the base's)
            "look": {...}}             the shaft's facade, see LOOK
  "closed": [3, 4, ...]                floors that are shut: a locked steel door on the stair, nothing behind it
  "decks": [9, 10, ...]                floors without outer walls (a building site, a parking garage)

The stair always runs from the street to the roof. A shut floor has a slab under the stair only, no rooms, no
furniture, and its facade is a skin of strips (6 triangles a window, not 1,000). An open shaft floor has a real
wall with real windows on the same bay grid, so nothing outside says which floors can be entered: the glass of the
game is opaque, and a third of the blinds are down everywhere.

Plain Python; the functions that draw take exterior.py's Geo and Building, never bpy.
"""
from __future__ import annotations

import math
import random

SLAB_ZONE = 0.30        # openings.SLAB: no hole reaches into the slab under the next floor
RAIL_H = 1.05
LOOK = {
    "bay": 3.0,         # wanted distance between window middles
    "pier": 1.2,        # wall between two windows
    "corner": 0.9,      # solid wall at every corner
    "sill": 0.85, "head": 2.65,     # window, over its floor
    "inset": 0.18,      # the glass behind the wall's face
    "mull": 1,          # vertical bars in a window
    "transom": 0.0,     # a horizontal bar this far under the head (0: none)
    "wall": "wall", "spandrel": None, "spandrel_o": 0.0,     # slots; spandrel None: as the wall; its depth
    "fins": None,       # {"w", "d", "every", "mat"}: piers standing proud from the first shaft floor to the top
    "band": None,       # {"every", "h", "d", "mat"}: ledges
    "balcony": None,    # {"edges": [..] | None, "every": 2, "at": 0, "d": 1.4, "solid": True}
    "blinds": 0.28,     # share of the windows with a blind down
    "slits": (),        # edges with one column of windows only (a slab's narrow ends)
}


def is_tall(spec) -> bool:
    return bool(spec.get("tower"))


def shut(spec, level) -> bool:
    return level in (spec.get("closed") or ())


def deck(spec, level) -> bool:
    return level in (spec.get("decks") or ())


def first(spec) -> int:
    """The first floor of the shaft (every floor, when the building is not a tall one)."""
    return int(spec["tower"]["from"]) if is_tall(spec) else int(spec["floors"])


def tiers(spec) -> list[dict]:
    """[{from, to, footprint}] of the shaft, bottom to top."""
    if not is_tall(spec):
        return []
    lo, hi = first(spec), int(spec["floors"])
    given = sorted(spec["tower"].get("tiers") or [{"from": lo, "footprint": spec["footprint"]}], key=lambda t: t["from"])
    if given[0]["from"] > lo:
        given = [{"from": lo, "footprint": spec["footprint"]}] + given
    return [{"from": t["from"], "to": (given[i + 1]["from"] if i + 1 < len(given) else hi),
             "footprint": [list(p) for p in t["footprint"]]} for i, t in enumerate(given)]


def footprint_at(spec, level):
    """The outline of floor `level` (the roof's level counts as the floor under it)."""
    level = min(level, int(spec["floors"]) - 1)
    for t in tiers(spec):
        if t["from"] <= level < t["to"]:
            return t["footprint"]
    return spec["footprint"]


def at(spec, level):
    """The spec as one floor sees it: its own footprint. The spec itself where nothing differs."""
    if not is_tall(spec) or footprint_at(spec, level) == spec["footprint"]:
        return spec
    out = dict(spec)
    out["footprint"] = footprint_at(spec, level)
    return out


def base_spec(spec):
    """The floors under the shaft, as an ordinary building of that height."""
    out = {k: v for k, v in spec.items() if k not in ("tower", "closed", "decks")}
    out["floors"] = first(spec)
    out["roof"] = {"kind": "parapet", "parapet_h": 0.9}
    return out


def top_spec(spec):
    """The building as its roof sees it: the last tier's outline at the full height, no fire escapes or fences."""
    if not is_tall(spec):
        return spec
    out = {k: v for k, v in spec.items() if k not in ("tower", "closed", "decks")}
    out["footprint"] = footprint_at(spec, spec["floors"] - 1)
    style = dict(spec.get("style") or {})
    style.update(fire_escape_edges=[], balcony="none", balcony_edges=[], base=None, edge_clear=None)
    if style.get("wall") == "curtain":
        style["wall"] = "panel"
    out["style"] = style
    out["program"] = None
    return out


def fb(spec, k) -> float:
    return 0.0 if k <= 0 else spec["ground_h"] + (k - 1) * spec["floor_h"]


def top_height(spec) -> float:
    """The highest point: the parapet or the stair box, with the crown on it."""
    z = fb(spec, spec["floors"])
    crown = spec["tower"].get("crown") or {}
    if isinstance(crown, str):
        crown = {"kind": crown}
    what = crown.get("kind")
    top = z + max(2.75 if spec.get("core") else 0.0, spec["roof"].get("parapet_h", 0.9))
    if what in ("frame", "fin"):
        top = max(top, z + crown.get("h", 4.5))
    if what in ("steps", "spire"):
        top = z + 2.75 + sum(3.6 - 0.5 * i for i in range(crown.get("n", 3)))
        if what == "spire":
            top += crown.get("h", 14.0)
    return round(top, 3)


def look(spec) -> dict:
    return {**LOOK, **((spec.get("tower") or {}).get("look") or {})}


# ----------------------------------------------------------------------------------------- the bay grid

def _edges(poly):
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        yield i, a, b, math.dist(a, b)


def bays(length, k, edge=0) -> list[tuple[float, float]]:
    """The windows of one edge of that length: [(u0, u1)]."""
    usable = length - 2 * k["corner"] + k["pier"]
    if edge in k["slits"]:
        w = min(1.3, length - 1.6)
        return [((length - w) / 2, (length + w) / 2)] if w > 0.5 else []
    n = int(usable / k["bay"] + 0.5)
    if n < 1 or usable / n - k["pier"] < 0.5:
        n = max(0, int(usable / (k["pier"] + 0.8)))
    if n < 1:
        return []
    step = usable / n
    x0 = k["corner"] - k["pier"] / 2
    return [(round(x0 + i * step + k["pier"] / 2, 4), round(x0 + (i + 1) * step - k["pier"] / 2, 4)) for i in range(n)]


def heights(spec, k) -> tuple[float, float]:
    """Sill and head over the floor, kept out of the slab."""
    return k["sill"], min(k["head"], spec["floor_h"] - SLAB_ZONE)


def balcony_bays(edge, count, k) -> set[int]:
    b = k["balcony"]
    if not b or (b.get("edges") is not None and edge not in b["edges"]):
        return set()
    return set(range(b.get("at", 0), count, b.get("every", 2)))


def windows(spec, level) -> list[dict]:
    """The real windows of an open shaft floor, in openings.py's format, on the shaft's own bay grid."""
    k = look(spec)
    sill, head = heights(spec, k)
    out = []
    for e, _, _, length in _edges(footprint_at(spec, level)):
        row = bays(length, k, e)
        doors = balcony_bays(e, len(row), k)
        for n, (u0, u1) in enumerate(row):
            s = min(sill, 0.12) if n in doors else sill
            out.append({"id": f"o{e}_{level}_{n}", "kind": "window", "edge": e, "floor": level, "u": u0,
                        "sill": round(s, 4), "w": round(u1 - u0, 4), "h": round(head - s, 4), "style": "tower_pane"})
    return out


def plan_openings(spec, planner) -> list[dict]:
    """The base's own openings (planner: openings._Planner's run on a spec) and the open shaft floors' windows."""
    if not is_tall(spec):
        return [o for o in planner(spec) if not shut(spec, o["floor"]) and not deck(spec, o["floor"])]
    out = [o for o in planner(base_spec(spec)) if not shut(spec, o["floor"]) and not deck(spec, o["floor"])]
    for level in range(first(spec), spec["floors"]):
        if not shut(spec, level) and not deck(spec, level):
            out += windows(spec, level)
    return out


# ----------------------------------------------------------------------------------------- what stands where

def runs(spec) -> list[dict]:
    """Stretches of the shaft of one kind: [{from, to, footprint, kind: open | shut | deck}]."""
    out = []
    for t in tiers(spec):
        for level in range(t["from"], t["to"]):
            kind = "deck" if deck(spec, level) else ("shut" if shut(spec, level) else "open")
            if out and out[-1]["kind"] == kind and out[-1]["to"] == level and out[-1]["footprint"] == t["footprint"] \
                    and kind != "open":
                out[-1]["to"] = level + 1
            else:
                out.append({"from": level, "to": level + 1, "footprint": t["footprint"], "kind": kind})
    return out


def _inset(poly, t):
    """The polygon moved inwards by t (counter-clockwise, convex or not, mitred)."""
    n = len(poly)
    out = []
    for i in range(n):
        a, b, c = poly[i - 1], poly[i], poly[(i + 1) % n]
        la, lb = math.dist(a, b), math.dist(b, c)
        n0 = ((b[1] - a[1]) / la, -(b[0] - a[0]) / la)
        n1 = ((c[1] - b[1]) / lb, -(c[0] - b[0]) / lb)
        s = max(0.15, 1.0 + n0[0] * n1[0] + n0[1] * n1[1])
        out.append((b[0] - (n0[0] + n1[0]) / s * t, b[1] - (n0[1] + n1[1]) / s * t))
    return out


def shut_walls(spec) -> list[tuple[list, float, float, str]]:
    """The collision of the shaft's shut floors and the decks' parapets: [(plan quad, z0, z1, kind)]."""
    out = []
    for r in runs(spec):
        if r["kind"] == "open":
            continue
        poly = r["footprint"]
        inner = _inset(poly, spec["wall_t"])
        n = len(poly)
        spans = [(fb(spec, r["from"]), fb(spec, r["to"]))] if r["kind"] == "shut" else \
            [(fb(spec, k), fb(spec, k) + RAIL_H) for k in range(r["from"], r["to"])]
        for i in range(n):
            j = (i + 1) % n
            for z0, z1 in spans:
                out.append(([tuple(poly[i]), tuple(poly[j]), inner[j], inner[i]], z0, z1, r["kind"]))
    return out


def slab_rects(spec, level):
    """What of slab `level` is made: 'full', or 'core' where both the floor over it and the one under it are shut."""
    if level <= 0 or level >= spec["floors"]:
        return "full"
    return "core" if shut(spec, level) and shut(spec, level - 1) else "full"


# ----------------------------------------------------------------------------------------- the shaft's skin

def _quad(g, fr, u0, u1, o, z0, z1, mat):
    g.face_out([fr.p(u0, o, z0), fr.p(u1, o, z0), fr.p(u1, o, z1), fr.p(u0, o, z1)], fr.n3, mat)


def _side(g, fr, u, o0, o1, z0, z1, mat, way):
    g.face_out([fr.p(u, o0, z0), fr.p(u, o1, z0), fr.p(u, o1, z1), fr.p(u, o0, z1)],
               (fr.t3[0] * way, fr.t3[1] * way, 0.0), mat)


def _flat(g, fr, u0, u1, o0, o1, z, mat, up):
    g.face_out([fr.p(u0, o0, z), fr.p(u1, o0, z), fr.p(u1, o1, z), fr.p(u0, o1, z)], (0, 0, 1 if up else -1), mat)


def skin(g, frames, spec, k, k0, k1, rng, detail=True):
    """The strips of the shut floors k0..k1 on one outline: full-height piers, their reveals, one pane behind each
    column of windows, a spandrel over every floor line."""
    zlo, zhi = fb(spec, k0), fb(spec, k1)
    sill, head = heights(spec, k)
    fh = spec["floor_h"]
    wall, sp = k["wall"], k["spandrel"] or k["wall"]
    inset, so = k["inset"], k["spandrel_o"]
    for e, fr in enumerate(frames):
        row = bays(fr.L, k, e)
        doors = balcony_bays(e, len(row), k)
        g.part()
        at_u = 0.0
        for u0, u1 in row:                                      # the wall between the columns of windows
            if u0 - at_u > 1e-3:
                _quad(g, fr, at_u, u0, 0.0, zlo, zhi, wall)
            at_u = u1
        if fr.L - at_u > 1e-3:
            _quad(g, fr, at_u, fr.L, 0.0, zlo, zhi, wall)
        for n, (u0, u1) in enumerate(row):
            g.part()
            _quad(g, fr, u0, u1, -inset, zlo, zhi, "glass")
            if detail:
                _side(g, fr, u0, -inset, 0.0, zlo, zhi, wall, 1)
                _side(g, fr, u1, -inset, 0.0, zlo, zhi, wall, -1)
            s = 0.12 if n in doors else sill
            g.part()
            lo = zlo
            for level in range(k0, k1 + 1):                     # the spandrel under each floor's windows
                hi = min(zhi, fb(spec, level) + (s if level < k1 else 0.0))
                if hi - lo > 1e-3:
                    _quad(g, fr, u0, u1, so, lo, hi, sp)
                    if detail:
                        if level < k1:
                            _flat(g, fr, u0, u1, -inset, so, hi, sp, True)
                        if level > k0:
                            _flat(g, fr, u0, u1, -inset, so, lo, sp, False)
                lo = fb(spec, level) + head if level < k1 else zhi
            if not detail:
                continue
            for m in range(1, int(k["mull"]) + 1):
                u = u0 + (u1 - u0) * m / (int(k["mull"]) + 1)
                g.part()
                _quad(g, fr, u - 0.03, u + 0.03, -inset + 0.05, zlo, zhi, "metal")
                _side(g, fr, u - 0.03, -inset, -inset + 0.05, zlo, zhi, "metal", -1)
                _side(g, fr, u + 0.03, -inset, -inset + 0.05, zlo, zhi, "metal", 1)
            for level in range(k0, k1):
                z = fb(spec, level)
                if k["transom"]:
                    _quad(g, fr, u0, u1, -inset + 0.045, z + head - k["transom"] - 0.03, z + head - k["transom"] + 0.03,
                          "metal")
                if rng.random() < k["blinds"]:                  # a blind, let down a little or all the way
                    down = rng.choice((0.35, 0.5, 0.8, 1.0)) * (head - s)
                    _quad(g, fr, u0, u1, -inset + 0.012, z + head - down, z + head, "wall_alt")


def dress(G, frames, ol, spec, k, k0, k1, z_top=None):
    """What stands proud of the wall on one tier, over shut and open floors alike: fins, ledges, balconies."""
    g = G["shaft"]
    zlo, zhi = fb(spec, k0), z_top if z_top is not None else fb(spec, k1)
    fins = k["fins"]
    for e, fr in enumerate(frames):
        row = bays(fr.L, k, e)
        if fins and row:
            step = (row[1][0] - row[0][0]) if len(row) > 1 else row[0][1] - row[0][0] + k["pier"]
            middles = [row[0][0] - k["pier"] / 2 + i * step for i in range(len(row) + 1)]
            for i, u in enumerate(middles):
                if i % fins.get("every", 1):
                    continue
                w = fins["w"] / 2
                g.ebox(fr, max(0.0, u - w), min(fr.L, u + w), 0.0, fins["d"], zlo, zhi + fins.get("over", 0.0),
                       fins.get("mat", k["wall"]), skip=("back", "bottom") + (() if fins.get("over") else ("top",)))
        doors = balcony_bays(e, len(row), k)
        if doors:
            b = k["balcony"]
            d = b.get("d", 1.4)
            for level in range(k0, k1):
                z = fb(spec, level)
                for n in doors:
                    u0, u1 = row[n][0] - b.get("side", 0.35), row[n][1] + b.get("side", 0.35)
                    g.ebox(fr, u0, u1, 0.0, d, z - 0.18, z, b.get("mat", "ground"), skip=("back",))
                    if b.get("solid", True):
                        g.ebox(fr, u0, u1, d - 0.08, d, z, z + 1.0, b.get("rail", "wall_alt"), skip=("bottom",))
                        for a, c in ((u0, u0 + 0.06), (u1 - 0.06, u1)):
                            g.ebox(fr, a, c, 0.0, d - 0.08, z, z + 1.0, b.get("rail", "wall_alt"), skip=("back", "bottom", "front"))
                    else:
                        gm = G["metal"]
                        gm.ebox(fr, u0, u1, d - 0.05, d, z + 0.96, z + 1.02, "metal", skip=("bottom",))
                        gm.ebox(fr, u0, u1, d - 0.03, d - 0.02, z + 0.08, z + 0.9, "glass", skip=("top", "bottom", "left", "right"))
                        for a, c in ((u0, u0 + 0.04), (u1 - 0.04, u1)):
                            gm.ebox(fr, a, c, 0.0, d, z + 0.96, z + 1.02, "metal", skip=("back", "bottom"))
                            gm.ebox(fr, a, c, d - 0.05, d, z, z + 0.96, "metal", skip=("back", "bottom", "top"))
    band = k["band"]
    if band:
        for level in range(k0 + band.get("at", 0), k1 + 1, band.get("every", 1)):
            z = fb(spec, level) + band.get("z", -0.35)
            if z < zlo - 1e-3 or z + band["h"] > zhi + 1e-3:
                continue
            o = band["d"]
            g.sweep(ol, [(0.0, z), (o, z), (o, z + band["h"]), (0.0, z + band["h"])], band.get("mat", "wall_alt"))


def open_floor(G, X, ol, spec, k, level, openings, wall_t, bottom=None):
    """A real wall ring with real holes for one shaft floor that can be entered."""
    z0, z1 = fb(spec, level), fb(spec, level + 1)
    holes = {i: [] for i in range(ol.n)}
    for o in openings:
        if o["floor"] == level:
            holes[o["edge"]].append([o["u"], o["u"] + o["w"], z0 + o["sill"], z0 + o["sill"] + o["h"]])
    zs = sorted({z0, z1, *[v for hs in holes.values() for h in hs for v in h[2:]]})
    X._build_shell(G["walls"], ol, wall_t, holes, zs, lambda e, z: k["wall"], lambda e, z: "interior_wall")
    sp = k["spandrel"]
    if sp and sp != k["wall"]:
        g = G["shaft"]
        for e, hs in holes.items():
            fr = ol.frames[e]
            for u0, u1, a, b in hs:
                o = max(0.004, k["spandrel_o"])
                _quad(g, fr, u0, u1, o, z0, a, sp)
                _quad(g, fr, u0, u1, o, b, z1, sp)


def deck_floor(G, ol, spec, level, wall_t, rng, mat="ground"):
    """A floor without walls: the edge beam, a parapet, columns behind it."""
    g = G["shaft"]
    z0, z1 = fb(spec, level), fb(spec, level + 1)
    site = (spec["tower"] or {}).get("deck") == "site"
    for fr in ol.frames:
        g.ebox(fr, 0.0, fr.L, -wall_t, 0.0, z0 - 0.35, z0 + 0.004, mat)
        if site:                                  # scaffold rail: two bars and posts
            gm = G["metal"]
            for h in (0.55, RAIL_H):
                gm.ebox(fr, 0.1, fr.L - 0.1, -0.12, -0.07, z0 + h - 0.03, z0 + h + 0.03, "metal")
            n = max(2, int(fr.L / 2.4))
            for i in range(n + 1):
                u = 0.12 + (fr.L - 0.24) * i / n
                gm.ebox(fr, u - 0.03, u + 0.03, -0.13, -0.07, z0, z0 + RAIL_H, "metal", skip=("bottom",))
        else:
            g.ebox(fr, 0.0, fr.L, -wall_t, 0.0, z0 + 0.004, z0 + RAIL_H, spec["tower"].get("deck_mat", "wall"), skip=("bottom",))
        n = max(1, round(fr.L / 6.0))
        for i in range(n):
            u = fr.L * i / n + 0.25
            g.ebox(fr, u, u + 0.45, -0.5 if site else -0.6, -0.05, z0, z1 - 0.2, mat, skip=("top", "bottom"))


def columns(spec, level):
    """Plan rectangles of the inner columns of a deck floor (also its collision)."""
    poly = footprint_at(spec, level)
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    c = spec["core"]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    nx, ny = max(1, round((x1 - x0) / 6.5)), max(1, round((y1 - y0) / 6.5))
    out = []
    for i in range(1, nx):
        for j in range(1, ny):
            x, y = x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny
            if c["x"] - 1.9 < x < c["x"] + c["w"] + 1.9 and c["y"] - 1.9 < y < c["y"] + c["d"] + 1.9:
                continue
            out.append((x - 0.25, y - 0.25, x + 0.25, y + 0.25))
    return out


def terraces(spec) -> list[dict]:
    """The flat roofs where a tier steps in: [{z, outer, inner, edge_h}]."""
    out, below = [], spec["footprint"]
    for t in tiers(spec):
        if t["footprint"] != below:
            out.append({"z": fb(spec, t["from"]), "outer": below, "inner": t["footprint"]})
        below = t["footprint"]
    return out


def crane(G, x, y, z, reach, rng):
    """A tower crane standing on the top deck, stopped where it was the day it ended."""
    g = G["shaft"]
    h, s = 15.0, 0.8
    for a, b in ((-s, -s), (s, -s), (s, s), (-s, s)):
        g.beam((x + a, y + b, z), (x + a, y + b, z + h), 0.14, 0.14, "wall_alt")
    n = 7
    for i in range(n):
        z0, z1 = z + h * i / n, z + h * (i + 1) / n
        for p, q in (((-s, -s), (s, -s)), ((s, -s), (s, s)), ((s, s), (-s, s)), ((-s, s), (-s, -s))):
            if i % 2:
                p, q = q, p
            g.beam((x + p[0], y + p[1], z0), (x + q[0], y + q[1], z1), 0.07, 0.07, "wall_alt")
    a = rng.uniform(0, 2 * math.pi)
    d = (math.cos(a), math.sin(a))

    def p(r, up, side=0.0):
        return (x + d[0] * r - d[1] * side, y + d[1] * r + d[0] * side, z + h + up)

    for side in (-0.55, 0.55):
        g.beam(p(-7.5, 0.4, side), p(reach, 0.4, side), 0.12, 0.12, "wall_alt")
    g.beam(p(-1.0, 1.7), p(reach - 1.0, 1.7), 0.12, 0.12, "wall_alt")
    m = int(reach / 2.2)
    for i in range(m):
        r = reach * i / m
        for side in (-0.55, 0.55):
            g.beam(p(r, 0.4, side), p(r + 1.1, 1.7), 0.06, 0.06, "wall_alt")
            g.beam(p(r + 1.1, 1.7), p(r + 2.2, 0.4, side), 0.06, 0.06, "wall_alt")
    g.beam(p(0, 0), p(0, 4.5), 0.5, 0.5, "wall_alt")
    g.beam(p(0, 4.4), p(reach * 0.7, 1.7), 0.05, 0.05, "metal")
    g.beam(p(0, 4.4), p(-7.2, 0.5), 0.05, 0.05, "metal")
    g.obox(p(-6.6, -0.5), (d[0] * 1.0, d[1] * 1.0, 0), (-d[1] * 0.7, d[0] * 0.7, 0), (0, 0, 0.9), "ground")
    g.obox(p(1.3, -0.4, 1.0), (d[0] * 0.8, d[1] * 0.8, 0), (-d[1] * 0.6, d[0] * 0.6, 0), (0, 0, 1.0), "wall_alt")
    r = reach * 0.62
    g.beam(p(r, 0.4), p(r, -9.0), 0.04, 0.04, "metal")
    g.obox(p(r, -9.3), (0.2, 0, 0), (0, 0.2, 0), (0, 0, 0.35), "metal")


def crown(G, X, spec, top):
    """What ends a tall building: 'steps' (deco), 'frame' (an open grid round the plant), 'spire', 'fin'."""
    kind = (spec["tower"].get("crown") or {})
    if isinstance(kind, str):
        kind = {"kind": kind}
    what = kind.get("kind")
    if not what:
        return
    g = G["roof"]
    poly = top.poly
    z = top.roof_z
    if what in ("frame", "fin"):                             # the facade goes on past the roof
        h = kind.get("h", 4.5)
        n_mat = kind.get("mat", "wall")
        for fr in top.frames:
            n = max(1, round(fr.L / kind.get("bay", 3.0)))
            for i in range(n + 1):
                u = min(max(fr.L * i / n, 0.2), fr.L - 0.2)
                G["shaft"].ebox(fr, u - 0.2, u + 0.2, -0.45, 0.0, top.wall_top, z + h, n_mat, skip=("bottom",))
            G["shaft"].ebox(fr, 0.0, fr.L, -0.45, 0.02, z + h - 0.6, z + h, n_mat)
            if h > 6:
                G["shaft"].ebox(fr, 0.0, fr.L, -0.3, 0.0, z + h / 2 - 0.15, z + h / 2 + 0.15, n_mat)
    if what in ("steps", "spire"):
        c = spec["core"]
        cx, cy = c["x"] + c["w"] / 2, c["y"] + c["d"] / 2
        box = X._stair_box_rect(top, X._core_rect(top))
        z0 = z + 2.75
        if box is None:
            return
        # the plant room stands on the stair box, each step smaller
        r = [box[0] - 0.02, box[1] - 0.02, box[2] + 0.02, box[3] + 0.02]
        for i in range(kind.get("n", 3)):
            if r[2] - r[0] < 1.0 or r[3] - r[1] < 1.0:
                break
            hh = 3.4 - 0.5 * i
            g.wbox(r[0], r[2], r[1], r[3], z0, z0 + hh, "wall", skip=("-z",))
            G["trim"].wbox(r[0] - 0.12, r[2] + 0.12, r[1] - 0.12, r[3] + 0.12, z0 + hh - 0.02, z0 + hh + 0.22, "wall_alt")
            z0 += hh + 0.2
            r = [r[0] + 0.7, r[1] + 0.8, r[2] - 0.7, r[3] - 0.8]
        if what == "spire":
            G["metal"].pipe((cx, cy, z0), (cx, cy, z0 + kind.get("h", 14.0) * 0.45), 0.42, "metal", n=8, r1=0.26)
            G["metal"].pipe((cx, cy, z0 + kind.get("h", 14.0) * 0.45), (cx, cy, z0 + kind.get("h", 14.0)), 0.2, "metal", n=6, r1=0.03)


def build(spec, openings, G, X, base, top):
    """The whole shaft: skin, open floors, decks, terraces, crown. `base` and `top` are exterior.Buildings."""
    k = look(spec)
    rng = random.Random(f"tall:{spec.get('seed', 0)}:{spec['id']}")
    wt = float(spec["wall_t"])
    for t in tiers(spec):
        ol = X.Outline(t["footprint"])
        levels = range(t["from"], t["to"])
        skinned = [lv for lv in levels if not deck(spec, lv)]
        for r in runs(spec):
            if r["from"] not in levels:
                continue
            if r["kind"] == "shut":
                skin(G["shaft"], ol.frames, spec, k, r["from"], r["to"], rng)
            elif r["kind"] == "open":
                open_floor(G, X, ol, spec, k, r["from"], openings, wt)
            else:
                for level in range(r["from"], r["to"]):
                    deck_floor(G, ol, spec, level, wt, rng)
                    for x0, y0, x1, y1 in columns(spec, level):
                        G["shaft"].wbox(x0, x1, y0, y1, fb(spec, level), fb(spec, level + 1) - 0.2, "ground", skip=("-z", "+z"))
        if skinned:
            last = t["to"] == spec["floors"] and skinned[-1] == spec["floors"] - 1
            dress(G, ol.frames, ol, spec, k, skinned[0], skinned[-1] + 1,
                  z_top=top.wall_top - 0.1 if last and k["fins"] and k["fins"].get("over") is None else None)
    for t in terraces(spec):                                  # setbacks: a deck behind the lower wall's parapet
        ol = X.Outline(t["outer"])
        z, ph = t["z"], spec["tower"].get("terrace_h", 1.0)
        X._build_shell(G["roof"], ol, wt, {i: [] for i in range(ol.n)}, [z, z + ph], lambda e, zz: k["wall"],
                       lambda e, zz: k["wall"])
        G["roof"].fill([ol.offset(-wt), [tuple(p) for p in reversed(X.Outline(t["inner"]).poly)]], z + 0.004, "roof")
        G["trim"].sweep(ol, [(-wt - 0.05, z + ph), (-wt - 0.05, z + ph + 0.1), (0.07, z + ph + 0.1), (0.07, z + ph - 0.06),
                             (0.0, z + ph - 0.06)], "wall_alt")
    if not deck(spec, spec["floors"] - 1) or spec["tower"].get("deck") != "site":
        ol = X.Outline(top.poly)
        X._build_shell(G["walls"], ol, wt, {i: [] for i in range(ol.n)}, [top.roof_z, top.wall_top],
                       lambda e, z: k["wall"], lambda e, z: "wall")
    crown(G, X, spec, top)


# ----------------------------------------------------------------------------------------- the shut stairs

def shut_plan(spec, st, TC):
    """The walls round the stair on a shut floor: [(x0, y0, x1, y1)], centred on the core's edges like the others."""
    x0, y0, x1, y1 = st["core"]
    h = TC / 2
    return [(round(x0 - h, 4), round(y0 - h, 4), round(x1 + h, 4), round(y0 + h, 4)),
            (round(x0 - h, 4), round(y1 - h, 4), round(x1 + h, 4), round(y1 + h, 4)),
            (round(x0 - h, 4), round(y0 + h, 4), round(x0 + h, 4), round(y1 - h, 4)),
            (round(x1 - h, 4), round(y0 + h, 4), round(x1 + h, 4), round(y1 - h, 4))]


def shut_door(st, TC):
    """The locked door on a shut floor's landing: (axis, plane coordinate of the wall's stair face, u middle, way in)."""
    k = 1 if st["axis"] == "y" else 0
    o = 1 - k
    x = st["core"]
    c = x[k] + TC / 2 if st["end"] == "lo" else x[k + 2] - TC / 2
    zone = st["zone"]
    return k, c, (zone[o] + zone[o + 2]) / 2, 1 if st["end"] == "lo" else -1
