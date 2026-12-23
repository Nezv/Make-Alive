"""P370 · The buildings of the third city wave, written out one by one (library.py adds them after its own 66).

`entries()` gives [{"id", "name", "role", "spec"}] in id order; the same list on every machine. Each spec is a normal
spec.py spec whose footprint, floors and style are chosen here instead of rolled; what is not chosen comes from
spec._style with the entry's seed. Tall ones carry the `tower`, `closed` and `decks` of tall.py. Plain Python.

    python tools/P242_City_WaveFour/buildings/wave5.py [--check]     lists them; --check plans every floor
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import interior as I  # noqa: E402
import openings as O  # noqa: E402
import spec as S  # noqa: E402
import tall  # noqa: E402

_R = S._r


def _rect(x0, y0, x1, y1, cut=0.0):
    """A rectangle's outline from its front left corner, counter-clockwise; `cut` chamfers the four corners."""
    x0, y0, x1, y1 = _R(x0), _R(y0), _R(x1), _R(y1)
    if not cut:
        return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
    c = _R(cut)
    return [[_R(x0 + c), y0], [_R(x1 - c), y0], [x1, _R(y0 + c)], [x1, _R(y1 - c)], [_R(x1 - c), y1], [_R(x0 + c), y1],
            [x0, _R(y1 - c)], [x0, _R(y0 + c)]]


def make(num, name, role, w, d, floors, *, sector="centre", use="commercial", program=None, size=None, gh=4.2, fh=3.3,
         wt=0.3, front=3.0, side=1.5, back=1.5, cut=0.0, poly=None, core=None, lobby=True, roof=None, style=None,
         corner=None, seed=None, tower=None, opened=(), apron=None, streets=None, doors=None, windows=None, fill=None,
         plan=None, extras=None, lawn=False):
    """One entry. `core`: (x, y) of the stair core from the building's front left corner (None: in the middle,
    False: no stair); `style` goes over what spec._style rolls; `opened`: the shaft floors that can be entered."""
    seed = 5000 + num if seed is None else seed
    left = right = side
    if corner == "left":
        left = front
    if corner == "right":
        right = front
    x0, y0 = left, front
    foot = _rect(x0, y0, x0 + w, y0 + d, cut) if poly is None else [[_R(x0 + p[0]), _R(y0 + p[1])] for p in poly]
    if core is False:
        crect = None
    else:
        cd = _R(max(S.CORE_MIN_D, S.stair_depth_needed(max(gh, fh if floors > 1 else gh))) + 0.1)
        cw = 4.7 if lobby else 3.1
        cx, cy = core if core else ((w - cw) / 2, (d - cd) / 2)
        crect = {"x": _R(x0 + cx), "y": _R(y0 + cy), "w": _R(cw), "d": cd}
    edges = [0] if streets is None else list(streets)
    if streets is None and corner:
        edges.append((3 if corner == "left" else 1) if not cut else (7 if corner == "left" else 1))
    spec = {"id": f"lib_{num}", "seed": seed, "use": use, "size": size or (5 if floors > 6 else 4 if w * d > 330 else 3),
            "sector": sector,
            "lot": {"w": _R(left + w + right), "d": _R(front + d + back), "apron": _R(apron or min(front, 3.0)),
                    "street_sides": ["front"] + ([corner] if corner else [])},
            "placement": {"x": 0.0, "y": 0.0, "rot": 0.0}, "shape": "rect" if not cut else "cut", "corner": corner,
            "footprint": foot, "street_edges": edges, "floors": floors, "ground_h": gh, "floor_h": fh, "wall_t": wt,
            "roof": roof or {"kind": "parapet", "parapet_h": 1.0}, "core": crect}
    if lawn:
        spec["lot"]["lawn"] = True
    if doors:
        spec["doors"] = [[*o, None][:4] for o in doors]
    if windows:
        spec["windows"] = [list(o) for o in windows]
    if fill:
        spec["fill"] = {str(e): how for e, how in fill.items()}
    if plan:
        spec["plan"] = {str(level): {"rooms": [list(r) for r in rooms], "rest": rest} for level, (rooms, rest) in plan.items()}
    if extras:                                              # x and y are written from the building's front left corner
        spec["extras"] = [{k: (_R(v + x0) if k in ("x", "x0", "x1") else _R(v + y0) if k in ("y", "y0", "y1") else v)
                           for k, v in x.items()} for x in extras]
    rolled = S._style(spec)
    rolled.update(style or {})
    spec["style"] = rolled
    if program:
        spec["program"] = program
    if tower:
        t = dict(tower)
        lo = t["from"]
        t["tiers"] = [{"from": f, "footprint": _rect(x0 + ix, y0 + iy, x0 + w - ix, y0 + d - (by if by is not None else iy), c)}
                      for f, ix, iy, by, c in t.pop("steps", ())]
        if not t["tiers"]:
            t["tiers"] = [{"from": lo, "footprint": copy.deepcopy(foot)}]
        spec["tower"] = t
        decks = spec.get("decks") or t.pop("decks", [])
        spec["decks"] = sorted(decks)
        spec["closed"] = [k for k in range(lo, floors) if k not in opened and k not in decks]
    return {"id": spec["id"], "name": name, "role": role, "spec": spec}


# --------------------------------------------------------------------------------- tall ones: 8 to 40 floors

def _stone(**k):
    """A stone or brick front's shaft: deep small windows, piers."""
    return {"bay": 2.9, "pier": 1.45, "corner": 1.1, "sill": 0.8, "head": 2.6, "inset": 0.2, "mull": 1, "transom": 0.55, **k}


def _glass(**k):
    return {"bay": 1.6, "pier": 0.10, "corner": 0.25, "sill": 0.35, "head": 2.95, "inset": 0.07, "mull": 0,
            "wall": "metal", "spandrel": "trim", "spandrel_o": -0.02, "blinds": 0.16, **k}


def _concrete(**k):
    return {"bay": 3.4, "pier": 0.7, "corner": 0.8, "sill": 0.95, "head": 2.75, "inset": 0.3, "mull": 2, **k}


SHOPS = {"wall": "stone", "ground": "shopfront", "shopfront": "shopfront_transom", "sign": "fascia", "awnings": False,
         "balcony": "none", "balcony_edges": [], "fire_escapes": False, "fire_escape_edges": [], "end_edges": [], "base": None}
LOBBY = {**SHOPS, "ground": "lobby", "door": "panel_double", "sign": "fascia"}


