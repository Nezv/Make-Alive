"""P289: parity check for the library-mode runtime city generator.

    python tools/P242_City_WaveFour/world/parity_city.py
    python tools/P242_City_WaveFour/world/parity_city.py --seeds 1-20
    python tools/P242_City_WaveFour/world/parity_city.py --seeds 2611 --py-dir <cache> --cmd-dir <dumps>

Python side: tools/P242_City_WaveFour/world/city_gen.py + tools/P242_City_WaveFour/buildings/city_layout.py with the baked building library
(models/library/library.json + the sidecar openings/room graph of each entry), i.e. library mode:
every lot takes a library entry instead of make_archetypes/spec making (P285/P289).
C++ side: the MACityLayoutDump commandlet (MACityGen), run once through the one Unreal slot
(tools/night/turn.py --ue) or compared from an existing dump folder.
The two JSON trees are compared with keys exact, strings/bools/lists/dicts exact, numbers within 1e-6.
The comparison covers every layout field; barricades (P290), the Python weights_provenance hashes and the
per-building/spec JSON copies (library data copied verbatim) are left out.
Prints `<n> of <n> seeds identical`.
"""
import argparse
import copy
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools" / "P242_City_WaveFour" / "buildings"))
sys.dont_write_bytecode = True

TOL = 1e-6


def parse_seeds(spec):
    seeds = []
    for part in spec.split(","):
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


def find_unreal_cmd(explicit):
    if explicit:
        return explicit
    env = os.environ.get("UNREAL")
    if env:
        p = Path(env)
        if p.is_file():
            return str(p)
        cand = p / "Engine" / "Binaries" / "Win64" / "UnrealEditor-Cmd.exe"
        if cand.is_file():
            return str(cand)
    return r"C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"


# ------------------------------------------------------------------ Python library-mode reference

def load_library(library_path):
    import city_layout as CL
    import spec as S
    lib_path = Path(library_path)
    doc = json.loads(lib_path.read_text(encoding="utf-8"))
    entries = doc["entries"]
    by_id = {e["id"]: e for e in entries}
    side = {}
    for e in entries:
        sp = json.loads((lib_path.parent / f"{e['id']}.json").read_text(encoding="utf-8"))
        side[e["id"]] = sp
    return entries, by_id, side


def choose_for_city(entries):
    """Seed-independent role -> library entry choice (ARCHETYPES classes/filters, unused first, id tie)."""
    import city_layout as CL
    used = set()
    roles = {}
    for key, _zone, args, _floors, filt in CL.ARCHETYPES:
        want = "supermarket" if key == "supermarket" else CL.PROGRAM.get(key)

        def cls_ok(e):
            return e["style"] == args["sector"] and e["use"] == args["use"] and e["size"] == args["size"]

        def fit_ok(e):
            if "shape" in filt and e["shape"] != filt["shape"]:
                return False
            if "roof" in filt and e["roof"] != filt["roof"]:
                return False
            if "fp" in filt and (e["footprint"][0] > filt["fp"][0] or e["footprint"][1] > filt["fp"][1]):
                return False
            if "lot" in filt and (e["lot"][0] > filt["lot"][0] or e["lot"][1] > filt["lot"][1]):
                return False
            return True

        cands = [e for e in entries if (e.get("program") or None) == (want or None)]
        pool = [e for e in cands if cls_ok(e)] or cands
        fit = [e for e in pool if fit_ok(e)]
        if fit:
            pool = fit
        unused = [e for e in pool if e["id"] not in used]
        pick = min(unused or pool, key=lambda e: e["id"])
        used.add(pick["id"])
        roles[key] = pick["id"]
    return roles


