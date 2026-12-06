"""Counts of one or more .glb files: nodes, meshes, triangles (standard library only).

    python tools/glb_info.py models/street/*.glb
    python tools/glb_info.py file.glb --nodes        also one line per node with a mesh

`meshes` are the meshes stored in the file; `triangles` counts every node that places a mesh, as the scene draws
them. Collision nodes (names ending -colonly) are counted apart."""
import glob
import json
import struct
import sys
from pathlib import Path


def read(path):
    with open(path, "rb") as f:
        magic, _, _ = struct.unpack("<4sII", f.read(12))
        if magic != b"glTF":
            raise ValueError("not a .glb file")
        length, kind = struct.unpack("<I4s", f.read(8))
        if kind != b"JSON":
            raise ValueError("the first chunk is not JSON")
        return json.loads(f.read(length))


def triangles(doc, mesh):
    total = 0
    for p in mesh["primitives"]:
        mode = p.get("mode", 4)
        n = doc["accessors"][p["indices"] if "indices" in p else p["attributes"]["POSITION"]]["count"]
        total += n // 3 if mode == 4 else max(n - 2, 0) if mode in (5, 6) else 0
    return total


def info(path):
    doc = read(path)
    meshes = doc.get("meshes", [])
    per = [triangles(doc, m) for m in meshes]
    nodes = doc.get("nodes", [])
    placed = [(n.get("name", "?"), per[n["mesh"]]) for n in nodes if "mesh" in n]
    col = sum(t for name, t in placed if name.endswith("-colonly"))
    return {"nodes": len(nodes), "meshes": len(meshes), "triangles": sum(t for _, t in placed) - col,
            "collision": col, "placed": placed}


def main(argv):
    each = "--nodes" in argv
    paths = [p for a in argv if a != "--nodes" for p in (sorted(glob.glob(a)) or [a])]
    if not paths:
        print(__doc__)
        return 2
    sums = dict.fromkeys(("nodes", "meshes", "triangles", "collision"), 0)
    failed = 0
    for p in paths:
        try:
            i = info(p)
        except (OSError, ValueError, KeyError, struct.error) as e:
            print(f"FAIL {p}: {e}")
            failed += 1
            continue
        for k in sums:
            sums[k] += i[k]
        print(f"{Path(p).name:<28} nodes {i['nodes']:>6}  meshes {i['meshes']:>6}  triangles {i['triangles']:>9}"
              f"  collision {i['collision']:>8}  {Path(p).stat().st_size / 1e6:6.1f} MB")
        if each:
            for name, t in i["placed"]:
                print(f"    {t:>9}  {name}")
    if len(paths) - failed > 1:
        print(f"{'total (' + str(len(paths) - failed) + ' files)':<28} nodes {sums['nodes']:>6}  meshes {sums['meshes']:>6}"
              f"  triangles {sums['triangles']:>9}  collision {sums['collision']:>8}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
