"""Unreal editor: import the baked building library (models/library) into /Game/CityLib (P287).

    tools\\unreal.ps1 -CityLib
    ... or in the Unreal slot:
    UnrealEditor-Cmd.exe unreal\\MakeAlive.uproject -run=pythonscript -script=tools/unreal/city_library.py -unattended -nop4 -nosplash -NullRHI

Every entry of models/library/library.json (lib_001 .. lib_076) becomes:
    /Game/CityLib/<id>/<id>      the drawn static mesh: all non-collision nodes of models/library/<id>.glb,
                                 merged with their transforms baked (what prep.py's joined <id>.glb is today),
                                 imported the way build_street.py imports a city building: imported material
                                 slots replaced by the dark weathered, parameterised M_Building / M_Glass (glass slots; rebuild_city_materials.py),
                                 Nanite on by default (P345; MA_CITYLIB_NANITE=0 turns it off; built by Interchange,
                                 fallback mesh kept for SM5/DX11), no extra LODs (LOD0 only), axes checked against the
                                 source glb's bounds
    /Game/CityLib/<id>/<id>_col  the unseen collision mesh: the -colonly nodes of the same glb merged, with
                                 every triangle doubled in reversed winding (prep.py's two-sided soup);
                                 collision trace flag CTF_USE_COMPLEX_AS_SIMPLE
and the data asset /Game/CityLib/CityLibrary (UMACityLibrary) gets one FMACityLibraryEntry per id with the
two mesh references, footprint, spec basics, doors, stair route, fire-escape plan/hulls/climbs, rooms,
room links, entry room and furniture placements from models/library/<id>.json (all positions in local
centimetres, see MACityLibrary.h).

The two source glbs (<id>.glb and <id>_col.glb) are written into unreal/Saved/CityLib/ first, in plain
Python, so no Blender is needed; -CityLib deletes unreal/Content/CityLib before this script runs.
MA_CITYLIB_ONLY=lib_001,lib_010 imports only those ids (a quick test).
MA_CITYLIB_NANITE=0 imports the drawn buildings with Nanite off (the pre-P345 path); the collision meshes are
always imported with Nanite off. Nanite needs SM6/D3D12 at runtime (the packaged game ships both PCD3D_SM6 and
SM5; an SM5/DX11 machine draws the fallback mesh instead). tools/P345_DrawCall_WaveOne/enable_nanite.py toggles
Nanite on the already imported meshes in the open editor (live.py).
"""
import array
import json
import math
import os
import struct
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------------------------------------- glb split
# Pure Python (no unreal, no Blender): read a models/library/<id>.glb (drawn nodes + `-colonly` collision nodes,
# the generator's export) and write two single-mesh glbs like prep.py does: the drawn mesh and the two-sided
# collision mesh. Node transforms (translation + rotation quaternion; no scale) are baked into the vertices.

_FMT = {5120: ('b', 1), 5121: ('B', 1), 5122: ('h', 2), 5123: ('H', 2), 5125: ('I', 4), 5126: ('f', 4)}
_NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def read_glb(path):
    data = Path(path).read_bytes()
    if data[:4] != b"glTF":
        raise ValueError(f"{path}: not a glb")
    doc, binary = None, b""
    off = 12
    while off + 8 <= len(data):
        n, kind = struct.unpack_from("<II", data, off)
        off += 8
        chunk = data[off:off + n]
        off += n
        if kind == 0x4E4F534A:
            doc = json.loads(chunk.decode("utf-8"))
        elif kind == 0x004E4942:
            binary = chunk
    if doc is None:
        raise ValueError(f"{path}: no JSON chunk")
    return doc, binary


def read_accessor(doc, binary, index):
    acc = doc["accessors"][index]
    bv = doc["bufferViews"][acc["bufferView"]]
    fmt, size = _FMT[acc["componentType"]]
    n = _NCOMP[acc["type"]]
    stride = bv.get("byteStride") or size * n
    start = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    count = acc["count"]
    if stride == size * n:
        return struct.unpack_from(f"<{count * n}{fmt}", binary, start)
    out = []
    for i in range(count):
        out.extend(struct.unpack_from(f"<{n}{fmt}", binary, start + i * stride))
    return tuple(out)


def quat_matrix(q):
    x, y, z, w = q
    xx, yy, zz = x * x, y * y, z * z
    xy, xz, yz = x * y, x * z, y * z
    wx, wy, wz = w * x, w * y, w * z
    return ((1.0 - 2.0 * (yy + zz), 2.0 * (xy - wz), 2.0 * (xz + wy)),
            (2.0 * (xy + wz), 1.0 - 2.0 * (xx + zz), 2.0 * (yz - wx)),
            (2.0 * (xz - wy), 2.0 * (yz + wx), 1.0 - 2.0 * (xx + yy)))


IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
ZERO = (0.0, 0.0, 0.0)


def mat_mul(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def mat_vec(m, v):
    return (m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
            m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
            m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2])


def leaf_instances(doc):
    """Every mesh node with its world rotation and translation (parent groups have no transform, but compose anyway)."""
    nodes = doc.get("nodes", [])
    out = []

    def walk(i, pr, pt):
        nd = nodes[i]
        r = quat_matrix(nd["rotation"]) if "rotation" in nd else IDENTITY
        t = tuple(nd.get("translation", (0.0, 0.0, 0.0)))
        r = mat_mul(pr, r)
        rt = mat_vec(pr, t)
        t = (pt[0] + rt[0], pt[1] + rt[1], pt[2] + rt[2])
        if "mesh" in nd:
            out.append((nd.get("name", ""), nd["mesh"], r, t))
        for c in nd.get("children", []):
            walk(c, r, t)

    for root in doc.get("scenes", [{}])[0].get("nodes", []):
        walk(root, IDENTITY, ZERO)
    return out


def _is_identity(r, t):
    return r == IDENTITY and t == ZERO


def transform_positions(pos, r, t):
    n = len(pos) // 3
    if _is_identity(r, t):
        return list(pos)
    r0, r1, r2 = r
    tx, ty, tz = t
    out = [0.0] * (3 * n)
    for i in range(n):
        x, y, z = pos[3 * i], pos[3 * i + 1], pos[3 * i + 2]
        out[3 * i] = r0[0] * x + r0[1] * y + r0[2] * z + tx
        out[3 * i + 1] = r1[0] * x + r1[1] * y + r1[2] * z + ty
        out[3 * i + 2] = r2[0] * x + r2[1] * y + r2[2] * z + tz
    return out


def transform_normals(nrm, r):
    if r == IDENTITY:
        return list(nrm)
    n = len(nrm) // 3
    r0, r1, r2 = r
    out = [0.0] * (3 * n)
    for i in range(n):
        x, y, z = nrm[3 * i], nrm[3 * i + 1], nrm[3 * i + 2]
        out[3 * i] = r0[0] * x + r0[1] * y + r0[2] * z
        out[3 * i + 1] = r1[0] * x + r1[1] * y + r1[2] * z
        out[3 * i + 2] = r2[0] * x + r2[1] * y + r2[2] * z
    return out


class GlbBuilder:
    """Collects merged primitives into one minimal glTF 2.0 binary."""

    def __init__(self):
        self.binary = bytearray()
        self.views = []
        self.accessors = []
        self.prims = []
        self.materials = []

    def _view(self, data, target):
        while len(self.binary) % 4:
            self.binary.append(0)
        offset = len(self.binary)
        self.binary.extend(data)
        self.views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(data), "target": target})
        return len(self.views) - 1

    def add_primitive(self, positions, normals, indices, material=None):
        pa = array.array("f", positions)
        lo = [math.inf, math.inf, math.inf]
        hi = [-math.inf, -math.inf, -math.inf]
        for i in range(0, len(pa), 3):
            for a in range(3):
                v = pa[i + a]
                if v < lo[a]:
                    lo[a] = v
                if v > hi[a]:
                    hi[a] = v
        pv = self._view(pa.tobytes(), 34962)
        pos_acc = len(self.accessors)
        self.accessors.append({"bufferView": pv, "componentType": 5126, "count": len(pa) // 3,
                               "type": "VEC3", "min": lo, "max": hi})
        attrs = {"POSITION": pos_acc}
        if normals and len(normals) == len(positions):
            na = array.array("f", normals)
            nv = self._view(na.tobytes(), 34962)
            attrs["NORMAL"] = len(self.accessors)
            self.accessors.append({"bufferView": nv, "componentType": 5126, "count": len(na) // 3,
                                   "type": "VEC3"})
        ia = array.array("I", indices)
        iv = self._view(ia.tobytes(), 34963)
        idx_acc = len(self.accessors)
        self.accessors.append({"bufferView": iv, "componentType": 5125, "count": len(ia), "type": "SCALAR"})
        prim = {"attributes": attrs, "indices": idx_acc}
        if material is not None:
            prim["material"] = material
        self.prims.append(prim)
        return lo, hi

    def write(self, path, mesh_name):
        doc = {
            "asset": {"version": "2.0", "generator": "Make Alive tools/unreal/city_library.py"},
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            "nodes": [{"name": mesh_name, "mesh": 0}],
            "meshes": [{"name": mesh_name, "primitives": self.prims}],
        }
        if self.materials:
            doc["materials"] = self.materials
        if self.accessors:
            doc["accessors"] = self.accessors
            doc["bufferViews"] = self.views
            doc["buffers"] = [{"byteLength": len(self.binary)}]
        js = json.dumps(doc, separators=(",", ":")).encode("utf-8")
        js += b" " * ((4 - len(js) % 4) % 4)
        binary = bytes(self.binary) + b"\0" * ((4 - len(self.binary) % 4) % 4)
        total = 12 + 8 + len(js) + (8 + len(binary) if binary else 0)
        out = bytearray(struct.pack("<4sII", b"glTF", 2, total))
        out += struct.pack("<II", len(js), 0x4E4F534A) + js
        if binary:
            out += struct.pack("<II", len(binary), 0x004E4942) + binary
        Path(path).write_bytes(out)


