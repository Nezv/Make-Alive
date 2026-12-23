"""Reads each .glb and counts its nodes and collision meshes (the generator's `-colonly` nodes).
    python tools/P242_City_WaveFour/buildings/glb_load.py [--collision] <glb...>
--collision: each file must carry walls, slabs and steps (library.py check asks for the stairs)."""
import json
import struct
import sys
from pathlib import Path


def read(path):
    data = Path(path).read_bytes()
    if data[:4] != b"glTF":
        raise ValueError("not a glb")
    length = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + length])


def colliders(doc):
    for node in doc.get("nodes", []):
        name = node.get("name", "")
        if not name.endswith("-colonly") or "mesh" not in node:
            continue
        faces = 0
        for part in doc["meshes"][node["mesh"]]["primitives"]:
            count = doc["accessors"][part.get("indices", part["attributes"]["POSITION"])]["count"]
            faces += count // 3
        if faces:
            yield name.split("_col_")[-1].split("-")[0], faces


def main(args):
    need = "--collision" in args
    files = [a for a in args if a != "--collision"]
    failed = 0
    for path in files:
        name = Path(path).name
        try:
            doc = read(path)
        except (OSError, ValueError) as error:
            print("FAIL", name, error)
            failed += 1
            continue
        found = list(colliders(doc))
        groups = [g for g, _ in found]
        print(f"LOADED {name} nodes={len(doc.get('nodes', []))} collision={','.join(groups)} ({sum(f for _, f in found)} triangles)")
        if need and not {"walls", "slabs", "steps"} <= set(groups):
            print("FAIL", name, "has no full collision")
            failed += 1
    print(f"GLB ok {len(files) - failed} of {len(files)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