def build_library_city(seed, rules_path=None, library_path=None, world=None):
    """The library-mode city json for one seed (raw city_gen output + library_mode/library fields)."""
    import world_roll as WR
    import city_layout as CL
    import spec as S
    import city_gen as CG
    import storefronts as SF
    rules_path = Path(rules_path) if rules_path else (ROOT / "tools" / "P242_City_WaveFour" / "world" / "world_rules.json")
    library_path = Path(library_path) if library_path else (ROOT / "models" / "library" / "library.json")
    rules = json.loads(rules_path.read_text(encoding="utf-8"))
    if world is None:
        world = WR.roll_world(int(seed), rules)
    entries, by_id, side = load_library(library_path)
    roles_map = choose_for_city(entries)
    archetypes, roles, ops = [], {}, {}
    for key, _zone, _args, _floors, _filt in CL.ARCHETYPES:
        eid = roles_map[key]
        roles[key] = eid
        if not any(a["id"] == eid for a in archetypes):
            archetypes.append(copy.deepcopy(by_id[eid]["spec"]))
        if eid not in ops:
            ops[eid] = side[eid]["openings"]

    def lib_templates(city, arch_id):
        cache = city.__dict__.setdefault("_templates", {})
        if arch_id in cache:
            return cache[arch_id]
        sp = city.arch[arch_id]
        sc = side[arch_id]
        edges = S.edges_of(sp["footprint"])
        t = sp["wall_t"]
        windows = []
        for o in sc["openings"]:
            if o["floor"] != 0 or o["kind"] != "window":
                continue
            a, b = edges[o["edge"]]
            length = math.dist(a, b)
            dx, dy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
            nx, ny = S.outward(a, b)
            u = o["u"] + o["w"] / 2
            windows.append({"c": (a[0] + dx * u - nx * t / 2, a[1] + dy * u - ny * t / 2), "n": (nx, ny),
                            "z": o["sill"] + o["h"] / 2, "w": max(0.2, o["w"] - 0.06),
                            "h": max(0.2, o["h"] - 0.06)})
        sd = []
        for o in sc["openings"]:
            if o["floor"] != 0 or o["kind"] not in ("door", "shopfront") or o["edge"] in sp["street_edges"]:
                continue
            a, b = edges[o["edge"]]
            length = math.dist(a, b)
            dx, dy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
            nx, ny = S.outward(a, b)
            u = o["u"] + o["w"] / 2
            sd.append({"c": (a[0] + dx * u - nx * t / 2, a[1] + dy * u - ny * t / 2), "along": (dx, dy),
                       "w": o["w"] - 2 * CL.DOOR_FRAME, "h": o["h"] - 0.02})
        graph = sc["rooms"]
        inner = []
        for d in graph["doors"]:
            if d["floor"] != 0:
                continue
            c = (d["c"], d["u"]) if d["axis"] == "x" else (d["u"], d["c"])
            along = (0.0, 1.0) if d["axis"] == "x" else (1.0, 0.0)
            inner.append({"c": c, "along": along, "w": d["hole_w"] - 2 * CL.INNER_LINING,
                          "h": d["hole_h"] - CL.INNER_LINING})
        rooms = []
        for r in graph["rooms"]:
            if r["floor"] != 0 or r["kind"] not in CL.ROOM_CLUTTER_KINDS or not r["rects"]:
                continue
            rect = max(r["rects"], key=lambda q: (q[2] - q[0]) * (q[3] - q[1]))
            if (rect[2] - rect[0]) < 1.6 or (rect[3] - rect[1]) < 1.6:
                continue
            rooms.append({"id": r["id"], "kind": r["kind"], "rect": tuple(rect)})
        cache[arch_id] = {"windows": windows, "inner": inner, "side": sd, "rooms": rooms}
        return cache[arch_id]

    def reconcile(city):
        used = {a["id"] for a in city.archetypes if a["id"] in by_id}
        for i, arch in enumerate(list(city.archetypes)):
            old_id = arch["id"]
            if old_id in by_id:
                continue
            prog = arch.get("program")
            cands = [e for e in entries if e.get("program") == prog and e["id"] not in used]
            if not cands:
                cands = [e for e in entries if e.get("program") == prog and e["id"] != old_id]
            if not cands:
                raise RuntimeError(f"library has no entry for business program {prog!r} (was {old_id})")
            xs, ys = [p[0] for p in arch["footprint"]], [p[1] for p in arch["footprint"]]
            fw, fd = max(xs) - min(xs), max(ys) - min(ys)
            lw, ld = arch["lot"]["w"], arch["lot"]["d"]

            def score(e):
                return (0 if e["style"] == arch["sector"] else 1,
                        0 if e["use"] == arch["use"] else 1,
                        0 if e["size"] == arch["size"] else 1,
                        0 if e["shape"] == arch["shape"] else 1,
                        round(math.hypot(e["footprint"][0] - fw, e["footprint"][1] - fd), 6),
                        round(math.hypot(e["lot"][0] - lw, e["lot"][1] - ld), 6),
                        e["id"])

            pick = min(cands, key=score)
            new_id = pick["id"]
            used.add(new_id)
            new_spec = copy.deepcopy(pick["spec"])
            city.archetypes[i] = new_spec
            city.arch.pop(old_id, None)
            city.arch[new_id] = new_spec
            city.ops[new_id] = side[new_id]["openings"]
            city.ops.pop(old_id, None)
            for key, val in list(city.roles.items()):
                if val == old_id:
                    city.roles[key] = new_id
            if old_id in city.role_of:
                city.role_of[new_id] = city.role_of.pop(old_id)
            for lot in city.lots:
                if lot["arch"] == old_id:
                    lot["arch"] = new_id

    old_make = CL.make_archetypes
    old_tpl = CL._templates
    old_assign = SF.assign

    def fake_make_archetypes(seed_, validate_programs=False):
        return copy.deepcopy(archetypes), dict(roles), {k: list(v) for k, v in ops.items()}

    def assign_and_reconcile(city):
        old_assign(city)
        reconcile(city)

    CL.make_archetypes = fake_make_archetypes
    CL._templates = lib_templates
    SF.assign = assign_and_reconcile
    try:
        city = CG.RollCity(world, rules, int(seed))
        js = city.make()
        js["library_mode"] = True
        for b in js["buildings"]:
            b["library"] = b["archetype"]
        return js
    finally:
        CL.make_archetypes = old_make
        CL._templates = old_tpl
        SF.assign = old_assign


