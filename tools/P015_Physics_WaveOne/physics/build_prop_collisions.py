"""P020 (PHYS-06): clean simple collision for the furniture props: <= 6 boxes per prop, CTF_UseDefault, a dominant UPhysicalMaterial.

  python tools/unreal/live.py run tools/P015_Physics_WaveOne/physics/build_prop_collisions.py [ONLY=sofa,bed] [SHEET=1]     all props under /Game/Props
  python tools/P015_Physics_WaveOne/physics/build_prop_collisions.py --sheet                                              joins parts/P020_*.png into prop_collisions_3x2.png
  python tools/P015_Physics_WaveOne/physics/build_prop_collisions.py --audit                                              plain Python: boxes and surface per prop

The boxes are the props' own authored collision boxes (tools/P168_Props_WaveThree/props/common.py `col`, unseen mesh in assets/props/<id>.glb: axis-aligned
boxes in the prop's frame, metres, glTF Y up, origin on the floor at the middle of the footprint, front +z). props_join.py leaves
them out of unreal/Source_models/props/*.glb (they were drawn as opaque boxes), so they are read from the originals here. More than six
boxes would be merged pairwise by the smallest added volume (none of the 107 props needs it). A prop whose original has no `col` gets
the box of its bounds.

Unreal's import of a .glb has its own axes: the mapping from the glTF frame to the mesh frame is found per prop by matching the boxes'
union to the imported mesh's bounding box (the six candidate axis assignments with a sign for the flipped one), so no convention is
assumed. The boxes land in the mesh's BodySetup AggGeom (KBoxElem), `collision_trace_flag` = CTF_USE_DEFAULT (never complex-as-simple:
a trace by complex still hits the drawn triangles, a pawn or ragdoll meets the boxes) and `phys_material` = PM_Wood / PM_Metal /
PM_Concrete (/Game/Authored/Physics, P019/P016; there is no enamel material: toilets, sinks, tubs and white goods' ceramic get Concrete).

rooms.py calls apply_to_mesh() right after each import; this file run alone fixes every mesh already imported. Safe to run again.
Never calls quit_editor (it runs through live.py)."""
import itertools
import json
import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PROPS_DIR = ROOT / "assets/props"
PM_FOLDER = "/Game/Authored/Physics"
MAX_BOXES = 6

# prop group -> surface; everything else is Wood. Metal: appliances, lockers, racks and shop fittings; Concrete: ceramic/enamel
# sanitary ware (and the stove/oven/washer, whose big white enamel panels read as hard and dull rather than ringing).
METAL = {"fridge", "mini_fridge", "display_fridge", "drink_cooler", "chest_freezer", "dishwasher", "microwave", "oven", "stove",
         "washing_machine", "filing_cabinet", "gondola", "shop_shelf", "endcap_stand", "kettlebell_rack", "dumbbell_rack",
         "weight_bench", "shopping_cart", "shopping_basket", "scale_stand", "pedal_bin", "bin_counter", "checkout_counter",
         "office_chair", "floor_lamp", "cart_table", "crate_wheels", "kitchen_wall", "ice_chest"}
CONCRETE = {"toilet", "washbasin", "kitchen_sink", "bathtub"}


def surface_of(group):
    if group in CONCRETE:
        return "Concrete"
    if group in METAL:
        return "Metal"
    return "Wood"


# ------------------------------------------------------------------ plain Python: the boxes out of the .glb

def _read_glb(path):
    data = Path(path).read_bytes()
    jlen, = struct.unpack("<I", data[12:16])
    doc = json.loads(data[20:20 + jlen])
    return doc, data[20 + jlen + 8:]


def _accessor(doc, blob, index):
    """The accessor's values as a list of tuples (VEC3) or ints (SCALAR)."""
    a = doc["accessors"][index]
    view = doc["bufferViews"][a["bufferView"]]
    fmt = {5126: "f", 5123: "H", 5125: "I"}[a["componentType"]]
    width = {"VEC3": 3, "SCALAR": 1}[a["type"]]
    off = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    flat = struct.unpack_from("<%d%s" % (a["count"] * width, fmt), blob, off)
    return [flat[i:i + 3] for i in range(0, len(flat), 3)] if width == 3 else list(flat)


