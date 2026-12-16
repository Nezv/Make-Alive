"""S081: what numbers can prove about the built props. Inside Blender, after make.py:

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1 --python tools/P253_Weapons_WaveFour/S081/check.py

Every prop is there and at most 1,500 triangles, wears only the guns' slots and has its anchors; loot props rest on
the origin; rounds are their calibre's real size; no silencer or laser cuts into its gun, none rises into the iron
sights' line; every magazine put back in its gun fills the space the shipped magazine does. Exits 1 on a failure."""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "tools" / "P253_Weapons_WaveTwo" / "guns")]

import guninfo  # noqa: E402
import kit  # noqa: E402
import parts  # noqa: E402

OUT = ROOT / "models" / "night" / "S081"
LIMIT = 1500
FAILS = []


def check(ok, text):
    if not ok:
        FAILS.append(text)
        print("FAIL " + text, flush=True)


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(path))
    return list(bpy.context.scene.collection.all_objects)


def game_points(objs):
    """Every vertex in the game's axes (Blender (x, y, z) -> (x, z, -y))."""
    out = []
    for o in objs:
        if o.type == "MESH":
            for v in o.data.vertices:
                p = o.matrix_world @ v.co
                out.append((p.x, p.z, -p.y))
    return out


def bounds(pts):
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def tree(objs, offset=(0, 0, 0), only=None):
    verts, tris = [], []
    off = Vector((offset[0], -offset[2], offset[1]))
    for o in objs:
        if o.type != "MESH" or (only and o.name.split(".")[0] not in only):
            continue
        o.data.calc_loop_triangles()
        base = len(verts)
        verts += [o.matrix_world @ v.co + off for v in o.data.vertices]
        tris += [[base + i for i in t.vertices] for t in o.data.loop_triangles]
    return BVHTree.FromPolygons(verts, tris), verts, tris


def fitted(name, gid, at):
    """The piece at `at` on the shipped gun: how many triangle pairs cross."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(ROOT / "assets" / "guns" / f"{gid}.glb"))
    gun = list(bpy.context.scene.collection.all_objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT / f"{name}.glb"))
    piece = [o for o in bpy.context.scene.collection.all_objects if o not in gun]
    bpy.context.view_layer.update()
    a, _, _ = tree(gun)
    b, bv, bt = tree(piece, at)
    hits = a.overlap(b)
    if hits:                                       # where: the span of the piece's own crossing triangles
        pts = [(v.x, v.z, -v.y) for _i, j in hits for v in (bv[k] for k in bt[j])]
        lo, hi = bounds(pts)
        print(f"  {name} on {gid}: {len(hits)} crossing pairs, game " +
              " ".join(f"{a}{lo[i]:.4f}..{hi[i]:.4f}" for i, a in enumerate("xyz")))
    return len(hits)


def main():
    info = json.loads((OUT / "ammo.json").read_text(encoding="utf-8"))
    names = [n for n, _, _ in parts.props()]
    for n in names:
        check((OUT / f"{n}.glb").exists() and n in info, f"{n}: not built")
    if FAILS:
        return
    for n in names:
        e = info[n]
        path = OUT / f"{n}.glb"
        tris = guninfo.triangles(path)
        check(tris <= LIMIT, f"{n}: {tris} triangles")
        g = guninfo.glb_json(path)
        check(all(m["name"].split(".")[0] in kit.SLOTS for m in g["materials"]), f"{n}: a material that is no slot")
        nodes = {x["name"].split(".")[0] for x in g["nodes"]}
        check(("mag" if e["kind"] == "magazine" else "body") in nodes, f"{n}: mesh node missing, has {nodes}")
        objs = load(path)
        bpy.context.view_layer.update()
        pts = game_points(objs)
        lo, hi = bounds(pts)
        size = [hi[i] - lo[i] for i in range(3)]
        if e["kind"] in ("round", "loose", "box", "magazine"):
            check(abs(lo[1]) < 0.0008, f"{n}: does not rest on y = 0 (lowest {lo[1] * 1000:.2f} mm)")
            check(abs(lo[0] + hi[0]) < 0.003 and abs(lo[2] + hi[2]) < 0.003, f"{n}: not centred on the origin")
        if e["kind"] == "round":
            c = parts.CALIBRES[e["calibre"]]
            dia = max(c["rim"], c.get("hull", c["base"]))
            check(abs(size[2] * 1000 - c["oal"]) < 0.8, f"{n}: {size[2] * 1000:.1f} mm long, real {c['oal']}")
            check(abs(size[0] * 1000 - dia) < 0.8, f"{n}: {size[0] * 1000:.1f} mm across, real {dia}")
        if e["kind"] == "silencer":
            gid = e["gun"]
            a = guninfo.anchors(gid)
            check("muzzle" in nodes and e["anchors"]["muzzle"][2] < -0.1, f"{n}: no muzzle anchor ahead")
            check(fitted(n, gid, a["muzzle"]) == 0, f"{n}: cuts into the {gid}")
            if gid not in ("t5000", "dragunov"):                       # the scoped two look over their scopes
                top = a["muzzle"][1] + hi[1]
                check(top < a["sight"][1] - 0.003, f"{n}: top {top:.4f} in the sight line {a['sight'][1]:.4f}")
        if e["kind"] == "laser":
            check("laser" in nodes, f"{n}: no laser anchor")
            check(fitted(n, "p19", parts.LASER_MOUNT) == 0, f"{n}: cuts into the p19")
        if e["kind"] == "magazine":
            gid = e["gun"]
            back = Matrix.Rotation(-math.radians(e["in_gun"]["roll_z_deg"]), 3, "Z")
            shift = Vector(e["in_gun"]["then_shift"])
            mine = bounds([tuple(back @ (Vector(p) - shift)) for p in pts])
            shipped = load(ROOT / "assets" / "guns" / f"{gid}.glb")
            bpy.context.view_layer.update()
            theirs = bounds(game_points([o for o in shipped if o.name == "mag"]))
            off = max(abs(mine[k][i] - theirs[k][i]) for k in (0, 1) for i in range(3))
            check(off < 0.012, f"{n}: {off * 1000:.1f} mm off the shipped magazine's space")
            print(f"  {n}: within {off * 1000:.1f} mm of the shipped magazine")
    check({info[n].get("calibre") for n in names if info[n]["kind"] == "magazine"} | {"12ga"} == set(parts.CALIBRES),
          "a calibre without a magazine")
    most = max(names, key=lambda n: info[n]["triangles"])
    print(f"{len(names)} props, most triangles {info[most]['triangles']} ({most})")


main()
print("S081 check: " + ("passed" if not FAILS else f"{len(FAILS)} failed"), flush=True)
if FAILS:
    sys.exit(1)
