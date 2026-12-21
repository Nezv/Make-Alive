"""P047 W2: bakes the slow walker's gore meshes from its own rig (Blender 5.3, run headless).

python tools/night/turn.py -- <blender.exe> -b work/gated/slow_walkers/SlowWalker.blend \
    --python tools/P047_Dismember_WaveTwo/bake_gore.py -- work/gated/dismember/bake

Every mesh is skinned to the same armature and exported with the same FBX settings as SK_SlowWalker
(tools/P321_ZombieMotion_WaveOne/motion.py), so Unreal puts them on the same USkeleton and the same physics asset:

  SK_GorePiece_<Cut>.fbx  the cut-off part: the limb's own vertices beyond the cut plane (exact, by skin weight), its skin
                          edge made jagged, and an irregular bloody cap (black-red rim, red flesh, a pale bone core).
  SK_GoreStump_<Cut>.fbx  the body-side cap, skinned 100 % to the cut bone (it follows the body with leader pose).
  SM_GoreChunk_<n>.fbx    head-explosion chunks; SM_GoreDrop.fbx: a blood droplet.
  cuts.json               the cut planes, and for each segment of the limb's chain (cut -> next joint -> end -> tip) the
                          radius that holds every limb vertex beyond the plane; the runtime cut material uses these radii.

Cuts: mid upper arm (upperarm -> lowerarm), mid thigh (thigh -> calf), mid neck (neck_01 -> head). The plane passes through
the middle of the bone, its normal along the bone. Units are the scene's (scale_length 0.01: one unit = one centimetre).
"""
import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
out = Path(argv[0] if argv else "work/gated/dismember/bake").resolve()
out.mkdir(parents=True, exist_ok=True)

rig = bpy.data.objects["Armature"]
body = bpy.data.objects["Walker_Play"]
scene = bpy.context.scene
rig.animation_data_clear()
for pb in rig.pose.bones:
    pb.matrix_basis.identity()
bpy.context.view_layer.update()

bones = rig.data.bones
to_local = body.matrix_world.inverted() @ rig.matrix_world


def head(name):
    return to_local @ bones[name].head_local


def subtree(root):
    names = {root}
    grew = True
    while grew:
        grew = False
        for b in bones:
            if b.parent and b.parent.name in names and b.name not in names:
                names.add(b.name)
                grew = True
    return names


def chain(cut):
    """The runtime's chain (MAZombieDismemberComponent::BuildCutSpecs): A cut point, B next joint, C end, D tip."""
    bone, joint, end, tip = cut["bone"], cut["joint"], cut["end"], cut["tip"]
    a, b = head(bone), head(joint)
    n = (b - a).normalized()
    p0 = (a + b) * 0.5
    if cut["name"] == "Neck":
        c = b + n * 12.0
        d = b + n * 26.0
    else:
        c = head(end)
        t = head(tip)
        d = t + (t - head(cut["tip_parent"])).normalized() * cut["tip_extra"]
    return p0, n, b, c, d


CUTS = [
    {"name": "ArmL", "bone": "upperarm_l", "joint": "lowerarm_l", "end": "hand_l", "tip": "middle_03_l", "tip_parent": "middle_02_l", "tip_extra": 3.0},
    {"name": "ArmR", "bone": "upperarm_r", "joint": "lowerarm_r", "end": "hand_r", "tip": "middle_03_r", "tip_parent": "middle_02_r", "tip_extra": 3.0},
    {"name": "LegL", "bone": "thigh_l", "joint": "calf_l", "end": "foot_l", "tip": "ball_l", "tip_parent": "foot_l", "tip_extra": 9.0},
    {"name": "LegR", "bone": "thigh_r", "joint": "calf_r", "end": "foot_r", "tip": "ball_r", "tip_parent": "foot_r", "tip_extra": 9.0},
    {"name": "Neck", "bone": "neck_01", "joint": "head", "end": "head", "tip": "head", "tip_parent": "head", "tip_extra": 0.0},
]