def towers():
    T = make
    out = [
        # eight and nine floors: the step between the walk-ups and the towers
        T(101, "narrow brick infill, 8 floors", "midrise", 14, 15, 8, sector="old_town", use="mixed", fh=3.1, lobby=False,
          style={**SHOPS, "wall": "brick", "window": "sash_1x1", "cornice": "dentil", "string_courses": True},
          tower={"from": 2, "look": _stone(bay=2.4, pier=1.25, sill=0.8, head=2.45, spandrel=None,
                                           band={"every": 3, "h": 0.22, "d": 0.12, "z": -0.3})}, opened=(2, 7)),
        T(102, "office with ribbon windows, 8 floors", "midrise", 24, 16, 8, sector="modern", fh=3.3,
          style={**LOBBY, "wall": "panel", "window": "ribbon", "cornice": "slab"},
          tower={"from": 2, "look": _concrete(bay=7.0, pier=0.35, corner=0.35, sill=1.0, head=2.6, mull=5, inset=0.22)},
          opened=(2, 7)),
        T(103, "hotel, 9 floors", "hotel", 22, 17, 9, use="commercial", program="hotel", fh=3.0,
          style={**LOBBY, "wall": "stone", "window": "sash_1x1", "cornice": "heavy", "string_courses": True},
          tower={"from": 2, "look": _stone(bay=2.7, pier=1.35, head=2.4, band={"every": 6, "at": 5, "h": 0.35, "d": 0.3, "z": -0.2})},
          opened=(2, 3, 8)),
        T(104, "narrow rendered house, 9 floors", "midrise", 12, 16, 9, sector="old_town", use="mixed", fh=3.0, lobby=False,
          style={**SHOPS, "wall": "render", "window": "casement", "cornice": "simple"},
          tower={"from": 2, "look": _stone(bay=2.5, pier=1.2, head=2.4, inset=0.14, transom=0,
                                           balcony={"edges": [0], "every": 3, "at": 1, "d": 1.1, "solid": False})}, opened=(2, 8)),
        # eleven to sixteen
        T(105, "balcony flats, 11 floors", "flats", 20, 18, 11, sector="modern", use="residential", fh=2.9, gh=3.6, front=4.5,
          style={**LOBBY, "wall": "render", "window": "casement", "cornice": "slab", "sign": "none"},
          tower={"from": 1, "look": _concrete(bay=3.3, pier=1.3, corner=1.0, sill=0.85, head=2.35, mull=1, inset=0.16,
                                              balcony={"edges": [0, 2], "every": 2, "at": 0, "d": 1.4, "solid": True})},
          opened=(1, 2, 10)),
        T(106, "brutalist office, 12 floors", "office", 26, 17, 12, sector="modern", fh=3.4, front=5.0,
          style={**LOBBY, "wall": "panel", "window": "ribbon", "cornice": "none"},
          tower={"from": 2, "look": _concrete(bay=3.2, pier=0.9, sill=1.1, head=2.8, inset=0.55, mull=1,
                                              fins={"w": 0.5, "d": 0.35, "every": 1}, band={"every": 1, "h": 0.5, "d": 0.2, "z": -0.25}),
                 "crown": {"kind": "fin", "h": 3.4, "bay": 3.2}}, opened=(2, 6, 11)),
        T(107, "brick apartments with a setback, 13 floors", "flats", 18, 18, 13, use="mixed", fh=3.0,
          style={**SHOPS, "wall": "brick", "window": "sash_2x2", "cornice": "stepped", "string_courses": True},
          tower={"from": 2, "steps": [(2, 0, 0, None, 0), (10, 2.2, 2.2, None, 0)],
                 "look": _stone(bay=2.6, pier=1.3, head=2.4, band={"every": 4, "at": 3, "h": 0.25, "d": 0.14, "z": -0.3})},
          opened=(2, 9)),
        T(108, "long slab of flats, 14 floors", "flats", 30, 14, 14, sector="modern", use="residential", fh=2.8, gh=3.4, front=5.0,
          style={**LOBBY, "wall": "panel", "window": "casement", "cornice": "none", "sign": "none"},
          tower={"from": 1, "look": _concrete(bay=3.0, pier=1.1, corner=0.6, sill=0.9, head=2.3, inset=0.14, mull=1, slits=(1, 3),
                                              balcony={"edges": [0], "every": 1, "at": 0, "d": 1.2, "solid": True, "side": 0.5, "rail": "wall"})},
          opened=(1, 2, 13)),
        T(109, "glass office, 15 floors", "office", 22, 22, 15, fh=3.5, gh=4.6,
          style={**LOBBY, "window": "ribbon", "cornice": "simple"},
          tower={"from": 2, "look": _glass(), "crown": {"kind": "frame", "h": 3.0, "bay": 3.2, "mat": "metal"}}, opened=(2, 7, 14)),
        T(110, "stepped stone tower, 16 floors", "office", 24, 20, 16, fh=3.3, gh=4.8,
          style={**SHOPS, "wall": "stone", "window": "sash_1x1", "cornice": "stepped", "pilasters": True},
          tower={"from": 3, "steps": [(3, 0, 0, None, 0), (9, 2.4, 2.2, None, 0), (13, 4.6, 4.2, None, 0)],
                 "look": _stone(bay=2.4, pier=1.1, head=2.55, spandrel="trim", spandrel_o=-0.08, transom=0,
                                fins={"w": 0.55, "d": 0.22, "every": 1, "over": 0.9}),
                 "crown": {"kind": "steps", "n": 2}}, opened=(3, 8)),
        # eighteen to twenty-four
        T(111, "point tower of flats, 18 floors", "flats", 20, 20, 18, sector="modern", use="residential", fh=2.9, gh=3.8, front=6.0,
          style={**LOBBY, "wall": "render", "window": "casement", "cornice": "slab", "sign": "none"}, cut=2.2,
          tower={"from": 1, "steps": [(1, 0, 0, None, 2.2)],
                 "look": _concrete(bay=3.1, pier=1.2, corner=0.7, sill=0.85, head=2.35, inset=0.16, mull=1,
                                   balcony={"edges": [1, 3, 5, 7], "every": 1, "at": 0, "d": 1.3, "solid": False, "side": 0.2})},
          opened=(1, 2, 17)),
        T(112, "concrete grid office, 20 floors", "office", 28, 24, 20, fh=3.4, gh=4.8, front=4.0,
          style={**LOBBY, "wall": "stone", "window": "ribbon", "cornice": "slab"},
          tower={"from": 2, "look": _concrete(bay=2.8, pier=0.45, corner=0.6, sill=0.7, head=2.85, inset=0.4, mull=0,
                                              fins={"w": 0.42, "d": 0.4, "every": 1}, band={"every": 1, "h": 0.42, "d": 0.4, "z": -0.3})},
          opened=(2, 10, 19)),
        T(113, "stepped landmark with a crown, 22 floors", "landmark", 26, 26, 22, fh=3.4, gh=5.2, front=4.0,
          style={**SHOPS, "wall": "brick", "window": "arched", "cornice": "heavy", "pilasters": True},
          tower={"from": 3, "steps": [(3, 0, 0, None, 0), (8, 2.4, 2.4, None, 0), (15, 4.6, 4.6, None, 0), (19, 6.4, 6.4, None, 0)],
                 "look": _stone(bay=2.3, pier=1.05, head=2.7, spandrel="trim", spandrel_o=-0.1, transom=0,
                                fins={"w": 0.5, "d": 0.26, "every": 1, "over": 1.2}),
                 "crown": {"kind": "spire", "n": 3, "h": 15.0}}, opened=(3, 7)),
        T(114, "unfinished tower, 24 floors", "landmark", 28, 24, 24, sector="modern", fh=3.4, gh=4.6, front=5.0,
          style={**LOBBY, "wall": "panel", "window": "ribbon", "cornice": "none", "sign": "none"}, program="construction",
          tower={"from": 2, "deck": "site", "decks": list(range(9, 24)), "look": _concrete(bay=3.4, pier=0.5, corner=0.5, sill=0.9,
                                                                                            head=2.8, inset=0.25, mull=1)},
          opened=(2,), plan={0: ([["site_office", 0, 17.4, 6.4, 24], ["storage", 21.6, 17.4, 28, 24]], "site_floor"), 1: ([], "site_floor"),
                             2: ([], "site_floor")}),
        # twenty-five and up
        T(115, "chamfered glass tower, 26 floors", "office", 24, 24, 26, fh=3.5, gh=5.0, front=4.0, cut=3.4,
          style={**LOBBY, "window": "ribbon", "cornice": "simple"},
          tower={"from": 2, "steps": [(2, 0, 0, None, 3.4)],
                 "look": _glass(bay=1.7, band={"every": 6, "at": 5, "h": 0.8, "d": 0.12, "z": -0.8, "mat": "trim"}),
                 "crown": {"kind": "frame", "h": 5.0, "bay": 3.4, "mat": "metal"}}, opened=(2, 12, 25)),
        T(116, "stone piers, 29 floors", "office", 30, 26, 29, fh=3.4, gh=5.4, front=4.0,
          style={**LOBBY, "wall": "stone", "window": "casement", "cornice": "heavy", "pilasters": True},
          tower={"from": 3, "look": _stone(bay=3.0, pier=1.0, corner=1.0, sill=0.7, head=2.8, spandrel="trim", spandrel_o=-0.12,
                                           transom=0, fins={"w": 0.8, "d": 0.45, "every": 1}),
                 "crown": {"kind": "fin", "h": 6.5, "bay": 3.0}}, opened=(3, 14, 28)),
        T(117, "tall flats with balconies, 32 floors", "flats", 26, 26, 32, use="residential", sector="modern", fh=2.9, gh=4.4, front=6.0,
          style={**LOBBY, "wall": "render", "window": "casement", "cornice": "slab", "sign": "none"},
          tower={"from": 2, "look": _concrete(bay=3.6, pier=1.3, corner=1.2, sill=0.8, head=2.4, inset=0.16, mull=1,
                                              balcony={"edges": [0, 1, 2, 3], "every": 3, "at": 0, "d": 1.5, "solid": True},
                                              band={"every": 8, "at": 7, "h": 0.5, "d": 0.16, "z": -0.4})},
          opened=(2, 15, 31)),
        T(118, "glass landmark, 36 floors", "landmark", 32, 30, 36, fh=3.6, gh=5.6, front=5.0,
          style={**LOBBY, "wall": "stone", "window": "ribbon", "cornice": "simple"},
          tower={"from": 3, "steps": [(3, 1.6, 1.6, None, 2.0)],
                 "look": _glass(bay=1.8, fins={"w": 0.16, "d": 0.32, "every": 2, "mat": "metal"},
                                band={"every": 12, "at": 11, "h": 1.6, "d": 0.1, "z": -1.6, "mat": "roof"}),
                 "crown": {"kind": "frame", "h": 9.0, "bay": 3.6, "mat": "metal"}}, opened=(18, 35)),
        T(119, "stepped tower with a spire, 40 floors", "landmark", 34, 34, 40, fh=3.5, gh=5.8, front=5.0,
          style={**SHOPS, "wall": "stone", "window": "arched", "cornice": "heavy", "pilasters": True},
          tower={"from": 4, "steps": [(4, 2.6, 2.6, None, 0), (14, 5.0, 5.0, None, 0), (26, 7.4, 7.4, None, 0), (35, 9.6, 9.6, None, 0)],
                 "look": _stone(bay=2.5, pier=1.1, corner=1.3, sill=0.75, head=2.85, spandrel="trim", spandrel_o=-0.12, transom=0,
                                fins={"w": 0.6, "d": 0.32, "every": 1, "over": 1.3}),
                 "crown": {"kind": "spire", "n": 4, "h": 20.0}}, opened=(4, 13)),
        T(120, "parking garage, 6 floors", "parking", 32, 28, 6, sector="modern", fh=3.0, gh=3.6, front=4.0, program="parking",
          style={**LOBBY, "wall": "panel", "ground": "garage", "shopfront": "garage", "door": "panel_double", "window": "barred",
                 "window_ground": "barred", "cornice": "none", "sign": "fascia"},
          tower={"from": 1, "deck": "parking", "deck_room": "parking_deck", "decks": [1, 2, 3, 4, 5], "base_cornice": False},
          plan={0: ([["booth", 0, 0, 4.0, 4.6], ["storage", 26, 22, 32, 28]], "parking_deck")}),
    ]
    return out


