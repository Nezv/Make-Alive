"""Assembly and export (S011). Runs inside Blender, no window:

    blender -b --factory-startup --python-exit-code 1 --python tools/P242_City_WaveFour/buildings/build.py -- [options]

Normally run through tools/buildings.ps1. From a seed it makes one building or a block: spec (spec.py),
openings (openings.py), outer shell (exterior.py), rooms (interior.py), each building in its own
collection `<id>` with the sub-collections exterior, openings, interior, props.

A module that is not there yet is replaced by a plain stand-in at the bottom of this file, and the run says
which were used. A module that is there but fails is also replaced and reported (--strict: fail instead).

Options
    --seed N                 default 1
    --count N                a block of N lots along one street (1 = one building)
    --sector S --use U --size 1..5
    (none of count/sector/use/size)  the sheet set: 15 buildings, every sector x use, sizes 1-5, three streets
    --fixtures               the three hand-written specs instead
    --export DIR             one <id>.glb per building (in lot space), and <tag>.json: specs, openings, rooms
    --tag NAME               the name of that index (default block)
    --render DIR             the clay pictures (render.py)
    --views a,b              which pictures: aerial,feature,object,street,cutaway,catalogue
    --hash FILE              a fingerprint of every mesh, to prove same seed = same building
    --strict                 a failing module stops the run
    --street FILE            the buildings of the game's street (models/street/street.json, S012), each with
                             its collision meshes (collision.py) and a triangle budget for the whole street (S013)
    --only ID,ID             with --street: only these buildings (street_cache.py then judges the budget)
                             (a city.json with "archetypes", S132: --street builds those, not its lots)
"""
import argparse
import hashlib
import importlib
import json
import math
import re
import sys
import traceback
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True  # no __pycache__ beside the modules other threads are editing

import stub  # noqa: E402
from street_cache import BUDGET as STREET_BUDGET, CITY_BUDGET  # noqa: E402

SLOTS = ("wall", "wall_alt", "trim", "frame", "glass", "roof", "metal", "ground", "interior_wall", "floor")
# P345 draw calls: slots that the runtime maps to the same facade role (MACityStreetFurniture.cpp SfRoleOf) and
# gives the same material, merged onto one slot name at export: 10 slots -> 7 sections per building, same look.
#   frame -> metal (Metal role)
# P370: interior_wall and floor keep their names again: P367 dresses the rooms by them.
SLOT_ALIAS = {"frame": "metal"}
ROLES = ("exterior", "openings", "interior", "props")

# The sheet: every sector with every use once, sizes 1-5 spread; three streets, tall at the back.
SHEET_ROWS = (
    (("industrial", "residential", 2), ("suburb", "residential", 1), ("suburb", "mixed", 2),
     ("industrial", "commercial", 1), ("suburb", "commercial", 1)),
    (("old_town", "residential", 3), ("industrial", "mixed", 3), ("old_town", "mixed", 3),
     ("modern", "mixed", 3), ("old_town", "commercial", 2)),
    (("modern", "residential", 4), ("centre", "commercial", 5), ("modern", "commercial", 4),
     ("centre", "mixed", 5), ("centre", "residential", 4)),
)
STREET_W = 9.0  # between the back of one row of lots and the front of the next


# ---------------------------------------------------------------- modules

class Modules:
    """The four other modules, each real when its file is there and loads, else a stand-in."""

    NEEDED = {"spec": ("make_spec", "make_block"), "openings": ("plan_openings", "build_opening"),
              "exterior": ("build_exterior",), "interior": ("build_interior",)}

    def __init__(self, strict: bool):
        self.strict = strict
        self.mod = {}
        self.why = {}
        self.failures = []  # (module, building id, message)
        for name, funcs in self.NEEDED.items():
            self.mod[name], self.why[name] = self._load(name, funcs)

    def _load(self, name, funcs):
        if not (HERE / f"{name}.py").exists():
            return None, "stand-in: file not there yet"
        try:
            module = importlib.import_module(name)
        except Exception as exc:  # a module another thread is still writing
            if self.strict:
                raise
            traceback.print_exc()
            return None, f"stand-in: import failed: {exc!r}"
        missing = [f for f in funcs if not callable(getattr(module, f, None))]
        if missing:
            if self.strict:
                raise RuntimeError(f"{name}.py has no {', '.join(missing)}")
            return None, f"stand-in: no {', '.join(missing)}"
        return module, "real"

    def run(self, name, building_id, real, standin):
        """real(module) or standin(); objects a failing module left behind are removed first."""
        module = self.mod[name]
        if module is not None:
            before = set(bpy.data.objects)
            try:
                return real(module)
            except Exception as exc:
                if self.strict:
                    raise
                traceback.print_exc()
                for obj in set(bpy.data.objects) - before:
                    bpy.data.objects.remove(obj, do_unlink=True)
                self.failures.append((name, building_id, repr(exc)))
                print(f"!! {name}.py failed on {building_id}: {exc!r} -> stand-in")
        return standin()


