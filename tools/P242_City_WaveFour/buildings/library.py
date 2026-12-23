"""P285: the fixed building library every runtime city draws its buildings from. Plain Python around Blender.

    python tools/P242_City_WaveFour/buildings/library.py make
        rolls city_layout's archetypes for seeds 1-40, clusters them into 66 library entries (civic
        programs and businesses kept apart, same style/use/size/shape class) and writes
        models/library/library.json.

    python tools/P242_City_WaveFour/buildings/library.py specs --out DIR/library_street.json
        writes the buildable street json (its "archetypes" are the library entries).

    python tools/P242_City_WaveFour/buildings/library.py finish --work DIR --dest models/library
        copies the built glbs and street_build.json out of the Blender stage and checks the budget
        (LIBRARY_BUDGET).

    blender -b --factory-startup --python tools/P242_City_WaveFour/buildings/library.py -- sidecars --dest models/library
        writes <id>.json beside each <id>.glb: the spec, openings, room graph, stairs, fire escape,
        collision hulls (Unreal cm, the same data as tools/unreal/prep.py) and furniture placed by
        populate.py for that entry with its fixed seed.

    python tools/P242_City_WaveFour/buildings/library.py check [--seed 2611]
        checks library.json, every glb/sidecar and the budget; with --seed also makes the library-mode
        city and prints how far each lot's footprint is from the entry it took.

Library entries are deterministic: ids lib_001.. in class order, the representative spec is the valid
medoid of its class by footprint, and every tie is broken by (seed, id).
"""
import argparse
import copy
import json
import math
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import spec as S  # noqa: E402
import openings as O  # noqa: E402
import interior as I  # noqa: E402
import city_layout as CL  # noqa: E402
import collision  # noqa: E402
import populate  # noqa: E402
import wave5  # noqa: E402

LIBRARY_DIR = ROOT / "models" / "library"
LIBRARY_JSON = LIBRARY_DIR / "library.json"
# P370: the 66 rolled entries kept inside 3 x CITY_BUDGET; the towers, houses and shops of wave5.py came on top.
LIBRARY_BUDGET = {"triangles": 9_000_000, "collision": 2_600_000}
ENTRIES = (100, 160)

# Synthesized storefront shells, the same eligibility storefronts.assign uses (tools/P242_City_WaveFour/buildings/storefronts.py).
STORE_GROUPS = ("shop", "walkup_a", "walkup_c", "slab", "tower_b", "tower_a")
BUSINESS_PROGRAMS = ("pizza", "burger", "convenience")
BUSINESS_TARGETS = {
    "pizza": [("old_town", "mixed", 2), ("centre", "mixed", 3)],
    "burger": [("old_town", "mixed", 3), ("centre", "mixed", 4)],
    "convenience": [("industrial", "commercial", 1), ("old_town", "mixed", 2), ("centre", "mixed", 3)],
}
SHAPE_LIMIT = {"school": 1, "hospital": 3, "police": 3, "supermarket": 3, "military": 2}
CIVIC = ("school", "hospital", "police", "military", "supermarket")
# Shape classes left out to keep the baked library inside 3 x street_cache.CITY_BUDGET; their
# (style, use, size) combos keep every other shape class and all the heavy classes keep 1-2 shapes.
# The slot numbers of the other classes stay fixed, so their ids do not move.
DROP_CLASSES = {
    ("centre", "commercial", 5, "T"), ("centre", "commercial", 5, "cut"),
    ("centre", "commercial", 5, "rect"),
    ("centre", "mixed", 5, "T"), ("centre", "mixed", 5, "cut"), ("centre", "mixed", 5, "rect"),
    ("centre", "mixed", 4, "U"), ("centre", "mixed", 4, "chamfer"),
    ("centre", "mixed", 4, "court"), ("centre", "mixed", 4, "cut"),
}


def _r(v):
    return round(float(v), 2) + 0.0


