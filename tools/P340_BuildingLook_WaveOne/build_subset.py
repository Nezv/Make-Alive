"""P340: build a subset of the library glbs into a scratch folder (for previews), via the real build.py.

    python tools/P340_BuildingLook_WaveOne/build_subset.py --ids lib_010,lib_037 --out work/gated/P340/glb_after
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUILDINGS = ROOT / "tools" / "P242_City_WaveFour" / "buildings"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--library", default=str(ROOT / "models" / "library" / "library.json"))
    a = ap.parse_args()
    out = Path(a.out)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    lib = json.loads(Path(a.library).read_text(encoding="utf-8"))
    ids = [x.strip() for x in a.ids.split(",") if x.strip()]
    by = {e["id"]: e for e in lib["entries"]}
    specs = {"seed": 0, "layout_type": "city", "archetypes": [by[i]["spec"] for i in ids], "buildings": []}
    specs_path = out / "specs.json"
    specs_path.write_text(json.dumps(specs, indent=1), encoding="utf-8")
    sys.path.insert(0, str(ROOT / "tools"))
    import exe_paths
    cmd = [exe_paths.blender(), "-b", "--factory-startup", "--python-exit-code", "1",
           "--python", str(BUILDINGS / "build.py"), "--", "--street", str(specs_path), "--seed", "0",
           "--only", ",".join(ids), "--export", str(out), "--tag", "street_build", "--strict"]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in r.stdout.splitlines():
        if line.startswith(("BUILT", "BUDGET", "EXPORTED", "!!", "MODULE", "Traceback")) or "Error" in line:
            print(line)
    if r.returncode != 0:
        print(r.stdout[-3000:])
        print(r.stderr[-2000:])
        sys.exit(r.returncode)
    idx = json.loads((out / "street_build.json").read_text(encoding="utf-8"))
    for b in idx["buildings"]:
        print(f"BUILT {b['id']}: {b['info']['triangles']} drawn tris, {b['info']['collision_triangles']} collision")
    print("total drawn", sum(b["info"]["triangles"] for b in idx["buildings"]))


if __name__ == "__main__":
    main()