# ---------------------------------------------------------------- which buildings

def plan_set(args, mods) -> tuple[list[dict], list[dict], str]:
    """(specs of the block, specs of the corner trio for the object view, what this is)."""
    spec_mod = mods.mod["spec"]
    if args.street:
        street = json.loads(Path(args.street).read_text(encoding="utf-8"))
        wanted = set(args.only.split(",")) if args.only else None
        if "archetypes" in street:  # the city (S132): each archetype is a spec, built once, instanced on its lots
            return [a for a in street["archetypes"] if wanted is None or a["id"] in wanted], [], "city"
        return [b["spec"] for b in street["buildings"] if wanted is None or b["id"] in wanted], [], "street"
    if args.fixtures or spec_mod is None:
        return stub.fixtures(), [], "fixtures"
    chosen = args.sector or args.use or args.size
    if args.count is None and not chosen:
        block, y = [], 0.0
        mixes = [[{"sector": s, "use": u, "size": n} for s, u, n in row] for row in SHEET_ROWS]
        rows = [spec_mod.make_block(args.seed * 10 + k, len(mix), mix=mix) for k, mix in enumerate(mixes)]
        widest = max(sum(s["lot"]["w"] for s in row) for row in rows)
        for row in rows:
            # lots stay side by side; a shorter street is centred and its ends are open squares
            shift = (widest - sum(s["lot"]["w"] for s in row)) / 2
            for s in row:
                s["placement"]["x"] = round(s["placement"]["x"] + shift, 2)
                s["placement"]["y"] = round(y, 2)
            y += max(s["lot"]["d"] for s in row) + STREET_W
            block += row
        # reference 1: a corner block of old-town walk-ups
        trio = spec_mod.make_block(args.seed * 10 + 7, 3, sector="old_town", size=3,
                                   mix=[{"use": "mixed"}, {"use": "mixed"}, {"use": "commercial"}])
        return block, trio, "sheet"
    count = args.count or 1
    if count == 1:
        return [spec_mod.make_spec(args.seed, use=args.use, size=args.size, sector=args.sector)], [], "one"
    return spec_mod.make_block(args.seed, count, sector=args.sector, use=args.use, size=args.size), [], "block"


# ---------------------------------------------------------------- one building

def material(slot: str):
    mat = bpy.data.materials.get(slot)
    if mat is None:
        mat = bpy.data.materials.new(slot)
    return mat


def _walk(collection):
    yield collection
    for child in collection.children:
        yield from _walk(child)


def _base_name(name: str) -> str:
    return re.sub(r"\.\d{3}$", "", name)


def _role_of_collection(name: str) -> str | None:
    name = _base_name(name).lower()
    for role in ROLES:
        if name == role or name.endswith("_" + role) or name.endswith("." + role):
            return role
    return None


def build_one(spec: dict, mods: Modules) -> dict:
    """Make one building in lot space. Returns {spec, openings, rooms, collection, objects: {role: [...]}}."""
    bid = spec["id"]
    col = bpy.data.collections.new(bid)
    if col.name != bid:
        raise RuntimeError(f"two buildings called {bid}")
    bpy.context.scene.collection.children.link(col)

    made_by: dict = {}  # object -> default role

    def step(role, fn):
        before = set(bpy.data.objects)
        result = fn()
        for obj in set(bpy.data.objects) - before:
            made_by[obj] = role
        return result

    openings = mods.run("openings", bid, lambda m: m.plan_openings(spec), lambda: stub.stub_openings(spec))

    def open_real(m):
        for o in openings:
            m.build_opening(o, spec, col)

    step("openings", lambda: mods.run("openings", bid, open_real, lambda: standin_openings(spec, openings, col)))
    step("exterior", lambda: mods.run("exterior", bid, lambda m: m.build_exterior(spec, openings, col, place=False),
                                      lambda: standin_exterior(spec, openings, col)))
    rooms = step("interior", lambda: mods.run("interior", bid, lambda m: m.build_interior(spec, openings, col),
                                              lambda: standin_interior(spec, openings, col)))
    objects = sort_into_roles(bid, col, made_by)
    return {"spec": spec, "openings": openings, "rooms": rooms or {}, "collection": col, "objects": objects}