def _dims(sp):
    xs, ys = [p[0] for p in sp["footprint"]], [p[1] for p in sp["footprint"]]
    return max(xs) - min(xs), max(ys) - min(ys)


def _program_of(rec):
    if rec["role"] == "supermarket":
        return "supermarket"
    return rec["spec"].get("program")


# ------------------------------------------------------------------------------------------ collect

def collect(seeds):
    """Every archetype spec city_layout/city_gen roll for these seeds, plus the storefront shells."""
    base, business = [], []
    for seed in seeds:
        archetypes, roles, _openings = CL.make_archetypes(seed)
        by_id = {a["id"]: a for a in archetypes}
        for role, aid in roles.items():
            sp = by_id[aid]
            rec = {"seed": seed, "role": role, "spec": sp, "program": _program_of({"role": role, "spec": sp})}
            base.append(rec)
            if role in STORE_GROUPS or role == "armory":
                for prog in BUSINESS_PROGRAMS:
                    if role == "armory" and prog != "convenience":
                        continue
                    if role != "armory" and prog == "convenience":
                        # the gas station takes convenience; a city without gas may use a shop shell too
                        pass
                    variant = copy.deepcopy(sp)
                    variant["program"] = prog
                    business.append({"seed": seed, "role": role, "spec": variant, "program": prog,
                                     "synthetic": True})
    return base, business


def _descriptors(base, business):
    """The classes to bake: all non-program shapes, the civic shapes by budget, and the businesses."""
    plans = []
    # non-program and civic/military classes
    classes = {}
    for rec in base:
        sp = rec["spec"]
        key = (sp["sector"], sp["use"], sp["size"], sp["shape"], rec["program"])
        classes.setdefault(key, []).append(rec)
    for key, members in classes.items():
        style, use, size, shape, program = key
        if program in CIVIC:
            combo = (style, use, size, program)
            shapes = {}
            for k, ms in classes.items():
                if (k[0], k[1], k[2], k[4]) == combo:
                    shapes[k[3]] = ms
            limit = SHAPE_LIMIT.get(program, 1)
            ranked = sorted(shapes.items(), key=lambda kv: (-len(kv[1]), kv[0]))
            if shape not in dict(ranked[:limit]):
                continue
            plans.append({"kind": "base", "program": program, "role": members[0]["role"],
                          "sort": (0 if program is None else 1, style, use, size, shape, str(program or "")),
                          "members": members})
        else:
            plans.append({"kind": "base", "program": program, "role": members[0]["role"],
                          "sort": (0, style, use, size, shape, ""),
                          "members": members})
    # businesses: one representative per (program, target style/use/size), the commonest shape class
    for prog in BUSINESS_PROGRAMS:
        for style, use, size in BUSINESS_TARGETS[prog]:
            pool = [r for r in business if r["program"] == prog and r["spec"]["sector"] == style
                    and r["spec"]["use"] == use and r["spec"]["size"] == size]
            if not pool:
                continue
            by_shape = {}
            for r in pool:
                by_shape.setdefault(r["spec"]["shape"], []).append(r)
            shape = sorted(by_shape.items(), key=lambda kv: (-len(kv[1]), kv[0]))[0][0]
            members = by_shape[shape]
            plans.append({"kind": "business", "program": prog, "role": members[0]["role"],
                          "sort": (2, prog, style, use, size, shape), "members": members})
    plans.sort(key=lambda p: p["sort"])
    for plan in plans:
        plan["drop"] = (plan["kind"] == "base" and plan["program"] is None
                        and (plan["sort"][1], plan["sort"][2], plan["sort"][3], plan["sort"][4]) in DROP_CLASSES)
    return plans


def _valid(sp, ops, role, program):
    try:
        I.plan_rooms(sp, ops)
    except Exception:
        return False
    if program in ("school", "hospital", "police", "military") and role in (
            "school", "hospital", "police", "military_hq", "barracks", "armory"):
        try:
            if not CL._fits_program(role, sp, ops):
                return False
        except Exception:
            return False
    try:
        fronts = S.street_fronts(sp, ops)
    except Exception:
        return False
    return any(d["front"] for d in fronts["doors"])


