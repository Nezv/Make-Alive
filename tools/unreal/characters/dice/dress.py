"""S104, in Blender: her sewn garments (sew.py) come down to how she stands, take the skin's weights and go out as FBX
on her skeleton.

  blender -b --factory-startup --python tools/unreal/characters/dice/dress.py -- <models/dice> <out folder>

The garment solver drapes with the arms swung out (garments/arrange.py, Fit), with an arm line of its own that is not
her skeleton's. So its pose is made again here, and undone on the cloth, point by point. Then the cloth is tidied (the
crumpled ring where a sleeve joins; tops go outside the bottoms), and her boots are made here: they are not sewn.

Out: <out>/SK_<garment>.fbx, one skeletal mesh each, in centimetres as Unreal reads them (survivors/rig.py), and
<out>/her_<garment>_normal.png: the sewn fold map without its garbage. The sewn shadow (AO) maps are not used: they
painted the lower part of every top black.
"""
import glob
import math
import os
import shutil
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

dice, out = sys.argv[sys.argv.index("--") + 1:][:2]
MALE = os.environ.get("DICE_WHO") == "male"  # S117: the man (his.blend), the same work
P = "his" if MALE else "her"
os.makedirs(out, exist_ok=True)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "garments"))
import arrange  # noqa: E402
import body  # noqa: E402

SIDES = (1, -1)  # her left (+x), her right
WAVE2_TOPS = ("tee2", "henley2", "flannel2")  # S118 step 3
BOTTOMS = ("jeans", "jeans2", "skirt")  # jeans2: S118, wave 2's, with its hardware as a second material (metal)


def only(objs):
    for o in bpy.data.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[-1]


def carry(source, cloth):
    """Each of the cloth's points takes the vertex groups of the skin nearest to it."""
    cloth.vertex_groups.clear()
    for g in source.vertex_groups:
        cloth.vertex_groups.new(name=g.name)
    move = cloth.modifiers.new("weights", "DATA_TRANSFER")
    move.object = source
    move.use_vert_data = True
    move.data_types_verts = {"VGROUP_WEIGHTS"}
    move.vert_mapping = "POLYINTERP_NEAREST"
    only([cloth])
    bpy.ops.object.datalayout_transfer(modifier=move.name)
    bpy.ops.object.modifier_apply(modifier=move.name)


def welded(mesh):
    """The mesh with points that share a place (UV seams) taken as one: each point's number there, and who is beside whom."""
    places = {}
    at = [places.setdefault(tuple(round(c, 5) for c in v.co), len(places)) for v in mesh.vertices]
    near = [set() for _ in places]
    for e in mesh.edges:
        a, b = at[e.vertices[0]], at[e.vertices[1]]
        if a != b:
            near[a].add(b)
            near[b].add(a)
    return at, near


def smoothed(mesh, value, rounds):
    """A value per point, evened out over the surface."""
    at, near = welded(mesh)
    held = [0.0] * len(near)
    for i, w in zip(at, value):
        held[i] = w
    for _ in range(rounds):
        held = [0.5 * h + 0.5 * sum(held[j] for j in near[i]) / len(near[i]) if near[i] else h for i, h in enumerate(held)]
    return np.array([held[i] for i in at])


def tree(mesh):
    return BVHTree.FromPolygons([v.co.copy() for v in mesh.vertices], [list(f.vertices) for f in mesh.polygons])


def body_tree(mesh):
    """The mesh's cloth without its hardware (second material: rivets, buttons), for what must go over the garment and not over its buttons."""
    return BVHTree.FromPolygons([v.co.copy() for v in mesh.vertices], [list(f.vertices) for f in mesh.polygons if f.material_index == 0])


def relax(mesh, share, rounds, skin_tree, gap):
    """Even out the surface where share > 0, never letting it nearer the skin than the gap."""
    at, near = welded(mesh)
    co = [None] * len(near)
    how = [0.0] * len(near)
    for v in mesh.vertices:
        co[at[v.index]] = v.co.copy()
        how[at[v.index]] = max(how[at[v.index]], share[v.index])
    moving = [i for i in range(len(co)) if how[i] > 0 and near[i]]
    for _ in range(rounds):
        mean = {i: sum((co[j] for j in near[i]), Vector()) / len(near[i]) for i in moving}
        for i in moving:
            co[i] = co[i].lerp(mean[i], 0.6 * how[i])
            point, normal, _, _ = skin_tree.find_nearest(co[i])
            out = (co[i] - point).dot(normal)
            if out < gap:
                co[i] += normal * (gap - out)
    for v in mesh.vertices:
        v.co = co[at[v.index]]
    mesh.update()