# --------------------------------------------------------------------------------- homes

HOME = {"ground": "house", "shopfront": None, "sign": "none", "awnings": False, "balcony": "none", "balcony_edges": [],
        "fire_escapes": False, "fire_escape_edges": [], "end_edges": [], "party_edges": [], "base": None, "string_courses": False,
        "quoins": False, "pilasters": False, "door": "panel_single", "cornice": "eaves", "window_ground": "casement"}


def _house(num, name, w, d, floors, *, role="house", style=None, **k):
    """A house in its garden."""
    given = {"sector": "suburb", "use": "residential", "size": 1, "gh": 2.95, "fh": 2.8, "front": 5.0, "side": 3.0,
             "back": 3.5, "lobby": False, "lawn": True, **k}
    return make(num, name, role, w, d, floors, style={**HOME, **(style or {})}, **given)


def _roof(pitch, ridge=None, **k):
    return {"kind": "gable", "pitch": pitch, "parapet_h": 0.0, "rh": 0.0, **({"ridge": ridge} if ridge else {}), **k}


def _porch(u0, u1, d=1.9, h=2.6, **k):
    return {"kind": "porch", "edge": 0, "u0": u0, "u1": u1, "d": d, "h": h, **k}


def houses():
    H = _house
    return [
        H(121, "cottage", 9.6, 8.6, 1, core=False, roof=_roof(38, "x"), style={"wall": "siding", "window": "sash_2x2"},
          doors=[[0, 3.4, "panel_single"], [2, 7.4, "service"]], windows=[[1, 7.0, 1.4, "sash_2x2"]], extras=[_porch(1.6, 5.4), {"kind": "chimney", "x": 9.95, "y": 2.0, "outside": True}],
          plan={0: ([["living", 0, 0, 5.6, 4.9], ["bedroom", 5.6, 0, 9.6, 3.9], ["kitchen", 0, 4.9, 4.4, 8.6],
                     ["bathroom", 4.4, 6.4, 6.6, 8.6], ["bedroom", 6.6, 5.2, 9.6, 8.6]], "hall")}),
        H(122, "ranch house with a garage", 16.4, 9.4, 1, core=False, roof=_roof(22, "x", over=0.5, eave=0.6), side=2.5,
          style={"wall": "brick", "wall_alt": "siding", "window": "casement", "shutters": True},
          doors=[[0, 10.5, "panel_single"], [0, 14.1, "garage", 3.0], [2, 6.0, "service"]],
          plan={0: ([["bedroom", 0, 0, 3.8, 4.6], ["living", 3.8, 0, 9.4, 4.6], ["storage", 0, 4.6, 2.0, 6.1], ["bedroom", 0, 6.1, 3.4, 9.4],
                     ["bathroom", 3.4, 6.1, 5.6, 9.4], ["bedroom", 5.6, 6.1, 8.6, 9.4], ["kitchen", 8.6, 6.1, 12, 9.4],
                     ["garage", 12, 0, 16.4, 6.1], ["storage", 12, 6.1, 16.4, 9.4]], "hall")}),
        H(123, "gable to the street, two floors", 8.6, 10.6, 2, core=(5.2, 3.0), roof=_roof(40, "y"),
          style={"wall": "siding", "window": "sash_1x1"}, extras=[_porch(0.0, 8.6, 2.1), {"kind": "chimney", "x": 2.2, "y": 6.0}]),
        H(124, "colonial, two floors", 12.4, 9.4, 2, core=(4.65, 4.2), roof=_roof(30, "x"), side=2.6,
          style={"wall": "brick", "window": "sash_2x2", "shutters": True, "door": "portal"},
          extras=[{"kind": "chimney", "x": 0.6, "y": 4.7, "over": 0.9}, {"kind": "chimney", "x": 11.8, "y": 4.7, "over": 0.9}]),
        H(125, "farmhouse, two floors", 11, 10, 2, role="farmhouse", core=(7.6, 4.0), roof=_roof(42, "x"),
          style={"wall": "siding", "window": "sash_2x2"},
          extras=[_porch(0.0, 11.0, 2.2), {"kind": "chimney", "x": 11.35, "y": 3.0, "outside": True, "w": 0.8, "d": 1.1}],
          plan={0: ([["living", 0, 0, 5.2, 5.0], ["kitchen", 0, 5.0, 5.2, 10], ["bathroom", 5.2, 7.4, 7.6, 10]], "hall")}),
        H(126, "modern box, two floors", 12, 10, 2, core=(5.0, 4.9), roof={"kind": "parapet", "parapet_h": 0.5}, side=2.6,
          style={"wall": "render", "wall_alt": "panel", "window": "pivot", "cornice": "slab", "door": "panel_single"},
          doors=[[0, 6.9, "panel_single"], [0, 10.0, "garage", 3.0], [2, 9.0, "service"]]),
        H(127, "duplex", 16, 9, 1, core=False, roof=_roof(26, "x"), side=2.6, style={"wall": "render", "window": "casement"},
          doors=[[0, 8.0, "panel_single"], [2, 8.0, "service"]], extras=[_porch(6.2, 9.8, 1.5)],
          plan={0: ([["living", 2.9, 0, 7.2, 5.2], ["kitchen", 0, 0, 2.9, 5.2], ["bedroom", 0, 5.2, 4.4, 9], ["bathroom", 4.4, 5.2, 6.6, 9],
                     ["living", 8.8, 0, 13.1, 5.2], ["kitchen", 13.1, 0, 16, 5.2], ["bedroom", 11.6, 5.2, 16, 9], ["bathroom", 9.4, 5.2, 11.6, 9]], "hall")}),
        H(128, "bungalow round a corner", 13, 11, 1, core=False, roof={"kind": "hip", "pitch": 28, "parapet_h": 0.0},
          poly=[[0, 0], [6.4, 0], [6.4, 3.4], [13, 3.4], [13, 11], [0, 11]], streets=[2, 0], side=2.6,
          style={"wall": "brick", "window": "casement"}, doors=[[2, 1.5, "panel_single"], [4, 1.6, "service"]],
          fill={0: "none", 1: "none", 4: "none", 5: "none"},
          windows=[[4, 6.4, 1.3, "casement"], [4, 10.8, 1.3, "casement"], [0, 2.0, 1.4, "casement"], [0, 5.2, 0.8, "casement"],
                   [5, 8.8, 1.3, "casement"], [5, 2.4, 1.3, "casement"]],
          plan={0: ([["bedroom", 0, 0, 4.0, 4.4], ["bathroom", 4.0, 0, 6.4, 3.3], ["bedroom", 0, 6.2, 4.4, 11], ["bedroom", 4.4, 6.2, 8.9, 11],
                     ["living", 8.9, 3.4, 13, 7.6], ["kitchen", 8.9, 7.6, 13, 11]], "hall")}),
        H(129, "trailer", 13.6, 4.4, 1, core=False, gh=2.95, roof=_roof(9, "x", over=0.1, eave=0.15), front=4.0, side=2.0, back=2.0,
          style={"wall": "corrugated", "wall_alt": "siding", "window": "casement"}, doors=[[0, 4.1, "panel_single"]], fill={0: "none", 2: "none"},
          windows=[[0, 1.9, 1.3, "casement"], [0, 6.8, 1.3, "casement"], [0, 12.1, 1.3, "casement"], [2, 11.0, 1.3, "casement"], [2, 6.9, 1.0, "casement"],
                   [2, 4.2, 0.7, "casement"], [2, 1.5, 1.3, "casement"]],
          plan={0: ([["living", 0, 0, 5.2, 4.4], ["bathroom", 8.2, 1.75, 10.6, 4.4], ["bedroom", 10.6, 0, 13.6, 4.4]], "kitchen")}),
        H(130, "shotgun house", 5.4, 13.6, 1, core=False, roof=_roof(32, "y"), side=1.8, front=4.0, back=1.8,
          style={"wall": "siding", "window": "sash_1x1"}, doors=[[0, 1.5, "panel_single"], [2, 1.6, "service"]], extras=[_porch(0.0, 5.4, 1.7)],
          plan={0: ([["living", 0, 0, 5.4, 4.6], ["bedroom", 0, 4.6, 5.4, 8.2], ["bathroom", 0, 8.2, 2.4, 10.4],
                     ["kitchen", 0, 10.4, 5.4, 13.6]], "hall")}),
        H(131, "narrow brick house, two floors", 7.4, 9.8, 2, core=(4.0, 3.2), roof=_roof(45, "x"), side=2.2,
          style={"wall": "brick", "window": "segmental", "door": "portal", "string_courses": True},
          extras=[{"kind": "chimney", "x": 0.6, "y": 4.9, "over": 1.0}]),
    ]


