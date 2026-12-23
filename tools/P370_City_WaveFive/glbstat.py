"""Triangles and vertices of library glbs by node group and by material: python glbstat.py lib_001 [lib_002 ...] | --all"""
import json, struct, sys
from collections import Counter
from pathlib import Path

LIB = Path(__file__).resolve().parents[2] / "models" / "library"


def stats(path):
    with open(path, "rb") as f:
        f.seek(12)
        n, _ = struct.unpack("<II", f.read(8))
        g = json.loads(f.read(n))
    parent = {c: i for i, nd in enumerate(g["nodes"]) for c in nd.get("children", [])}
    mats = [m["name"] for m in g.get("materials", [])]
    role, slot, verts, kinds = Counter(), Counter(), Counter(), Counter()
    for i, nd in enumerate(g["nodes"]):
        if "mesh" not in nd:
            continue
        p = g["nodes"][parent[i]]["name"].rsplit("_", 1)[-1] if i in parent else "?"
        for pr in g["meshes"][nd["mesh"]]["primitives"]:
            t = g["accessors"][pr["indices"]]["count"] // 3
            role[p] += t
            verts[p] += g["accessors"][pr["attributes"]["POSITION"]]["count"]
            if p != "collision":
                slot[mats[pr["material"]] if "material" in pr else "-"] += t
            kinds["_".join(w for w in nd["name"].split("_")[2:] if not w.isdigit())[:22]] += t
    return role, verts, slot, kinds


if __name__ == "__main__":
    ids = [p.stem for p in sorted(LIB.glob("lib_*.glb"))] if "--all" in sys.argv else sys.argv[1:]
    tot = Counter()
    for i in ids:
        role, verts, slot, kinds = stats(LIB / f"{i}.glb")
        tot.update(role)
        print(i, dict(role), "verts", sum(v for k, v in verts.items() if k != "collision"), dict(slot))
        if len(ids) < 4:
            print("   ", kinds.most_common(25))
    print("all", dict(tot))
