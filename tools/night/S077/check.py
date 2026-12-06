"""What numbers can prove about the S077 rifles, inside Blender, without a window (after build.py):

    python tools/night/turn.py -- <blender> -b --factory-startup --python tools/night/S077/check.py

Per gun and copy, against the shipped assets/guns/<gun>.glb: the same part nodes and anchor names; slot materials
only; at most 15,000 / 4,000 triangles; the real overall length (1.5 %); grip, support, sight and mag_at unmoved and
the muzzle at the barrel's end; nothing floating; the sight line clear with the front post at its height; the
action slid back as the game slides it sticks nothing new out sideways or on top."""
import json
import struct
import sys
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import ar_models  # noqa: E402
import parts  # noqa: E402

MODELS = ROOT / "models" / "night" / "S077"
TRAVEL = {"type95": 0.07, "ak47": 0.08, "asval": 0.07}
# the receiver's half width: what moves inside it slides hidden
WALL = {"type95": 0.0236, "ak47": 0.019, "asval": 0.019}
fails = []


def check(ok, what):
    if not ok:
        fails.append(what)
        print("FAIL", what, flush=True)


def gltf(path):
    """The .glb's json, as {node name: node}, and its material names."""
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    j = json.loads(data[20:20 + n])
    return {x["name"]: x for x in j["nodes"]}, {m["name"] for m in j.get("materials", [])}


def game(v):
    """Blender -> the game's axes."""
    return Vector((v.x, v.z, -v.y))


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    meshes = {}
    for o in bpy.data.objects:
        if o.type == "MESH":
            me = o.data
            vs = [game(o.matrix_world @ v.co) for v in me.vertices]
            meshes[o.name] = (vs, [list(p.vertices) for p in me.polygons])
    return meshes


def top(trees, z, x=0.0):
    """The highest surface at (x, z)."""
    best = None
    for t in trees:
        hit = t.ray_cast(Vector((x, 1.0, z)), Vector((0, -1, 0)))[0]
        if hit is not None and (best is None or hit.y > best):
            best = hit.y
    return best


def main():
    for name in ar_models.NAMES:
        old_nodes, _ = gltf(ROOT / "assets" / "guns" / f"{name}.glb")
        old = {k: Vector(v.get("translation", (0, 0, 0))) for k, v in old_nodes.items() if "mesh" not in v}
        for suffix, budget in (("", 15000), ("_light", 4000)):
            tag = name + suffix
            path = MODELS / f"{tag}.glb"
            nodes, mats = gltf(path)
            check(set(nodes) == set(old_nodes), f"{tag}: nodes {sorted(nodes)} != {sorted(old_nodes)}")
            check(mats <= set(parts.SLOTS), f"{tag}: materials {mats - set(parts.SLOTS)}")
            new = {k: Vector(v.get("translation", (0, 0, 0))) for k, v in nodes.items() if "mesh" not in v}
            for a in ("grip", "support", "sight", "mag_at"):
                check((new[a] - old[a]).length < 1e-5, f"{tag}: {a} moved {tuple(new[a] - old[a])}")
            meshes = load(path)
            tris = sum(len(p) - 2 for _, polys in meshes.values() for p in polys)
            check(tris <= budget, f"{tag}: {tris} triangles over {budget}")
            every = [v for vs, _ in meshes.values() for v in vs]
            lo = Vector([min(v[i] for v in every) for i in range(3)])
            hi = Vector([max(v[i] for v in every) for i in range(3)])
            length = hi.z - lo.z
            real = ar_models.LENGTHS[name]
            check(abs(length - real) / real < 0.015, f"{tag}: length {length:.3f} not {real}")
            check(abs(new["muzzle"].z - lo.z) < 0.004, f"{tag}: muzzle at {new['muzzle'].z:.3f}, front {lo.z:.3f}")
            check(hi.x - lo.x < 0.09, f"{tag}: {hi.x - lo.x:.3f} wide")
            trees = {k: BVHTree.FromPolygons(vs, polys) for k, (vs, polys) in meshes.items()}
            # sights: from just ahead of the rear sight to the muzzle, nothing above the line; a post reaches it
            sight = new["sight"]
            fixed = [trees["body"], trees["action"]]
            z = sight.z - 0.02
            highest, at = -9.0, None
            while z > lo.z:
                for x in (-0.0006, 0.0, 0.0006):
                    h = top(fixed, z, x)
                    # type95's front hood rings the line: look up from inside the ring, where only the post is
                    if h is not None and name == "type95" and h > sight.y + 0.004:
                        hit = fixed[0].ray_cast(Vector((x, sight.y - 0.006, z)), Vector((0, 1, 0)))[0]
                        h = hit.y if hit is not None and hit.y < sight.y + 0.004 else -9.0
                    if h is not None and h > highest:
                        highest, at = h, z
                z -= 0.001
            check(highest <= sight.y + 0.0012, f"{tag}: {highest - sight.y:.4f} above the sight line at z {at}")
            check(highest >= sight.y - 0.0025, f"{tag}: front post stops {sight.y - highest:.4f} under the line")
            # the action pulled back: its outline sideways and upwards stays within what it had at rest
            act = meshes["action"][0]
            moved = [v + Vector((0, 0, TRAVEL[name])) for v in act]
            hits = 0
            for v, w in zip(act, moved):
                if abs(w.x) > WALL[name] and trees["body"].ray_cast(v, Vector((0, 0, 1)), TRAVEL[name])[0] is not None:
                    hits += 1
            check(hits == 0, f"{tag}: the pulled action runs into the body at {hits} points")
            print(f"checked {tag}: {tris} triangles, {length:.3f} m long ({real}), muzzle "
                  f"{old['muzzle'].z:.3f} -> {new['muzzle'].z:.3f}", flush=True)
    info = json.loads((MODELS / "build.json").read_text(encoding="utf-8"))
    for tag, d in info.items():
        check(not d["loose"], f"{tag}: floating pieces {d['loose']}")
    print(f"result: {'OK' if not fails else f'{len(fails)} failures'}", flush=True)


main()