def sort_into_roles(bid, col, made_by) -> dict:
    """Leave the building collection with exactly the four contract sub-collections."""
    role_of: dict = {}
    for child in col.children:
        role = _role_of_collection(child.name)
        for sub in _walk(child):
            for obj in sub.objects:
                if role:
                    role_of[obj] = role
    everything = list(made_by)
    for sub in _walk(col):
        everything += [o for o in sub.objects if o not in made_by]
    everything = list(dict.fromkeys(everything))
    for obj in everything:
        for owner in list(obj.users_collection):
            owner.objects.unlink(obj)
    for sub in list(_walk(col))[1:]:
        bpy.data.collections.remove(sub)
    out = {role: [] for role in ROLES}
    subs = {}
    for role in ROLES:
        subs[role] = bpy.data.collections.new(role)
        col.children.link(subs[role])
    for obj in sorted(everything, key=lambda o: o.name):
        role = role_of.get(obj) or made_by.get(obj) or "exterior"
        subs[role].objects.link(obj)
        out[role].append(obj)
    # one material per slot, whoever made it; aliased slots share the role's material (P345)
    for obj in everything:
        for slot in obj.material_slots:
            mat = slot.material
            if mat and _base_name(mat.name) in SLOTS:
                target = SLOT_ALIAS.get(_base_name(mat.name), _base_name(mat.name))
                if mat.name != target:
                    slot.material = material(target)
    return out


def all_objects(building) -> list:
    return [o for role in ROLES for o in building["objects"][role]]


def parent_up(building) -> None:
    """A node tree <id> / <id>_<role> / meshes, so the glb keeps the four groups."""
    bid = building["spec"]["id"]
    col = building["collection"]
    root = bpy.data.objects.new(bid, None)
    col.objects.link(root)
    bpy.context.view_layer.update()
    for role in ROLES:
        node = bpy.data.objects.new(f"{bid}_{role}", None)
        col.objects.link(node)
        node.parent = root
        for obj in building["objects"][role]:
            if obj.parent is None:
                obj.parent = node
        building.setdefault("nodes", {})[role] = node
    if building.get("collision"):
        node = bpy.data.objects.new(f"{bid}_collision", None)
        col.objects.link(node)
        node.parent = root
        for obj in building["collision"].values():
            obj.parent = node
        building["nodes"]["collision"] = node
    building["root"] = root


def place(building) -> None:
    p = building["spec"]["placement"]
    root = building["root"]
    root.location = (p["x"], p["y"], 0.0)
    root.rotation_euler = (0.0, 0.0, math.radians(p["rot"]))


# ---------------------------------------------------------------- checks, fingerprint, export

def inspect(building) -> dict:
    """Counts and contract slips, for the run's summary."""
    bid = building["spec"]["id"]
    depsgraph = bpy.context.evaluated_depsgraph_get()
    tris = zero = far = 0
    names, slots = [], set()
    for obj in all_objects(building):
        if not obj.name.startswith(bid):
            names.append(obj.name)
        if obj.type != "MESH":
            continue
        ev = obj.evaluated_get(depsgraph)
        mesh = ev.to_mesh()
        for poly in mesh.polygons:
            if obj.name.endswith("_far"):
                far += len(poly.vertices) - 2
                continue
            tris += len(poly.vertices) - 2
            if poly.area < 1e-9:
                zero += 1
        if not obj.material_slots:
            slots.add("(none)")
        slots.update(s.material.name if s.material else "(none)" for s in obj.material_slots)
        ev.to_mesh_clear()
    coll = list((building.get("collision") or {}).values())
    return {"triangles": tris, "far_triangles": far, "collision_triangles": sum(len(p.vertices) - 2 for o in coll for p in o.data.polygons),
            "collision": sorted(building.get("collision") or {}), "zero_area_faces": zero,
            "objects": sum(len(v) for v in building["objects"].values()),
            "badly_named": names[:5], "other_materials": sorted(slots - set(SLOTS))[:8],
            "empty_roles": [r for r in ROLES if not building["objects"][r]]}


