"""P345: count material slots (sections) and triangles per building in models/library/lib_*.glb.

Pure Python (no unreal, no Blender). Reads the glb JSON chunk and sums triangles / instances per material.
    python tools/P345_DrawCall_WaveOne/analyze.py [--json out.json] [glob...]
"""
import json
import struct
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT / "models/library"


def glb_json(path):
    data = Path(path).read_bytes()
    off = 12
    while off + 8 <= len(data):
        n, kind = struct.unpack_from("<II", data, off)
        off += 8
        if kind == 0x4E4F534A:
            return json.loads(data[off:off + n].decode("utf-8"))
        off += n
    raise ValueError(f"{path}: no JSON chunk")


def analyze(path):
    doc = glb_json(path)
    mats = [m.get("name", f"mat{i}") for i, m in enumerate(doc.get("materials", []))]
    # count drawn triangles per material across mesh nodes (each mesh node = one drawn instance)
    tris = Counter()
    node_mats = Counter()
    for nd in doc.get("nodes", []):
        if "mesh" not in nd:
            continue
        if "-colonly" in nd.get("name", ""):
            continue
        for prim in doc["meshes"][nd["mesh"]]["primitives"]:
            mi = prim.get("material")
            name = mats[mi] if mi is not None else "(none)"
            acc = doc["accessors"][prim["indices"]]["count"] if "indices" in prim else doc["accessors"][prim["attributes"]["POSITION"]]["count"]
            tris[name] += acc // 3
        node_mats[len(doc["meshes"][nd["mesh"]]["primitives"])] += 1
    return {"id": Path(path).stem, "file_slots": len(mats), "used_slots": len(tris),
            "triangles": sum(tris.values()), "per_material": dict(tris.most_common()),
            "mesh_nodes": sum(node_mats.values()), "all_mats": mats}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = next((a[7:] for a in sys.argv[1:] if a.startswith("--json=")), None)
    files = [Path(a) for a in args] if args else sorted(LIB.glob("lib_*.glb"))
    rows = [analyze(f) for f in files]
    for r in rows:
        print(f"{r['id']}: {r['used_slots']} used slots ({r['file_slots']} in file), {r['triangles']} tris, "
              f"{r['mesh_nodes']} drawn nodes, mats={r['per_material']}")
    n = len(rows)
    tot_tris = sum(r["triangles"] for r in rows)
    slots = [r["used_slots"] for r in rows]
    all_used = Counter()
    for r in rows:
        for k, v in r["per_material"].items():
            all_used[k] += 1
    print(f"\nSUMMARY {n} buildings: slots/building min {min(slots)} max {max(slots)} avg {sum(slots)/n:.2f} "
          f"total-slot-instances {sum(slots)}; triangles total {tot_tris} avg {tot_tris/n:.0f}; "
          f"material use across buildings {dict(all_used.most_common())}")
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json.dumps({"buildings": rows, "summary": {
            "count": n, "slots_total": sum(slots), "slots_min": min(slots), "slots_max": max(slots),
            "triangles_total": tot_tris, "material_use": dict(all_used)}}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
