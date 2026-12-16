"""What numbers can prove about the melee weapons (S080), plain Python on the exported .glb files:

    python tools/P253_Weapons_WaveFour/S080/check.py

Triangles, one `body` mesh, the anchors where melee.json says, the grip at the origin inside the weapon, the
striking anchors on its surface, closed meshes that face outwards, real sizes, known flat-colour slots."""
import json
import math
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "models" / "night" / "S080"
SLOTS = {"metal", "metal_worn", "polymer", "wood", "rubber", "paint"}
LENGTH = {"kitchen_knife": (0.30, 0.36), "machete": (0.55, 0.65), "baseball_bat": (0.80, 0.87),
          "fire_axe": (0.80, 0.92), "crowbar": (0.68, 0.80)}
TWO_HANDS = {"baseball_bat", "fire_axe", "crowbar"}
MAX_TRIS = 5000
FMT = {5121: ("B", 1), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
PARTS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

fails = []


def ok(cond, what):
    if not cond:
        fails.append(what)


def read(path):
    data = path.read_bytes()
    jlen = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + jlen])
    blob = data[20 + jlen + 8:]

    def accessor(i):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        code, size = FMT[a["componentType"]]
        k = PARTS[a["type"]]
        stride = v.get("byteStride", size * k)
        at = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        return [struct.unpack_from("<%d%s" % (k, code), blob, at + n * stride) for n in range(a["count"])]

    return doc, accessor


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def distance(p, a, b, c):
    """From p to the triangle abc."""
    ab, ac, ap = sub(b, a), sub(c, a), sub(p, a)
    d1, d2 = dot(ab, ap), dot(ac, ap)
    if d1 <= 0 and d2 <= 0:
        return math.dist(p, a)
    bp = sub(p, b)
    d3, d4 = dot(ab, bp), dot(ac, bp)
    if d3 >= 0 and d4 <= d3:
        return math.dist(p, b)
    vc = d1 * d4 - d3 * d2
    if vc <= 0 <= d1 and d3 <= 0:
        t = d1 / (d1 - d3)
        return math.dist(p, [a[i] + ab[i] * t for i in range(3)])
    cp = sub(p, c)
    d5, d6 = dot(ab, cp), dot(ac, cp)
    if d6 >= 0 and d5 <= d6:
        return math.dist(p, c)
    vb = d5 * d2 - d1 * d6
    if vb <= 0 <= d2 and d6 <= 0:
        t = d2 / (d2 - d6)
        return math.dist(p, [a[i] + ac[i] * t for i in range(3)])
    va = d3 * d6 - d5 * d4
    if va <= 0 and d4 - d3 >= 0 and d5 - d6 >= 0:
        t = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        return math.dist(p, [b[i] + (c[i] - b[i]) * t for i in range(3)])
    s = va + vb + vc
    v, w = vb / s, vc / s
    return math.dist(p, [a[i] + ab[i] * v + ac[i] * w for i in range(3)])


def inside(p, tris):
    """Is p inside any closed shell: a ray's crossings, a slightly skewed direction."""
    d = (0.9731, 0.2113, 0.0917)
    wind = 0
    for a, b, c in tris:
        e1, e2 = sub(b, a), sub(c, a)
        h = cross(d, e2)
        det = dot(e1, h)
        if abs(det) < 1e-12:
            continue
        s = sub(p, a)
        u = dot(s, h) / det
        q = cross(s, e1)
        v = dot(d, q) / det
        if u < 0 or v < 0 or u + v > 1 or dot(e2, q) / det <= 0:
            continue
        wind += 1 if det < 0 else -1  # leaving a shell counts up
    return wind > 0