def fingerprint(building) -> str:
    """The same for two builds only when every mesh is the same: names, points, faces, slots, rooms."""
    h = hashlib.sha256()

    def add(*parts):
        h.update(repr(parts).encode())

    def r(v):
        return tuple(round(float(c), 4) + 0.0 for c in v)

    depsgraph = bpy.context.evaluated_depsgraph_get()
    add(json.dumps(building["spec"], sort_keys=True))
    add(json.dumps(building["openings"], sort_keys=True))
    add(json.dumps(building["rooms"], sort_keys=True, default=str))
    for role in ROLES:
        for obj in sorted(building["objects"][role], key=lambda o: o.name):
            add(role, obj.name, obj.type, [r(row) for row in obj.matrix_world])
            if obj.type != "MESH":
                continue
            ev = obj.evaluated_get(depsgraph)
            mesh = ev.to_mesh()
            add([r(v.co) for v in mesh.vertices])
            add([(tuple(p.vertices), p.material_index) for p in mesh.polygons])
            add([s.material.name if s.material else None for s in obj.material_slots])
            ev.to_mesh_clear()
    for name, obj in sorted((building.get("collision") or {}).items()):
        add("collision", name, obj.name, [r(v.co) for v in obj.data.vertices], [tuple(p.vertices) for p in obj.data.polygons])
    return h.hexdigest()


def export_glb(building, folder: Path) -> Path:
    path = folder / f"{building['spec']['id']}.glb"
    bpy.ops.object.select_all(action="DESELECT")
    for obj in [building["root"], *building["nodes"].values(), *all_objects(building),
                *(building.get("collision") or {}).values()]:
        obj.hide_set(False)
        obj.select_set(True)
    bpy.context.view_layer.objects.active = building["root"]
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True,
                              export_apply=True, export_yup=True, export_cameras=False, export_lights=False)
    return path


# ---------------------------------------------------------------- run

def parse(argv):
    ap = argparse.ArgumentParser(prog="build.py")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--count", type=int)
    ap.add_argument("--sector")
    ap.add_argument("--use")
    ap.add_argument("--size", type=int)
    ap.add_argument("--fixtures", action="store_true")
    ap.add_argument("--export")
    ap.add_argument("--tag", default="block")
    ap.add_argument("--render")
    ap.add_argument("--views", default="aerial,feature,object,street,cutaway,catalogue")
    ap.add_argument("--hash")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--street")
    ap.add_argument("--only")
    return ap.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for slot in SLOTS:
        material(slot)


