"""P370: the far version of a building, one mesh of a few hundred triangles.

    far.build(spec, openings, b, X, G) fills G["far"] -> <id>_far in the glb.

The engine draws it from about 80 m (tools/unreal/city_library.py makes it the last level of detail): flat walls,
a pane per window, the bands, balconies and escapes as plain boxes, the roof. No rooms, no reveals, no yard. Same slot
names as the near mesh, so the runtime tints both alike."""
import math
import random

import extras
import tall

SHOP_KINDS = ("shopfront", "door", "garage", "balcony_door", "window")


def _quad(g, fr, u0, u1, o, z0, z1, mat):
    if u1 - u0 > 0.02 and z1 - z0 > 0.02:
        g.part()
        g.face([fr.p(u0, o, z0), fr.p(u1, o, z0), fr.p(u1, o, z1), fr.p(u0, o, z1)], mat)


def _walls(g, b, z0, z1):
    """Flat wall per edge, split where the base's material ends."""
    cuts = [z0, z1]
    if b.base_floors and z0 < b.base_top < z1:
        cuts.insert(1, b.base_top)
    for e, fr in enumerate(b.frames):
        for a, c in zip(cuts, cuts[1:]):
            _quad(g, fr, 0.0, fr.L, 0.0, a, c, b.wall_mat(e, (a + c) / 2))


def _openings(g, b):
    rng = random.Random(f"far:{b.seed}:{b.id}")
    for e, fr in enumerate(b.frames):
        for (edge, _f), (u0, u1, z0, z1) in b.curtain_bands.items():
            if edge == e:
                _quad(g, fr, u0, u1, 0.03, z0, z1, "glass")
        for o in b.ops[e]:
            if (e, o["floor"]) in b.curtain_bands:
                continue
            u0, u1, z0, z1 = o["u0"], o["u1"], o["z0"], o["z1"]
            if o["kind"] in ("door", "garage") or o["style"] == "roll_shutter":
                _quad(g, fr, u0, u1, 0.03, z0, z1, "metal" if o["kind"] == "garage" else "trim")
                continue
            if o["kind"] == "window" and u1 - u0 > 0.5 and not b.curtain:
                _quad(g, fr, u0 - 0.1, u1 + 0.1, 0.02, z0 - 0.14, z0, "wall_alt")          # the sill
                _quad(g, fr, u0 - 0.1, u1 + 0.1, 0.02, z1, z1 + 0.18, "wall_alt")          # the lintel
            _quad(g, fr, u0, u1, 0.03, z0, z1, "glass")
            if o["kind"] == "window" and rng.random() < 0.35:
                _quad(g, fr, u0, u1, 0.045, z1 - (z1 - z0) * rng.choice((0.3, 0.5)), z1, "wall_alt")


def _band(g, ol, z0, z1, o, mat):
    g.sweep(ol, [(0.0, z0), (o, z0), (o, z1), (0.0, z1)], mat)


def _roof(g, b, X):
    if b.rk == "hip" and b.hips:
        eave = min(float(b.roof.get("eave") or 0.4), max(0.1, min(b.clear) - 0.25))
        tp = math.tan(math.radians(float(b.roof.get("pitch") or 32.0)))
        for r in b.hips:
            x0, y0, x1, y1 = r[0] - eave, r[1] - eave, r[2] + eave, r[3] + eave
            z = b.roof_z + 0.2
            half = min(x1 - x0, y1 - y0) / 2
            top = z + half * tp
            if x1 - x0 >= y1 - y0:
                ra, rb = (x0 + half, (y0 + y1) / 2, top), (x1 - half, (y0 + y1) / 2, top)
            else:
                ra, rb = ((x0 + x1) / 2, y0 + half, top), ((x0 + x1) / 2, y1 - half, top)
            g.part()
            c = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
            wide = x1 - x0 >= y1 - y0
            g.face_out([c[0], c[1], rb, ra] if wide else [c[0], c[1], ra], (0, -1, 1), "roof")
            g.face_out([c[2], c[3], ra, rb] if wide else [c[2], c[3], rb], (0, 1, 1), "roof")
            g.face_out([c[3], c[0], ra] if wide else [c[3], c[0], ra, rb], (-1, 0, 1), "roof")
            g.face_out([c[1], c[2], rb] if wide else [c[1], c[2], rb, ra], (1, 0, 1), "roof")
            g.wbox(x0, x1, y0, y1, b.roof_z + 0.02, z, "wall_alt", skip=("+z",))
        return
    if b.rk == "gable":
        extras.gable(b, _all(g), X, far=True)
        return
    g.fill([b.poly], b.wall_top - 0.02, "roof")


