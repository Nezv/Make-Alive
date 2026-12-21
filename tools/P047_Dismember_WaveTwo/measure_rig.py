"""P047 W2: measures SK_SlowWalker's bind pose for the dismemberment cuts (run in Blender, read-only).

blender -b --factory-startup --python tools/P047_Dismember_WaveTwo/measure_rig.py -- <SK_SlowWalker.fbx> <out.json>

For each cut (mid upper arm, mid thigh, mid neck) it reports, in the armature's space (metres, Blender axes):
  - the cut point (the bone's midpoint) and the normal (along the bone, towards the far end),
  - the cross-section's radius at the cut (vertices within 1.5 cm of the plane, near the axis),
  - for a range of capsule radii around the limb's chain (cut -> next joint -> end), how many vertices the region
    "beyond the plane and inside the capsule" gets wrong against the skin weights (limb vertices left out, body vertices
    taken in). The runtime's cut material uses the same region on the pre-skinned position, so a radius with 0/0 is safe.
"""
import json
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
src, out = argv[0], argv[1]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=src)
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
bones = arm.data.bones
M = arm.matrix_world


def head(name):
    return M @ bones[name].head_local


def tail(name):
    return M @ bones[name].tail_local


report = {"bones": {}, "meshes": [m.name for m in meshes], "cuts": {}}
for b in bones:
    report["bones"][b.name] = {"parent": b.parent.name if b.parent else None, "head": list(head(b.name)), "tail": list(tail(b.name))}

# Vertices in world space with their dominant-weight bone.
verts = []
for o in meshes:
    names = {g.index: g.name for g in o.vertex_groups}
    mw = o.matrix_world
    for v in o.data.vertices:
        best, bw = None, 0.0
        for g in v.groups:
            if g.weight > bw and g.group in names:
                best, bw = names[g.group], g.weight
        verts.append((mw @ v.co, best))


def descendants(root):
    out = {root}
    for b in bones:
        p = b
        while p.parent:
            if p.parent.name == root:
                out.add(b.name)
                break
            p = p.parent
    # all descendants
    changed = True
    while changed:
        changed = False
        for b in bones:
            if b.parent and b.parent.name in out and b.name not in out:
                out.add(b.name)
                changed = True
    return out


def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (p - (a + ab * t)).length


CUTS = {
    # name: (bone, next joint bone, end bone, the limb's bones (dominant weight), extra end offset along last segment)
    "arm_l": ("upperarm_l", "lowerarm_l", "hand_l"),
    "arm_r": ("upperarm_r", "lowerarm_r", "hand_r"),
    "leg_l": ("thigh_l", "calf_l", "foot_l"),
    "leg_r": ("thigh_r", "calf_r", "foot_r"),
    "neck": ("neck_01", "head", "head"),
}

for cut, (bone, joint, end) in CUTS.items():
    if bone not in bones or joint not in bones:
        report["cuts"][cut] = {"missing": [n for n in (bone, joint, end) if n not in bones]}
        continue
    a = head(bone)
    b = head(joint)
    point = (a + b) * 0.5
    normal = (b - a).normalized()
    # The chain's far end: the end bone's own tail, or the farthest limb vertex along the chain.
    limb_bones = descendants(bone if cut != "neck" else joint)
    if cut == "neck":
        limb_bones |= {joint}
    limb = [p for p, n in verts if n in limb_bones]
    far = max(limb, key=lambda p: (p - point).dot(normal)) if limb else tail(end)
    c = head(end) if end != joint else tail(end)
    # cross-section radius
    ring = [p for p, n in verts if abs((p - point).dot(normal)) < 0.015 and seg_dist(p, point, b) < 0.2]
    radii = sorted(seg_dist(p, point - normal, point + normal) for p in ring)
    beyond_limb = [p for p, n in verts if n in limb_bones and (p - point).dot(normal) > 0]
    beyond_body = [p for p, n in verts if n not in limb_bones and (p - point).dot(normal) > 0]
    table = []
    for r in [0.06, 0.08, 0.10, 0.12, 0.14, 0.16, 0.18, 0.20, 0.24]:
        def inside(p):
            return min(seg_dist(p, point, b), seg_dist(p, b, c), seg_dist(p, c, far)) < r
        miss = sum(1 for p in beyond_limb if not inside(p))
        take = sum(1 for p in beyond_body if inside(p))
        table.append({"r": r, "limb_left_out": miss, "body_taken": take})
    report["cuts"][cut] = {
        "point": list(point), "normal": list(normal), "joint": list(b), "end": list(c), "far": list(far),
        "ring_n": len(ring), "ring_r_med": radii[len(radii) // 2] if radii else None, "ring_r_max": radii[-1] if radii else None,
        "limb_beyond": len(beyond_limb), "body_beyond": len(beyond_body), "table": table,
    }

with open(out, "w", encoding="utf-8") as f:
    json.dump(report, f, indent=1)
print("MEASURE DONE", out)
