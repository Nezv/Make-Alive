"""Checks the room props (S107) as written, standard library only: python tools/P168_Props_WaveThree/props/check.py

Every entry of assets/props/props.json is complete and its .glb loads, holds `col` and the anchors, uses only the grey
slots and has the triangles it says. Every model stands on the floor about its origin, flat backed. The two states of
a lootable pair share size, origin, collision, anchors and the unmoving meshes, byte for byte. A drawer may only move
straight out; an open one, and the things lying on top (`clutter`), may reach past the size."""
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PROPS = ROOT / "assets" / "props"
KEYS = ["id", "file", "group", "lootable", "state", "pair", "size_m", "triangles", "slots"]
SLOTS = {"wood", "fabric", "metal", "paper", "plastic", "enamel",
         # P373: colours and surfaces (common.PAINTS)
         "glass", "mirror", "neon_red", "neon_blue", "paint_red", "paint_yellow", "paint_blue", "felt_green", "leaf_green",
         "cloth_red", "cloth_tan", "straw", "terracotta", "glass_green", "glass_brown"}
LIMIT = 20000
CONTENTS = {"books", "boxes", "binders", "clutter"}   # what may differ between a pair


def load(path):
    data = path.read_bytes()
    magic, _, total = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and total == len(data), "not a whole .glb"
    n, _ = struct.unpack_from("<I4s", data, 12)
    doc = json.loads(data[20:20 + n])
    blob = data[20 + n + 8:]
    return doc, blob


def raw(doc, blob, index):
    a = doc["accessors"][index]
    v = doc["bufferViews"][a["bufferView"]]
    size = {5121: 1, 5123: 2, 5125: 4, 5126: 4}[a["componentType"]] * {"SCALAR": 1, "VEC2": 2, "VEC3": 3,
                                                                          "VEC4": 4}[a["type"]]
    start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    return blob[start:start + a["count"] * size]


def mesh_bytes(doc, blob, mesh):
    out = []
    for p in doc["meshes"][mesh]["primitives"]:
        slot = doc["materials"][p["material"]]["name"] if "material" in p else None
        out.append((slot, raw(doc, blob, p["indices"]),
                    tuple((k, raw(doc, blob, i)) for k, i in sorted(p["attributes"].items()))))
    return out


def bounds(doc, node):
    """The mesh's own box (min, max) moved by the node's place; turned nodes (open doors) are left out."""
    if "rotation" in node:
        return None
    t = node.get("translation", [0, 0, 0])
    lo, hi = [1e9] * 3, [-1e9] * 3
    for p in doc["meshes"][node["mesh"]]["primitives"]:
        a = doc["accessors"][p["attributes"]["POSITION"]]
        lo = [min(lo[i], a["min"][i] + t[i]) for i in range(3)]
        hi = [max(hi[i], a["max"][i] + t[i]) for i in range(3)]
    return lo, hi


def main():
    bad = []

    def need(ok, text):
        if not ok:
            bad.append(text)

    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None

    def wanted(pid):
        return not only or any(pid == o or pid.startswith(o + "_") for o in only)

    entries = json.loads((PROPS / "props.json").read_text(encoding="utf-8"))
    by_id = {e["id"]: e for e in entries}
    entries = [e for e in entries if wanted(e["id"])]
    files = {}
    need(entries, "nothing to check")
    need({e["file"] for e in entries} == {p.name for p in PROPS.glob("*.glb") if wanted(p.stem)},
         "props.json and the .glb files differ")
    for e in entries:
        pid = e["id"]
        need(sorted(e) == sorted(KEYS), f"{pid}: keys {sorted(e)}")
        try:
            doc, blob = load(PROPS / e["file"])
        except (OSError, AssertionError, ValueError, struct.error) as err:
            bad.append(f"{pid}: {err}")
            continue
        nodes = {n["name"]: n for n in doc["nodes"]}
        files[pid] = (doc, blob, nodes)
        for name in ("body", "col", "front", "interact"):
            need(name in nodes, f"{pid}: no `{name}`")
        slots, tris = set(), 0
        lo, hi = [1e9] * 3, [-1e9] * 3
        for name, n in nodes.items():
            if "mesh" not in n or name == "col":
                continue
            for p in doc["meshes"][n["mesh"]]["primitives"]:
                slots.add(doc["materials"][p["material"]]["name"])
                tris += doc["accessors"][p["indices"]]["count"] // 3
            pulled = name.startswith("drawer") and e["state"] == "open"
            b = None if pulled or name == "clutter" else bounds(doc, n)
            if b:
                lo = [min(lo[i], b[0][i]) for i in range(3)]
                hi = [max(hi[i], b[1][i]) for i in range(3)]
        need(slots <= SLOTS, f"{pid}: slots {slots - SLOTS} are not grey slots")
        need(sorted(slots) == e["slots"], f"{pid}: slots say {e['slots']}, file has {sorted(slots)}")
        need(tris == e["triangles"], f"{pid}: triangles say {e['triangles']}, file has {tris}")
        need(tris <= LIMIT, f"{pid}: {tris} triangles, over {LIMIT}")
        w, h, d = e["size_m"]
        need(abs(lo[1]) < 0.002, f"{pid}: does not stand on the floor (lowest {lo[1]:.4f})")
        need(lo[0] >= -w / 2 - 0.001 and hi[0] <= w / 2 + 0.001, f"{pid}: wider than {w} ({lo[0]:.4f}..{hi[0]:.4f})")
        need(hi[1] <= h + 0.001, f"{pid}: taller than {h} ({hi[1]:.4f})")
        need(lo[2] >= -d / 2 - 0.001, f"{pid}: pokes through the wall behind ({lo[2]:.4f})")
        need(hi[2] <= d / 2 + 0.001, f"{pid}: deeper than {d} ({hi[2]:.4f})")
        need(e["lootable"] == (e["pair"] is not None), f"{pid}: lootable and pair disagree")
        need(e["state"] == "single" if e["pair"] is None else e["state"] in ("closed", "open"), f"{pid}: state")
    for e in entries:
        a, b = e["id"], e["pair"]
        if b is None or e["state"] != "closed":
            continue
        need(b in by_id and by_id[b]["pair"] == a and by_id[b]["state"] == "open", f"{a}: pair {b} does not answer")
        if a not in files or b not in files:
            continue
        need(by_id[a]["size_m"] == by_id[b]["size_m"], f"{a}/{b}: sizes differ")
        da, ba, na = files[a]
        db, bb, nb = files[b]
        for name in sorted((set(na) | set(nb)) - CONTENTS):
            need(name in na and name in nb, f"{a}/{b}: `{name}` is only in one")
            if name not in na or name not in nb:
                continue
            x, y = na[name], nb[name]
            if name.startswith("drawer"):
                p, q = x.get("translation", [0, 0, 0]), y.get("translation", [0, 0, 0])
                need(p[:2] == q[:2] and q[2] > p[2], f"{a}/{b}: `{name}` is not just pulled out")
            else:
                need(x.get("translation") == y.get("translation"), f"{a}/{b}: `{name}` is placed differently")
            if not name.startswith(("door", "flap", "lid")):
                need(x.get("rotation") == y.get("rotation"), f"{a}/{b}: `{name}` is turned differently")
            if "mesh" in x:
                need(mesh_bytes(da, ba, x["mesh"]) == mesh_bytes(db, bb, y["mesh"]), f"{a}/{b}: `{name}` meshes differ")
    for line in bad:
        print("FAIL", line)
    print(f"props check: {len(entries)} models, {len(bad)} faults")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
