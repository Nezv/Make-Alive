"""P370: bakes some of wave5.py's buildings into a scratch folder (for the sheets), through the real build.py.

    python tools/P370_City_WaveFive/bake.py --ids lib_101,lib_117 --out work/gated/P370/glb
    python tools/P370_City_WaveFive/bake.py --ids all
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILDINGS = ROOT / "tools" / "P242_City_WaveFour" / "buildings"
sys.path[:0] = [str(BUILDINGS), str(ROOT / "tools")]
sys.dont_write_bytecode = True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", default="all")
    ap.add_argument("--out", default="work/gated/P370/glb")
    a = ap.parse_args()
    import exe_paths
    import library
    import openings
    import wave5
    items = {i["spec"]["id"]: i for i in wave5.entries()}
    ids = list(items) if a.ids == "all" else [x.strip() for x in a.ids.split(",") if x.strip()]
    out = ROOT / a.out
    out.mkdir(parents=True, exist_ok=True)
    index = out / "library.json"
    old = {e["id"]: e for e in json.loads(index.read_text(encoding="utf-8"))["entries"]} if index.is_file() else {}
    for i in ids:
        sp = items[i]["spec"]
        old[i] = dict(library._entry(sp, openings.plan_openings(sp), items[i]["role"], {}), name=items[i]["name"])
    index.write_text(json.dumps({"entries": [old[k] for k in sorted(old)]}, indent=1), encoding="utf-8")
    specs = out / "specs.json"
    specs.write_text(json.dumps({"seed": 0, "layout_type": "city", "buildings": [],
                                 "archetypes": [items[i]["spec"] for i in ids]}), encoding="utf-8")
    cmd = [sys.executable, str(ROOT / "tools" / "night" / "turn.py"), "--", exe_paths.blender(), "-b",
           "--factory-startup", "--python-exit-code", "1", "--python", str(BUILDINGS / "build.py"), "--",
           "--street", str(specs), "--seed", "0", "--only", ",".join(ids), "--export", str(out), "--tag", "bake"]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in r.stdout.splitlines():
        if line.startswith(("BUILT", "  NOTE", "BUDGET", "!!", "Traceback", "  File")) or "Error" in line:
            print(line)
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-1500:])
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