def _pick(plan, lib_id):
    """The medoid-by-footprint member that is valid under its library id."""
    members = plan["members"]
    dims = [_dims(r["spec"]) for r in members]
    mf, md = statistics.median(d[0] for d in dims), statistics.median(d[1] for d in dims)
    order = sorted(range(len(members)),
                   key=lambda i: (round(abs(dims[i][0] - mf) + abs(dims[i][1] - md), 6),
                                  members[i]["seed"], members[i]["role"]))
    last = None
    for i in order:
        rec = members[i]
        sp = copy.deepcopy(rec["spec"])
        sp["id"] = lib_id
        sp["placement"] = {"x": 0.0, "y": 0.0, "rot": 0.0}
        if plan["program"]:
            sp["program"] = plan["program"]
        else:
            sp.pop("program", None)
        ops = O.plan_openings(sp)
        if _valid(sp, ops, rec["role"], plan["program"]):
            return sp, ops, rec
        last = rec
    raise RuntimeError(f"library {lib_id}: no valid member for {plan['program']} {plan['sort']} (last {last})")


def _entry(sp, ops, role, cluster):
    """One line of library.json: what the city generator reads of a building."""
    fw, fd = _dims(sp)
    fronts = S.street_fronts(sp, ops)
    door_kinds = {}
    for d in fronts["doors"]:
        door_kinds[d["kind"]] = door_kinds.get(d["kind"], 0) + 1
    return {
        "id": sp["id"],
        "spec": sp,
        "style": sp["sector"],
        "use": sp["use"],
        "size": sp["size"],
        "shape": sp["shape"],
        "program": sp.get("program"),
        "role": role,
        "floors": sp["floors"],
        "height": _r(S.height(sp)),
        "footprint": [_r(fw), _r(fd)],
        "lot": [_r(sp["lot"]["w"]), _r(sp["lot"]["d"])],
        "roof": sp["roof"]["kind"],
        "wall": sp["style"].get("wall"),
        "ground": sp["style"].get("ground"),
        "shopfront": sp["style"].get("shopfront"),
        "sign": sp["style"].get("sign"),
        "doors": fronts["doors"],
        "shopfronts": fronts["shopfronts"],
        "sign_blanks": fronts["sign_blanks"],
        "door_kinds": door_kinds,
        "seed": sp["seed"],
        "cluster": cluster,
    }


def make_library(seeds=range(1, 41), out=LIBRARY_JSON):
    base, business = collect(seeds)
    plans = _descriptors(base, business)
    entries = []
    for n, plan in enumerate(plans, 1):
        if plan["drop"]:
            continue
        lib_id = f"lib_{n:03d}"
        sp, ops, rec = _pick(plan, lib_id)
        dims = [_dims(r["spec"]) for r in plan["members"]]
        entries.append(_entry(sp, ops, rec["role"],
                              {"members": len(plan["members"]),
                               "w": [_r(min(d[0] for d in dims)), _r(max(d[0] for d in dims))],
                               "d": [_r(min(d[1] for d in dims)), _r(max(d[1] for d in dims))]}))
    for item in wave5.entries():
        sp = item["spec"]
        ops = O.plan_openings(sp)
        I.plan_rooms(sp, ops)  # raises when the plan does not work
        w, d = (_r(v) for v in _dims(sp))
        entry = _entry(sp, ops, item["role"], {"members": 1, "w": [w, w], "d": [d, d]})
        if not any(door["front"] for door in entry["doors"]):
            raise RuntimeError(f"library {sp['id']}: no front door")
        entry["name"] = item["name"]
        entries.append(entry)
    if len({e["id"] for e in entries}) != len(entries):
        raise RuntimeError("two library entries with one id")
    doc = {
        "version": 1,
        "generator": "tools/P242_City_WaveFour/buildings/library.py",
        "seeds": [int(s) for s in seeds],
        "counts": {
            "entries": len(entries),
            "by_program": {},
            "by_style_use_size": {},
        },
        "fields": "footprint and lot are [width, depth] in metres; style is the architectural sector; "
                  "spec.style holds the full facade style; doors/shopfronts/sign_blanks are in lot space "
                  "(placement 0,0,0, y = floor_y 0.42).",
        "entries": entries,
    }
    for e in entries:
        p = e["program"] or "none"
        doc["counts"]["by_program"][p] = doc["counts"]["by_program"].get(p, 0) + 1
        k = f"{e['style']}/{e['use']}/{e['size']}"
        doc["counts"]["by_style_use_size"][k] = doc["counts"]["by_style_use_size"].get(k, 0) + 1
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    cov = {}
    for e in entries:
        cov.setdefault(e["style"], {}).setdefault(e["use"], set()).add(e["size"])
    print(f"wrote {out}: {len(entries)} entries")
    progs = sorted(set(e["program"] or "none" for e in entries))
    print("programs: " + ", ".join(f"{p} {doc['counts']['by_program'][p]}" for p in progs))
    for style in sorted(cov):
        parts = [f"{use} {','.join(str(s) for s in sorted(sizes))}" for use, sizes in sorted(cov[style].items())]
        print(f"  {style}: " + "; ".join(parts))
    return doc