def check(name, info):
    path = OUT / f"{name}.glb"
    ok(path.exists(), f"{name}: no .glb")
    if not path.exists():
        return
    doc, accessor = read(path)
    nodes = {n["name"]: n for n in doc["nodes"]}
    meshes = [n["name"] for n in doc["nodes"] if "mesh" in n]
    ok(meshes == ["body"], f"{name}: mesh nodes {meshes}")
    want = {"grip", "edge", "edge_start", "edge_end"} | ({"support"} if name in TWO_HANDS else set())
    ok(want <= set(nodes), f"{name}: anchors missing {want - set(nodes)}")
    anchors = {k: tuple(nodes[k].get("translation", (0, 0, 0))) for k in want if k in nodes}
    for k, at in anchors.items():
        ok(math.dist(at, info["anchors"][k]) < 1e-3, f"{name}: {k} in the glb is not where melee.json says")
    ok(math.dist(anchors.get("grip", (1, 1, 1)), (0, 0, 0)) < 1e-6, f"{name}: grip is not the origin")
    body = nodes["body"]
    ok(not any(k in body for k in ("translation", "rotation", "scale")), f"{name}: body is moved")

    tris, count = [], 0
    for prim in doc["meshes"][body["mesh"]]["primitives"]:
        mat = doc["materials"][prim["material"]]
        ok(mat["name"] in SLOTS, f"{name}: slot {mat['name']}")
        ok("baseColorTexture" not in mat.get("pbrMetallicRoughness", {}), f"{name}: has a texture")
        pos = accessor(prim["attributes"]["POSITION"])
        idx = [i[0] for i in accessor(prim["indices"])]
        count += len(idx) // 3
        for i in range(0, len(idx), 3):
            tris.append(tuple(pos[j] for j in idx[i:i + 3]))
    ok(count <= MAX_TRIS, f"{name}: {count} triangles")

    # closed: every edge (by position) is walked as often one way as the other. The bat's tape turns are open
    # sleeves round the handle, so their rims are allowed.
    walk = {}
    for t in tris:
        p = [tuple(round(c, 6) for c in v) for v in t]
        for a, b in ((p[0], p[1]), (p[1], p[2]), (p[2], p[0])):
            key, s = ((a, b), 1) if a < b else ((b, a), -1)
            walk[key] = walk.get(key, 0) + s
    open_edges = sum(1 for v in walk.values() if v)
    allowed = 9 * 2 * 14 if name == "baseball_bat" else 0
    ok(open_edges <= allowed, f"{name}: {open_edges} open edges")
    volume = sum(dot(a, cross(b, c)) for a, b, c in tris) / 6
    ok(volume > 0, f"{name}: faces inwards")

    size = [max(v[i] for t in tris for v in t) - min(v[i] for t in tris for v in t) for i in range(3)]
    lo, hi = LENGTH[name]
    ok(lo <= size[2] <= hi, f"{name}: {size[2]:.3f} m long")
    ok(inside((0.0001, 0.0002, 0.0003), tris), f"{name}: the grip is not inside the weapon")
    if "support" in anchors:
        s = anchors["support"]
        ok(inside((s[0] + 0.0001, s[1] + 0.0002, s[2] + 0.0003), tris), f"{name}: support is not inside")
    worst = 0.0
    for k in ("edge", "edge_start", "edge_end"):
        d = min(distance(anchors[k], *t) for t in tris)
        worst = max(worst, d)
        # the crowbar's blow lands between its two claw points: in the V, 14 mm to either side
        allowed_gap = 0.013 if (name, k) == ("crowbar", "edge") else 0.0035
        ok(d < allowed_gap, f"{name}: {k} is {d * 1000:.1f} mm off the surface")
    ok(anchors["edge_end"][2] < anchors["edge_start"][2], f"{name}: edge_end is not the far one")
    print(f"{name:14s} {count:5d} triangles  {size[2]:.3f} m  open {open_edges:3d}  "
          f"edge anchors within {worst * 1000:.1f} mm  slots {[m['name'] for m in doc['materials']]}")


def main():
    info = json.loads((OUT / "melee.json").read_text(encoding="utf-8"))
    for name in LENGTH:
        ok(name in info, f"{name}: not in melee.json")
        if name in info:
            check(name, info[name])
    for f in fails:
        print("FAIL", f)
    print("check S080:", "FAILED" if fails else "ok")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