SKIN_MATS = [s.material for s in body.material_slots]
gore_mat = bpy.data.materials.get("Gore") or bpy.data.materials.new("Gore")
group_names = [g.name for g in body.vertex_groups]


def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (p - (a + ab * t)).length


def limb_weight(dv, limb_idx):
    total = sum(w for w in dv.values())
    if total <= 0.0:
        return 0.0
    return sum(w for g, w in dv.items() if g in limb_idx) / total


def color_layer(bm):
    layer = bm.loops.layers.float_color.get("Col")
    return layer if layer else bm.loops.layers.float_color.new("Col")


RIM = (0.035, 0.002, 0.002, 1.0)
DARK = (0.16, 0.010, 0.008, 1.0)
FLESH = (0.30, 0.028, 0.022, 1.0)
BONE = (0.52, 0.45, 0.36, 1.0)
MARROW = (0.70, 0.64, 0.54, 1.0)


def jitter(c, rng, lo=0.65, hi=1.0):
    k = rng.uniform(lo, hi)
    return (c[0] * k, c[1] * k, c[2] * k, 1.0)


def boundary_loops(bm, p0, n, eps=0.05):
    """Closed (or open) chains of boundary edges that lie on the cut plane."""
    edges = [e for e in bm.edges if e.is_boundary and all(abs((v.co - p0).dot(n)) < eps for v in e.verts)]
    adj = {}
    for e in edges:
        a, b = e.verts
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    seen, loops = set(), []
    for start in adj:
        if start in seen:
            continue
        loop, prev, cur = [start], None, start
        seen.add(start)
        while True:
            nxt = [v for v in adj[cur] if v is not prev and v not in seen]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
            loop.append(cur)
            seen.add(cur)
        loops.append(loop)
    return loops


def loop_area(points, n):
    c = sum(points, Vector()) / len(points)
    area = Vector()
    for i, p in enumerate(points):
        q = points[(i + 1) % len(points)]
        area += (p - c).cross(q - c)
    return abs(area.dot(n)) * 0.5, c


def build_cap(bm, rim_verts, centre, cap_n, rng, mat_index, col, bone_core, deform, group_index):
    """Rings from the rim inwards, bulged along cap_n, coloured rim -> flesh -> bone; faces wound to face cap_n."""
    rings = [(0.80, (0.3, 1.1), DARK), (0.52, (0.5, 1.5), FLESH), (0.24, (0.9, 1.4), BONE if bone_core else FLESH)]
    rows = [rim_verts]
    for t, (lo, hi), _c in rings:
        row = []
        for v in rim_verts:
            off = (v.co - centre) * t
            side = off.cross(cap_n).normalized() * rng.uniform(-0.35, 0.35)
            nv = bm.verts.new(centre + off + side + cap_n * rng.uniform(lo, hi))
            if deform is not None:
                nv[deform][group_index] = 1.0
            row.append(nv)
        rows.append(row)
    tip = bm.verts.new(centre + cap_n * (2.0 if bone_core else 1.4))
    if deform is not None:
        tip[deform][group_index] = 1.0
    colors = [RIM] + [c for _t, _r, c in rings]
    faces = []
    count = len(rim_verts)
    closed = count > 2
    for r in range(len(rows) - 1):
        for i in range(count if closed else count - 1):
            j = (i + 1) % count
            quad = [rows[r][i], rows[r][j], rows[r + 1][j], rows[r + 1][i]]
            faces.append((bm.faces.new(quad), [colors[r], colors[r], colors[r + 1], colors[r + 1]]))
    for i in range(count if closed else count - 1):
        j = (i + 1) % count
        tri = [rows[-1][i], rows[-1][j], tip]
        faces.append((bm.faces.new(tri), [colors[-1], colors[-1], MARROW if bone_core else FLESH]))
    for f, cs in faces:
        f.material_index = mat_index
        f.smooth = True
        for loop, c in zip(f.loops, cs):
            loop[col] = jitter(c, rng)
    # Wind every cap face towards cap_n.
    for f, _cs in faces:
        f.normal_update()
        if f.normal.dot(cap_n) < 0:
            f.normal_flip()
    return [f for f, _ in faces]


