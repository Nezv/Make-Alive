"""The shipped guns' anchors, read from assets/guns/<id>.glb (guns.json carries triangle counts, not anchors).
Plain Python: the numbers are in the game's axes (x right, y up, z back, the barrel along -z, metres)."""
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GUNS = ROOT / "assets" / "guns"


def glb_json(path):
    data = Path(path).read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + n])


def anchors(gun_id):
    """{anchor name: (x, y, z)} of a shipped gun."""
    out = {}
    for node in glb_json(GUNS / f"{gun_id}.glb")["nodes"]:
        if "mesh" not in node:
            out[node["name"]] = tuple(node.get("translation", (0.0, 0.0, 0.0)))
    return out


def gun_ids():
    return list(json.loads((GUNS / "guns.json").read_text(encoding="utf-8")))


def triangles(path):
    g = glb_json(path)
    return sum(g["accessors"][p["indices"]]["count"] // 3 for m in g["meshes"] for p in m["primitives"])