def main(argv):
    args = parse(argv)
    clear_scene()
    mods = Modules(args.strict)
    print("MODULES", ", ".join(f"{k}: {v}" for k, v in mods.why.items()))
    specs, trio_specs, what = plan_set(args, mods)

    buildings = []
    for spec in specs:
        b = build_one(spec, mods)
        if args.street:
            import collision
            b["collision"] = collision.add_collision(b)
        parent_up(b)
        b["info"] = inspect(b)
        buildings.append(b)
        i = b["info"]
        print(f"BUILT {spec['id']} {spec['sector']} {spec['use']} size {spec['size']}: {spec['floors']} floors, "
              f"{len(b['openings'])} openings, {len(b['rooms'].get('rooms', []))} rooms, "
              f"{i['objects']} objects, {i['triangles']} triangles, far {i['far_triangles']}"
              + (f", collision {i['collision_triangles']} triangles in {len(i['collision'])} meshes" if b.get("collision") else ""))
        for key in ("zero_area_faces", "badly_named", "other_materials", "empty_roles"):
            if i[key]:
                print(f"  NOTE {spec['id']} {key}: {i[key]}")

    if args.street:
        tris = sum(b["info"]["triangles"] for b in buildings)
        coll = sum(b["info"]["collision_triangles"] for b in buildings)
        missing = [b["spec"]["id"] for b in buildings
                   if not {"walls", "slabs", "steps"} | ({"stairs"} if b["spec"].get("core") else set())
                   <= set(b["info"]["collision"])]
        budget = CITY_BUDGET if what == "city" else STREET_BUDGET
        over = tris > budget["triangles"] or coll > budget["collision"]
        if not args.only:
            print(f"BUDGET {what}: {tris} triangles of {budget['triangles']}, {coll} collision triangles of "
                  f"{budget['collision']}: {'OVER' if over else 'within'}")
        elif over and args.strict:  # the stop below must say why
            print(f"!! these {len(buildings)} alone are over the {what} budget: {tris} triangles of "
                  f"{budget['triangles']}, {coll} collision triangles of {budget['collision']}")
        if missing:
            print(f"!! no full collision on {', '.join(missing)}")
        if (over or missing) and args.strict:
            sys.stdout.flush()  # a piped log keeps the BUDGET and !! lines
            raise SystemExit(1)

    if args.hash:
        bpy.context.view_layer.update()
        prints = {b["spec"]["id"]: fingerprint(b) for b in buildings}
        Path(args.hash).write_text(json.dumps(prints, indent=1), encoding="utf-8")
        print("HASHED", len(prints), "buildings ->", args.hash)

    if args.export:
        import render
        render.clay_materials()  # one clay look per slot in the glb, whoever made the material
        folder = Path(args.export).resolve()
        folder.mkdir(parents=True, exist_ok=True)
        index = []
        for b in buildings:
            path = export_glb(b, folder)  # before placement: the glb is in lot space
            entry = {"id": b["spec"]["id"], "glb": path.name, "spec": b["spec"], "openings": b["openings"],
                     "rooms": b["rooms"], "info": b["info"]}
            if args.street:
                import collision
                entry["roof_exit"] = collision.roof_exit(b["spec"], b["openings"])
            index.append(entry)
            print(f"EXPORTED {path.name} {path.stat().st_size // 1024} kB")
        (folder / f"{args.tag}.json").write_text(
            json.dumps({"seed": args.seed, "what": what, "modules": mods.why, "buildings": index},
                       indent=1, default=str), encoding="utf-8")

    if args.render:
        import render
        for b in buildings:
            place(b)
        trio = []
        views = [v for v in args.views.split(",") if v]
        if "object" in views:
            for spec in trio_specs:
                b = build_one(spec, mods)
                parent_up(b)
                place(b)
                trio.append(b)
        bpy.context.view_layer.update()
        out = Path(args.render).resolve()
        out.mkdir(parents=True, exist_ok=True)
        render.render_all(buildings, trio, out, views, args.seed, what)

    if mods.failures:
        print("MODULE FAILURES", len(mods.failures))
        for name, bid, message in mods.failures[:20]:
            print(f"  {name}.py on {bid}: {message}")
    print("DONE", len(buildings), "buildings;", ", ".join(f"{k}: {v}" for k, v in mods.why.items()))


# ================================================================ stand-ins
# Plain geometry used only while a module is missing: extruded walls with holes, simple frames, floor slabs.

class _Mesh:
    """Collects faces by material slot and makes one object per slot."""

    def __init__(self, bid, part, collection):
        self.bid, self.part, self.col = bid, part, collection
        self.data: dict[str, tuple[dict, list, dict]] = {}

    def face(self, slot, pts):
        index, verts, faces = self.data.setdefault(slot, ({}, [], {}))
        ids = []
        for p in pts:
            key = (round(p[0], 4), round(p[1], 4), round(p[2], 4))
            if key not in index:
                index[key] = len(verts)
                verts.append(key)
            if index[key] not in ids:
                ids.append(index[key])
        if len(ids) < 3:
            return
        # a face two solids share is inside the join: neither keeps it
        key = frozenset(ids)
        if key in faces:
            del faces[key]
        else:
            faces[key] = ids

    def solid(self, slot, bottom, top):
        """A prism between two rings of the same length."""
        n = len(bottom)
        self.face(slot, list(reversed(bottom)))
        self.face(slot, top)
        for i in range(n):
            j = (i + 1) % n
            self.face(slot, [bottom[i], bottom[j], top[j], top[i]])

    def box(self, slot, x0, y0, z0, x1, y1, z1):
        ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        self.solid(slot, [(x, y, z0) for x, y in ring], [(x, y, z1) for x, y in ring])

    def finish(self):
        for slot, (_, verts, faces) in self.data.items():
            mesh = bpy.data.meshes.new(f"{self.bid}_{self.part}_{slot}")
            mesh.from_pydata(verts, [], list(faces.values()))
            mesh.validate()
            mesh.update()
            bm = bmesh.new()
            bm.from_mesh(mesh)
            bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(mesh)
            bm.free()
            mesh.materials.append(material(slot))
            obj = bpy.data.objects.new(f"{self.bid}_{self.part}_{slot}", mesh)
            self.col.objects.link(obj)