def fill_pits(mesh, share, rounds):
    """Smooth the front of the belly where share > 0, never letting a point back past where it was: pits and creases fill,
    and what sticks out over the trousers stays. The skin's own normals are no use here: they meet inside the navel."""
    at, near = welded(mesh)
    co = [None] * len(near)
    held = [False] * len(near)
    for v in mesh.vertices:
        co[at[v.index]] = v.co.copy()
        held[at[v.index]] |= share[v.index] > 0
    moving = [i for i in range(len(co)) if held[i] and near[i]]
    start = {i: co[i].y for i in moving}
    for _ in range(rounds):
        for i in moving:
            co[i] = co[i].lerp(sum((co[j] for j in near[i]), Vector()) / len(near[i]), 0.6)
            co[i].y = min(co[i].y, start[i])  # her front is -y
    for v in mesh.vertices:
        v.co = co[at[v.index]]
    mesh.update()


def over(cloth, under, skin_tree, gap=0.008, reach=0.045):
    """Where the two overlap, the cloth goes outside what is under it, easing off around the overlap."""
    below = body_tree(under.data)
    outward = 0
    for face in list(under.data.polygons)[::7]:
        point = skin_tree.find_nearest(face.center)[0]
        outward += 1 if face.normal.dot(face.center - point) > 0 else -1
    side = 1.0 if outward > 0 else -1.0
    top = max(v.co.z for v in under.data.vertices) + 0.02
    at, near = welded(cloth.data)
    need = [Vector() for _ in near]
    for v in cloth.data.vertices:
        if v.co.z > top:
            continue
        point, normal, _, far = below.find_nearest(v.co)
        if far > reach:
            continue
        normal = normal * side
        out = (v.co - point).dot(normal)
        if out < gap:
            need[at[v.index]] = normal * (gap - out)
    push = list(need)
    for _ in range(14):
        for i, beside in enumerate(near):
            if beside:
                mean = sum((push[j] for j in beside), Vector()) / len(beside)
                push[i] = mean if mean.length > need[i].length else need[i]
    for v in cloth.data.vertices:
        v.co += push[at[v.index]]
    cloth.data.update()


def trim(obj, height, drop_above):
    """Cut the mesh level at a height and throw away one side."""
    cut = bmesh.new()
    cut.from_mesh(obj.data)
    bmesh.ops.bisect_plane(cut, geom=list(cut.verts) + list(cut.edges) + list(cut.faces), plane_co=(0, 0, height),
                           plane_no=(0, 0, 1), clear_outer=drop_above, clear_inner=not drop_above)
    cut.to_mesh(obj.data)
    cut.free()


def folds(name, source):
    """The garment's fold map, flat wherever it holds noise (steeper than a fold is). No source: all flat."""
    image = bpy.data.images.load(source) if source else bpy.data.images.new("flat", 4, 4, alpha=True)
    image.colorspace_settings.name = "Non-Color"
    width, height = image.size
    pixels = np.full(width * height * 4, 1.0, np.float32)
    if source:
        image.pixels.foreach_get(pixels)
    pixels = pixels.reshape(height, width, 4)
    tilt = np.hypot(pixels[..., 0] * 2 - 1, pixels[..., 1] * 2 - 1)
    bad = np.clip((tilt - 0.3) / 0.15, 0, 1) if source else np.ones((height, width))
    for _ in range(6 if source else 0):  # a little around the noise too
        bad = np.maximum(bad, (np.roll(bad, 1, 0) + np.roll(bad, -1, 0) + np.roll(bad, 1, 1) + np.roll(bad, -1, 1)) / 4)
    pixels[..., :3] += (np.array((0.5, 0.5, 1.0), np.float32) - pixels[..., :3]) * bad[..., None].astype(np.float32)
    image.pixels.foreach_set(pixels.ravel())
    image.filepath_raw, image.file_format = f"{out}/{P}_{name}_normal.png", "PNG"
    image.save()
    bpy.data.images.remove(image)