def col_boxes(prop_id):
    """The prop's authored collision boxes as [(min xyz, max xyz)], glTF metres; [] if the original has none."""
    path = PROPS_DIR / f"{prop_id}.glb"
    if not path.exists():
        return []
    doc, blob = _read_glb(path)
    nodes = [n for n in doc["nodes"] if n.get("name") == "col" and "mesh" in n]
    boxes = []
    for node in nodes:
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            pos = _accessor(doc, blob, prim["attributes"]["POSITION"])
            # the box meshes carry six faces of four loose vertices each, box after box: 24 vertices a box. (Joining vertices at the
            # same place would fuse boxes that touch.) Anything else is split by connectivity.
            if len(pos) % 24 == 0:
                groups = [pos[i:i + 24] for i in range(0, len(pos), 24)]
            else:
                ids = {}
                canon = [ids.setdefault(tuple(round(c, 5) for c in p), len(ids)) for p in pos]
                parent = list(range(len(ids)))

                def find(x):
                    while parent[x] != x:
                        parent[x] = parent[parent[x]]
                        x = parent[x]
                    return x
                idx = _accessor(doc, blob, prim["indices"])
                for k in range(0, len(idx), 3):
                    a, b, c = (canon[i] for i in idx[k:k + 3])
                    parent[find(b)] = find(a)
                    parent[find(c)] = find(a)
                by = {}
                for i, c in enumerate(canon):
                    by.setdefault(find(c), []).append(pos[i])
                groups = list(by.values())
            for pts in groups:
                boxes.append((tuple(min(p[i] for p in pts) for i in range(3)), tuple(max(p[i] for p in pts) for i in range(3))))
    return boxes


def merge_to(boxes, limit=MAX_BOXES):
    """Merge pairs (smallest added volume) until `limit` boxes are left."""
    boxes = [(tuple(a), tuple(b)) for a, b in boxes]

    def volume(b):
        v = 1.0
        for lo, hi in zip(*b):
            v *= max(hi - lo, 1e-6)
        return v

    def union(p, q):
        return (tuple(min(x, y) for x, y in zip(p[0], q[0])), tuple(max(x, y) for x, y in zip(p[1], q[1])))
    while len(boxes) > limit:
        best = None
        for i, j in itertools.combinations(range(len(boxes)), 2):
            u = union(boxes[i], boxes[j])
            cost = volume(u) - volume(boxes[i]) - volume(boxes[j])
            if best is None or cost < best[0]:
                best = (cost, i, j, u)
        _, i, j, u = best
        boxes = [b for k, b in enumerate(boxes) if k not in (i, j)] + [u]
    return boxes


# ------------------------------------------------------------------ Unreal

# glTF (x right, y up, z front) -> candidate mesh frames (centimetres): each is (axis for mesh x, y, z) as (source axis, sign)
AXES = [tuple(zip(perm, signs)) for perm in itertools.permutations(range(3))
        for signs in itertools.product((1, -1), repeat=3)]


def _map_point(p, axes):
    return [p[a] * s * 100.0 for a, s in axes]


def _box_mapped(box, axes):
    lo, hi = _map_point(box[0], axes), _map_point(box[1], axes)
    return [min(a, b) for a, b in zip(lo, hi)], [max(a, b) for a, b in zip(lo, hi)]


# The import's convention: mesh (x, y, z) = glTF (x, z, y) * 100, the project's (x, z, y) street rule, which puts a prop's +z front on
# the mesh's +y. The bounds cannot tell the signs apart (props are centred on their origin), so this is fixed; the first candidate
# that matches the bounds is still checked, and the sheet's collision view shows an asymmetric prop (sofa) against its boxes.
AXES_FIXED = ((0, 1), (2, 1), (1, 1))