class _Edge:
    def __init__(self, a, b):
        self.a = Vector((a[0], a[1]))
        self.length = (Vector((b[0], b[1])) - self.a).length
        self.d = (Vector((b[0], b[1])) - self.a) / self.length
        self.out = Vector((self.d.y, -self.d.x))

    def at(self, u, depth, z):
        """u along the edge, depth into the wall (negative: sticking out), height z."""
        p = self.a + self.d * u - self.out * depth
        return (p.x, p.y, z)

    def box(self, mesh, slot, u0, u1, d0, d1, z0, z1):
        ring = [(u0, d0), (u1, d0), (u1, d1), (u0, d1)]
        mesh.solid(slot, [self.at(u, d, z0) for u, d in ring], [self.at(u, d, z1) for u, d in ring])


def _edges(poly):
    return [_Edge(poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))]


def _offset(poly, dist):
    """The polygon with every side moved by dist: positive outward, negative inward."""
    edges = _edges(poly)
    out = []
    for i, e in enumerate(edges):
        prev = edges[i - 1]
        p1 = prev.a + prev.out * dist
        p2 = e.a + e.out * dist
        cross = prev.d.x * e.d.y - prev.d.y * e.d.x
        if abs(cross) < 1e-6:
            out.append(tuple(p2))
            continue
        t = ((p2.x - p1.x) * e.d.y - (p2.y - p1.y) * e.d.x) / cross
        out.append(tuple(p1 + prev.d * t))
    return out


def _flat(mesh, slot, outline, z, hole=None):
    loops = [[Vector((x, y, z)) for x, y in outline]]
    if hole:
        loops.append([Vector((x, y, z)) for x, y in hole])
    points = [p for loop in loops for p in loop]
    for tri in tessellate_polygon(loops):
        a, b, c = (points[i] for i in tri)
        if (b - a).cross(c - a).length > 1e-5:  # a hole against the outline leaves slivers
            mesh.face(slot, [tuple(a), tuple(b), tuple(c)])


def _slab(mesh, slot, outline, z0, z1, hole=None):
    _flat(mesh, slot, outline, z0, hole)
    _flat(mesh, slot, outline, z1, hole)
    for loop in [outline] + ([hole] if hole else []):
        for i, a in enumerate(loop):
            b = loop[(i + 1) % len(loop)]
            mesh.face(slot, [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)])


def _top(spec):
    return spec["ground_h"] + (spec["floors"] - 1) * spec["floor_h"]


def standin_openings(spec, openings, collection):
    bid, t = spec["id"], spec["wall_t"]
    edges = _edges(spec["footprint"])
    for o in openings:
        mesh = _Mesh(bid, f"open_{o['id']}", collection)
        e = edges[o["edge"]]
        u0, u1 = o["u"], o["u"] + o["w"]
        z0 = stub.floor_base(spec, o["floor"]) + o["sill"]
        z1 = z0 + o["h"]
        f, d0, d1 = 0.07, t * 0.45, t * 0.45 + 0.08
        door = o["kind"] in ("door", "shopfront", "garage")
        e.box(mesh, "frame", u0, u0 + f, d0, d1, z0, z1)
        e.box(mesh, "frame", u1 - f, u1, d0, d1, z0, z1)
        e.box(mesh, "frame", u0 + f, u1 - f, d0, d1, z1 - f, z1)
        if not door:
            e.box(mesh, "frame", u0 + f, u1 - f, d0, d1, z0, z0 + f)
            mid = (u0 + u1) / 2
            e.box(mesh, "frame", mid - 0.025, mid + 0.025, d0, d1, z0 + f, z1 - f)
            e.box(mesh, "glass", u0 + f, mid - 0.025, d0 + 0.04, d0 + 0.05, z0 + f, z1 - f)
            e.box(mesh, "glass", mid + 0.025, u1 - f, d0 + 0.04, d0 + 0.05, z0 + f, z1 - f)
            e.box(mesh, "trim", u0 - 0.08, u1 + 0.08, -0.09, 0.0, z0 - 0.09, z0)
        e.box(mesh, "trim", u0 - 0.1, u1 + 0.1, -0.04, 0.0, z1, z1 + 0.16)
        mesh.finish()