# ------------------------------------------------------------------------------------------ loaded library

class Library:
    def __init__(self, path, doc):
        self.path = Path(path)
        self.doc = doc
        self.entries = doc["entries"]
        self.by_id = {e["id"]: e for e in self.entries}
        self._ops = {}

    def openings_of(self, entry):
        eid = entry["id"]
        if eid not in self._ops:
            self._ops[eid] = O.plan_openings(entry["spec"])
        return self._ops[eid]

    def choose_for_city(self, seed):
        """One library entry per city_layout archetype role, the nearest in its program and class."""
        targets, troles, _tops = CL.make_archetypes(seed)
        by_id = {a["id"]: a for a in targets}
        used, roles, ops, entries = set(), {}, {}, {}
        for key, _zone, _args, _floors, _filt in CL.ARCHETYPES:
            target = by_id[troles[key]]
            want = "supermarket" if key == "supermarket" else target.get("program")
            cands = [e for e in self.entries
                     if (e.get("program") or None) == (want or None) and e["id"] not in used]
            if not cands:
                cands = [e for e in self.entries if (e.get("program") or None) == (want or None)]
            if not cands:
                raise RuntimeError(f"library has no entry for role {key} program {want}")
            tfw, tfd = _dims(target)
            tlw, tld = target["lot"]["w"], target["lot"]["d"]

            def score(e):
                fw, fd = e["footprint"]
                return (0 if e["style"] == target["sector"] else 1,
                        0 if e["use"] == target["use"] else 1,
                        0 if e["size"] == target["size"] else 1,
                        0 if e["shape"] == target["shape"] else 1,
                        round(math.hypot(fw - tfw, fd - tfd), 6),
                        round(math.hypot(e["lot"][0] - tlw, e["lot"][1] - tld), 6),
                        e["id"])

            pick = min(cands, key=score)
            used.add(pick["id"])
            roles[key] = pick["id"]
            entries[pick["id"]] = pick
            ops[pick["id"]] = self.openings_of(pick)
        archetypes = []
        for _key, _zone, _args, _floors, _filt in CL.ARCHETYPES:
            eid = roles[_key]
            if any(a["id"] == eid for a in archetypes):
                continue
            sp = copy.deepcopy(self.by_id[eid]["spec"])
            archetypes.append(sp)
        return archetypes, roles, ops

    def reconcile(self, city):
        """Point storefront variants created by storefronts.assign at their business library entries."""
        used = {a["id"] for a in city.archetypes if a["id"] in self.by_id}
        for i, arch in enumerate(list(city.archetypes)):
            old_id = arch["id"]
            if old_id in self.by_id:
                continue
            prog = arch.get("program")
            cands = [e for e in self.entries if e.get("program") == prog and e["id"] not in used]
            if not cands:
                cands = [e for e in self.entries if e.get("program") == prog and e["id"] != old_id]
            if not cands:
                raise RuntimeError(f"library has no entry for business program {prog!r} (was {old_id})")
            fw, fd = _dims(arch)
            lw, ld = arch["lot"]["w"], arch["lot"]["d"]

            def score(e):
                efw, efd = e["footprint"]
                return (0 if e["style"] == arch["sector"] else 1,
                        0 if e["use"] == arch["use"] else 1,
                        0 if e["size"] == arch["size"] else 1,
                        0 if e["shape"] == arch["shape"] else 1,
                        round(math.hypot(efw - fw, efd - fd), 6),
                        round(math.hypot(e["lot"][0] - lw, e["lot"][1] - ld), 6),
                        e["id"])

            pick = min(cands, key=score)
            new_id = pick["id"]
            used.add(new_id)
            new_spec = copy.deepcopy(pick["spec"])
            city.archetypes[i] = new_spec
            city.arch.pop(old_id, None)
            city.arch[new_id] = new_spec
            city.ops[new_id] = self.openings_of(pick)
            city.ops.pop(old_id, None)
            for key, val in list(city.roles.items()):
                if val == old_id:
                    city.roles[key] = new_id
            if old_id in city.role_of:
                city.role_of[new_id] = city.role_of.pop(old_id)
            for lot in city.lots:
                if lot["arch"] == old_id:
                    lot["arch"] = new_id