def _all(g):
    return {n: g for n in ("walls", "trim", "roof", "metal", "glass", "shaft", "lot")}


def _roof_box(g, b, X):
    core = X._core_rect(b)
    if b.spec.get("core") and b.rk not in ("hip", "gable"):
        x0, y0, x1, y1 = X._stair_box_rect(b, core)
        g.wbox(x0, x1, y0, y1, b.roof_z, b.roof_z + 2.7, "wall", skip=("-z",))


def _lot(g, b, X):
    if b.spec["lot"].get("lawn"):
        return
    g.part()
    g.face([(0, 0, X.PAVEMENT_Z), (b.lot_w, 0, X.PAVEMENT_Z), (b.lot_w, b.lot_d, X.PAVEMENT_Z), (0, b.lot_d, X.PAVEMENT_Z)],
           "ground")


def _hung(g, b, X):
    """Balconies and fire escapes, each a box."""
    for e, fr in enumerate(b.frames):
        for o in b.ops[e]:
            if o["kind"] == "balcony_door" and o["floor"] > 0:
                g.ebox(fr, o["u0"] - 0.5, o["u1"] + 0.5, 0.0, min(1.1, max(0.4, b.clear[e] - 0.1)), o["z0"] - 0.16,
                       o["z0"] + 0.02, "ground", skip=("back",))
    if b.rk in ("hip", "gable"):
        return
    for _e, fr, depth, _sw, u0, u1, levels, _run in X.fire_escape_plan(b):
        for z in levels:
            g.ebox(fr, u0, u1, 0.05, depth, z - 0.1, z, "metal", skip=("back",))
        for u in (u0, u1 - 0.06):
            g.ebox(fr, u, u + 0.06, depth - 0.08, depth, levels[0], levels[-1] + 1.0, "metal", skip=("back", "bottom"))


def build(spec, openings, b, X, G):
    g = G["far"]
    if not tall.is_tall(spec):
        top = b.wall_top
        _walls(g, b, X.PAVEMENT_Z, top)
        _openings(g, b)
        _band(g, b.ol, X.PAVEMENT_Z, b.plinth_top, 0.08, "ground")
        if b.floors > 1:
            _band(g, b.ol, b.fb(1) - 0.25, b.fb(1), 0.14, "wall_alt")
        if b.rk not in ("hip", "gable"):
            _band(g, b.ol, top - 0.45, top + 0.05, 0.3 if b.style.get("cornice") in ("dentil", "heavy") else 0.14, "wall_alt")
        _roof(g, b, X)
        _roof_box(g, b, X)
        _hung(g, b, X)
    else:
        base = X.Building(tall.base_spec(spec), [o for o in openings if o["floor"] < tall.first(spec)])
        _walls(g, base, X.PAVEMENT_Z, base.roof_z)
        _openings(g, base)
        _band(g, base.ol, X.PAVEMENT_Z, base.plinth_top, 0.08, "ground")
        k = tall.look(spec)
        for t in tall.tiers(spec):
            ol = X.Outline(t["footprint"])
            low = max(t["from"], tall.first(spec))
            solid = [lv for lv in range(low, t["to"]) if not tall.deck(spec, lv)]
            if solid:
                tall.skin(g, ol.frames, spec, k, solid[0], solid[-1] + 1, None, detail=False)
                sub = {n: (g if n in ("shaft", "metal", "trim") else v) for n, v in G.items()}
                tall.dress(sub, ol.frames, ol, spec, k, solid[0], solid[-1] + 1)
            for lv in range(low, t["to"]):
                if tall.deck(spec, lv):
                    z = tall.fb(spec, lv)
                    g.prism(ol.poly, z - 0.25, z, "ground")
                    for x0, y0, x1, y1 in tall.columns(spec, lv):
                        g.wbox(x0, x1, y0, y1, z, tall.fb(spec, lv + 1) - 0.2, "ground", skip=("-z", "+z"))
        for t in tall.terraces(spec):
            z = t["z"] + spec["tower"].get("terrace_h", 1.0)
            g.prism(t["outer"], t["z"] - 0.1, z, k["wall"], skip=("bottom",))
        top = X.Building(tall.top_spec(spec), [])
        if spec["tower"].get("deck") != "site":
            g.prism(top.poly, top.roof_z, top.wall_top, k["wall"], skip=("bottom", "top"))
            g.fill([top.poly], top.wall_top - 0.02, "roof")
        _roof_box(g, top, X)
        if spec["tower"].get("crown"):
            tall.crown(_all(g), X, spec, top)
    extras.build(b, _all(g), X, far=True)
    _lot(g, b, X)
    return g