def standin_exterior(spec, openings, collection):
    bid, t = spec["id"], spec["wall_t"]
    poly = spec["footprint"]
    edges = _edges(poly)
    inner = _offset(poly, -t)
    top = _top(spec)
    roof = spec["roof"]
    parapet = 0.0 if roof["kind"] == "hip" else roof.get("parapet_h", 0.9)
    wall_top = top + parapet
    walls = _Mesh(bid, "shell", collection)

    holes = []
    for o in openings:
        z0 = stub.floor_base(spec, o["floor"]) + o["sill"]
        holes.append((o["edge"], o["u"], o["u"] + o["w"], z0, z0 + o["h"]))
    zs = {0.0, wall_top, top}
    zs.update(stub.floor_base(spec, k) for k in range(spec["floors"]))
    for h in holes:
        zs.update((h[3], h[4]))
    zs = sorted({round(z, 4) for z in zs if z <= wall_top + 1e-6})

    for i, e in enumerate(edges):
        mine = [h for h in holes if h[0] == i]
        us = {0.0, e.length}
        for h in mine:
            us.update((h[1], h[2]))
        us = sorted(us)
        in0 = (Vector(inner[i]) - e.a).dot(e.d)
        in1 = (Vector(inner[(i + 1) % len(poly)]) - e.a).dot(e.d)

        def outer_pt(u, z):
            return e.at(u, 0.0, z)

        def inner_pt(u, z, i=i, e=e, in0=in0, in1=in1):
            if u <= 0.0:
                return (inner[i][0], inner[i][1], z)
            if u >= e.length:
                j = (i + 1) % len(poly)
                return (inner[j][0], inner[j][1], z)
            return e.at(min(max(u, in0), in1), t, z)

        def solid(a, b, mine=mine, us=us):
            if a < 0 or b < 0 or a >= len(us) - 1 or b >= len(zs) - 1:
                return False
            u, z = (us[a] + us[a + 1]) / 2, (zs[b] + zs[b + 1]) / 2
            return not any(h[1] < u < h[2] and h[3] < z < h[4] for h in mine)

        for a in range(len(us) - 1):
            for b in range(len(zs) - 1):
                if not solid(a, b):
                    continue
                u0, u1, z0, z1 = us[a], us[a + 1], zs[b], zs[b + 1]
                walls.face("wall", [outer_pt(u0, z0), outer_pt(u1, z0), outer_pt(u1, z1), outer_pt(u0, z1)])
                walls.face("wall", [inner_pt(u0, z1), inner_pt(u1, z1), inner_pt(u1, z0), inner_pt(u0, z0)])
                if a > 0 and not solid(a - 1, b):
                    walls.face("wall", [outer_pt(u0, z0), outer_pt(u0, z1), inner_pt(u0, z1), inner_pt(u0, z0)])
                if a < len(us) - 2 and not solid(a + 1, b):
                    walls.face("wall", [outer_pt(u1, z0), inner_pt(u1, z0), inner_pt(u1, z1), outer_pt(u1, z1)])
                if not solid(a, b - 1):
                    walls.face("wall", [outer_pt(u0, z0), inner_pt(u0, z0), inner_pt(u1, z0), outer_pt(u1, z0)])
                if not solid(a, b + 1):
                    walls.face("wall", [outer_pt(u0, z1), outer_pt(u1, z1), inner_pt(u1, z1), inner_pt(u0, z1)])

    def band(slot, z0, z1, out, skip=True):
        """A moulding round the building, broken at any opening it would cross."""
        ring = _offset(poly, out)
        for i, e in enumerate(edges):
            cuts = sorted((h[1], h[2]) for h in holes if h[0] == i and h[3] < z1 and h[4] > z0) if skip else []
            start = 0.0
            for cut0, cut1 in cuts + [(e.length, e.length)]:
                if cut0 - start > 0.02:
                    a = Vector(ring[i]) if start <= 0.0 else e.a + e.d * start + e.out * out
                    b = Vector(ring[(i + 1) % len(poly)]) if cut0 >= e.length else e.a + e.d * cut0 + e.out * out
                    base = [e.at(start, 0.0, 0.0), e.at(cut0, 0.0, 0.0), (b.x, b.y, 0.0), (a.x, a.y, 0.0)]
                    walls.solid(slot, [(p[0], p[1], z0) for p in base], [(p[0], p[1], z1) for p in base])
                start = max(start, cut1)

    band("wall_alt", 0.0, 0.5, 0.06)
    for k in range(1, spec["floors"]):
        z = stub.floor_base(spec, k)
        band("trim", z - 0.07, z + 0.07, 0.07)
    band("trim", top - 0.18, top + 0.12, 0.22)
    if parapet:
        band("trim", wall_top, wall_top + 0.08, 0.08, skip=False)
        c = spec["core"]
        well = [(c["x"], c["y"]), (c["x"] + c["w"], c["y"]), (c["x"] + c["w"], c["y"] + c["d"]), (c["x"], c["y"] + c["d"])]
        _slab(walls, "roof", inner, top + 0.04, top + 0.1, well)  # over the top ceiling, never in it
    else:
        eave = _offset(poly, 0.4)
        ys = [p[1] for p in poly]
        xs = [p[0] for p in poly]
        run = min(max(xs) - min(xs), max(ys) - min(ys)) * 0.32
        rise = run * math.tan(math.radians(roof.get("pitch", 32.0)))
        ridge = _offset(poly, -run)
        low = [(x, y, top) for x, y in eave]
        high = [(x, y, top + rise) for x, y in ridge]
        for i in range(len(poly)):
            j = (i + 1) % len(poly)
            walls.face("roof", [low[i], low[j], high[j], high[i]])
        _flat(walls, "roof", ridge, top + rise)
        _flat(walls, "roof", eave, top)

    pent = roof.get("penthouse")
    if roof["kind"] == "setback":
        if pent:
            foot, h = pent["footprint"], pent["h"]
        else:
            foot, h = _offset(poly, -3.0), 3.2
        _slab(walls, "wall_alt", foot, top, top + h)
        _slab(walls, "trim", _offset(foot, 0.2), top + h, top + h + 0.2)
    else:
        c = spec["core"]
        if roof["kind"] != "hip":
            walls.box("wall_alt", c["x"], c["y"], top, c["x"] + c["w"], c["y"] + c["d"], top + 2.4)
    walls.finish()

    props = _Mesh(bid, "lot", collection)
    lot = spec["lot"]
    props.box("ground", 0.0, 0.0, -0.15, lot["w"], lot["d"], 0.0)
    for x in (0.5, lot["w"] - 0.5):
        props.box("metal", x - 0.05, 0.35, 0.0, x + 0.05, 0.45, 3.4)
        props.box("metal", x - 0.18, 0.22, 3.4, x + 0.18, 0.58, 3.62)
    props.finish()
    # props go to their own group
    for obj in list(collection.objects):
        if obj.name.startswith(f"{bid}_lot_"):
            sub = next((c for c in collection.children if _role_of_collection(c.name) == "props"), None)
            if sub is None:
                sub = bpy.data.collections.new("props")
                collection.children.link(sub)
            sub.objects.link(obj)
            collection.objects.unlink(obj)


