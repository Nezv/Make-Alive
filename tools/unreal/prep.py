"""Blender: each street building's .glb as one drawn mesh and one collision mesh, ready for Unreal.

    blender -b --factory-startup --python tools/unreal/prep.py -- <models/street | models/city> <out>

The .glb files left at the top of <out> by an earlier run are removed first (its folders are other scripts' and stay).
A city's folder holds one .glb per archetype: the lots that share one are placed in Unreal.

Also writes <out>/bounds.json: each building's size in its own space, in the street's axes (Y up), which the
Unreal side uses to prove the import kept axes and scale.

P023: also writes <out>/<id>_collision.json for every model: P022's convex hulls (collision.plan_boxes: wall piers, lintels,
floor slabs, stair ramps, landings, roof pieces, door steps) and one convex hull per fire-escape platform, railing and stair run,
in Unreal's centimetres and axes (lot space x, y, z -> (x, -y, z) * 100; the same mapping as routes.py), for build_street.py to
put into the meshes' simple collision. The `_col` triangle soup is still written: build_street.py falls back to it for a
model without hulls (MA_COLLISION=legacy forces that).
"""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

src, out = (Path(a) for a in sys.argv[sys.argv.index("--") + 1:])
out.mkdir(parents=True, exist_ok=True)
sources = sorted(src.glob("*.glb"))
if not sources or src.resolve() == out.resolve():
    raise SystemExit(f"PREP Error: no buildings to prepare in {src}")
for old in (*out.glob("*.glb"), *out.glob("*_collision.json")):  # the other layout's buildings; not recursive
    old.unlink()
bounds = {}

def one_mesh(glb, solid, name):
    """The glb's drawn meshes (solid=False) or its collision meshes (solid=True), joined into one."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb))
    meshes = []
    for ob in list(bpy.context.scene.objects):
        if ob.type == "MESH" and ("-colonly" in ob.name) == solid:
            meshes.append(ob)
    world = {ob: ob.matrix_world.copy() for ob in meshes}
    for ob in meshes:
        ob.data = ob.data.copy()  # shared meshes (frames, steps) would block applying transforms
        ob.parent = None
        ob.data.transform(world[ob])
        if world[ob].determinant() < 0:
            ob.data.flip_normals()
        ob.matrix_world.identity()
    for ob in list(bpy.context.scene.objects):
        if ob not in world:
            bpy.data.objects.remove(ob)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in meshes:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    if solid:
        # Both sides of every face: Unreal lets a body into a face seen from behind, and some of the generator's
        # solids (the stair ramps among them) are wound inwards.
        back = joined.copy()
        back.data = joined.data.copy()
        back.data.flip_normals()
        bpy.context.scene.collection.objects.link(back)
        back.select_set(True)
        bpy.ops.object.join()
    joined.name = joined.data.name = name
    bpy.ops.export_scene.gltf(filepath=str(out / f"{name}.glb"), export_format="GLB", use_selection=True)
    return joined


sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "P242_City_WaveFour" / "buildings"))
import collision  # noqa: E402  (plain-Python planner; bpy is optional there)
import exterior as X  # noqa: E402
from exterior import _subtract  # noqa: E402

RAIL_H = 1.05        # a railing's box: from the platform up to its top rail (exterior._railing, h=1.0 + the rail's 0.05)
RAIL_T = 0.06
PLATFORM_T = 0.05    # exterior.fire_escapes: the grating slab
STAIR_T = 0.12       # the stair run: stringers under the treads
built = {v["id"]: v for v in json.loads((src / "street_build.json").read_text())["buildings"]}


def ue_cm(p):
    """Lot space (Blender, Z up) -> the building's own Unreal space, centimetres."""
    return [round(p[0] * 100.0, 2), round(-p[1] * 100.0, 2), round(p[2] * 100.0, 2)]


def box_hull(fr, u0, u1, o0, o1, z0, z1):
    """The eight corners of a box in an edge's frame (u along, o out, z up)."""
    return [fr.p(u, o, z) for u in (u0, u1) for o in (o0, o1) for z in (z0, z1)]