def soften(cloth, share, rounds):
    """Hanging cloth does not follow the one bit of skin under it: even out the weights where share > 0."""
    at, near = welded(cloth.data)
    held = [None] * len(near)
    how = [0.0] * len(near)
    for v in cloth.data.vertices:
        held[at[v.index]] = {g.group: g.weight for g in v.groups}
        how[at[v.index]] = max(how[at[v.index]], share[v.index])
    for _ in range(rounds):
        new = list(held)
        for i, beside in enumerate(near):
            if how[i] > 0 and beside:
                keep = 1 - 0.6 * how[i]
                mix = {g: w * keep for g, w in held[i].items()}
                for j in beside:
                    for g, w in held[j].items():
                        mix[g] = mix.get(g, 0.0) + w * (1 - keep) / len(beside)
                new[i] = mix
        held = new
    for group in cloth.vertex_groups:
        group.remove(range(len(cloth.data.vertices)))
    for v in cloth.data.vertices:
        for g, w in held[at[v.index]].items():
            if w > 0.001:
                cloth.vertex_groups[g].add([v.index], w, "REPLACE")


def irises():
    """Her iris picture in the other eye colours (dark brown, blue, green, grey: the game's order), fibres and pupil kept."""
    colours = ((62, 34, 18), (52, 72, 92), (60, 74, 44), (76, 80, 82))
    for side in "LR":
        source = bpy.data.images.load(os.path.join(out, "iris_%s.png" % side))
        width, height = source.size
        pixels = np.empty(width * height * 4, dtype=np.float32)
        source.pixels.foreach_get(pixels)
        pixels = pixels.reshape(-1, 4)
        light = pixels[:, :3] @ np.array([0.30, 0.59, 0.11], dtype=np.float32)
        shade = (light / light[light > 0.04].mean()) ** 1.3  # a little more contrast in the fibres
        for number, colour in enumerate(colours, 1):
            made = pixels.copy()
            made[:, :3] = np.clip(shade[:, None] * (np.array(colour, dtype=np.float32) / 255.0), 0.0, 1.0)
            picture = bpy.data.images.new("iris", width, height, alpha=True)
            picture.pixels.foreach_set(made.ravel())
            picture.filepath_raw = os.path.join(out, "her_iris_%s_%d.png" % (side, number))
            picture.file_format = "PNG"
            picture.save()
            bpy.data.images.remove(picture)
    print("DRESS irises made")


def boots(skin):
    """Closed smooth boots around her feet: the shape of each foot and ankle wrapped, joined and rounded."""
    made = []
    for s in SIDES:
        whole = bmesh.new()
        for low, high in ((-1.0, 0.075), (0.045, 0.2)):
            hull = bmesh.new()
            for v in skin.data.vertices:
                if v.co.x * s > 0 and low < v.co.z < high:
                    hull.verts.new(v.co)
            found = bmesh.ops.convex_hull(hull, input=list(hull.verts))
            bmesh.ops.delete(hull, geom=[g for g in found["geom_interior"] if isinstance(g, bmesh.types.BMVert)], context="VERTS")
            bmesh.ops.recalc_face_normals(hull, faces=list(hull.faces))
            hull.normal_update()
            for v in hull.verts:
                v.co += v.normal * 0.009
            part = bpy.data.meshes.new("part")
            hull.to_mesh(part)
            hull.free()
            whole.from_mesh(part)
        mesh = bpy.data.meshes.new(f"boot{s}")
        whole.to_mesh(mesh)
        whole.free()
        boot = bpy.data.objects.new(f"boot{s}", mesh)
        bpy.context.scene.collection.objects.link(boot)
        only([boot])
        one = boot.modifiers.new("one", "REMESH")
        one.mode, one.voxel_size = "VOXEL", 0.004
        bpy.ops.object.modifier_apply(modifier=one.name)
        round_ = boot.modifiers.new("round", "SMOOTH")
        round_.factor, round_.iterations = 0.5, 12
        bpy.ops.object.modifier_apply(modifier=round_.name)
        few = boot.modifiers.new("few", "DECIMATE")
        few.ratio = min(1.0, 4000 / max(1, 2 * len(boot.data.polygons)))
        bpy.ops.object.modifier_apply(modifier=few.name)
        trim(boot, 0.165, drop_above=True)
        for v in boot.data.vertices:
            if v.co.z < 0.008:
                v.co.z = -0.008  # a flat sole
        made.append(boot)
    only(made)
    bpy.ops.object.join()
    pair = bpy.context.view_layer.objects.active
    pair.name = pair.data.name = "boots"
    for polygon in pair.data.polygons:
        polygon.use_smooth = True
    for name in ("UVMap", "UVMap.001"):
        pair.data.uv_layers.new(name=name)
    pair.data.materials.clear()
    pair.data.materials.append(bpy.data.materials["cloth"])
    folds("boots", None)
    return pair