def fit_axes(boxes, bounds):
    """The axis assignment whose union of boxes best matches the mesh's bounds (min xyz, max xyz in cm). Ties (a symmetric
    prop) go to the first, the glTF-to-Unreal convention (x, z, y with z flipped) listed first among the likely ones."""
    ulo = [min(b[0][i] for b in boxes) for i in range(3)]
    uhi = [max(b[1][i] for b in boxes) for i in range(3)]
    best = None
    for axes in AXES:
        lo, hi = _box_mapped((ulo, uhi), axes)
        err = sum(abs(lo[i] - bounds[0][i]) + abs(hi[i] - bounds[1][i]) for i in range(3))
        if best is None or err < best[0] - 1e-6:
            best = (err, axes)
    return best


def vote_axes(meshes):
    """Which axis assignment fits the most props (strictly, within 1 cm): the import's one convention, logged to hard-code in AXES_FIXED."""
    import unreal
    tally = {}
    for name, mesh in meshes.items():
        boxes = col_boxes(name)
        if not boxes:
            continue
        bb = mesh.get_bounding_box()
        bounds = ([bb.min.x, bb.min.y, bb.min.z], [bb.max.x, bb.max.y, bb.max.z])
        ulo = [min(b[0][i] for b in boxes) for i in range(3)]
        uhi = [max(b[1][i] for b in boxes) for i in range(3)]
        fits = []
        for axes in AXES:
            lo, hi = _box_mapped((ulo, uhi), axes)
            if sum(abs(lo[i] - bounds[0][i]) + abs(hi[i] - bounds[1][i]) for i in range(3)) < 6.0:
                fits.append(axes)
        for axes in fits:  # a prop whose bounds are not symmetric about its origin tells the signs apart
            tally[axes] = tally.get(axes, 0) + 1
    for axes, n in sorted(tally.items(), key=lambda kv: -kv[1])[:4]:
        unreal.log(f"P020 VOTE {n}/{len(meshes)}: {axes}")


def prop_report(name):
    boxes = merge_to(col_boxes(name))
    return boxes, surface_of(group_of(name))


_GROUPS = None


def group_of(name):
    global _GROUPS
    if _GROUPS is None:
        _GROUPS = {e["id"]: e["group"] for e in json.loads((PROPS_DIR / "props.json").read_text(encoding="utf-8"))}
    return _GROUPS.get(name, name)


def apply_to_mesh(mesh, name, log=True):
    """Box collision on an imported prop StaticMesh. Returns a dict (boxes, surface, fit error cm, trace flag)."""
    import unreal
    boxes = merge_to(col_boxes(name))
    bounds_box = mesh.get_bounding_box()
    bounds = ([bounds_box.min.x, bounds_box.min.y, bounds_box.min.z], [bounds_box.max.x, bounds_box.max.y, bounds_box.max.z])
    if not boxes:  # no authored boxes: the bounds themselves
        boxes = [(unreal.Vector(0, 0, 0), unreal.Vector(0, 0, 0))]
        elems = [(bounds[0], bounds[1])]
        fit = 0.0
    else:
        fit, axes = fit_axes(boxes, bounds)
        ulo = [min(b[0][i] for b in boxes) for i in range(3)]
        uhi = [max(b[1][i] for b in boxes) for i in range(3)]
        lo, hi = _box_mapped((ulo, uhi), AXES_FIXED)
        fixed_err = sum(abs(lo[i] - bounds[0][i]) + abs(hi[i] - bounds[1][i]) for i in range(3))
        if fixed_err <= fit + 1.0:
            axes, fit = AXES_FIXED, fixed_err
        elems = [_box_mapped(b, axes) for b in boxes]
    surface = surface_of(group_of(name))

    body = mesh.get_editor_property("body_setup")
    if body is None:
        mesh.create_body_setup() if hasattr(mesh, "create_body_setup") else None
        body = mesh.get_editor_property("body_setup")
    geom = unreal.KAggregateGeom()
    box_list = []
    for lo, hi in elems:
        k = unreal.KBoxElem()
        k.set_editor_property("center", unreal.Vector((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2))
        k.set_editor_property("rotation", unreal.Rotator(0, 0, 0))
        k.set_editor_property("x", max(hi[0] - lo[0], 1.0))
        k.set_editor_property("y", max(hi[1] - lo[1], 1.0))
        k.set_editor_property("z", max(hi[2] - lo[2], 1.0))
        box_list.append(k)
    geom.set_editor_property("box_elems", box_list)
    body.set_editor_property("agg_geom", geom)
    body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT)
    pm = unreal.EditorAssetLibrary.load_asset(f"{PM_FOLDER}/PM_{surface}")
    if pm is None:
        unreal.log_warning(f"P020 PM_{surface} missing (run seed_physical_materials.py): {name} keeps no physical material")
    else:
        body.set_editor_property("phys_material", pm)
    body.set_editor_property("default_instance", body.get_editor_property("default_instance"))
    for fn in ("invalidate_physics_data", "create_physics_meshes"):  # exposed on some builds only; the cook does it on save anyway
        if hasattr(body, fn):
            getattr(body, fn)()
    mesh.modify()
    if log:
        unreal.log(f"P020 {name}: {len(elems)} boxes, {surface}, bounds fit {fit:.2f} cm")
    return {"boxes": len(elems), "surface": surface, "fit_cm": fit}


