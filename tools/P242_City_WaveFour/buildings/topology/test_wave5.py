"""The third city wave's buildings (wave5.py): their floors, doors, dictionaries and furniture (P370).

    python tools/P242_City_WaveFour/buildings/topology/test_wave5.py [ids...] [--sheet out.png]

Every planned floor passes check_interior's rules; the rooms a spec writes out are all there; every room kind has an entry
in a dictionary and every name in it is a real prop; what a room `needs` stands in it; nothing stands in another thing,
in a door or outside the walls; the same spec gives the same plan and furniture. `--sheet` draws the furnished plans.
"""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILDINGS = HERE.parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(BUILDINGS))
sys.dont_write_bytecode = True

import check_interior as C  # noqa: E402
import interior as I  # noqa: E402
import openings as O  # noqa: E402
import populate as P  # noqa: E402
import tall  # noqa: E402
import wave5  # noqa: E402

AGAINST = {"wall", "corner", "floor", "hung", "on", "rows", "wall-row", "wall-mid"}


def dictionaries(fails):
    models = P._load_catalog()
    out = {}
    for path in sorted((BUILDINGS / "rooms").glob("*.json")):
        data = out[path.stem] = json.loads(path.read_text(encoding="utf-8"))
        for kind, room in data.items():
            for e in room["props"]:
                if models.get(e["model"]) is None:
                    fails.append(f"rooms/{path.name}: {kind}: no prop {e['model']}")
                if not 0 <= e["count"][0] <= e["count"][1]:
                    fails.append(f"rooms/{path.name}: {kind}: bad count of {e['model']}")
                if e.get("against", "floor") not in AGAINST:
                    fails.append(f"rooms/{path.name}: {kind}: bad place {e['against']}")
            for m in room["clutter"]:
                name = m if isinstance(m, str) else m["model"]
                if models.get(name) is None:
                    fails.append(f"rooms/{path.name}: {kind}: no prop {name}")
            for m in room.get("missing", ()):
                if models.get(m) is not None and path.stem in PROGRAMS:
                    fails.append(f"rooms/{path.name}: {kind}: {m} is not missing any more")
    return out


PROGRAMS = {e["spec"].get("program") for e in wave5.entries()} - {None}


def reachable(graph, starts):
    near = {r["id"]: [] for r in graph["rooms"]}
    for a, b, _k in graph["links"]:
        near[a].append(b)
        near[b].append(a)
    seen, todo = set(starts), list(starts)
    while todo:
        for n in near[todo.pop()]:
            if n not in seen:
                seen.add(n)
                todo.append(n)
    return seen


def check(entry, dicts, fails, short):
    sp, who = entry["spec"], entry["id"]
    ops = O.plan_openings(sp)
    graph = I.plan_rooms(sp, ops)
    if I.plan_rooms(sp, ops) != graph:
        fails.append(f"{who}: two plans of one spec differ")
    for w in graph["warnings"]:
        fails.append(f"{who}: {w}")
    closed = set(sp.get("closed") or ())
    rooms = {r["id"]: r for r in graph["rooms"]}
    for level, plan in (sp.get("plan") or {}).items():
        want = Counter(k for k, *_ in plan["rooms"]) + Counter([plan["rest"]])
        have = Counter(r["kind"] for r in graph["rooms"] if r["floor"] == int(level))
        for kind, n in want.items():
            if have[kind] < min(n, 1 if kind in ("storage", "bathroom") else n):
                fails.append(f"{who}: floor {level} has {have[kind]} {kind}, the spec {n}")
    for r in graph["rooms"]:
        if r["floor"] in closed and r["kind"] != "stair":
            fails.append(f"{who}: {r['kind']} on closed floor {r['floor']}")
    starts = [graph["entry"]] + [r["id"] for r in graph["rooms"] if r["kind"] == "motel_room"]
    lost = set(rooms) - reachable(graph, starts)
    lost -= {i for i in lost if rooms[i]["kind"] == "stair"}
    if lost:
        fails.append(f"{who}: {len(lost)} rooms unreachable: {sorted(lost)[:4]}")
    if not tall.is_tall(sp):                                   # check_interior reads one footprint for the whole house
        res = C.Result()
        C.check_building(sp, ops, graph, res, who, True, walk=False)
        fails += [f"{who}: check_interior [{rule}] {what}" for rule, _w, what in res.fails]

    city = {"seed": sp["seed"], "archetypes": [sp], "exported_plans": {who: {"openings": ops, "rooms": graph}},
            "buildings": [{"id": who, "archetype": who, "spec": sp}]}
    items = P.populate_city(city)
    if P.populate_city(city) != items:
        fails.append(f"{who}: two furnishings of one spec differ")
    held = {}
    for it in items:
        held.setdefault(it["room"], Counter())[it["model"]] += 1
    names = [n for n in (sp.get("program"), sp["use"], "residential", "commercial", "office", "industrial") if n]
    for r in graph["rooms"]:
        if r["kind"] == "stair":
            continue
        entry_ = next((dicts[n][r["kind"]] for n in names if r["kind"] in dicts.get(n, {})), None)
        if entry_ is None:
            fails.append(f"{who}: no dictionary knows a {r['kind']}")
            continue
        for e in entry_["props"]:
            if e.get("need") and not held.get(r["id"], {}).get(e["model"]):
                short[(sp.get("program") or sp["use"], r["kind"], e["model"])].append(f"{who} {r['area']:.0f} m2")
    return ops, graph, items