def project_python(js):
    """The layout fields MACityGen dumps: no barricades (P290), no provenance hashes, archetypes as ids,
    no building spec copies."""
    out = copy.deepcopy(js)
    out.pop("barricades", None)
    cg = out.get("city_gen")
    if isinstance(cg, dict):
        cg.pop("weights_provenance", None)
    out["archetypes"] = [a["id"] for a in out.get("archetypes", [])]
    for b in out.get("buildings", []):
        b.pop("spec", None)
    return out


def py_worker(args):
    seed, rules, library, out_path = args
    t0 = time.time()
    js = build_library_city(seed, rules_path=rules, library_path=library)
    data = project_python(js)
    if out_path:
        Path(out_path).write_text(json.dumps(data), encoding="utf-8")
    return seed, round(time.time() - t0, 1), len(data.get("buildings", [])), len(data.get("surfaces", {}).get("roads", []))


# ------------------------------------------------------------------ comparison

def compare_values(a, b, path, errors, max_errors=25):
    if len(errors) >= max_errors:
        return
    if isinstance(a, bool) or isinstance(b, bool):
        if not (isinstance(a, bool) and isinstance(b, bool) and a == b):
            errors.append("%s: bool mismatch python=%r cpp=%r" % (path, a, b))
        return
    if a is None or b is None:
        if not (a is None and b is None):
            errors.append("%s: null mismatch python=%r cpp=%r" % (path, a, b))
        return
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if isinstance(a, int) and isinstance(b, int):
            if a != b:
                errors.append("%s: int mismatch python=%r cpp=%r" % (path, a, b))
            return
        try:
            fa, fb = float(a), float(b)
        except Exception:
            errors.append("%s: bad number python=%r cpp=%r" % (path, a, b))
            return
        if not (math.isfinite(fa) and math.isfinite(fb)) or abs(fa - fb) > TOL:
            errors.append("%s: float mismatch python=%.17g cpp=%.17g diff=%.3g" % (path, fa, fb, fa - fb))
        return
    if isinstance(a, str) and isinstance(b, str):
        if a != b:
            errors.append("%s: string mismatch python=%r cpp=%r" % (path, a, b))
        return
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            errors.append("%s: list length python=%d cpp=%d" % (path, len(a), len(b)))
            return
        for i, (va, vb) in enumerate(zip(a, b)):
            compare_values(va, vb, "%s[%d]" % (path, i), errors, max_errors)
            if len(errors) >= max_errors:
                return
        return
    if isinstance(a, dict) and isinstance(b, dict):
        ka, kb = set(a.keys()), set(b.keys())
        if ka != kb:
            errors.append("%s: dict keys differ missing_cpp=%s extra_cpp=%s"
                          % (path, sorted(ka - kb), sorted(kb - ka)))
            return
        for key in sorted(ka):
            compare_values(a[key], b[key], "%s.%s" % (path, key), errors, max_errors)
            if len(errors) >= max_errors:
                return
        return
    errors.append("%s: type mismatch python=%s cpp=%s" % (path, type(a).__name__, type(b).__name__))