def prop_meshes():
    import unreal
    out = {}
    assets = unreal.EditorAssetLibrary
    for p in assets.list_assets("/Game/Props", recursive=True, include_folder=False):
        if "/StaticMeshes/" not in p:
            continue
        a = assets.load_asset(p)
        if isinstance(a, unreal.StaticMesh):
            out[a.get_name()] = a
    return out


SHEET_PROPS = ["sofa", "bed", "fridge_closed", "toilet", "dining_table", "bin_counter_closed"]
PARTS = ROOT / "work/gated/physics/parts"
SHEET = ROOT / "work/gated/physics/prop_collisions_3x2.png"
LEVEL = "/Game/Maps/P020_PropCollisions"  # disposable folder
FAR = (60000.0, 60000.0)


def capture_sheet_parts(meshes, results):
    """Six props in a throw-away level, each seen by a scene capture with the Collision show flag (the editor's collision view: the
    simple shapes drawn over the shaded mesh). PNGs go to work/gated/physics/parts/P020_<name>.png; `--sheet` joins them."""
    import unreal
    PARTS.mkdir(parents=True, exist_ok=True)
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    levels.new_level(LEVEL)
    world = unreal.EditorLevelLibrary.get_editor_world()
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    floor = eas.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(FAR[0], FAR[1], -5))
    floor.set_actor_scale3d(unreal.Vector(400, 400, 0.1))
    floor.static_mesh_component.set_static_mesh(cube)
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(FAR[0], FAR[1], 600))
    sun.set_actor_rotation(unreal.Rotator(roll=0, pitch=-45, yaw=-30), False)
    sun.get_component_by_class(unreal.DirectionalLightComponent).set_editor_property("intensity", 10.0)
    sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(FAR[0], FAR[1], 400))
    sky.get_component_by_class(unreal.SkyLightComponent).set_editor_property("intensity", 2.0)
    for i, name in enumerate(SHEET_PROPS):
        mesh = meshes.get(name)
        if mesh is None:
            unreal.log_warning(f"P020 sheet: no mesh {name}")
            continue
        origin = unreal.Vector(FAR[0] + 1500.0 * i, FAR[1], 0)
        actor = eas.spawn_actor_from_class(unreal.StaticMeshActor, origin)
        actor.static_mesh_component.set_static_mesh(mesh)
        box = mesh.get_bounding_box()
        size = max(box.max.x - box.min.x, box.max.y - box.min.y, box.max.z - box.min.z)
        centre = unreal.Vector(origin.x + (box.min.x + box.max.x) / 2, origin.y + (box.min.y + box.max.y) / 2, (box.min.z + box.max.z) / 2)
        eye = unreal.Vector(centre.x + size * 1.15, centre.y - size * 1.5, centre.z + size * 0.75)
        rt = unreal.RenderingLibrary.create_render_target2d(world, 960, 720, unreal.TextureRenderTargetFormat.RTF_RGBA8)
        cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, eye)
        cap.set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(eye, centre), False)
        cc = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
        cc.set_editor_property("texture_target", rt)
        cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        cc.set_editor_property("capture_every_frame", False)
        cc.set_editor_property("capture_on_movement", False)
        cc.set_editor_property("fov_angle", 45.0)
        flags = []
        for flag in ("Collision",):
            f = unreal.EngineShowFlagsSetting()
            f.set_editor_property("show_flag_name", flag)
            f.set_editor_property("enabled", True)
            flags.append(f)
        cc.set_editor_property("show_flag_settings", flags)
        pp = cc.get_editor_property("post_process_settings")
        pp.override_auto_exposure_method = True
        pp.auto_exposure_method = unreal.AutoExposureMethod.AEM_MANUAL
        pp.override_auto_exposure_bias = True
        pp.auto_exposure_bias = 3.0
        cc.set_editor_property("post_process_settings", pp)
        cc.capture_scene()
        unreal.RenderingLibrary.export_render_target(world, rt, str(PARTS), f"P020_{name}.png")
        r = results.get(name, {})
        (PARTS / f"P020_{name}.txt").write_text(f"{name}: {r.get('boxes')} boxes, PM_{r.get('surface')}, CTF_UseDefault", encoding="utf-8")
    unreal.log(f"P020 sheet parts written to {PARTS}")