def load_library(path=LIBRARY_JSON):
    path = Path(path)
    return Library(path, json.loads(path.read_text(encoding="utf-8")))


# ------------------------------------------------------------------------------------------ build helpers

def write_specs(library_path, out):
    lib = load_library(library_path)
    doc = {"seed": 0, "layout_type": "city", "archetypes": [e["spec"] for e in lib.entries], "buildings": []}
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    print(f"wrote {out}: {len(lib.entries)} library specs")
    return 0


def finish(work, library_path, dest):
    work, dest = Path(work), Path(dest)
    lib = load_library(library_path)
    plan = json.loads((work / "plan.json").read_text(encoding="utf-8"))
    made = {}
    if plan["todo"]:
        index = json.loads((work / "street_build.json").read_text(encoding="utf-8"))
        made = {e["id"]: e for e in index["buildings"]}
        if set(made) != set(plan["todo"]):
            print("!! Blender did not export what was asked for")
            return 1
    header = None
    build = {}
    for e in lib.entries:
        eid = e["id"]
        if eid in made:
            if header is None:
                idx = json.loads((work / "street_build.json").read_text(encoding="utf-8"))
                header = {k: v for k, v in idx.items() if k != "buildings"}
            build[eid] = made[eid]
            glb = work / made[eid]["glb"]
        else:
            from street_cache import cached, read
            folder = cached(eid, plan["keys"][eid])
            if folder is None:
                print(f"!! the cached {eid} is gone: run again")
                return 1
            rec = read(folder / "entry.json")
            header = header or rec["header"]
            build[eid] = rec["entry"]
            glb = folder / rec["entry"]["glb"]
        dest.mkdir(parents=True, exist_ok=True)
        target = dest / build[eid]["glb"]
        if not target.is_file() or target.read_bytes() != glb.read_bytes():
            target.write_bytes(glb.read_bytes())
    tris = sum(b["info"]["triangles"] for b in build.values())
    coll = sum(b["info"]["collision_triangles"] for b in build.values())
    over = tris > LIBRARY_BUDGET["triangles"] or coll > LIBRARY_BUDGET["collision"]
    print(f"BUDGET library ({len(build)} entries): {tris} triangles of {LIBRARY_BUDGET['triangles']} "
          f", {coll} collision triangles of {LIBRARY_BUDGET['collision']} "
          f"{'OVER' if over else 'within'}")
    if over:
        return 1
    ordered = [build[e["id"]] for e in lib.entries]
    header = dict(header or {})
    header["seed"] = 0
    header["library"] = str(Path(library_path).name)
    (dest / "street_build.json").write_text(json.dumps({**header, "buildings": ordered}, indent=1, default=str),
                                            encoding="utf-8")
    return 0