ROW = {**HOME, "ground": "stoop", "door": "recessed_steps", "string_courses": True, "window_ground": "segmental"}


def rows():
    """Homes wall to wall, and the houses with a shop below: what fills a street between the towers and the gardens."""
    street = dict(sector="old_town", use="residential", lobby=False, side=0.02, front=2.2, back=2.5)
    flats = {**ROW, "fire_escapes": True, "fire_escape_edges": [0], "cornice": "heavy", "door": "portal"}
    shop = {**SHOPS, "shopfront": "shopfront_transom", "door": "shop_glazed", "string_courses": True, "party_edges": [1, 3]}
    side = {1: "none", 3: "none"}
    return [
        make(132, "row house, two floors", "row_house", 6.6, 11.4, 2, size=2, gh=3.1, fh=2.9, core=(0.3, 3.4), roof=_roof(35, "x", over=0.02),
             style={**ROW, "wall": "brick", "window": "sash_1x1", "cornice": "dentil"}, doors=[[0, 1.5, "panel_single"], [2, 2.2, "service"]], fill=side,
             extras=[{"kind": "chimney", "x": 6.0, "y": 5.7, "over": 0.9}], **street),
        make(133, "stone row house, three floors", "row_house", 6.8, 12.4, 3, size=2, gh=3.4, fh=3.1, core=(0.3, 3.6),
             style={**ROW, "wall": "stone", "window": "sash_1x1", "cornice": "heavy"}, doors=[[0, 1.7, "stoop"], [2, 2.2, "service"]], fill=side, **street),
        make(134, "rendered row house, four floors", "row_house", 7.0, 13.0, 4, size=3, gh=3.4, fh=3.0, core=(0.3, 3.8),
             style={**ROW, "wall": "render", "window": "sash_2x2", "cornice": "stepped", "shutters": True},
             doors=[[0, 1.7, "panel_single"], [2, 2.4, "service"]], fill=side, **street),
        make(135, "walk-up with a fire escape, five floors", "walkup", 9.0, 15.0, 5, size=3, gh=3.8, fh=3.0,
             style={**flats, "wall": "brick", "window": "sash_1x1"}, fill=side, **{**street, "front": 2.4}),
        make(136, "narrow shop house, three floors", "shop_house", 7.2, 13.0, 3, size=2, gh=3.8, fh=3.0, core=(3.8, 5.0),
             style={**shop, "wall": "render", "window": "sash_1x1", "cornice": "stepped"}, fill=side, **{**street, "use": "mixed"}),
        make(137, "shop with a home over it, two floors", "shop_house", 9.5, 11.0, 2, size=2, gh=3.6, fh=2.9, core=(6.1, 4.5),
             style={**shop, "wall": "siding", "window": "sash_2x2", "cornice": "stepped", "awnings": True}, fill=side, **{**street, "use": "mixed"}),
        make(138, "corner house, cut corner, four floors", "corner", 14, 14, 4, size=3, gh=4.0, fh=3.1, corner="left", streets=[0, 3, 4],
             poly=[[2.2, 0], [14, 0], [14, 14], [0, 14], [0, 2.2]], core=(9.6, 7.8),
             style={**shop, "wall": "brick", "window": "segmental", "cornice": "heavy", "quoins": True, "party_edges": [1]},
             **{**street, "use": "mixed", "side": 0.6}),
        make(139, "corner flats, cut corner, six floors", "corner", 16, 16, 6, size=4, gh=4.2, fh=3.1, corner="left", streets=[0, 3, 4],
             poly=[[2.6, 0], [16, 0], [16, 16], [0, 16], [0, 2.6]], core=(11.0, 9.0),
             style={**shop, "wall": "stone", "window": "sash_1x1", "cornice": "heavy", "pilasters": True, "party_edges": [1]},
             **{**street, "use": "mixed", "side": 0.6}),
    ]