def compose_sheet():
    """Plain Python (PIL): the six parts as a 3x2 sheet with a caption each."""
    from PIL import Image, ImageDraw, ImageFont
    w = 640
    tiles = []
    for name in SHEET_PROPS:
        im = Image.open(PARTS / f"P020_{name}.png").convert("RGB")
        im = im.resize((w, round(im.height * w / im.width)))
        d = ImageDraw.Draw(im)
        try:
            font = ImageFont.truetype("arial.ttf", 22)
        except OSError:
            font = ImageFont.load_default()
        caption = (PARTS / f"P020_{name}.txt").read_text(encoding="utf-8")
        d.rectangle([0, 0, w, 32], fill=(0, 0, 0))
        d.text((8, 4), caption, fill=(235, 235, 235), font=font)
        tiles.append(im)
    h = tiles[0].height
    sheet = Image.new("RGB", (w * 3, h * 2), (16, 16, 18))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % 3) * w, (i // 3) * h))
    sheet.save(SHEET)
    print("wrote", SHEET, sheet.size)


def audit():
    rows = []
    for e in json.loads((PROPS_DIR / "props.json").read_text(encoding="utf-8")):
        boxes = col_boxes(e["id"])
        merged = merge_to(boxes) if boxes else []
        rows.append((e["id"], len(boxes), len(merged), surface_of(e["group"])))
    over = [r for r in rows if r[1] > MAX_BOXES]
    print(f"{len(rows)} props, boxes min {min(r[1] for r in rows)} max {max(r[1] for r in rows)}, "
          f"{sum(1 for r in rows if r[1] == 0)} without authored boxes, {len(over)} merged down")
    counts = {}
    for r in rows:
        counts[r[3]] = counts.get(r[3], 0) + 1
    print("surfaces", counts)
    return rows


def main():
    import unreal
    only = [s for s in os.environ.get("ONLY", "").split(",") if s]
    meshes = prop_meshes()
    if only:
        meshes = {k: v for k, v in meshes.items() if k in only}
    if os.environ.get("VOTE"):
        vote_axes(meshes)
        return
    results = {}
    for name, mesh in sorted(meshes.items()):
        results[name] = apply_to_mesh(mesh, name)
        unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    bad = {n: r["fit_cm"] for n, r in results.items() if r["fit_cm"] > 6.0}
    complex_ = [n for n in results
                if meshes[n].get_editor_property("body_setup").get_editor_property("collision_trace_flag")
                == unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE]
    unreal.log(f"P020 DONE {len(results)} props: max boxes {max((r['boxes'] for r in results.values()), default=0)}, "
               f"complex-as-simple {len(complex_)}, bounds misfit >6 cm: {sorted(bad)}")
    if os.environ.get("SHEET"):
        capture_sheet_parts(meshes, results)


if __name__ == "__main__":
    if "--audit" in sys.argv:
        audit()
    elif "--sheet" in sys.argv:
        compose_sheet()
    else:
        main()