# ------------------------------------------------------------------------------------------ sidecars (Blender)

def _ue_cm(p):
    return [round(p[0] * 100.0, 2), round(-p[1] * 100.0, 2), round(p[2] * 100.0, 2)]


def _fire_escape_hulls(X, b):
    """Same hulls as tools/unreal/prep.py, in Unreal cm and axes."""
    from exterior import _subtract
    RAIL_H, RAIL_T, PLATFORM_T, STAIR_T = 1.05, 0.06, 0.05, 0.12
    out = []

    def box_hull(fr, u0, u1, o0, o1, z0, z1):
        return [fr.p(u, o, z) for u in (u0, u1) for o in (o0, o1) for z in (z0, z1)]

    for e, fr, D, sw, u0, u1, levels, run in X.fire_escape_plan(b):
        for k, z in enumerate(levels):
            zp = z - 0.04
            arriving = None
            if k > 0:
                arriving = (u0 + 0.1, u0 + 0.1 + run) if (k - 1) % 2 == 0 else (u1 - 0.1 - run, u1 - 0.1)
            out.append(("platform", k, box_hull(fr, u0, u1, 0.0, D - sw, zp - PLATFORM_T, zp)))
            for s0, s1 in _subtract([(u0, u1)], [arriving] if arriving else []):
                out.append(("platform", k, box_hull(fr, s0, s1, D - sw, D, zp - PLATFORM_T, zp)))
                out.append(("rail", k, box_hull(fr, s0, s1, D - 0.03 - RAIL_T / 2, D - 0.03 + RAIL_T / 2, zp, zp + RAIL_H)))
            out.append(("rail", k, box_hull(fr, u0, u0 + RAIL_T, 0.05, D - 0.03, zp, zp + RAIL_H)))
            out.append(("rail", k, box_hull(fr, u1 - RAIL_T, u1, 0.05, D - 0.03, zp, zp + RAIL_H)))
            if k + 1 < len(levels):
                ua, ub = (u0 + 0.1, u0 + 0.1 + run) if k % 2 == 0 else (u1 - 0.1, u1 - 0.1 - run)
                z1 = zp + levels[k + 1] - z
                o0, o1 = D - sw + 0.05, D - 0.08
                out.append(("stair", k, [fr.p(u, o, zz) for u, zz in ((ua, zp), (ub, z1)) for o in (o0, o1)]
                            + [fr.p(u, o, zz - STAIR_T) for u, zz in ((ua, zp), (ub, z1)) for o in (o0, o1)]))
    return [{"kind": kind, "level": level, "verts": [_ue_cm(p) for p in verts]} for kind, level, verts in out]


