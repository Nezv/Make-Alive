"""P363, inside Blender: the two bodies' skeletons and light meshes, and the props, for Motion's 3D view and for build_poses.py.

    python tools/night/turn.py -- <blender> -b --factory-startup --python tools/P363_Poses_WaveOne/export_body.py [-- --motion <Motion folder>]

Writes assets/poses/skeleton.json (both bodies: every main bone's parent, rest offset, sole points; read by build_poses.py)
and, into Motion's ui/assets/, bodies.json (the same with a decimated skinned mesh and a head) and props.json (the props in metres,
butt at the origin, handle along +Z, edge on +X; guns in their own frame, muzzle along +Y, up +Z).
Frame: Blender's (X the person's left, -Y front, Z up), metres. A pose is one rotation per bone against this rest pose, in the bone's own axes.
"""
import base64
import json
import re
import struct
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MOTION = Path(ARGV[ARGV.index("--motion") + 1]) if "--motion" in ARGV else ROOT.parent / "Motion"
SIDES = ("l", "r")
MAIN = (["pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "neck_02", "head"]
        + [f"{b}_{s}" for s in SIDES for b in ("clavicle", "upperarm", "lowerarm", "hand", "thigh", "calf", "foot", "ball")]
        + [f"{f}_{n:02d}_{s}" for s in SIDES for f in ("thumb", "index", "middle", "ring", "pinky") for n in (1, 2, 3)])
TWIST = [f"{b}_twist_{n:02d}_{s}" for s in SIDES for b in ("upperarm", "lowerarm") for n in (1, 2)]
GUNS = ("p19", "ak47", "spas12", "dragunov")


def b64(fmt, values):
    return base64.b64encode(struct.pack("<%d%s" % (len(values), fmt), *values)).decode()


def mesh_of(obj, target, bones=None, parents=None):
    """Decimated, triangulated: flat arrays (positions, normals are left to the viewer)."""
    n = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if n > target:
        m = obj.modifiers.new("less", 'DECIMATE')
        m.ratio = target / n
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    M = obj.matrix_world
    pos = [c for v in me.vertices for c in (M @ v.co)]
    tri = [i for t in me.loop_triangles for i in t.vertices]
    out = {"pos": b64("f", pos), "tri": b64("H" if len(me.vertices) < 65536 else "I", tri), "n": len(me.vertices)}
    if bones:
        names = [g.name for g in obj.vertex_groups]
        where = []
        for g in names:
            b = g
            while b and b not in bones:
                b = parents.get(b)
            where.append(bones.index(b) if b else 0)
        idx, wgt = [], []
        for v in me.vertices:
            acc = {}
            for g in v.groups:
                acc[where[g.group]] = acc.get(where[g.group], 0) + g.weight
            top = sorted(acc.items(), key=lambda kv: -kv[1])[:4] or [(0, 1.0)]
            s = sum(w for _, w in top) or 1
            top += [(0, 0.0)] * (4 - len(top))
            idx += [i for i, _ in top]
            wgt += [round(255 * w / s) for _, w in top]
        out.update(idx=b64("B", idx), wgt=b64("B", wgt))
    ev.to_mesh_clear()
    return out


def body(who, rig, face):
    bpy.ops.wm.open_mainfile(filepath=str(ROOT / rig))
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    skin = next(o for o in bpy.data.objects if o.type == 'MESH')
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    for m in list(skin.modifiers):
        skin.modifiers.remove(m)
    parents = {b.name: b.parent.name if b.parent else None for b in arm.data.bones}
    keep = MAIN + [t for t in TWIST if t in parents]
    out = []
    for n in keep:
        p = parents[n]
        while p and p not in keep:
            p = parents[p]
        L = arm.data.bones[n].matrix_local
        L = arm.data.bones[p].matrix_local.inverted() @ L if p else L
        q = L.to_quaternion()
        out.append({"name": n, "parent": p, "loc": [round(v, 6) for v in L.translation], "rot": [round(v, 7) for v in q]})
    sole = {}
    for s in SIDES:   # the lowest skin under the heel, the ball and the toes, in the foot's and the ball's own axes
        foot, ball = arm.data.bones[f"foot_{s}"].matrix_local, arm.data.bones[f"ball_{s}"].matrix_local
        near = [skin.matrix_world @ v.co for v in skin.data.vertices if v.co.z < 0.05 and (v.co.x > 0) == (s == "l")]
        back, front = max(v.y for v in near), min(v.y for v in near)
        low = min(v.z for v in near)
        mid = foot.translation
        heel, toe = Vector((mid.x, back - 0.03, low)), Vector((ball.translation.x + (0.004 if s == "l" else -0.004), front + 0.02, low))
        ballp = Vector((ball.translation.x, ball.translation.y, low))
        sole[s] = {"heel": list(foot.inverted() @ heel), "ball": list(foot.inverted() @ ballp), "toe": list(ball.inverted() @ toe)}
    head = arm.data.bones["head"].matrix_local.translation.copy()
    data = {"bones": out, "sole": sole, "height": round(max((skin.matrix_world @ v.co).z for v in skin.data.vertices), 4)}
    shown = dict(data, mesh=mesh_of(skin, 15000, keep, parents))
    with bpy.data.libraries.load(str(ROOT / face)) as (src, dst):
        dst.objects = [n for n in src.objects]
    top = None
    parts = []
    eye = Vector((0, 0, 0))
    for o in dst.objects:
        if not o or o.type != 'MESH':
            continue
        bpy.context.collection.objects.link(o)
        for m in list(o.modifiers):
            o.modifiers.remove(m)
        bpy.context.view_layer.update()
        if "eye" in o.name:
            eye += o.matrix_world.translation / 2
        parts.append(o)
    # MetaHuman's eyes stand 5.9 cm over the head bone and 8.4 cm before it
    shift = head + Vector((0, -0.084, 0.059)) - eye
    for o in parts:
        o.matrix_world = Matrix.Translation(shift) @ o.matrix_world
    bpy.context.view_layer.update()
    shown["head"] = [mesh_of(o, 5000 if "eye" not in o.name else 300) for o in parts]
    return data, shown


def props():
    out = {}
    meta = json.loads((ROOT / "assets/melee/melee.json").read_text())

    def take(objs, turn=Matrix.Identity(4), target=1500):
        for o in objs:
            o.parent, w = None, o.matrix_world.copy()
            o.matrix_world = turn @ w
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        if len(objs) > 1:
            bpy.ops.object.join()
        o = bpy.context.view_layer.objects.active
        lo = [min((o.matrix_world @ v.co)[i] for v in o.data.vertices) for i in range(3)]
        hi = [max((o.matrix_world @ v.co)[i] for v in o.data.vertices) for i in range(3)]
        m = mesh_of(o, target)
        m.update(min=[round(v, 4) for v in lo], max=[round(v, 4) for v in hi])
        return m

    def fresh():
        bpy.ops.wm.read_factory_settings(use_empty=True)

    for k, v in meta.items():
        fresh()
        bpy.ops.import_scene.gltf(filepath=str(ROOT / f"assets/melee/{k}.glb"))
        out[k] = take([o for o in bpy.data.objects if o.type == 'MESH'])
        out[k]["hands"] = 2 if v["hands"] == "2H" else 1
        out[k]["sockets"] = {n: p for n, p in v["sockets"].items()}
    for k, f in (("pipe", "SM_lead_pipe"), ("sledgehammer", "SM_sledgehammer")):
        fresh()
        bpy.ops.import_scene.fbx(filepath=str(ROOT / f"assets/poses/melee_11_20/props/{f}.fbx"))
        out[k] = take([o for o in bpy.data.objects if o.type == 'MESH'])
        out[k]["hands"] = 2
    for k in GUNS:
        fresh()
        bpy.ops.import_scene.gltf(filepath=str(ROOT / f"assets/guns/{k}.glb"))
        print("GUN", k, [(o.name, o.type, [round(v, 3) for v in o.matrix_world.translation]) for o in bpy.data.objects])
        out[k] = take([o for o in bpy.data.objects if o.type == 'MESH'], target=3500)
        out[k]["hands"] = 2
    return out


her, her_s = body("her", "models/dice/her_rig.blend", "assets/bodies/female_face.blend")
his, his_s = body("his", "models/dice_male/his_rig.blend", "assets/bodies/male_face.blend")
note = "P363 export_body.py. Blender frame (X the person's left, -Y front, Z up), metres; rot w,x,y,z; loc/rot against the parent named here."
(ROOT / "assets/poses/skeleton.json").write_text(json.dumps({"note": note, "her": her, "his": his}, indent=0))
(MOTION / "ui/assets/bodies.json").write_text(json.dumps({"her": her_s, "his": his_s}))
P = props()
(MOTION / "ui/assets/props.json").write_text(json.dumps(P))
for k, v in P.items():
    print("PROP", k, v["n"], v["min"], v["max"])
print("DONE")