# --------------------------------------------------------------------------------- a trade each

SHOP1 = {**SHOPS, "door": "shop_glazed", "party_edges": [], "string_courses": False, "pilasters": False, "quoins": False, "shutters": False}
SHED = {**SHOP1, "ground": "loading", "shopfront": "roll_shutter", "door": "roll_shutter", "sign": "fascia"}


def businesses():
    M = make
    one = dict(size=2, core=False, use="commercial")
    flat = {"kind": "parapet", "parapet_h": 1.0}
    big = dict(size=3, core=False, use="commercial")
    return [
        M(142, "motel", "motel", 29, 7.6, 1, program="motel", gh=3.1, front=9.0, side=2.5, sector="suburb", roof=_roof(16, "x", over=0.4, eave=0.6),
          style={**SHOP1, "wall": "render", "wall_alt": "siding", "window": "casement", "cornice": "eaves"},
          doors=[[0, 2.2, "shop_glazed", 1.4]] + [[0, 5.45 + 4.1 * i, "panel_single", 1.4] for i in range(6)],
          windows=[[0, 7.25 + 4.1 * i, 1.75, "casement"] for i in range(6)], fill={0: "none", 1: "none", 3: "none"},
          extras=[{"kind": "porch", "edge": 0, "u0": 4.6, "u1": 29.0, "d": 1.9, "h": 2.75, "n": 7, "rail": False, "deck": "ground"},
                  {"kind": "pylon", "x": -1.2, "y": -7.6, "h": 6.6, "w": 2.2, "sign": 2.4}],
          plan={0: ([["motel_office", 0, 0, 4.4, 4.7], ["storage", 0, 4.7, 4.4, 7.6]]
                    + [["bathroom", 4.4 + 4.1 * i, 5.3, 6.8 + 4.1 * i, 7.6] for i in range(6)]
                    + [["motel_room", 4.4 + 4.1 * i, 0, 8.5 + 4.1 * i, 7.6] for i in range(6)], "storage")}, **one),
        M(143, "bank", "bank", 15, 14, 1, program="bank", gh=5.2, front=4.6, side=1.5, sector="centre", roof={"kind": "parapet", "parapet_h": 1.2},
          style={**SHOP1, "wall": "stone", "window": "arched", "window_ground": "arched", "cornice": "heavy", "quoins": True, "ground": "lobby"},
          doors=[[0, 7.5, "panel_double", 2.1], [2, 2.6, "service"]], fill={0: "tall", 1: "tall", 3: "tall"},
          extras=[{"kind": "portico", "edge": 0, "u0": 3.6, "u1": 11.4, "d": 2.4, "h": 4.2, "n": 4}], windows=[[2, 8.2, 1.4, "barred"]],
          plan={0: ([["bank_vault", 0, 8.2, 4.6, 14], ["bathroom", 4.6, 8.2, 9.0, 10.1], ["office", 4.6, 10.1, 9.0, 14],
                     ["back_room", 9.0, 8.2, 15, 14]], "banking_hall")}, **one),
        M(144, "church", "church", 12, 24, 1, program="church", gh=6.4, front=5.0, side=3.0, back=2.0, sector="old_town", roof=_roof(48, "y"),
          style={**HOME, "wall": "stone", "window": "arched", "window_ground": "arched", "quoins": True, "ground": "lobby", "door": "portal"},
          doors=[[0, 6.0, "panel_double", 2.2], [2, 9.4, "service"]], fill={0: "tall", 1: "tall", 3: "tall"}, lawn=True,
          extras=[{"kind": "tower", "x": 4.0, "y": 0.2, "w": 4.0, "z": 6.4, "h": 17.5, "cap": "spire", "cross": True}],
          plan={0: ([["narthex", 0, 0, 12, 3.8], ["vestry", 0, 20, 4.8, 24], ["storage", 7.2, 20, 12, 24]], "nave")}, **{**big, "size": 2}),
        M(145, "public library, two floors", "library", 24, 16, 2, size=3, program="library", gh=4.4, fh=4.0, core=(10.45, 9.6), lobby=False,
          front=4.4, side=2.0, back=2.0, sector="old_town", use="commercial",
          style={**SHOP1, "wall": "brick", "window": "segmental", "window_ground": "segmental", "cornice": "dentil", "string_courses": True,
                 "ground": "lobby", "quoins": True},
          doors=[[0, 12.0, "panel_double", 2.2], [2, 20.0, "service"]], fill={0: "windows"},
          extras=[{"kind": "portico", "edge": 0, "u0": 8.2, "u1": 15.8, "d": 2.2, "h": 3.9, "n": 4, "pediment": False}],
          plan={0: ([["stacks", 0, 0, 9, 16], ["reading_room", 15, 0, 24, 9.4], ["office", 15, 9.4, 19.4, 16],
                     ["storage", 19.4, 9.4, 24, 12.6], ["bathroom", 19.4, 12.6, 24, 16]], "library_hall"),
                1: ([["stacks", 0, 0, 9, 16], ["reading_room", 15, 0, 24, 9], ["computer_room", 15, 9, 24, 16]], "library_hall")}),
        M(146, "cinema", "cinema", 18, 28, 1, program="cinema", gh=8.0, front=3.8, side=1.5, sector="centre", roof=flat,
          style={**SHOP1, "wall": "brick", "window": "segmental", "cornice": "stepped", "pilasters": True, "sign": "none"},
          doors=[[0, 9.0, "lobby", 3.8], [2, 3.0, "service"], [3, 6.0, "service"]], fill={0: "display", 1: "none", 2: "none", 3: "none"},
          extras=[{"kind": "marquee", "edge": 0, "u0": 3.0, "u1": 15.0, "d": 2.5, "z": 3.7, "blade": 6.6}],
          plan={0: ([["bathroom", 0, 7.2, 4.6, 11], ["storage", 0, 0, 3.4, 7.2], ["projection_room", 13.4, 7.2, 18, 11],
                     ["foyer", 3.4, 0, 18, 7.2]], "auditorium")}, **big),
        M(147, "gym", "gym", 20, 16, 1, program="gym", gh=4.6, front=4.0, sector="modern", roof=flat,
          style={**SHOP1, "wall": "panel", "window": "ribbon", "cornice": "slab"},
          doors=[[0, 3.0, "shop_glazed", 1.6], [2, 17.0, "service"]], fill={0: "display", 1: "high", 3: "none"},
          plan={0: ([["reception", 0, 0, 6, 5.2], ["changing_room", 0, 5.2, 6, 9.6], ["bathroom", 0, 9.6, 6, 12.6], ["storage", 0, 12.6, 6, 16]],
                    "gym_floor")}, **big),
        M(148, "diner", "diner", 18, 8, 1, program="diner", gh=3.5, front=7.0, side=1.6, sector="suburb", roof={"kind": "parapet", "parapet_h": 0.7},
          style={**SHOP1, "wall": "panel", "wall_alt": "brick", "window": "casement", "cornice": "slab", "awnings": True},
          doors=[[0, 9.0, "shop_glazed", 1.6], [2, 14.0, "service"]], fill={0: "display", 1: "display", 3: "display"},
          extras=[{"kind": "pylon", "x": 0.6, "y": -5.6, "h": 6.0, "w": 2.0}],
          plan={0: ([["kitchen", 0, 4.9, 9, 8], ["bathroom", 9, 4.9, 12, 8], ["bathroom", 12, 4.9, 15, 8], ["storage", 15, 4.9, 18, 8]],
                    "diner_floor")}, **one),
        M(149, "bar with flats over it, three floors", "bar", 10, 14, 3, size=2, program="bar", gh=3.8, fh=3.0, core=(6.6, 4.4), lobby=False,
          sector="old_town", use="mixed", side=0.6, front=2.4,
          style={**SHOP1, "wall": "brick", "window": "segmental", "cornice": "dentil", "string_courses": True, "party_edges": [1, 3]},
          doors=[[0, 2.4, "shop_glazed", 1.5], [0, 8.3, "panel_single"], [2, 8.4, "service"]],
          plan={0: ([["bar_room", 0, 0, 6.6, 9.6], ["keg_room", 0, 9.6, 4.0, 14], ["bathroom", 4.0, 9.6, 6.6, 14]], "hall")}),
        M(150, "laundromat", "laundromat", 9, 13, 1, program="laundromat", gh=3.7, front=2.6, side=0.6, sector="old_town", roof=flat,
          style={**SHOP1, "wall": "render", "window": "casement", "cornice": "simple", "party_edges": [1, 3]},
          doors=[[0, 4.5, "shop_glazed", 1.6], [2, 6.4, "service"]], fill={0: "display", 1: "none", 3: "none"},
          plan={0: ([["back_room", 0, 9.4, 5.4, 13], ["bathroom", 5.4, 9.4, 9, 13]], "laundry_floor")}, **one),
        M(151, "clothes shop, three floors", "clothes", 10, 14, 3, size=2, program="clothes", gh=4.0, fh=3.1, core=(6.6, 8.0), lobby=False,
          sector="centre", use="mixed", side=0.6, front=2.6,
          style={**SHOP1, "wall": "stone", "window": "sash_1x1", "cornice": "heavy", "string_courses": True, "party_edges": [1, 3]},
          doors=[[0, 5.0, "shop_glazed", 1.7], [2, 5.0, "service"]], fill={0: "display"},
          plan={0: ([["fitting_room", 0, 8.0, 3.4, 10.8], ["stock_room", 0, 10.8, 3.4, 14], ["clothes_floor", 0, 0, 10, 8.0]], "hall")}),
        M(152, "hardware shop, two floors", "hardware", 14, 14, 2, size=2, program="hardware", gh=4.0, fh=3.2, core=(5.5, 8.0), lobby=False,
          sector="centre", use="commercial", side=1.2, front=3.0,
          style={**SHOP1, "wall": "brick", "window": "industrial_grid", "cornice": "stepped"},
          doors=[[0, 7.0, "shop_glazed", 1.7], [2, 11.4, "service"]], fill={0: "display"}, windows=[[1, 9.6, 1.4, "industrial_grid"]],
          plan={0: ([["hardware_floor", 0, 0, 14, 8.0], ["tool_store", 0, 8.0, 5.5, 14], ["office", 10.2, 8.0, 14, 11.2],
                     ["bathroom", 10.2, 11.2, 14, 14]], "hall")}),
        M(153, "pharmacy, two floors", "pharmacy", 10, 13.4, 2, size=2, program="pharmacy", gh=3.9, fh=3.0, core=(6.6, 7.6), lobby=False,
          sector="old_town", use="mixed", side=0.6, front=2.6,
          style={**SHOP1, "wall": "render", "window": "sash_2x2", "cornice": "simple", "party_edges": [1, 3]},
          doors=[[0, 5.0, "shop_glazed", 1.6], [2, 5.2, "service"]], fill={0: "display"},
          plan={0: ([["dispensary", 0, 7.6, 4.8, 10.6], ["storage", 0, 10.6, 3.2, 13.4], ["pharmacy_floor", 0, 0, 10, 7.6]], "hall")}),
        M(154, "gun shop", "gun_shop", 9, 13, 1, program="gun_shop", gh=3.6, front=2.6, side=1.0, sector="old_town", roof=flat,
          style={**SHOP1, "wall": "brick", "window": "barred", "window_ground": "barred", "cornice": "simple"},
          doors=[[0, 4.5, "shop_glazed", 1.4], [2, 2.6, "service"]], fill={0: "windows", 1: "none", 3: "none"},
          plan={0: ([["gun_store", 0, 6.6, 4.2, 13], ["gunsmith", 4.2, 6.6, 9, 13]], "gun_shop_floor")}, **one),
        M(155, "car workshop", "garage", 17, 13, 1, program="garage", gh=4.6, front=6.0, side=1.6, sector="industrial", roof=flat,
          style={**SHED, "wall": "render", "wall_alt": "corrugated", "window": "industrial_grid", "cornice": "simple"},
          doors=[[0, 2.7, "shop_glazed", 1.5], [0, 7.6, "roll_shutter", 3.2], [0, 11.2, "roll_shutter", 3.2], [0, 14.7, "roll_shutter", 3.2]],
          fill={0: "none", 1: "high", 2: "high"},
          plan={0: ([["office", 0, 0, 5.4, 4.6], ["parts_store", 0, 4.6, 5.4, 10], ["bathroom", 0, 10, 5.4, 13]], "repair_bay")}, **big),
        M(156, "petrol station", "petrol", 13, 8, 1, program="petrol", gh=3.9, front=16.0, side=3.0, sector="modern", roof={"kind": "parapet", "parapet_h": 0.8},
          style={**SHOP1, "wall": "panel", "window": "casement", "cornice": "slab"},
          doors=[[0, 6.5, "shop_glazed", 1.7], [2, 2.6, "service"]], fill={0: "display", 1: "none", 3: "none"},
          extras=[{"kind": "canopy", "x0": -1.2, "x1": 14.2, "y0": -12.6, "y1": -4.8, "h": 4.7, "pumps": 4},
                  {"kind": "pylon", "x": -1.8, "y": -14.6, "h": 7.4, "w": 2.0, "sign": 3.0}],
          plan={0: ([["bathroom", 0, 5.1, 3.0, 8], ["storage", 3.0, 5.1, 8.6, 8], ["office", 8.6, 5.1, 13, 8]], "fuel_shop")}, **one),
        M(157, "warehouse with racks", "depot", 32, 22, 1, program="warehouse", gh=7.4, front=7.0, side=2.0, back=2.0, sector="industrial", roof=flat,
          style={**SHED, "wall": "panel", "wall_alt": "corrugated", "window": "ribbon", "cornice": "none", "pilasters": True},
          doors=[[0, 2.6, "panel_single"]] + [[0, u, "roll_shutter", 3.4] for u in (10.0, 16.0, 22.0, 28.0)] + [[2, 27.0, "service"]],
          fill={0: "high", 1: "high", 2: "high", 3: "high"},
          plan={0: ([["loading_office", 0, 0, 5.8, 5.0], ["bathroom", 0, 5.0, 5.8, 8.0]], "warehouse_floor")}, **big),
        M(158, "tin shed", "depot", 18, 15, 1, program="warehouse", gh=5.0, front=6.0, side=2.0, back=2.0, sector="industrial", roof=_roof(14, "y", over=0.25, eave=0.3),
          style={**SHED, "wall": "corrugated", "wall_alt": "panel", "window": "industrial_grid", "cornice": "none"},
          doors=[[0, 2.2, "panel_single"], [0, 8.4, "roll_shutter", 3.4], [0, 13.6, "roll_shutter", 3.4]], fill={0: "none", 1: "high", 2: "none", 3: "high"},
          plan={0: ([["loading_office", 0, 0, 4.6, 4.2]], "warehouse_floor")}, **big),
        M(159, "factory", "factory", 36, 24, 1, program="factory", gh=7.0, front=7.0, side=2.0, back=2.0, sector="industrial",
          roof={"kind": "parapet", "parapet_h": 0.8},
          style={**SHED, "wall": "brick", "window": "industrial_grid", "cornice": "stepped", "pilasters": True},
          doors=[[0, 3.6, "panel_double", 2.0], [0, 18.0, "roll_shutter", 3.4], [0, 24.0, "roll_shutter", 3.4], [2, 20.0, "service"]],
          fill={0: "windows", 1: "windows", 2: "high", 3: "windows"},
          extras=[{"kind": "sawtooth", "n": 5, "h": 2.0}, {"kind": "stack", "x": 33.6, "y": 21.6, "h": 24.0, "r": 1.0}],
          plan={0: ([["control_room", 0, 0, 7, 5.4], ["changing_room", 7, 0, 13, 5.4], ["storage", 0, 18, 8, 24],
                     ["machine_shop", 27, 16, 36, 24], ["bathroom", 0, 14.8, 5, 18]], "factory_floor")}, **big),
        M(160, "fire station, two floors", "fire_house", 20, 16, 2, size=3, program="fire_station", gh=4.8, fh=3.3, core=(16.5, 5.6), lobby=False,
          front=6.0, side=1.6, sector="centre", use="commercial",
          style={**SHED, "wall": "brick", "window": "sash_1x1", "cornice": "dentil", "string_courses": True},
          doors=[[0, 17.6, "panel_double", 1.9], [0, 2.7, "roll_shutter", 3.4], [0, 6.9, "roll_shutter", 3.4], [0, 11.1, "roll_shutter", 3.4],
                 [2, 5.4, "service"]], fill={0: "none", 1: "windows"},
          extras=[{"kind": "tower", "x": 16.0, "y": 12.0, "w": 3.6, "z": 8.0, "h": 15.5, "cap": "pyramid"}],
          plan={0: ([["watch_room", 13.6, 0, 16.5, 5.0], ["gear_room", 0, 12.6, 8.4, 16], ["bathroom", 8.4, 12.6, 13.6, 16],
                     ["engine_bay", 0, 0, 13.6, 12.6]], "hall"),
                1: ([["dormitory", 0, 0, 8, 7.4], ["mess", 8, 0, 14.4, 7.4], ["office", 14.4, 0, 20, 5.4], ["dormitory", 0, 9.3, 7, 16],
                     ["changing_room", 7, 9.3, 12, 16], ["bathroom", 12, 9.3, 14.8, 16]], "hall")}),
        M(161, "town hall with a clock, three floors", "town_hall", 28, 16, 3, size=4, program="town_hall", gh=4.8, fh=3.8, core=(11.65, 9.3),
          front=6.0, side=2.0, back=2.0, sector="centre", use="commercial",
          style={**SHOP1, "wall": "stone", "window": "arched", "window_ground": "segmental", "cornice": "heavy", "quoins": True, "pilasters": True,
                 "string_courses": True, "ground": "lobby"},
          doors=[[0, 14.0, "panel_double", 2.25], [2, 5.0, "service"]], fill={0: "windows"}, windows=[[1, 9.9, 1.4, "segmental"], [3, 3.6, 1.4, "segmental"]],
          extras=[{"kind": "portico", "edge": 0, "u0": 9.2, "u1": 18.8, "d": 3.0, "h": 4.1, "n": 6, "pediment": False},
                  {"kind": "tower", "x": 11.8, "y": 0.6, "w": 4.4, "z": 12.4, "h": 22.5, "clock": True, "cap": "pyramid"}],
          plan={0: ([["records_office", 0, 0, 9, 9], ["office", 0, 9, 9, 16], ["waiting_room", 19, 0, 28, 7.4], ["office", 19, 7.4, 28, 12.4],
                     ["bathroom", 23, 12.4, 28, 16]], "civic_hall"),
                1: ([["council_chamber", 0, 0, 10.4, 16], ["meeting", 17.6, 0, 28, 7.6], ["office", 17.6, 9.2, 28, 16]], "hall")}),
        M(165, "barn", "farm_barn", 14, 11, 1, program="barn", gh=4.3, front=5.0, side=2.0, back=2.0, sector="suburb", roof=_roof(40, "x", over=0.4),
          style={**SHED, "wall": "siding", "wall_alt": "siding", "window": "barred", "cornice": "eaves", "sign": "none"},
          doors=[[0, 5.6, "service"], [0, 9.8, "roll_shutter", 3.4], [2, 5.4, "roll_shutter", 3.0]], fill={0: "none", 1: "none", 3: "none"}, lawn=True,
          plan={0: ([["tack_room", 0, 0, 4.2, 4.0]], "barn_floor")}, **one),
    ]