def sidecars(library_path, dest):
    try:
        unreal_dir = str(ROOT / "tools" / "unreal")
        if unreal_dir not in sys.path:
            sys.path.insert(0, unreal_dir)
        import exterior as X
        import routes as R
    except Exception as exc:  # plain Python: no Blender, no exterior
        print(f"!! sidecars need Blender (exterior.py): {exc}")
        return 1
    dest = Path(dest)
    lib = load_library(library_path)
    built = {b["id"]: b for b in json.loads((dest / "street_build.json").read_text(encoding="utf-8"))["buildings"]}
    for entry in lib.entries:
        eid = entry["id"]
        rec = built[eid]
        spec, openings, rooms = rec["spec"], rec["openings"], rec["rooms"]
        manifest = collision.plan_boxes(spec, openings, graph=rooms)
        hulls = [{"group": h["group"], "kind": h["kind"], "level": h["level"], "walk": h["walk"],
                  "verts": [_ue_cm(p) for p in h["verts"]]} for h in manifest["hulls"]]
        b = X.Building(spec, openings)
        fire_hulls = _fire_escape_hulls(X, b)
        fire_plan = [{"edge": e, "u0": u0, "u1": u1, "depth": D, "stair_w": sw, "levels": levels, "run": run}
                     for e, _fr, D, sw, u0, u1, levels, run in X.fire_escape_plan(b)]
        climbs = [[list(p) for p in line] for line in R.climb_lines(b)]
        st = rooms.get("stair")
        stair_route = None
        if st:
            points, roof = R.stair_points(spec, st, rec.get("roof_exit"))
            stair_route = {"points": [list(p) for p in points], "roof": roof}
        city = {"seed": spec.get("seed", 0), "floor_y": CL.FLOOR_Y, "archetypes": [spec],
                "buildings": [{"id": eid, "archetype": eid, "spec": spec}]}
        furniture = populate.populate_city(city)
        doc = {
            "version": 1,
            "id": eid,
            "glb": f"{eid}.glb",
            "spec": spec,
            "openings": openings,
            "rooms": rooms,
            "info": rec.get("info"),
            "roof_exit": rec.get("roof_exit"),
            "collision": {"hulls": hulls, "doors": manifest.get("doors"), "stairs": manifest.get("stairs"),
                          "stats": manifest.get("stats")},
            "stairs": {"plan": st, "route": stair_route},
            "fire_escape": {"plan": fire_plan, "hulls": fire_hulls, "climbs": climbs},
            "furniture": furniture,
            "furniture_seed": f"{spec.get('seed', 0)}:{eid}",
        }
        out = dest / f"{eid}.json"
        out.write_text(json.dumps(doc, separators=(",", ":"), default=str), encoding="utf-8")
        print(f"SIDECAR {eid}: {len(openings)} openings, {len(rooms.get('rooms', []))} rooms, "
              f"{len(hulls)} collision hulls, {len(fire_hulls)} fire-escape hulls, {len(furniture)} furniture")
    print(f"SIDECARS {len(lib.entries)} written to {dest}")
    return 0


# ------------------------------------------------------------------------------------------ check

def _load_glb(path):
    import struct
    data = Path(path).read_bytes()
    if data[:4] != b"glTF":
        raise ValueError("not a glb")
    n = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + n])


def distances(seed, library_path=LIBRARY_JSON):
    """Per-lot: the legacy role target footprint against the library entry the lot took."""
    lib = load_library(library_path)
    js = CL.make_city(seed, library=library_path)
    legacy = CL.make_city(seed)
    role_spec = {}
    for b in legacy["buildings"]:
        role_spec.setdefault(b["role"], b["spec"])
    rows = []
    for b in js["buildings"]:
        entry = lib.by_id[b["library"]]
        role = b["role"]
        target = role_spec[role]
        tw, td = _dims(target)
        ew, ed = entry["footprint"]
        fw, fd = _dims(b["spec"])
        rows.append({
            "lot": b["id"], "role": role, "library": entry["id"],
            "sector": b["sector"], "use": b["use"], "size": b["size"],
            "entry_footprint": [ew, ed], "target_footprint": [_r(tw), _r(td)],
            "distance_m": round(math.hypot(ew - tw, ed - td), 2),
            "max_delta_m": round(max(abs(ew - tw), abs(ed - td)), 2),
            "spec_footprint": [_r(fw), _r(fd)],
        })
    return js, rows