def fire_escape_hulls(b):
    """Simple hulls for each fire escape (X.fire_escape_plan, the numbers fire_escapes draws): platforms, railings, stair runs.
    No ladders (AClimbRoute carries the player) and no braces. -> [{"kind", "level", "verts"}] in lot space"""
    out = []
    for e, fr, D, sw, u0, u1, levels, run in X.fire_escape_plan(b):
        for k, z in enumerate(levels):
            zp = z - 0.04
            arriving = None
            if k > 0:
                arriving = (u0 + 0.1, u0 + 0.1 + run) if (k - 1) % 2 == 0 else (u1 - 0.1 - run, u1 - 0.1)
            out.append(("platform", k, box_hull(fr, u0, u1, 0.0, D - sw, zp - PLATFORM_T, zp)))
            for s0, s1 in _subtract([(u0, u1)], [arriving] if arriving else []):
                out.append(("platform", k, box_hull(fr, s0, s1, D - sw, D, zp - PLATFORM_T, zp)))
                out.append(("rail", k, box_hull(fr, s0, s1, D - 0.03 - RAIL_T / 2, D - 0.03 + RAIL_T / 2, zp, zp + RAIL_H)))
            out.append(("rail", k, box_hull(fr, u0, u0 + RAIL_T, 0.05, D - 0.03, zp, zp + RAIL_H)))
            out.append(("rail", k, box_hull(fr, u1 - RAIL_T, u1, 0.05, D - 0.03, zp, zp + RAIL_H)))
            if k + 1 < len(levels):
                ua, ub = (u0 + 0.1, u0 + 0.1 + run) if k % 2 == 0 else (u1 - 0.1, u1 - 0.1 - run)
                z1 = zp + levels[k + 1] - z
                o0, o1 = D - sw + 0.05, D - 0.08
                out.append(("stair", k, [fr.p(u, o, zz) for u, zz in ((ua, zp), (ub, z1)) for o in (o0, o1)]
                            + [fr.p(u, o, zz - STAIR_T) for u, zz in ((ua, zp), (ub, z1)) for o in (o0, o1)]))
    return [{"kind": kind, "level": level, "verts": [ue_cm(p) for p in verts]} for kind, level, verts in out]


def write_collision(stem):
    v = built[stem]
    manifest = collision.plan_boxes(v["spec"], v["openings"], graph=v.get("rooms"))
    hulls = [{"group": h["group"], "kind": h["kind"], "level": h["level"], "walk": h["walk"],
              "verts": [ue_cm(p) for p in h["verts"]]} for h in manifest["hulls"]]
    fire = fire_escape_hulls(X.Building(v["spec"], v["openings"]))
    (out / f"{stem}_collision.json").write_text(
        json.dumps({"version": 1, "building": stem, "hulls": hulls, "fire_escape": fire}, separators=(",", ":")),
        encoding="utf-8")
    return len(hulls), len(fire)


for glb in sources:
    joined = one_mesh(glb, False, glb.stem)
    co = [v.co for v in joined.data.vertices]
    lo = Vector([min(c[i] for c in co) for i in range(3)])
    hi = Vector([max(c[i] for c in co) for i in range(3)])
    # Blender (x, y, z) is glTF (x, z, -y).
    bounds[glb.stem] = {"min": [lo.x, lo.z, -hi.y], "max": [hi.x, hi.z, -lo.y]}
    joined.data.calc_loop_triangles()
    triangles = len(joined.data.loop_triangles)
    one_mesh(glb, True, f"{glb.stem}_col")
    hulls, fire = write_collision(glb.stem)
    print(f"PREP {glb.stem}: {triangles} triangles, {hulls} collision hulls, {fire} fire-escape hulls")

(out / "bounds.json").write_text(json.dumps(bounds, indent=1))

sys.path.insert(0, str(Path(__file__).resolve().parent))
import routes  # noqa: E402

routes.write(src, out)
print(f"PREP done: {len(bounds)} buildings")
