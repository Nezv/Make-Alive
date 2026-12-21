"""P047 W2: detail for one cut (Blender, read-only): which bones the misclassified vertices belong to, by radius.
blender -b --factory-startup --python measure_detail.py -- <fbx> <out.json>"""
import json, sys
import bpy
from collections import Counter
argv = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=argv[0])
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
bones = arm.data.bones
M = arm.matrix_world
H = lambda n: M @ bones[n].head_local
T = lambda n: M @ bones[n].tail_local
verts = []
for o in [o for o in bpy.data.objects if o.type == "MESH"]:
    names = {g.index: g.name for g in o.vertex_groups}
    for v in o.data.vertices:
        ws = sorted(((g.weight, names.get(g.group)) for g in v.groups), reverse=True)
        verts.append((o.matrix_world @ v.co, ws[0][1] if ws else None, ws))
def desc(root):
    out = {root}; ch = True
    while ch:
        ch = False
        for b in bones:
            if b.parent and b.parent.name in out and b.name not in out: out.add(b.name); ch = True
    return out
def sd(p, a, b):
    ab = b - a; t = max(0., min(1., (p - a).dot(ab) / max(ab.length_squared, 1e-9))); return (p - (a + ab * t)).length
res = {}
for cut, bone, joint, end, limbroot in [("arm_l","upperarm_l","lowerarm_l","hand_l","upperarm_l"),("arm_r","upperarm_r","lowerarm_r","hand_r","upperarm_r"),
                                        ("leg_l","thigh_l","calf_l","foot_l","thigh_l"),("neck","neck_01","head","head","head")]:
    a, b = H(bone), H(joint); pt = (a + b) * .5; n = (b - a).normalized()
    c = H(end) if end != joint else T(end)
    lb = desc(limbroot) | ({bone} if cut == "neck" else set())
    lv = [p for p, d, w in verts if d in lb and (p - pt).dot(n) > 0]
    far = max(lv, key=lambda p: (p - pt).dot(n))
    # hand/fingers extent: farthest vertex from c among limb verts
    out = {"far": list(far), "c": list(c)}
    for r in (0.10, 0.12, 0.14, 0.16, 0.18):
        ins = lambda p: min(sd(p, pt, b), sd(p, b, c), sd(p, c, far)) < r
        miss = Counter(d for p, d, w in verts if d in lb and (p - pt).dot(n) > 0 and not ins(p))
        take = Counter(d for p, d, w in verts if d not in lb and (p - pt).dot(n) > 0 and ins(p))
        out[str(r)] = {"miss": dict(miss), "take": dict(take)}
    # limb verts below the plane (stay on the body) by bone
    out["limb_below"] = dict(Counter(d for p, d, w in verts if d in lb and (p - pt).dot(n) <= 0))
    res[cut] = out
json.dump(res, open(argv[1], "w"), indent=1)
print("DETAIL DONE")