def check(library_path, seed=None):
    lib = load_library(library_path)
    dest = Path(library_path).parent
    bad = 0
    if not ENTRIES[0] <= len(lib.entries) <= ENTRIES[1]:
        print(f"FAIL {len(lib.entries)} entries, not {ENTRIES[0]}-{ENTRIES[1]}")
        bad += 1
    for e in lib.entries:
        for name in (f"{e['id']}.glb", f"{e['id']}.json"):
            if not (dest / name).is_file():
                print(f"FAIL missing {name}")
                bad += 1
        glb = dest / f"{e['id']}.glb"
        if glb.is_file():
            doc = _load_glb(glb)
            names = [n.get("name", "") for n in doc.get("nodes", [])]
            for group in ("walls", "slabs", "stairs", "steps"):
                if group == "stairs" and not e["spec"].get("core"):
                    continue
                if not any(n.endswith("-colonly") and f"_col_{group}" in n for n in names):
                    print(f"FAIL {e['id']}.glb has no {group} collision")
                    bad += 1
        sc = dest / f"{e['id']}.json"
        if sc.is_file():
            d = json.loads(sc.read_text(encoding="utf-8"))
            for key in ("rooms", "collision", "stairs", "fire_escape", "furniture"):
                if key not in d:
                    print(f"FAIL {e['id']}.json has no {key}")
                    bad += 1
    built = dest / "street_build.json"
    if not built.is_file():
        print("FAIL no street_build.json")
        bad += 1
    else:
        bs = json.loads(built.read_text(encoding="utf-8"))["buildings"]
        tris = sum(b["info"]["triangles"] for b in bs)
        coll = sum(b["info"]["collision_triangles"] for b in bs)
        over = tris > LIBRARY_BUDGET["triangles"] or coll > LIBRARY_BUDGET["collision"]
        print(f"BUDGET library ({len(bs)} entries): {tris} triangles of {LIBRARY_BUDGET['triangles']}, "
              f"{coll} collision triangles of {LIBRARY_BUDGET['collision']}: {'OVER' if over else 'within'}")
        if over or len(bs) != len(lib.entries):
            bad += 1
    print(f"LIBRARY {len(lib.entries)} entries, {bad} faults")
    if seed is not None and bad == 0:
        js, rows = distances(seed, library_path)
        print(CL.summary(js))
        print(f"seed {seed} library mode: {len(js['buildings'])} lots, max distance "
              f"{max(r['distance_m'] for r in rows):.2f} m, mean "
              f"{sum(r['distance_m'] for r in rows) / len(rows):.2f} m")
        for r in rows:
            print(f"  {r['lot']} {r['role']:<10} {r['library']} {r['entry_footprint']} "
                  f"target {r['target_footprint']} d {r['distance_m']:.2f} m")
    return 1 if bad else 0


def main(argv):
    ap = argparse.ArgumentParser(description="Make Alive building library (P285)")
    sub = ap.add_subparsers(dest="command", required=True)
    a = sub.add_parser("make")
    a.add_argument("--seeds", default="1-40")
    a.add_argument("--out", default=str(LIBRARY_JSON))
    a = sub.add_parser("specs")
    a.add_argument("--library", default=str(LIBRARY_JSON))
    a.add_argument("--out", required=True)
    a = sub.add_parser("finish")
    a.add_argument("--work", required=True)
    a.add_argument("--library", default=str(LIBRARY_JSON))
    a.add_argument("--dest", default=str(LIBRARY_DIR))
    a = sub.add_parser("sidecars")
    a.add_argument("--library", default=str(LIBRARY_JSON))
    a.add_argument("--dest", default=str(LIBRARY_DIR))
    a = sub.add_parser("check")
    a.add_argument("--library", default=str(LIBRARY_JSON))
    a.add_argument("--seed", type=int)
    args = ap.parse_args(argv)
    if args.command == "make":
        lo, _, hi = args.seeds.partition("-")
        seeds = range(int(lo), int(hi or lo) + 1)
        make_library(seeds, args.out)
        return 0
    if args.command == "specs":
        return write_specs(args.library, args.out)
    if args.command == "finish":
        return finish(args.work, args.library, args.dest)
    if args.command == "sidecars":
        return sidecars(args.library, args.dest)
    if args.command == "check":
        return check(args.library, args.seed)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]))
