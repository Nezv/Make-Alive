"""Plain Python: what the lighting needs from models/street/ or models/city/ - window panes, footprints, lamp posts.

Everything is in Unreal's frame: the street data's (x, y up, z) -> (x, z, y) * 100.
    python tools/P245_Lighting_WaveOne/S089/street_data.py [models/street | models/city]     prints a summary
"""
import json
import math
import re
import struct
import sys
import zlib
from pathlib import Path

LAMP_EVERY = 14.0
_GLASS = {}  # resolved .glb path -> glass_by_node's answer: a city places one archetype's glb many times


def layout(folder):
    """The folder's data: a city's city.json if there is one, else street.json."""
    path = Path(folder) / "city.json"
    if not path.exists():
        path = Path(folder) / "street.json"
    return json.loads(path.read_text(encoding="utf-8"))


def place(p):
    return (p[0] * 100.0, p[2] * 100.0, p[1] * 100.0)


def read_glb(path):
    data = Path(path).read_bytes()
    n = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20:20 + n])
    return doc, data[20 + n + 8:]


def values(doc, blob, index):
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    fmt = {5121: "B", 5123: "H", 5125: "I", 5126: "f"}[acc["componentType"]]
    count = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[acc["type"]]
    size = struct.calcsize(fmt) * count
    stride = view.get("byteStride") or size
    at = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    return [struct.unpack_from("<" + fmt * count, blob, at + i * stride) for i in range(acc["count"])]


def matrix(node):
    """Column-major 4x4 as rows."""
    if "matrix" in node:
        m = node["matrix"]
        return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    sx, sy, sz = node.get("scale", (1, 1, 1))
    t = node.get("translation", (0, 0, 0))
    return [[(1 - 2 * (y * y + z * z)) * sx, 2 * (x * y - z * w) * sy, 2 * (x * z + y * w) * sz, t[0]],
            [2 * (x * y + z * w) * sx, (1 - 2 * (x * x + z * z)) * sy, 2 * (y * z - x * w) * sz, t[1]],
            [2 * (x * z - y * w) * sx, 2 * (y * z + x * w) * sy, (1 - 2 * (x * x + y * y)) * sz, t[2]],
            [0, 0, 0, 1]]


def times(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


def apply(m, p):
    return tuple(m[r][0] * p[0] + m[r][1] * p[1] + m[r][2] * p[2] + m[r][3] for r in range(3))


def determinant(m):
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def inside(x, z, polygon):
    hit = False
    for (ax, az), (bx, bz) in zip(polygon, polygon[-1:] + polygon[:-1]):
        if (az > z) != (bz > z) and x < (bx - ax) * (z - az) / (bz - az) + ax:
            hit = not hit
    return hit


def edge_normal(footprint, edge):
    """The outward normal of the footprint's edge (the openings are named by their edge), level."""
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(footprint, footprint[1:] + footprint[:1]))
    (ax, az), (bx, bz) = footprint[edge], footprint[(edge + 1) % len(footprint)]
    sign = 1.0 if area > 0 else -1.0
    length = math.hypot(bx - ax, bz - az)
    return ((bz - az) * sign / length, 0.0, -(bx - ax) * sign / length)


def glass_by_node(path):
    """{node name: [triangle (3 points, building space, counter-clockwise from outside the solid)]}"""
    key = str(Path(path).resolve())
    if key not in _GLASS:
        _GLASS[key] = read_glass(path)
    return _GLASS[key]


def read_glass(path):
    doc, blob = read_glb(path)
    names = [m["name"].lower() for m in doc.get("materials", [])]
    found = {}

    def walk(index, parent):
        node = doc["nodes"][index]
        here = times(parent, matrix(node))
        name = node.get("name", "")
        if "mesh" in node and "-colonly" not in name:
            for prim in doc["meshes"][node["mesh"]]["primitives"]:
                if "material" not in prim or "glass" not in names[prim["material"]]:
                    continue
                points = [apply(here, p) for p in values(doc, blob, prim["attributes"]["POSITION"])]
                order = [i[0] for i in values(doc, blob, prim["indices"])]
                flip = determinant(here) < 0
                for i in range(0, len(order), 3):
                    a, b, c = (points[order[i + k]] for k in range(3))
                    found.setdefault(name, []).append((a, c, b) if flip else (a, b, c))
        for child in node.get("children", []):
            walk(child, here)

    identity = [[float(r == c) for c in range(4)] for r in range(4)]
    for root in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        walk(root, identity)
    return found