# The solver's pose of her: where every point of the skin went, and so how far round each was swung.
measured = body.Body.load(f"{dice}/{P}.blend")
fit = arrange.Fit(measured)
rest, swung, joint, angle = measured.v.copy(), fit.v.copy(), fit.joint, math.radians(fit.arm_deg)

bpy.ops.wm.open_mainfile(filepath=f"{dice}/{P}_rig.blend")
rig = bpy.data.objects["root"]
skin = bpy.data.objects[P + "_skin"]
K = max(v.co.z for v in skin.data.vertices) / 1.698  # the heights below were found on her, 1.70 m tall
count = len(skin.data.vertices)  # her.blend is the body's points, then the face's
apart = max((v.co - Vector(rest[v.index])).length for v in skin.data.vertices)
if apart > 0.001:
    raise RuntimeError(f"{P}.blend and {P}_rig.blend are not the same body ({apart:.3f} m apart)")

posed = skin.copy()
posed.data = skin.data.copy()
bpy.context.scene.collection.objects.link(posed)
posed.modifiers.clear()
posed.data.vertices.foreach_set("co", swung[:count].astype(np.float32).ravel())
posed.data.update()
posed.vertex_groups.clear()
for s in SIDES:
    J = joint[s]
    was = np.arctan2(rest[:count, 0] - J[0], rest[:count, 2] - J[2])
    now = np.arctan2(swung[:count, 0] - J[0], swung[:count, 2] - J[2])
    turned = np.angle(np.exp(1j * (now - was)))
    share = np.where(rest[:count, 0] * s > 0, np.clip(-turned / (s * angle), 0, 1), 0)
    group = posed.vertex_groups.new(name=f"swing{s}")
    for i, w in enumerate(share):
        group.add([i], float(w), "REPLACE")

grow = Matrix.Scale(100, 4)
skin_tree = tree(skin.data)
# the skin the tops are relaxed over, its navel and creases filled: cloth bridges them
sleek = skin.copy()
sleek.data = skin.data.copy()
bpy.context.scene.collection.objects.link(sleek)
sleek.modifiers.clear()
fill = sleek.modifiers.new("fill", "SMOOTH")
fill.factor, fill.iterations = 0.6, 30
only([sleek])
bpy.ops.object.modifier_apply(modifier=fill.name)
sleek_tree = tree(sleek.data)
bpy.data.objects.remove(sleek)
cloth_material = bpy.data.materials.new("cloth")
metal_material = bpy.data.materials.new("metal")
shoulders = []  # where each sleeve joins: a little way down the upper arm
for name in ("l", "r"):
    top = rig.data.bones[f"upperarm_{name}"].head_local
    shoulders.append(top + (rig.data.bones[f"lowerarm_{name}"].head_local - top).normalized() * 0.075)
made = []
for path in sorted(glob.glob(f"{dice}/finished/{P}/{P}_*_game.glb")):
    name = os.path.basename(path)[len(P + "_"):-len("_game.glb")]
    if name == "boots":
        continue
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    cloth = next(o for o in new if o.type == "MESH")
    world = cloth.matrix_world.copy()
    cloth.parent = None
    cloth.matrix_world = world
    only([cloth])
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in new:
        if o != cloth:
            bpy.data.objects.remove(o)
    cloth.name = cloth.data.name = name
    slots = len(cloth.data.materials)
    cloth.data.materials.clear()
    cloth.data.materials.append(cloth_material)
    if slots > 1:  # S118: rivets and buttons (finish.py), a slot of their own
        cloth.data.materials.append(metal_material)
    # down from the solver's pose
    carry(posed, cloth)
    for s in SIDES:
        index = cloth.vertex_groups[f"swing{s}"].index
        share = np.array([next((g.weight for g in v.groups if g.group == index), 0.0) for v in cloth.data.vertices])
        share = smoothed(cloth.data, share, 8)
        J = joint[s]
        for v, w in zip(cloth.data.vertices, share):
            if w > 0 and v.co.x * s > 0:
                turn = -s * angle * w
                dx, dz = v.co.x - J[0], v.co.z - J[2]
                v.co.x = J[0] + dx * math.cos(turn) - dz * math.sin(turn)
                v.co.z = J[2] + dx * math.sin(turn) + dz * math.cos(turn)
    if cloth.data.has_custom_normals:  # they point as the raised arms did
        only([cloth])
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    folds(name, f"{dice}/finished/{P}/{P}_{name}_normal.png")
    detail = f"{dice}/finished/{P}/{P}_{name}_detail.png"  # S118: the stitches, seams and pockets, on the same atlas
    if os.path.exists(detail):
        shutil.copyfile(detail, f"{out}/{P}_{name}_detail.png")
    made.append(cloth)