def run_commandlet(exe, rules, library, seeds_spec, out_dir, timeout):
    project = ROOT / "unreal" / "MakeAlive.uproject"
    cmd = [
        sys.executable, str(ROOT / "tools" / "night" / "turn.py"),
        "--ue", "--stall", "15", "--",
        exe, str(project),
        "-run=MACityLayoutDump",
        "-seeds=" + seeds_spec,
        "-out=" + str(out_dir),
        "-rules=" + str(Path(rules).resolve()),
        "-library=" + str(Path(library).resolve()),
        "-unattended", "-nop4", "-nosplash", "-NullRHI",
    ]
    print("running commandlet (one Unreal slot): -run=MACityLayoutDump -seeds=%s" % seeds_spec, flush=True)
    t0 = time.time()
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    dt = time.time() - t0
    for line in p.stdout.splitlines():
        if "CITYLAYOUT" in line or "Error" in line or "turn:" in line or "slot" in line.lower():
            print("  " + line.strip())
    if p.returncode != 0:
        raise RuntimeError("commandlet failed (exit %d)" % p.returncode)
    print("commandlet finished in %.1f s" % dt, flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description="P289 library-mode city_gen vs MACityLayoutDump parity")
    ap.add_argument("--seeds", default="1-20", help="seed or range, e.g. 1-20")
    ap.add_argument("--rules", default=str(ROOT / "tools" / "P242_City_WaveFour" / "world" / "world_rules.json"))
    ap.add_argument("--library", default=str(ROOT / "models" / "library" / "library.json"))
    ap.add_argument("--exe", default=None)
    ap.add_argument("--cmd-dir", default=None, help="compare against already-dumped city_<seed>.json files here")
    ap.add_argument("--py-dir", default=None, help="cache folder for the Python reference py_<seed>.json")
    ap.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 4))
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args(argv)
    seeds = parse_seeds(args.seeds)
    if not seeds:
        print("no seeds")
        return 1

    py_dir = Path(args.py_dir) if args.py_dir else None
    if py_dir:
        py_dir.mkdir(parents=True, exist_ok=True)
    jobs = []
    py_results = {}
    for seed in seeds:
        cache = py_dir / ("py_%d.json" % seed) if py_dir else None
        if cache and cache.is_file():
            py_results[seed] = (0.0, cache)
        else:
            jobs.append((seed, args.rules, args.library, str(cache) if cache else None))
    if jobs:
        t0 = time.time()
        if len(jobs) == 1 or args.workers <= 1:
            results = [py_worker(j) for j in jobs]
        else:
            with ProcessPoolExecutor(max_workers=min(args.workers, len(jobs))) as ex:
                results = list(ex.map(py_worker, jobs))
        for (seed, dt, nb, nr) in results:
            print("python seed %d: %.1f s, %d buildings, %d roads" % (seed, dt, nb, nr), flush=True)
        print("python reference for %d seeds in %.1f s" % (len(jobs), time.time() - t0), flush=True)
    for seed in seeds:
        cache = py_dir / ("py_%d.json" % seed) if py_dir else None
        py_results[seed] = (0.0, cache)

    keep = args.keep or bool(args.cmd_dir)
    tmp_dir = None
    if args.cmd_dir:
        cmd_dir = Path(args.cmd_dir)
    else:
        tmp_dir = Path(tempfile.mkdtemp(prefix="ma_city_dump_"))
        cmd_dir = tmp_dir
        run_commandlet(find_unreal_cmd(args.exe), args.rules, args.library, args.seeds, cmd_dir, args.timeout)

    ok = 0
    for seed in seeds:
        py_path = py_results[seed][1] if py_dir else None
        if py_path and py_path.is_file():
            py_js = json.loads(py_path.read_text(encoding="utf-8"))
        else:
            t0 = time.time()
            py_js = project_python(build_library_city(seed, rules_path=args.rules, library_path=args.library))
            print("python seed %d: %.1f s" % (seed, time.time() - t0), flush=True)
        dump_path = cmd_dir / ("city_%d.json" % seed)
        if not dump_path.is_file():
            print("seed %d: MISSING cpp dump %s" % (seed, dump_path))
            continue
        cpp_js = json.loads(dump_path.read_text(encoding="utf-8"))
        errors = []
        compare_values(py_js, cpp_js, "city", errors)
        if errors:
            print("seed %d: DIFF (%d+ differences)" % (seed, len(errors)))
            for e in errors[:25]:
                print("  " + e)
        else:
            ok += 1
            nb = len(py_js.get("buildings", []))
            nr = len(py_js.get("surfaces", {}).get("roads", []))
            print("seed %d: identical (%s, %d buildings, %d roads, %d trees, %d lamps)"
                  % (seed, py_js.get("name"), nb, nr, len(py_js.get("forest", [])), len(py_js.get("lamps", []))))
    print("%d of %d seeds identical" % (ok, len(seeds)))
    if tmp_dir is not None and not keep:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    elif tmp_dir is not None:
        print("kept temp dumps: %s" % tmp_dir)
    return 0 if ok == len(seeds) else 1


if __name__ == "__main__":
    sys.exit(main())