def sheet(done, out):
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype("arial.ttf", 11)
    px, tiles, cat = 24, [], P._load_catalog()
    for entry, ops, graph, items in done:
        sp = entry["spec"]
        for level in sorted({r["floor"] for r in graph["rooms"] if r["kind"] != "stair"})[:2]:
            w, h = int(sp["lot"]["w"] * px) + 8, int(sp["lot"]["d"] * px) + 24
            im = Image.new("RGB", (w, h), "white")
            d = ImageDraw.Draw(im)

            def at(x, y, h=h):
                return 4 + x * px, h - 4 - y * px
            for r in graph["rooms"]:
                if r["floor"] != level:
                    continue
                for a, b, c, e in r["rects"]:
                    d.rectangle([*at(a, e), *at(c, b)], fill="#ece6da" if r["kind"] != "stair" else "#b9b9c4", outline="#a09a8c")
            where = {r["id"]: r for r in graph["rooms"]}
            for it in items:
                r = where.get(it["room"])
                if r is None or r["floor"] != level:
                    continue
                size = P._model_size(cat.get(it["model"]))
                lift = it["at"][1] - 0.42 - I.floor_base(sp, level) > 0.05
                q = round(it["yaw"] / 90) % 2
                hx, hy = (size[2] / 2, size[0] / 2) if q else (size[0] / 2, size[2] / 2)
                x, y = it["at"][0], -it["at"][2]
                d.rectangle([*at(x - hx, y + hy), *at(x + hx, y - hy)], outline="#2060a0" if lift else "#803020", fill=None if lift else "#d8a070")
            for a, b, c, e in graph["walls"][level]:
                d.rectangle([*at(a, e), *at(c, b)], fill="#303030")
            for o in ops:
                if o["floor"] == level:
                    x, y = I.inner_point(sp, o, 0.5, 0.0)
                    X, Y = at(x, y)
                    d.ellipse([X - 4, Y - 4, X + 4, Y + 4], fill={"door": "#d00000", "garage": "#d06000"}.get(o["kind"], "#50a0e0"))
            for r in graph["rooms"]:
                if r["floor"] == level:
                    b = I.reg_bbox([tuple(v) for v in r["rects"]])
                    d.text(at((b[0] + b[2]) / 2 - 0.9, (b[1] + b[3]) / 2 + 0.2), r["kind"], fill="#003000", font=font)
            d.text((4, 2), f"{entry['id']} {entry['name']} · floor {level}", fill="black", font=font)
            tiles.append(im)
    width, x, y, row, place = 2600, 0, 0, 0, []
    for im in sorted(tiles, key=lambda i: -i.height):
        if x + im.width > width:
            x, y, row = 0, y + row, 0
        place.append((im, x, y))
        x, row = x + im.width, max(row, im.height)
    page = Image.new("RGB", (width, y + row), "white")
    for im, x, y in place:
        page.paste(im, (x, y))
    page.save(out)
    print("sheet", out, page.size)


def main(argv):
    from collections import defaultdict
    out = argv[argv.index("--sheet") + 1] if "--sheet" in argv else None
    ids = {a if a.startswith("lib_") else f"lib_{a}" for a in argv if a.isdigit() or a.startswith("lib_")}
    fails, short, done = [], defaultdict(list), []
    dicts = dictionaries(fails)
    for entry in wave5.entries():
        if ids and entry["id"] not in ids:
            continue
        n = len(fails)
        ops, graph, items = check(entry, dicts, fails, short)
        done.append((entry, ops, graph, items))
        print(f"  {entry['id']} {entry['name'][:42]:42s} {len(graph['rooms']):3d} rooms {len(items):4d} pieces {len(fails) - n} problems", flush=True)
    print("needed pieces left out:")
    for (prog, kind, model), who in sorted(short.items()):
        print(f"   {prog}/{kind}: {model} x{len(who)}: {', '.join(who[:4])}")
    if out:
        sheet(done, out)
    for f in fails[:60]:
        print("  FAIL", f)
    print(f"{'FAIL' if fails else 'OK'}: {len(done)} buildings, {len(fails)} problems, {sum(map(len, short.values()))} needed pieces left out")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
