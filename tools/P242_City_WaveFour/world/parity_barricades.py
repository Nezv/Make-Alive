"""P290: parity check for the C++ barricades port (tools/P242_City_WaveFour/buildings/barricades.py).

    python tools/P242_City_WaveFour/world/parity_barricades.py
    python tools/P242_City_WaveFour/world/parity_barricades.py --seeds 1-20
    python tools/P242_City_WaveFour/world/parity_barricades.py --seeds 2611 --py-dir <cache> --cmd-dir <dumps>

Python side: the library-mode city from parity_city.build_library_city (city_gen.py + city_layout.py);
its "barricades" block is build_barricades_for_city(result, existing=world_physics) from that same
dict, which is the reference the C++ port (MABarricadeGen) must match.
C++ side: MACityGen::Generate (P289) + MABarricadeGen::Build via the MACityBarricadeDump commandlet,
run once through the one Unreal slot (tools/night/turn.py --ue) or compared from an existing dump folder.
The two barricades JSON trees are compared with keys exact, strings/bools/lists/dicts exact, numbers
within 1e-6. Prints `<n> of <n> seeds identical`.
"""
import argparse
import json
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

import parity_city as PC


def py_worker(args):
    seed, rules, library, out_path = args
    t0 = time.time()
    js = PC.build_library_city(seed, rules_path=rules, library_path=library)
    bar = js["barricades"]
    if out_path:
        Path(out_path).write_text(json.dumps(bar), encoding="utf-8")
    return seed, round(time.time() - t0, 1), len(bar.get("clusters", [])), len(bar.get("items", []))


def run_commandlet(exe, rules, library, seeds_spec, out_dir, timeout):
    project = ROOT / "unreal" / "MakeAlive.uproject"
    cmd = [
        sys.executable, str(ROOT / "tools" / "night" / "turn.py"),
        "--ue", "--stall", "15", "--",
        exe, str(project),
        "-run=MACityBarricadeDump",
        "-seeds=" + seeds_spec,
        "-out=" + str(out_dir),
        "-rules=" + str(Path(rules).resolve()),
        "-library=" + str(Path(library).resolve()),
        "-unattended", "-nop4", "-nosplash", "-NullRHI",
    ]
    print("running commandlet (one Unreal slot): -run=MACityBarricadeDump -seeds=%s" % seeds_spec, flush=True)
    t0 = time.time()
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    dt = time.time() - t0
    for line in p.stdout.splitlines():
        if "CITYBARRICADE" in line or "Error" in line or "turn:" in line or "slot" in line.lower():
            print("  " + line.strip())
    if p.returncode != 0:
        raise RuntimeError("commandlet failed (exit %d)" % p.returncode)
    print("commandlet finished in %.1f s" % dt, flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description="P290 barricades.py vs MABarricadeGen parity")
    ap.add_argument("--seeds", default="1-20", help="seed or range, e.g. 1-20")
    ap.add_argument("--rules", default=str(ROOT / "tools" / "P242_City_WaveFour" / "world" / "world_rules.json"))
    ap.add_argument("--library", default=str(ROOT / "models" / "library" / "library.json"))
    ap.add_argument("--exe", default=None)
    ap.add_argument("--cmd-dir", default=None, help="compare against already-dumped barricades_<seed>.json files here")
    ap.add_argument("--py-dir", default=None, help="cache folder for the Python reference pybar_<seed>.json")
    ap.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 4))
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args(argv)
    seeds = PC.parse_seeds(args.seeds)
    if not seeds:
        print("no seeds")
        return 1

    py_dir = Path(args.py_dir) if args.py_dir else None
    if py_dir:
        py_dir.mkdir(parents=True, exist_ok=True)
    jobs = []
    for seed in seeds:
        cache = py_dir / ("pybar_%d.json" % seed) if py_dir else None
        if not (cache and cache.is_file()):
            jobs.append((seed, args.rules, args.library, str(cache) if cache else None))
    if jobs:
        t0 = time.time()
        if len(jobs) == 1 or args.workers <= 1:
            results = [py_worker(j) for j in jobs]
        else:
            with ProcessPoolExecutor(max_workers=min(args.workers, len(jobs))) as ex:
                results = list(ex.map(py_worker, jobs))
        for (seed, dt, nc, ni) in results:
            print("python seed %d: %.1f s, %d clusters, %d items" % (seed, dt, nc, ni), flush=True)
        print("python reference for %d seeds in %.1f s" % (len(jobs), time.time() - t0), flush=True)

    keep = args.keep or bool(args.cmd_dir)
    tmp_dir = None
    if args.cmd_dir:
        cmd_dir = Path(args.cmd_dir)
    else:
        tmp_dir = Path(tempfile.mkdtemp(prefix="ma_barricade_dump_"))
        cmd_dir = tmp_dir
        run_commandlet(PC.find_unreal_cmd(args.exe), args.rules, args.library, args.seeds, cmd_dir, args.timeout)

    ok = 0
    for seed in seeds:
        cache = py_dir / ("pybar_%d.json" % seed) if py_dir else None
        if cache and cache.is_file():
            py_bar = json.loads(cache.read_text(encoding="utf-8"))
        else:
            t0 = time.time()
            py_bar = PC.build_library_city(seed, rules_path=args.rules, library_path=args.library)["barricades"]
            print("python seed %d: %.1f s" % (seed, time.time() - t0), flush=True)
        dump_path = cmd_dir / ("barricades_%d.json" % seed)
        if not dump_path.is_file():
            print("seed %d: MISSING cpp dump %s" % (seed, dump_path))
            continue
        cpp_bar = json.loads(dump_path.read_text(encoding="utf-8"))
        errors = []
        PC.compare_values(py_bar, cpp_bar, "barricades", errors)
        if errors:
            print("seed %d: DIFF (%d+ differences)" % (seed, len(errors)))
            for e in errors[:25]:
                print("  " + e)
        else:
            ok += 1
            print("seed %d: identical (%d clusters, %d items)"
                  % (seed, len(py_bar.get("clusters", [])), len(py_bar.get("items", []))))
    print("%d of %d seeds identical" % (ok, len(seeds)))
    if tmp_dir is not None and not keep:
        shutil.rmtree(tmp_dir, ignore_errors=True)
    elif tmp_dir is not None:
        print("kept temp dumps: %s" % tmp_dir)
    return 0 if ok == len(seeds) else 1


if __name__ == "__main__":
    sys.exit(main())