def split_building(source, drawn_path, col_path):
    """models/library/<id>.glb -> drawn <id>.glb and two-sided <id>_col.glb. Returns stats + Unreal bounds."""
    doc, binary = read_glb(source)
    drawn = []
    collision = []
    for name, mesh_idx, r, t in leaf_instances(doc):
        for prim in doc["meshes"][mesh_idx]["primitives"]:
            attrs = prim["attributes"]
            pos = read_accessor(doc, binary, attrs["POSITION"])
            nrm = read_accessor(doc, binary, attrs["NORMAL"]) if "NORMAL" in attrs else None
            if "indices" in prim:
                idx = read_accessor(doc, binary, prim["indices"])
            else:
                idx = tuple(range(len(pos) // 3))
            item = (transform_positions(pos, r, t), transform_normals(nrm, r) if nrm else None, idx)
            if "-colonly" in name:
                collision.append(item)
            else:
                drawn.append((prim.get("material"), item))

    # Drawn: one merged primitive per source material, materials kept in source order so the imported slot
    # names (glass, wall, ...) are the same prep.py + build_street.py see.
    used = sorted({m for m, _ in drawn if m is not None})
    new_index = {old: i for i, old in enumerate(used)}
    builder = GlbBuilder()
    builder.materials = [dict(doc["materials"][i]) for i in used]
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    tri_drawn = 0
    groups = [(m, [item for mm, item in drawn if mm == m]) for m in used]
    if any(m is None for m, _ in drawn):
        groups.append((None, [item for mm, item in drawn if mm is None]))
    for old_m, items in groups:
        positions, normals, indices = array.array("f"), array.array("f"), array.array("I")
        base = 0
        for pos, nrm, idx in items:
            if not pos:
                continue
            positions.extend(pos)
            if nrm:
                normals.extend(nrm)
            indices.extend(i + base for i in idx)
            base += len(pos) // 3
        tri_drawn += len(indices) // 3
        plo, phi = builder.add_primitive(positions, normals, indices,
                                         material=new_index.get(old_m) if old_m is not None else None)
        for a in range(3):
            lo[a] = min(lo[a], plo[a])
            hi[a] = max(hi[a], phi[a])
    builder.write(drawn_path, Path(source).stem)

    # Collision: every -colonly triangle twice, the second reversed (prep.py's two-sided soup).
    tri_col = 0
    cbuilder = GlbBuilder()
    if collision:
        positions, normals, indices = array.array("f"), array.array("f"), array.array("I")
        base = 0
        for pos, nrm, idx in collision:
            if not pos:
                continue
            positions.extend(pos)
            if nrm:
                normals.extend(nrm)
            indices.extend(i + base for i in idx)
            base += len(pos) // 3
        tri_col = len(indices) // 3
        doubled = array.array("I", indices)
        for t in range(0, len(indices), 3):
            doubled.extend((indices[t], indices[t + 2], indices[t + 1]))
        cbuilder.add_primitive(positions, normals, doubled)
    cbuilder.write(col_path, Path(source).stem + "_col")

    # Source glb bounds (glTF x, y up, z = -lot y, metres) -> Unreal local cm (x, z, y) * 100.
    bounds = {"min": [lo[0] * 100.0, lo[2] * 100.0, lo[1] * 100.0],
              "max": [hi[0] * 100.0, hi[2] * 100.0, hi[1] * 100.0]} if lo[0] != math.inf else None
    return {"drawn_triangles": tri_drawn, "collision_triangles": tri_col, "bounds": bounds,
            "drawn_primitives": len(builder.prims), "collision_primitives": len(cbuilder.prims)}


# ---------------------------------------------------------------------------------------------------------- unreal
def python_main():
    import unreal

    ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).parent
    LIBRARY_DIR = ROOT / "models/library"
    SCRATCH = ROOT / "unreal/Saved/CityLib"
    PKG = "/Game/CityLib"
    SCRATCH.mkdir(parents=True, exist_ok=True)
    t_start = time.perf_counter()

    tools = unreal.AssetToolsHelpers.get_asset_tools()
    assets = unreal.EditorAssetLibrary

    def log(msg):
        unreal.log("CITYLIB " + msg)

    def setp(obj, cpp, value):
        """set_editor_property under Unreal's Python snake_case spelling."""
        names = []
        base = cpp[1:] if len(cpp) > 1 and cpp[0] == "b" and cpp[1].isupper() else None
        for b in ([base] if base else []) + [cpp]:
            n = "".join(("_" + c.lower()) if c.isupper() else c for c in b).lstrip("_")
            names.append(n)
        last = None
        for n in names:
            try:
                obj.set_editor_property(n, value)
                return n
            except Exception as err:
                last = err
        raise RuntimeError(f"cannot set {cpp} on {obj}: {last}")

    def soft_text(v):
        if v is None:
            return ""
        for fn in ("get_path_name",):
            if hasattr(v, fn):
                try:
                    s = getattr(v, fn)()
                    if s and s != "None":
                        return s
                except Exception:
                    pass
        try:
            if v.is_null():
                return ""
        except Exception:
            pass
        s = str(v)
        return "" if s in ("", "None") or 'asset_path_name: "None"' in s else s

    def getp(obj, cpp):
        names = []
        base = cpp[1:] if len(cpp) > 1 and cpp[0] == "b" and cpp[1].isupper() else None
        for b in ([base] if base else []) + [cpp]:
            names.append("".join(("_" + c.lower()) if c.isupper() else c for c in b).lstrip("_"))
        last = None
        for n in names:
            try:
                return obj.get_editor_property(n)
            except Exception as err:
                last = err
        raise RuntimeError(f"cannot read {cpp}: {last}")

    def set_soft_object(obj, cpp, path):
        loaded = assets.load_asset(path) if assets.does_asset_exist(path) else None
        candidates = ([loaded] if loaded is not None else []) + [unreal.SoftObjectPath(path)]
        last = None
        for cand in candidates:
            try:
                setp(obj, cpp, cand)
                if soft_text(getp(obj, cpp)):
                    return
            except Exception as err:
                last = err
        raise RuntimeError(f"{path}: could not store soft object ({last})")

    def city_materials():
        """Pass 2B: M_Building / M_Glass come from rebuild_city_materials.py (the same graphs the standalone
        `live.py run tools\\unreal\\rebuild_city_materials.py` rebuilds in place): BaseColor / Roughness / Metallic /
        GrimeStrength / GroundZ parameters, procedural world-space weathering, UsedWithInstancedStaticMeshes. The
        runtime city (City/Runtime/MACityStreetFurniture.cpp) gives every building its own dynamic instance. An
        existing material that is not this version (the old parameterless grey, or the first parameterised one) is
        rebuilt in place."""
        import importlib.util
        spec = importlib.util.spec_from_file_location("rebuild_city_materials", HERE / "rebuild_city_materials.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        made = mod.build_all(unreal, PKG, log=log, force=False)
        return made["M_Building"], made["M_Glass"]

    NANITE = os.environ.get("MA_CITYLIB_NANITE", "1").strip().lower() not in ("0", "false", "off", "no")

    def import_pipeline(nanite):
        """The Interchange pipeline for our glbs: the default generic assets pipeline (loaded from the engine
        plugin, edited in memory only) with Nanite as asked (P345: built on import for the drawn building;
        the _col collision mesh is always imported with it off, in a second pass), no Lumen mesh cards and no
        distance field (both are minutes per large building and the game starts without Lumen; the baked
        map's buildings have them, the runtime library does not) and no fallback convex collision (the
        separate _col mesh is the collision).
        P305: also no normal/tangent recompute. Our glbs have no UVs and the grey materials no normal maps,
        but the defaults recompute with MikkTSpace on the UV-less triangles anyway, which is pathologically
        slow (a 5.7k-triangle building: 79 s with it, 1.2 s without; lib_001's build alone took 9.4 min on
        12-15 under load and its save then waited ~8 min more). The glbs' own normals are kept. LOD0 only."""
        assets_pipe = unreal.load_asset("/Interchange/Pipelines/DefaultGLTFAssetsPipeline.DefaultGLTFAssetsPipeline")
        if assets_pipe is None:
            raise RuntimeError("cannot load the default glTF Interchange assets pipeline")
        common = getp(assets_pipe, "CommonMeshesProperties")  # on the assets pipeline, not the mesh one
        setp(common, "bRecomputeNormals", False)
        setp(common, "bRecomputeTangents", False)
        setp(common, "bUseMikkTSpace", False)
        setp(common, "bImportLods", False)
        mesh_pipe = getp(assets_pipe, "MeshPipeline")
        setp(mesh_pipe, "bBuildNanite", bool(nanite))
        setp(mesh_pipe, "NaniteTriangleThreshold", 0)
        setp(mesh_pipe, "MaxLumenMeshCards", 0)
        setp(mesh_pipe, "DistanceFieldResolutionScale", 0.0)
        setp(mesh_pipe, "bCollision", False)
        setp(mesh_pipe, "bGenerateLightmapUVs", False)
        setp(mesh_pipe, "bBuildReversedIndexBuffer", False)
        setp(assets_pipe, "bSceneNameSubFolder", False)
        setp(assets_pipe, "bAssetTypeSubFolders", False)
        override = unreal.InterchangePipelineStackOverride()
        override.add_pipeline(assets_pipe)
        return override

    pipe_override = import_pipeline(NANITE)

    def import_one(glb_path, eid, expected):
        """Import into /Game/CityLib/_Import/<expected> and move the static mesh to /Game/CityLib/<eid>/<expected>
        (the import_vehicles.py way: Interchange otherwise gives <dest>/<name>/StaticMeshes/<name>). The
        importer's own material instances stay in _Import until the script ends, then the folder goes."""
        scratch = f"{PKG}/_Import/{expected}"
        final = f"{PKG}/{eid}/{expected}"
        if assets.does_directory_exist(scratch):
            assets.delete_directory(scratch)
        task = unreal.AssetImportTask()
        task.filename = str(glb_path)
        task.destination_path = scratch
        task.automated = True
        task.replace_existing = True
        task.save = False
        task.options = pipe_override
        tools.import_asset_tasks([task])
        found = [assets.load_asset(p.split(".")[0]) for p in assets.list_assets(scratch, recursive=True)]
        meshes = [a for a in found if isinstance(a, unreal.StaticMesh)]
        if len(meshes) != 1:
            raise RuntimeError(f"{expected}: expected one static mesh in {scratch}, got {len(meshes)}")
        mesh = meshes[0]
        if hasattr(assets, "make_directory"):
            assets.make_directory(f"{PKG}/{eid}")
        if not assets.rename_loaded_asset(mesh, final):
            raise RuntimeError(f"cannot move {expected} to {final}")
        return mesh

    library_doc = json.loads((LIBRARY_DIR / "library.json").read_text(encoding="utf-8"))
    entries_doc = library_doc["entries"]
    only = [x.strip() for x in os.environ.get("MA_CITYLIB_ONLY", "").split(",") if x.strip()]
    if only:
        entries_doc = [e for e in entries_doc if e["id"] in only]
    ids = [e["id"] for e in entries_doc]

    # 1. Split every source glb into scratch drawn + _col glbs (pure Python).
    t_split = time.perf_counter()
    splits = {}
    for eid in ids:
        stats = split_building(LIBRARY_DIR / f"{eid}.glb", SCRATCH / f"{eid}.glb", SCRATCH / f"{eid}_col.glb")
        splits[eid] = stats
    log(f"split {len(ids)} glbs in {time.perf_counter() - t_split:.1f} s "
        f"({sum(s['drawn_triangles'] for s in splits.values())} drawn, "
        f"{sum(s['collision_triangles'] for s in splits.values())} collision triangles)")

    # 2. Import each pair into /Game/CityLib/<id>/<id> and <id>_col, same settings as build_street.py.
    t_import = time.perf_counter()
    building_grey, glass_grey = city_materials()
    t_meshes = time.perf_counter()
    nanite_on = 0
    # Pass 1, drawn meshes: Nanite as NANITE asks (Interchange builds it; P345), materials, bounds.
    for eid in ids:
        drawn = import_one(SCRATCH / f"{eid}.glb", eid, eid)
        want = splits[eid]["bounds"]
        box = drawn.get_bounding_box()
        for axis in ("x", "y", "z"):
            got = (getattr(box.min, axis), getattr(box.max, axis))
            exp = (want["min"]["xyz".index(axis)], want["max"]["xyz".index(axis)])
            if abs(got[0] - exp[0]) > 5 or abs(got[1] - exp[1]) > 5:
                raise RuntimeError(f"{eid}: bounds {axis} {got} but expected {exp}: import axes differ")
        slots = list(drawn.get_editor_property("static_materials"))
        glass = 0
        for slot in slots:
            name = str(slot.get_editor_property("imported_material_slot_name")).lower()
            if "glass" in name:
                glass += 1
            slot.set_editor_property("material_interface", glass_grey if "glass" in name else building_grey)
        drawn.set_editor_property("static_materials", slots)
        ns = drawn.get_editor_property("nanite_settings")
        built = bool(ns.get_editor_property("enabled"))
        if built:
            nanite_on += 1
        elif NANITE:
            log(f"WARN {eid}: Nanite asked but the imported mesh came back with nanite_settings.enabled=False; "
                f"run tools/P345_DrawCall_WaveOne/enable_nanite.py in the editor")
        assets.save_loaded_asset(drawn)
        log(f"{eid}: drawn {splits[eid]['drawn_triangles']} tris ({len(slots)} slots, {glass} glass, "
            f"nanite={built}), bounds ok")
    if NANITE and nanite_on != len(ids):
        log(f"WARN Nanite built on {nanite_on} of {len(ids)} drawn meshes")

    # Pass 2, collision meshes: the same pipeline with Nanite forced off, always.
    pipe_override = import_pipeline(False)
    for eid in ids:
        col = import_one(SCRATCH / f"{eid}_col.glb", eid, eid + "_col")
        body = col.get_editor_property("body_setup")
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        if col.get_editor_property("nanite_settings").get_editor_property("enabled"):
            raise RuntimeError(f"{eid}_col: collision mesh imported with Nanite on")
        assets.save_loaded_asset(col)
        log(f"{eid}: collision {splits[eid]['collision_triangles']} tris x2, nanite=False")
    if assets.does_directory_exist(f"{PKG}/_Import"):
        assets.delete_directory(f"{PKG}/_Import")
    t_import_done = time.perf_counter()
    log(f"imported {len(ids)} buildings (drawn + _col) in {time.perf_counter() - t_import:.1f} s "
        f"({t_meshes - t_import:.1f} s materials)")

    # 3. The data asset /Game/CityLib/CityLibrary from the sidecars (local Unreal cm, see MACityLibrary.h).
    t_asset = time.perf_counter()
    lib = assets.load_asset(f"{PKG}/CityLibrary") if assets.does_asset_exist(f"{PKG}/CityLibrary") else None
    if lib is None:
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", unreal.MACityLibrary)
        lib = tools.create_asset("CityLibrary", PKG, unreal.MACityLibrary, factory)
    if lib is None or not isinstance(lib, unreal.MACityLibrary):
        raise RuntimeError("could not create /Game/CityLib/CityLibrary")
    setp(lib, "Version", 1)
    setp(lib, "Generator", str(library_doc.get("generator", "tools/P242_City_WaveFour/buildings/library.py")))

    def lm(pts, up=0.0):
        """Lot-space (x, y, z_up) metres -> local Unreal cm (x, -y, z_up) * 100 (+ up)."""
        return unreal.Vector(float(pts[0]) * 100.0, -float(pts[1]) * 100.0, float(pts[2]) * 100.0 + up)

    counts = {"doors": 0, "rooms": 0, "links": 0, "furniture": 0, "climbs": 0, "fire_escapes": 0,
              "fe_hulls": 0, "stairs": 0}
    out_entries = []
    for rec in entries_doc:
        eid = rec["id"]
        side = json.loads((LIBRARY_DIR / f"{eid}.json").read_text(encoding="utf-8"))
        spec = side["spec"]
        entry = unreal.MACityLibraryEntry()
        setp(entry, "BuildingId", eid)
        set_soft_object(entry, "Mesh", f"{PKG}/{eid}/{eid}")
        set_soft_object(entry, "CollisionMesh", f"{PKG}/{eid}/{eid}_col")
        fp = [unreal.Vector2D(float(x) * 100.0, -float(y) * 100.0) for x, y in spec["footprint"]]
        setp(entry, "Footprint", fp)
        setp(entry, "Use", str(rec.get("use", spec.get("use", ""))))
        setp(entry, "Sector", str(rec.get("style", spec.get("sector", ""))))
        setp(entry, "Program", "" if rec.get("program") in (None, "none") else str(rec["program"]))
        setp(entry, "Shape", str(rec.get("shape", spec.get("shape", ""))))
        setp(entry, "Floors", int(spec.get("floors", 0)))
        setp(entry, "HeightM", float(rec.get("height", 0.0)))
        setp(entry, "FloorHeightM", float(spec.get("floor_h", 0.0)))
        setp(entry, "GroundHeightM", float(spec.get("ground_h", 0.0)))
        setp(entry, "FootprintWidthM", float(rec.get("footprint", [0.0, 0.0])[0]))
        setp(entry, "FootprintDepthM", float(rec.get("footprint", [0.0, 0.0])[1]))

        doors = []
        for d in side["collision"].get("doors") or []:
            o = unreal.MACityLibraryDoor()
            setp(o, "Id", str(d.get("id", "")))
            setp(o, "Kind", str(d.get("kind", "")))
            setp(o, "Where", str(d.get("where", "")))
            setp(o, "Level", -1 if d.get("level") is None else int(d["level"]))
            p = lm(d["p"])
            setp(o, "Position", p)
            setp(o, "Along", unreal.Vector2D(float(d["d"][0]), -float(d["d"][1])))
            setp(o, "Normal", unreal.Vector2D(float(d["n"][0]), -float(d["n"][1])))
            setp(o, "Width", float(d.get("w", 0.0)) * 100.0)
            setp(o, "Height", float(d.get("h", 0.0)) * 100.0)
            setp(o, "Depth", float(d.get("depth", 0.0)) * 100.0)
            doors.append(o)
        setp(entry, "Doors", doors)
        counts["doors"] += len(doors)

        route_doc = side["stairs"].get("route")
        route = unreal.MACityLibraryRoute()
        if route_doc:
            setp(entry, "HasStairRoute", True)
            setp(route, "Points", [lm(p) for p in route_doc.get("points") or []])
            setp(route, "RoofZ", float(route_doc.get("roof", 0.0)) * 100.0)
            counts["stairs"] += 1
        else:
            setp(entry, "HasStairRoute", False)
        setp(entry, "StairRoute", route)

        fe = side["fire_escape"]
        climbs = []
        for line in fe.get("climbs") or []:
            c = unreal.MACityLibraryRoute()
            setp(c, "Points", [lm(p) for p in line])
            setp(c, "RoofZ", 0.0)
            climbs.append(c)
        setp(entry, "FireEscapeClimbs", climbs)
        counts["climbs"] += len(climbs)

        plans = []
        for pl in fe.get("plan") or []:
            f = unreal.MACityLibraryFireEscape()
            setp(f, "Edge", int(pl.get("edge", -1)))
            setp(f, "U0", float(pl.get("u0", 0.0)))
            setp(f, "U1", float(pl.get("u1", 0.0)))
            setp(f, "Depth", float(pl.get("depth", 0.0)))
            setp(f, "StairWidth", float(pl.get("stair_w", 0.0)))
            setp(f, "Run", float(pl.get("run", 0.0)))
            setp(f, "Levels", [float(v) for v in pl.get("levels") or []])
            plans.append(f)
        setp(entry, "FireEscapes", plans)
        counts["fire_escapes"] += len(plans)

        hulls = []
        for h in fe.get("hulls") or []:
            o = unreal.MACityLibraryHull()
            setp(o, "Group", "fire_escape")
            setp(o, "Kind", str(h.get("kind", "")))
            setp(o, "Level", int(h.get("level", 0)))
            setp(o, "Walk", False)
            setp(o, "Verts", [unreal.Vector(float(v[0]), float(v[1]), float(v[2])) for v in h.get("verts") or []])
            hulls.append(o)
        setp(entry, "FireEscapeHulls", hulls)
        counts["fe_hulls"] += len(hulls)

        rooms_doc = side.get("rooms") or {}
        rooms = []
        for r in rooms_doc.get("rooms") or []:
            o = unreal.MACityLibraryRoom()
            setp(o, "Id", str(r.get("id", "")))
            setp(o, "Floor", int(r.get("floor", 0)))
            setp(o, "Kind", str(r.get("kind", "")))
            setp(o, "Unit", "" if r.get("unit") is None else str(r["unit"]))
            setp(o, "Area", float(r.get("area", 0.0)))
            setp(o, "Polygon", [unreal.Vector2D(float(x) * 100.0, -float(y) * 100.0)
                                for x, y in r.get("polygon") or []])
            rooms.append(o)
        setp(entry, "Rooms", rooms)
        counts["rooms"] += len(rooms)

        links = []
        for ln in rooms_doc.get("links") or []:
            o = unreal.MACityLibraryRoomLink()
            setp(o, "A", str(ln[0]))
            setp(o, "B", str(ln[1]))
            setp(o, "Kind", str(ln[2]) if len(ln) > 2 else "")
            links.append(o)
        setp(entry, "RoomLinks", links)
        counts["links"] += len(links)
        setp(entry, "EntryRoom", "" if rooms_doc.get("entry") is None else str(rooms_doc.get("entry")))

        furniture = []
        for it in side.get("furniture") or []:
            o = unreal.MACityLibraryFurniture()
            setp(o, "Model", str(it.get("model", "")))
            setp(o, "Room", "" if it.get("room") is None else str(it["room"]))
            setp(o, "Loot", "" if it.get("loot") is None else str(it["loot"]))
            at = it["at"]  # city axes, Y up, metres: (x, 0.42 + floor_z, -lot_y) -> subtract the 0.42 floor_y
            setp(o, "At", unreal.Vector(float(at[0]) * 100.0, float(at[2]) * 100.0,
                                         (float(at[1]) - 0.42) * 100.0))
            setp(o, "Yaw", float(it.get("yaw", 0.0)))
            furniture.append(o)
        setp(entry, "Furniture", furniture)
        counts["furniture"] += len(furniture)
        out_entries.append(entry)

    setp(lib, "Entries", out_entries)
    assets.save_loaded_asset(lib)
    t_end = time.perf_counter()
    log(f"data asset {PKG}/CityLibrary: {len(out_entries)} entries, {counts['doors']} doors, "
        f"{counts['stairs']} stair routes, {counts['climbs']} fire-escape climbs ({counts['fire_escapes']} "
        f"plans, {counts['fe_hulls']} hulls), {counts['rooms']} rooms ({counts['links']} links), "
        f"{counts['furniture']} furniture; {t_end - t_asset:.1f} s")
    # Read the saved asset back and check what landed.
    check = unreal.load_asset(f"{PKG}/CityLibrary")
    check_entries = list(check.get_editor_property("entries")) if isinstance(check, unreal.MACityLibrary) else []
    if len(check_entries) != len(out_entries):
        raise RuntimeError(f"CityLibrary read back {len(check_entries)} entries, expected {len(out_entries)}")
    missing = [eid for eid in ids
               if not assets.does_asset_exist(f"{PKG}/{eid}/{eid}") or not assets.does_asset_exist(f"{PKG}/{eid}/{eid}_col")]
    if missing:
        raise RuntimeError(f"missing /Game/CityLib meshes after import: {missing[:5]}")
    first = check_entries[0]
    log(f"verify: read back {len(check_entries)} entries, {len(missing)} missing meshes; "
        f"first {getp(first, 'BuildingId')} mesh='{soft_text(getp(first, 'Mesh'))}' "
        f"col='{soft_text(getp(first, 'CollisionMesh'))}' "
        f"doors={len(list(getp(first, 'Doors')))} rooms={len(list(getp(first, 'Rooms')))} "
        f"furniture={len(list(getp(first, 'Furniture')))}")
    log(f"built: {len(out_entries)} library buildings in {t_end - t_start:.1f} s "
        f"(split {t_meshes - t_split:.1f} s, import {t_import_done - t_meshes:.1f} s, "
        f"asset {t_end - t_asset:.1f} s)")


if __name__ == "__main__":
    if "--split-only" in sys.argv:
        root = HERE.parent.parent
        args = [a for a in sys.argv[1:] if a != "--split-only"]
        out_dir = root / "unreal/Saved/CityLib"
        out_dir.mkdir(parents=True, exist_ok=True)
        only = [a for a in args if not a.startswith("--out=")]
        out_dir = Path(next((a[6:] for a in args if a.startswith("--out=")), out_dir))
        out_dir.mkdir(parents=True, exist_ok=True)
        ids = only or [e["id"] for e in json.loads((root / "models/library/library.json").read_text(encoding="utf-8"))["entries"]]
        t0 = time.perf_counter()
        for eid in ids:
            stats = split_building(root / f"models/library/{eid}.glb", out_dir / f"{eid}.glb", out_dir / f"{eid}_col.glb")
            print(f"SPLIT {eid}: {stats}")
        print(f"SPLIT done: {len(ids)} in {time.perf_counter() - t0:.1f} s -> {out_dir}")
    else:
        python_main()
