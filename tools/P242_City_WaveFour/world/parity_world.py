"""P288: parity check for tools/P242_City_WaveFour/world/world_roll.py vs the C++ MACityWorldDump commandlet.

    python tools/P242_City_WaveFour/world/parity_world.py
    python tools/P242_City_WaveFour/world/parity_world.py --seeds 1-20 --rules tools/P242_City_WaveFour/world/world_rules.json
    python tools/P242_City_WaveFour/world/parity_world.py --seeds 1-20 --cmd-dir <folder of world_<seed>.json>

Runs Python's roll_world for each seed, runs the commandlet once through the one Unreal slot
(tools/night/turn.py --ue) to dump the C++ result, and compares the two JSON trees: ints/strings/
bools/lists/dicts must match, floats within 1e-6. Prints `<n> of <n> seeds identical`.
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import world_roll as WR  # noqa: E402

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


def compare_values(a, b, path, errors, max_errors=25):
    if len(errors) >= max_errors:
        return
    if isinstance(a, bool) or isinstance(b, bool):
        if not (isinstance(a, bool) and isinstance(b, bool) and a == b):
            errors.append("%s: bool mismatch python=%r cpp=%r" % (path, a, b))
        return
    if a is None or b is None:
        if a is not b and not (a is None and b is None):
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


def run_commandlet(exe, rules, seeds_spec, out_dir, timeout):
    project = ROOT / "unreal" / "MakeAlive.uproject"
    cmd = [
        sys.executable, str(ROOT / "tools" / "night" / "turn.py"),
        "--ue", "--stall", "15", "--",
        exe, str(project),
        "-run=MACityWorldDump",
        "-seeds=%s" % seeds_spec,
        "-out=%s" % out_dir,
        "-rules=%s" % rules,
        "-unattended", "-nop4", "-nosplash", "-NullRHI",
    ]
    print("running commandlet: %s" % " ".join('"%s"' % c if " " in c else c for c in cmd))
    proc = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, encoding="utf-8", errors="replace", timeout=timeout)
    out = proc.stdout or ""
    lines = [ln for ln in out.splitlines() if "CITYWORLD" in ln]
    for ln in lines:
        print("  " + ln)
    if proc.returncode != 0:
        print(out)
        raise RuntimeError("commandlet failed with exit code %d" % proc.returncode)


def main():
    ap = argparse.ArgumentParser(description="P288 world_roll.py vs MACityWorldDump parity")
    ap.add_argument("--seeds", default="1-20", help="seed or range, e.g. 1-20")
    ap.add_argument("--rules", default=str(HERE / "world_rules.json"))
    ap.add_argument("--exe", default=None, help="UnrealEditor-Cmd.exe (default UNREAL env or UE 5.8 path)")
    ap.add_argument("--cmd-dir", default=None,
                    help="compare against already-dumped world_<seed>.json files here (do not run the commandlet)")
    ap.add_argument("--timeout", type=int, default=1800, help="commandlet timeout seconds")
    ap.add_argument("--keep", action="store_true", help="keep temp files and print their folder")
    args = ap.parse_args()

    seeds = parse_seeds(args.seeds)
    rules_path = Path(args.rules)
    if not rules_path.is_absolute():
        rules_path = (ROOT / rules_path).resolve()
    rules = json.loads(rules_path.read_text(encoding="utf-8"))

    if args.cmd_dir:
        tmp = None
        cmd_dir = Path(args.cmd_dir).resolve()
    else:
        tmp = tempfile.mkdtemp(prefix="ma_world_parity_")
        cmd_dir = Path(tmp) / "cpp"
        cmd_dir.mkdir(parents=True, exist_ok=True)

    try:
        py_dir = Path(tmp) / "py" if tmp else cmd_dir / "_py_ignore"
        if tmp:
            py_dir.mkdir(parents=True, exist_ok=True)

        if not args.cmd_dir:
            exe = find_unreal_cmd(args.exe)
            if not Path(exe).is_file():
                print("parity_world: UnrealEditor-Cmd not found: %s" % exe)
                return 1
            try:
                run_commandlet(exe, str(rules_path), args.seeds, str(cmd_dir), args.timeout)
            except Exception as exc:
                print("parity_world: commandlet error: %s" % exc)
                return 1

        ok = 0
        for seed in seeds:
            world = WR.roll_world(seed, rules)
            py_path = py_dir / ("world_%d.json" % seed)
            if tmp:
                py_path.write_text(json.dumps(world), encoding="utf-8")
            cpp_path = cmd_dir / ("world_%d.json" % seed)
            if not cpp_path.is_file():
                print("seed %d: MISSING cpp dump %s" % (seed, cpp_path))
                continue
            try:
                cpp = json.loads(cpp_path.read_text(encoding="utf-8"))
            except Exception as exc:
                print("seed %d: MISMATCH bad cpp json: %s" % (seed, exc))
                continue
            errors = []
            compare_values(world, cpp, "$", errors)
            if errors:
                print("seed %d: MISMATCH (%d shown)" % (seed, len(errors)))
                for e in errors:
                    print("  " + e)
            else:
                ok += 1
                print("seed %d: identical (region %s, %d settlements, %d farms, %d pois)"
                      % (seed, world["region_name"], len(world["settlements"]),
                         len(world["farms"]), len(world["pois"])))
        print("%d of %d seeds identical" % (ok, len(seeds)))
        return 0 if ok == len(seeds) else 1
    finally:
        if tmp and not args.keep:
            shutil.rmtree(tmp, ignore_errors=True)
        elif tmp:
            print("kept temp folder: %s" % tmp)


if __name__ == "__main__":
    sys.exit(main())