def new_object(name, mesh):
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    obj.parent = rig
    obj.matrix_world = body.matrix_world.copy()
    for g in group_names:
        obj.vertex_groups.new(name=g)
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = rig
    return obj


def export_skeletal(obj, path):
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False,
                             bake_anim=False, use_armature_deform_only=True, axis_forward="-Z", axis_up="Y", apply_unit_scale=True,
                             apply_scale_options="FBX_SCALE_UNITS", path_mode="STRIP", colors_type="LINEAR")


def export_static(obj, path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, object_types={"MESH"}, add_leaf_bones=False, bake_anim=False,
                             axis_forward="-Z", axis_up="Y", apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS",
                             path_mode="STRIP", colors_type="LINEAR")


# The body's vertices (bind pose, the body object's space) and their weights, once.
verts = []
for v in body.data.vertices:
    verts.append((v.co.copy(), {g.group: g.weight for g in v.groups if g.weight > 0.0}))

report = {"units": "cm, Blender body space", "cuts": {}}
for cut in CUTS:
    rng = random.Random(sum(map(ord, cut["name"])))
    p0, n, b, c, d = chain(cut)
    limb_names = subtree(cut["bone"])
    limb_idx = {group_names.index(x) for x in limb_names if x in group_names}
    cut_group = group_names.index(cut["bone"])

    # ---- radii for the runtime mask: every limb vertex beyond the plane, assigned to its nearest segment ----
    segs = [(p0, b), (b, c), (c, d)]
    need = [0.0, 0.0, 0.0]
    limb_beyond, body_beyond = [], []
    for co, dv in verts:
        if (co - p0).dot(n) <= 0.0:
            continue
        (limb_beyond if limb_weight(dv, limb_idx) >= 0.5 else body_beyond).append(co)
    for co in limb_beyond:
        ds = [seg_dist(co, a, e) for a, e in segs]
        k = min(range(3), key=lambda i: ds[i])
        need[k] = max(need[k], ds[k])
    radii = [r + 1.0 for r in need]
    taken = sum(1 for co in body_beyond if any(seg_dist(co, a, e) < r for (a, e), r in zip(segs, radii)))

    # ---- the piece: duplicate, bisect, keep the limb's side by weight, cap the hole ----
    piece_mesh = body.data.copy()
    piece_mesh.name = "SK_GorePiece_" + cut["name"]
    bm = bmesh.new()
    bm.from_mesh(piece_mesh)
    deform = bm.verts.layers.deform.verify()
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, dist=0.001, plane_co=p0, plane_no=n, clear_inner=True)
    dead = [f for f in bm.faces if sum(limb_weight(dict(v[deform]), limb_idx) for v in f.verts) / len(f.verts) < 0.5]
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    # Only the limb's bones move the piece (the rest of its skeleton stays where it was spawned).
    for v in bm.verts:
        dv = v[deform]
        keep = {g: w for g, w in dv.items() if g in limb_idx}
        total = sum(keep.values())
        for g in list(dv.keys()):
            del dv[g]
        if total <= 0.0:
            dv[cut_group] = 1.0
        else:
            for g, w in keep.items():
                dv[g] = w / total

    loops = boundary_loops(bm, p0, n)
    loops = [lp for lp in loops if len(lp) >= 3]
    if not loops:
        raise RuntimeError("no cut boundary for " + cut["name"])
    scored = sorted(((loop_area([v.co for v in lp], n), lp) for lp in loops), key=lambda x: -x[0][0])
    (area, centre), rim = scored[0]
    rim_pts = [v.co.copy() for v in rim]
    radius_med = sorted((p - centre).length for p in rim_pts)[len(rim_pts) // 2]
    # A jagged skin edge: the rim's vertices move along the bone by noise (smoothed once, so it saws, not spikes).
    raw = [rng.uniform(-1.3, 1.3) for _ in rim]
    smooth = [(raw[i - 1] + 2 * raw[i] + raw[(i + 1) % len(raw)]) * 0.25 for i in range(len(raw))]
    for v, s in zip(rim, smooth):
        v.co += n * (s + rng.uniform(-0.5, 0.5))
    col = color_layer(bm)
    for f in bm.faces:
        for loop in f.loops:
            loop[col] = (1.0, 1.0, 1.0, 1.0)
    gore_index = len(SKIN_MATS)
    build_cap(bm, rim, centre, -n, rng, gore_index, col, True, deform, cut_group)
    bm.to_mesh(piece_mesh)
    bm.free()
    piece = new_object(piece_mesh.name, piece_mesh)
    piece.data.materials.append(gore_mat)  # the copy already has the skin's slots
    export_skeletal(piece, out / (piece_mesh.name + ".fbx"))

    # ---- the body-side stump cap: the same cross-section, a little wider, facing out of the body ----
    stump_mesh = bpy.data.meshes.new("SK_GoreStump_" + cut["name"])
    bm = bmesh.new()
    deform = bm.verts.layers.deform.verify()
    col = color_layer(bm)
    rim_verts = []
    for p in rim_pts:
        q = centre + (p - centre) * 1.05 - n * 0.4
        v = bm.verts.new(q)
        v[deform][cut_group] = 1.0
        rim_verts.append(v)
    build_cap(bm, rim_verts, centre - n * 0.4, n, rng, 0, col, True, deform, cut_group)
    bm.to_mesh(stump_mesh)
    bm.free()
    stump = new_object(stump_mesh.name, stump_mesh)
    stump.data.materials.append(gore_mat)
    export_skeletal(stump, out / (stump_mesh.name + ".fbx"))

    report["cuts"][cut["name"]] = {
        "bone": cut["bone"], "joint": cut["joint"], "point": list(p0), "normal": list(n),
        "chain": [list(b), list(c), list(d)], "radii_cm": [round(r, 2) for r in radii],
        "limb_beyond": len(limb_beyond), "body_beyond": len(body_beyond), "body_taken": taken,
        "rim_vertices": len(rim), "rim_radius_med_cm": round(radius_med, 2), "loops": len(loops),
        "piece_faces": len(piece_mesh.polygons), "stump_faces": len(stump_mesh.polygons),
    }
    print("GORE CUT", cut["name"], json.dumps(report["cuts"][cut["name"]]))

# ---- debris: three jagged chunks (one with skull-pale patches) and a droplet ----
for i in range(4):
    rng = random.Random(100 + i)
    name = "SM_GoreChunk_%d" % i if i < 3 else "SM_GoreDrop"
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=2.6 if i < 3 else 1.0)
    if i < 3:
        for v in bm.verts:
            v.co *= rng.uniform(0.6, 1.35)
        bmesh.ops.scale(bm, vec=Vector((rng.uniform(0.8, 1.4), rng.uniform(0.6, 1.0), rng.uniform(0.5, 0.9))), verts=bm.verts)
    else:
        bmesh.ops.scale(bm, vec=Vector((1.0, 1.0, 1.6)), verts=bm.verts)
    col = color_layer(bm)
    for f in bm.faces:
        f.smooth = True
        pale = i == 2 and rng.random() < 0.45
        for loop in f.loops:
            loop[col] = jitter(BONE if pale else (FLESH if i < 3 else DARK), rng, 0.45, 1.0)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    mesh.materials.append(gore_mat)
    export_static(obj, out / (name + ".fbx"))

(out / "cuts.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
print("GORE BAKE DONE", out)