def offices():
    """Plain offices between the shops and the towers, and a second look for the heights the first list leaves out."""
    return [
        make(162, "modern office, four floors", "midrise", 18, 14, 4, size=3, sector="modern", gh=4.0, fh=3.3, front=3.0,
             style={**LOBBY, "wall": "panel", "window": "ribbon", "cornice": "slab"}),
        make(163, "brick office, five floors", "midrise", 22, 15, 5, size=3, sector="centre", gh=4.2, fh=3.3, front=2.6,
             style={**LOBBY, "wall": "brick", "window": "segmental", "cornice": "stepped", "pilasters": True}),
        make(164, "stone office, seven floors", "midrise", 20, 16, 7, size=4, sector="centre", gh=4.6, fh=3.3, front=2.6,
             style={**LOBBY, "wall": "stone", "window": "sash_1x1", "cornice": "heavy", "string_courses": True}),
    ]


def more():
    """The heights the first tower list leaves out, in other widths and materials, and corners open to the right."""
    T = make
    street = dict(sector="old_town", use="mixed", lobby=False, side=0.6, front=2.2, back=2.5)
    shop = {**SHOPS, "shopfront": "shopfront_transom", "door": "shop_glazed", "string_courses": True, "party_edges": [3]}
    return [
        T(166, "brick apartments, 10 floors", "flats", 16, 17, 10, use="mixed", fh=3.0,
          style={**SHOPS, "wall": "brick", "window": "sash_2x2", "cornice": "heavy", "string_courses": True},
          tower={"from": 2, "look": _stone(bay=2.5, pier=1.3, head=2.4, band={"every": 7, "at": 6, "h": 0.4, "d": 0.25, "z": -0.3},
                                           balcony={"edges": [2], "every": 2, "at": 0, "d": 1.2, "solid": False})}, opened=(2, 9)),
        T(167, "wide panel office, 17 floors", "office", 36, 15, 17, sector="modern", fh=3.3, gh=4.4, front=5.0,
          style={**LOBBY, "wall": "panel", "window": "ribbon", "cornice": "none"},
          tower={"from": 2, "look": _concrete(bay=6.6, pier=0.35, corner=0.4, sill=0.95, head=2.55, mull=5, inset=0.2,
                                              band={"every": 5, "at": 4, "h": 0.5, "d": 0.18, "z": -0.3})}, opened=(2, 8, 16)),
        T(168, "rendered flats, 19 floors", "flats", 23, 17, 19, sector="modern", use="residential", fh=2.9, gh=3.8, front=5.0,
          style={**LOBBY, "wall": "render", "window": "casement", "cornice": "slab", "sign": "none"},
          tower={"from": 1, "look": _concrete(bay=3.2, pier=1.25, corner=0.9, sill=0.85, head=2.35, inset=0.16, mull=1,
                                              balcony={"edges": [0, 2], "every": 2, "at": 1, "d": 1.3, "solid": False, "side": 0.2},
                                              band={"every": 6, "at": 5, "h": 0.35, "d": 0.12, "z": -0.3})}, opened=(1, 2, 18)),
        T(169, "stepped brick office, 23 floors", "office", 24, 22, 23, fh=3.3, gh=5.0, front=3.4,
          style={**SHOPS, "wall": "brick", "window": "sash_1x1", "cornice": "stepped", "pilasters": True},
          tower={"from": 3, "steps": [(3, 0, 0, None, 0), (13, 2.0, 2.0, None, 0), (19, 4.4, 4.0, None, 0)],
                 "look": _stone(bay=2.4, pier=1.1, head=2.6, spandrel="trim", spandrel_o=-0.1, transom=0,
                                fins={"w": 0.5, "d": 0.24, "every": 1, "over": 1.0}),
                 "crown": {"kind": "steps", "n": 2}}, opened=(3, 12)),
        T(170, "glass slab, 28 floors", "office", 38, 19, 28, fh=3.5, gh=5.0, front=5.0,
          style={**LOBBY, "wall": "stone", "window": "ribbon", "cornice": "simple"},
          tower={"from": 2, "look": _glass(bay=1.9, fins={"w": 0.12, "d": 0.2, "every": 1, "mat": "metal"},
                                           band={"every": 9, "at": 8, "h": 1.2, "d": 0.1, "z": -1.2, "mat": "trim"}),
                 "crown": {"kind": "frame", "h": 4.0, "bay": 3.8, "mat": "metal"}}, opened=(2, 14, 27)),
        T(171, "stone residential tower, 34 floors", "flats", 25, 25, 34, use="mixed", fh=3.0, gh=5.0, front=4.0,
          style={**SHOPS, "wall": "stone", "window": "sash_2x2", "cornice": "heavy", "string_courses": True},
          tower={"from": 3, "steps": [(3, 0, 0, None, 0), (24, 2.2, 2.2, None, 0), (30, 4.6, 4.6, None, 0)],
                 "look": _stone(bay=2.7, pier=1.35, corner=1.3, head=2.45, transom=0,
                                band={"every": 7, "at": 6, "h": 0.4, "d": 0.24, "z": -0.3}),
                 "crown": {"kind": "steps", "n": 2}}, opened=(3, 23)),
        T(172, "corner shop and flats, five floors", "corner_r", 13, 15, 5, size=3, gh=4.0, fh=3.1, corner="right", streets=[0, 1],
          style={**shop, "wall": "render", "window": "sash_1x1", "cornice": "heavy", "quoins": True}, **street),
        T(173, "corner flats, seven floors", "corner_r", 17, 15, 7, size=4, gh=4.2, fh=3.1, corner="right", streets=[0, 1],
          style={**shop, "wall": "brick", "window": "segmental", "cornice": "stepped", "pilasters": True}, **street),
    ]


def entries():
    out = towers() + houses() + rows() + businesses() + offices() + more()
    ids = [e["id"] for e in out]
    assert len(set(ids)) == len(ids), "two entries with one id"
    return sorted(out, key=lambda e: e["id"])


def main():
    import time
    bad = 0
    for e in entries():
        sp = e["spec"]
        t = time.time()
        line = f"{e['id']} {sp['floors']:2d} fl {sp['footprint'][2][0]:.0f}x{sp['footprint'][2][1]:.0f} {e['role']:9s} {e['name']}"
        if "--check" in sys.argv:
            try:
                ops = O.plan_openings(sp)
                g = I.plan_rooms(sp, ops)
                rooms = [r for r in g["rooms"] if r["kind"] != "stair"]
                line += f" | {len(ops)} openings, {len(rooms)} rooms, {len(g['doors'])} doors, {len(g['warnings'])} warnings, {time.time() - t:.1f}s"
                if g["warnings"]:
                    line += " " + "; ".join(g["warnings"][:3])
            except Exception as err:
                import traceback
                bad += 1
                line += f" | FAILED {err!r}\n{traceback.format_exc()[-900:]}"
        print(line, flush=True)
    return bad


if __name__ == "__main__":
    raise SystemExit(main())