boot = boots(skin)
by_name = {o.name: o for o in made}
for cloth in made:
    if cloth.name not in BOTTOMS:
        share = [max(min(1.0, max(0.0, (0.125 - (v.co - c).length) / 0.045)) for c in shoulders) for v in cloth.data.vertices]
        relax(cloth.data, share, 60, skin_tree, 0.008)
        belly = [0.8 if 0.9 * K < v.co.z < 1.14 * K and abs(v.co.x) < 0.2 else 0.0 for v in cloth.data.vertices]
        relax(cloth.data, belly, 40, sleek_tree, 0.008)  # not the shoulders: smoothing sinks what sticks out
if "jeans" in by_name:
    trim(by_name["jeans"], 0.095, drop_above=False)  # they pooled on the floor: end them at the ankle, over the boot
    over(by_name["jeans"], boot, skin_tree)
if "jeans2" in by_name:
    over(by_name["jeans2"], boot, skin_tree)  # cut to the ankle by the pattern: no trim
    # behind the knees the cloth hung in one long soft crease (Nez, 12-09: "wool"): evened out there, never nearer the skin than 6 mm
    relax(by_name["jeans2"].data, [max(0.0, 1.0 - abs(v.co.z - 0.47 * K) / (0.14 * K)) for v in by_name["jeans2"].data.vertices], 60, skin_tree, 0.006)
for cloth in made:
    if cloth.name not in BOTTOMS:
        for name in BOTTOMS:
            if name in by_name and (name != "jeans2" or cloth.name in WAVE2_TOPS):  # wave 1's tops stay as shipped; wave 2's tops go over the jeans2
                over(cloth, by_name[name], skin_tree)
        # the navel still showed through as a hole
        fill_pits(cloth.data, [1.0 if 0.9 * K < v.co.z < 1.14 * K and abs(v.co.x) < 0.11 and v.co.y < 0 else 0.0 for v in cloth.data.vertices],
             60)
made.append(boot)

for cloth in made:
    name = cloth.name
    # and each point moves as the skin nearest to it does
    carry(skin, cloth)
    if name == "skirt":
        soften(cloth, [min(1.0, max(0.0, (0.98 * K - v.co.z) / 0.12)) for v in cloth.data.vertices], 40)
    elif name not in ("jeans", "jeans2", "boots"):
        soften(cloth, [min(1.0, max(0.0, (1.02 * K - v.co.z) / 0.12)) for v in cloth.data.vertices], 25)
    only([cloth])
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=8)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    loose = sum(1 for v in cloth.data.vertices if not v.groups)
    if loose:
        raise RuntimeError(f"{name}: {loose} points took no weight")
    top = max(v.co.z for v in cloth.data.vertices)
    if not 0.1 < top < 2.0:
        raise RuntimeError(f"{name}: not in metres (top at {top:.2f})")

bpy.data.objects.remove(posed)
# Unreal reads centimetres (survivors/rig.py). Set only now: the glTF importer reads the scene's unit.
bpy.context.scene.unit_settings.scale_length = 0.01
rig.data.transform(grow)
for cloth in made:
    cloth.data.transform(grow)
    cloth.parent = rig
    cloth.modifiers.new("rig", "ARMATURE").object = rig
    only([rig, cloth])
    bpy.ops.export_scene.fbx(filepath=f"{out}/SK_{cloth.name}.fbx", use_selection=True, object_types={"ARMATURE", "MESH"},
                             add_leaf_bones=False, use_mesh_modifiers=False, mesh_smooth_type="FACE",
                             bake_anim=False, apply_scale_options="FBX_SCALE_NONE")
    print("DRESS %s %d triangles" % (cloth.name, sum(len(p.vertices) - 2 for p in cloth.data.polygons)))

if not MALE:  # his irises are hers
    irises()