def windows(street, folder):
    out = []
    for b in street["buildings"]:
        turn = math.radians(b["placed"]["rot_y"])
        origin = b["placed"]["origin"]

        def world(p):
            return (origin[0] + p[0] * math.cos(turn) + p[2] * math.sin(turn), origin[1] + p[1],
                    origin[2] - p[0] * math.sin(turn) + p[2] * math.cos(turn))

        for name, tris in sorted(glass_by_node(Path(folder) / b["glb"]).items()):
            # Windows are the nodes <id>_o<edge>_<floor>_<k>_glass; other glass (wall lanterns, the
            # penthouse's one mesh) is not a room's window.
            found = re.search(r"_o(\d+)_(\d+)_(\d+)_glass", name)
            if not found:
                continue
            tris = [tuple(world(p) for p in t) for t in tris]
            normals = [cross(sub(t[1], t[0]), sub(t[2], t[0])) for t in tris]
            out_n = edge_normal(b["footprint"], int(found[1]))
            face = [t for t, n in zip(tris, normals)
                    if dot(n, n) > 1e-12 and dot(n, out_n) / math.sqrt(dot(n, n)) > 0.9]
            if not face:
                continue
            points = [p for t in face for p in t]
            c = place(tuple((min(p[i] for p in points) + max(p[i] for p in points)) / 2 for i in range(3)))
            # Copies of one archetype share their node names: the lot's id keeps their lit windows apart.
            # (The one street's names are already its buildings' own, and its windows stay as they were.)
            key = f"{b['id']}:{name}" if "archetype" in b else name
            out.append({
                "name": name, "building": b["id"], "floor": int(found[2]), "seed": zlib.crc32(key.encode()) & 0x7FFFFFFF,
                "centre": c, "out": (out_n[0], out_n[2], 0.0),
                "tris": [place(p) for t in face for p in t],
            })
    return out


def buildings(street):
    return [{"id": b["id"], "footprint": [(p[0] * 100.0, p[1] * 100.0) for p in b["footprint"]],
             "bottom": b["placed"]["origin"][1] * 100.0 - 20.0,
             "top": (b["placed"]["origin"][1] + b["height"]) * 100.0} for b in street["buildings"]]


def lamps(street):
    """The lamp posts, the arm over the road: a city says where its own stand; the one street has one every 14 m,
    sides in turn. (place, yaw in degrees)"""
    if "lamps" in street:
        # city.json's yaw is the arm's heading from +z toward +x (city_layout.build_lamps); Unreal's yaw turns
        # from its +X (the data's x) toward its +Y (the data's z).
        return [(place(l["at"]), 90.0 - float(l["yaw"])) for l in street["lamps"]]
    side_far, side_near = sorted(street["side_street"])
    z = street["end_z"] - 3.0
    out, i = [], 0
    while z > street["far_z"] + 3.0:
        side = -1.0 if i % 2 == 0 else 1.0
        at = z
        if side_far < at < side_near:  # the side street's mouth: no pavement there
            at = side_near + 1.0
        out.append((place((side * (street["road_half"] + 0.45), street["pavement_y"], at)),
                    0.0 if side < 0 else 180.0))
        z -= LAMP_EVERY
        i += 1
    return out


def read(folder):
    street = layout(folder)
    return {"windows": windows(street, folder), "buildings": buildings(street), "lamps": lamps(street)}


if __name__ == "__main__":
    got = read(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[3] / "models/street")
    per = {}
    for w in got["windows"]:
        per[w["building"]] = per.get(w["building"], 0) + 1
    print(f"{len(got['windows'])} windows {per}")
    print(f"{sum(len(w['tris']) for w in got['windows']) // 3} pane triangles, {len(got['lamps'])} lamps")
    for at, yaw in got["lamps"]:
        print("  lamp", [round(v) for v in at], yaw)
