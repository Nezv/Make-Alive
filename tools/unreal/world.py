"""World entry points for Make Alive.

Two jobs share this file:

1. `python tools/unreal/world.py` (no arguments) keeps the old F006 lighting and
   building-material helper: runs tools/P245_Lighting_WaveOne/S089/place.py in the editor
   (drawn off screen, no window): the buildings' materials, the window rooms,
   the lamps, the rig in the Street map. One Unreal process at a time.

2. A full generated city from the Muse world roll, ready for the Unreal build:

       python tools/unreal/world.py --trace-weights
       python tools/unreal/world.py --seed 1 --write models/city/city.json --check
       python tools/unreal/world.py --seed 1 --build

   `--seed N --check` rolls world seed N with tools/P242_City_WaveFour/world/world_rules.json,
   expands its largest settlement into models/city/city.json with
   tools/P242_City_WaveFour/world/city_gen.py and checks it.  `--build` does the same, builds the
   22 archetypes from the generated city (never runs city_layout.py, so the
   generated city.json is not overwritten), then runs
   `tools/unreal.ps1 -Build -City` so prep.py and build_street.py build
   /Game/Maps/Street from it.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE = Path(os.environ.get("UNREAL", r"C:\Program Files\Epic Games\UE_5.8"))
EDITOR = ENGINE / "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"


def lighting_main(argv=None):
    """The legacy F006 material/lighting step (unchanged)."""
    running = subprocess.run(["powershell", "-NoProfile", "-Command",
                              "Get-Process | Where-Object { $_.Name -match '^(UnrealEditor|UnrealBuildTool|MakeAlive)' } | "
                              "ForEach-Object { $_.Name }"], capture_output=True, text=True).stdout.split()
    if running:
        sys.exit(f"Unreal is running ({', '.join(running)}): wait for it")
    python = ROOT / "unreal/Content/Python"
    python.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "tools/P245_Lighting_WaveOne/S089/init_unreal.py", python / "init_unreal.py")
    log = ROOT / "unreal/Saved/world_f006.log"
    log.unlink(missing_ok=True)
    env = {**os.environ, "MA_JOB": str(ROOT / "tools/P245_Lighting_WaveOne/S089/place.py"), "MA_STREET": str(ROOT / "models/street")}
    try:
        subprocess.call([str(EDITOR), str(ROOT / "unreal/MakeAlive.uproject"), "-RenderOffScreen", "-unattended", "-nosplash",
                         "-nopause", "-NoSound", f"-abslog={log}"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    finally:
        shutil.rmtree(python, ignore_errors=True)
    text = log.read_text(errors="replace") if log.exists() else ""
    seen = set()
    for line in text.splitlines():
        if re.search(r"MAPLACE|MAJOB|LogPython: Error|Fatal error|error X\d+|Failed to compile|LogMaterial: Error|\(Row \d+|Traceback", line):
            line = re.sub(r"^\[[^\]]*\]\[[^\]]*\]", "", line)[:400]
            if line not in seen:
                seen.add(line)
                print(line)
    if "MAPLACE done" not in text:
        sys.exit(f"place failed; log: {log}")


# ------------------------------------------------------------------ generated city helpers
def _city_module():
    folder = str(ROOT / "tools" / "P242_City_WaveFour" / "world")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import city_gen  # noqa: E402
    import city_weights  # noqa: E402
    return city_gen, city_weights


def generate_city(seed, rules=None, write=None, check=False, settlement=None, legacy=False, scope="settlement"):
    """Write/return the generated city.json for a world seed (no Unreal process)."""
    city_gen, _cw = _city_module()
    rules = rules or (ROOT / "tools" / "P242_City_WaveFour" / "world" / "world_rules.json")
    if legacy:
        js = city_gen.legacy_city(seed)
        bad = []
    else:
        js = city_gen.make_city(seed, rules, settlement=settlement, scope=scope)
        bad = city_gen.check_city(js) if check else []
    print(city_gen.summary(js))
    for g in js.get("city_gen", {}).get("gaps", []) if isinstance(js, dict) else []:
        print("  gap:", g)
    if check:
        for b in bad:
            print(f"seed {seed}: CHECK FAIL: {b}")
        if not bad:
            print(f"seed {seed}: check OK")
    if write:
        path = Path(write)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(js, indent=1), encoding="utf-8")
        print("wrote", path)
    return js, bad


def prepare_archetypes(city_json, seed, blender=None):
    """Build the unique archetypes of an existing generated city.json into models/city (like buildings.ps1,
    without regenerating city.json).  -> exit code."""
    city_json = Path(city_json).resolve()
    if not city_json.is_file():
        raise SystemExit(f"no {city_json}: generate it first")
    if blender is None:
        sys.path.insert(0, str(ROOT / "tools"))
        import exe_paths  # noqa: E402
        blender = exe_paths.blender()
    street_json = json.loads(city_json.read_text(encoding="utf-8"))
    if "archetypes" not in street_json:
        raise SystemExit(f"{city_json} is not a city layout")
    stage = Path(tempfile.gettempdir()) / "ma_buildings" / f"world_city_{seed}"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True, exist_ok=True)
    cache = ROOT / "tools" / "P242_City_WaveFour" / "buildings" / "street_cache.py"
    r = subprocess.run([sys.executable, "-B", str(cache), "plan", "--street", str(city_json),
                        "--work", str(stage), "--blender", str(blender)], text=True)
    if r.returncode:
        return r.returncode
    todo = (stage / "todo.txt").read_text(encoding="ascii").strip()
    if todo:
        build_script = ROOT / "tools" / "P242_City_WaveFour" / "buildings" / "build.py"
        r = subprocess.run([str(blender), "-b", "--factory-startup", "--python-exit-code", "1",
                            "--python", str(build_script), "--street", str(city_json), "--seed", str(seed), "--strict",
                            "--only", todo, "--export", str(stage), "--tag", "street_build",
                            "--hash", str(stage / "hash.json")], text=True)
        if r.returncode:
            return r.returncode
    r = subprocess.run([sys.executable, "-B", str(cache), "finish", "--work", str(stage),
                        "--dest", str(city_json.parent)], text=True)
    return r.returncode


def build_generated_city(seed, rules=None, settlement=None, write=None, no_unreal=False, scope="settlement"):
    """Generate city.json for seed, build its archetypes and run `unreal.ps1 -Build -City`."""
    write = Path(write or (ROOT / "models" / "city" / "city.json"))
    _js, bad = generate_city(seed, rules=rules, write=write, check=True, settlement=settlement, scope=scope)
    if bad:
        return 1
    rc = prepare_archetypes(write, seed)
    if rc:
        return rc
    if no_unreal:
        return 0
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                           str(ROOT / "tools" / "unreal.ps1"), "-Build", "-City"]).returncode


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        lighting_main(argv)
        return 0
    ap = argparse.ArgumentParser(description="Make Alive world: F006 lighting (no args) or generated city from a seed")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--seeds", default=None, help="e.g. 1-10 (with --check)")
    ap.add_argument("--rules", default=None)
    ap.add_argument("--world", default=None)
    ap.add_argument("--settlement", default=None)
    ap.add_argument("--scope", choices=("settlement", "world"), default="settlement")
    ap.add_argument("--write", default=None)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--build", action="store_true", help="generate, build archetypes, then unreal.ps1 -Build -City")
    ap.add_argument("--no-unreal", action="store_true", help="with --build: stop after the archetype build")
    ap.add_argument("--legacy", action="store_true")
    ap.add_argument("--trace-weights", action="store_true")
    a = ap.parse_args(argv)
    city_gen, city_weights = _city_module()
    if a.trace_weights:
        print(json.dumps(city_weights.trace(a.rules), indent=1, ensure_ascii=True))
        return 0
    if a.build:
        if a.seed is None:
            ap.error("--build needs --seed N")
        return build_generated_city(a.seed, a.rules, a.settlement, a.write, a.no_unreal, a.scope)
    if a.seeds:
        args = ["--seeds", a.seeds]
        if a.rules:
            args += ["--rules", a.rules]
        if a.check:
            args += ["--check"]
        if a.legacy:
            args += ["--legacy"]
        if a.world:
            args += ["--world", a.world]
        if a.settlement:
            args += ["--settlement", a.settlement]
        if a.scope != "settlement":
            args += ["--scope", a.scope]
        return city_gen.main(args)
    if a.seed is None:
        ap.error("give --seed N, --seeds RANGE, --trace-weights, or no arguments for the F006 lighting step")
    if a.world:
        world = json.loads(Path(a.world).read_text(encoding="utf-8"))
        js = city_gen.RollCity(world, json.loads(Path(a.rules or (ROOT / "tools/P242_City_WaveFour/world/world_rules.json")).read_text(encoding="utf-8")),
                               a.seed, settlement_selector=a.settlement, scope=a.scope).make()
        bad = city_gen.check_city(js) if a.check else []
        print(city_gen.summary(js))
        if a.check:
            for b in bad:
                print(f"seed {a.seed}: CHECK FAIL: {b}")
            if not bad:
                print(f"seed {a.seed}: check OK")
        if a.write:
            path = Path(a.write)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(js, indent=1), encoding="utf-8")
            print("wrote", path)
        return 1 if bad else 0
    _js, bad = generate_city(a.seed, rules=a.rules, write=a.write, check=a.check, settlement=a.settlement, legacy=a.legacy, scope=a.scope)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main() or 0)