def standin_interior(spec, openings, collection):
    bid, t = spec["id"], spec["wall_t"]
    inner = _offset(spec["footprint"], -t)
    c = spec["core"]
    hole = [(c["x"], c["y"]), (c["x"] + c["w"], c["y"]), (c["x"] + c["w"], c["y"] + c["d"]), (c["x"], c["y"] + c["d"])]
    mesh = _Mesh(bid, "inside", collection)
    _slab(mesh, "floor", inner, 0.0, 0.03)
    for k in range(1, spec["floors"]):
        z = stub.floor_base(spec, k)
        _slab(mesh, "floor", inner, z - 0.22, z + 0.03, hole)
    for k in range(spec["floors"] - 1):
        z0, z1 = stub.floor_base(spec, k), stub.floor_base(spec, k + 1)
        steps = max(2, math.ceil((z1 - z0) / 0.36))
        run = (c["d"] - 2.2) / steps
        rise = (z1 - z0) / (2 * steps)
        w = c["w"] / 2 - 0.05
        for s in range(steps):
            y = c["y"] + 1.1 + s * run
            mesh.box("floor", c["x"], y, z0 + s * rise, c["x"] + w, y + run, z0 + (s + 1) * rise)
            y2 = c["y"] + c["d"] - 1.1 - (s + 1) * run
            mesh.box("floor", c["x"] + c["w"] - w, y2, z0 + (steps + s) * rise, c["x"] + c["w"], y2 + run,
                     z0 + (steps + s + 1) * rise)
        mesh.box("floor", c["x"], c["y"] + c["d"] - 1.1, z0 + steps * rise - 0.15, c["x"] + c["w"],
                 c["y"] + c["d"], z0 + steps * rise)
    mesh.finish()
    rooms = [{"id": f"r{k}", "floor": k, "polygon": [list(p) for p in inner], "kind": "open"}
             for k in range(spec["floors"])]
    links = [[f"r{k}", f"r{k + 1}", "stair"] for k in range(spec["floors"] - 1)]
    return {"rooms": rooms, "links": links}


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
