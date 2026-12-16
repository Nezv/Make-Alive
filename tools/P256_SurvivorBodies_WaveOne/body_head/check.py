"""The seam and the neck of the built survivors (S063), inside Blender:
    blender -b --factory-startup --python-exit-code 1 --python tools/P256_SurvivorBodies_WaveOne/body_head/check.py -- <survivor folder> <anim folder>

In every pose (rest, each frame of walk and idle, head turned 70, raised 40, lowered 30, tipped 30): the two models' ring points coincide
(place, normal, weights), no crack opens, no face of the neck folds over or cuts another. The face sliders leave the
ring alone. The neck's lean from the side is printed, standing, walking and idle, wave one beside it if given:
    ... -- <survivor folder> <anim folder> <wave one folder>
Lowering stops at 30: at 40 the man's chin meets his chest. 1e-3 on normals (0.06 degrees) is how finely Blender stores them.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pose  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
folder, anims = args[:2]
one = args[2] if len(args) > 2 else None
LEAN = {"neck_01": 11.5, "neck_02": 11.5, "head": 14.0}  # as build.py
failed = []


def check(ok, what):
    print("CHECK", "ok  " if ok else "FAIL", what)
    if not ok:
        failed.append(what)


def stand():
    turn, moved = pose.still()
    for bone, degrees in LEAN.items():
        a = math.radians(degrees)
        turn[bone] = np.array(((1, 0, 0), (0, math.cos(a), -math.sin(a)), (0, math.sin(a), math.cos(a))))
    return turn, moved


def lean(place):
    """The line from the neck's base to the head joint, degrees forward of upright (the head looks along -y)."""
    d = place["head"] - place["neck_01"]
    return math.degrees(math.atan2(-d[1], d[2]))


def chest(place):
    d = place["neck_01"] - place["spine_03"]
    return math.degrees(math.atan2(-d[1], d[2]))


def load(path, sex):
    bpy.ops.wm.open_mainfile(filepath=path)
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body, head = bpy.data.objects[f"{sex}_body"], bpy.data.objects[f"{sex}_head"]
    clips = {n: pose.animation(f"{anims}/{n}.fbx") for n in ("walk", "idle")}
    return rig, body, head, clips


BUILDS = [(sex, stem) for sex in ("male", "female") for stem in (sex, f"{sex}_L0", f"{sex}_L2")
          if os.path.exists(f"{folder}/{stem}.blend")]
for sex, stem in BUILDS:
    print("CHECK     ---", stem)
    rig, body, head, clips = load(f"{folder}/{stem}.blend", sex)
    ring_b, ring_h = np.array(body["ring"]), np.array(head["ring"])
    moved = 0.0
    if head.data.shape_keys:
        basis = head.data.shape_keys.key_blocks[0]
        for key in head.data.shape_keys.key_blocks[1:]:
            moved = max(moved, max((key.data[i].co - basis.data[i].co).length for i in ring_h))
        check(moved < 1e-6, f"{sex}: {len(head.data.shape_keys.key_blocks) - 1} face sliders leave the ring "
                            f"({moved * 1000:.4f} mm)")
    faces_b = [list(p.vertices) for p in body.data.polygons]
    faces_h = [list(p.vertices) for p in head.data.polygons]
    man = pose.Posable([body, head], rig)
    wb, wh = man.parts[0]["W"], man.parts[1]["W"]
    weights = np.abs(wb[ring_b] - wh[ring_h]).max()
    check(weights < 1e-6, f"{sex}: ring weights equal ({weights:.2e}), {len(ring_b)} points")
    # one skin: the head's ring points are the body's
    n_body = len(man.parts[0]["co"])
    same = {int(h): int(b) for b, h in zip(ring_b, ring_h)}
    faces = faces_b + [[same.get(v, v + n_body) for v in f] for f in faces_h]
    (rest, _), (rest_h, _) = man.skinned(pose.still())[0]
    whole = np.concatenate([rest, rest_h])
    ring_z = rest[ring_b][:, 2]
    centre = rest[ring_b].mean(0)
    near = []  # faces of the neck
    for i, f in enumerate(faces):
        m = whole[f].mean(0)
        if abs(m[0]) < 0.085 and ring_z.min() - 0.035 < m[2] < ring_z.max() + 0.03 and abs(m[1] - centre[1]) < 0.09:
            near.append(i)
    edges = {}
    for f in faces:
        for k in range(len(f)):
            e = frozenset((f[k], f[(k + 1) % len(f)]))
            edges[e] = edges.get(e, 0) + 1
    near_edges = {frozenset((faces[i][k], faces[i][(k + 1) % len(faces[i])])) for i in near
                  for k in range(len(faces[i]))}
    open_edges = sum(1 for e in near_edges if edges[e] != 2)
    check(open_edges == 0, f"{sex}: no hole or doubled face in the neck ({len(near)} faces, {open_edges} bad edges)")

    poses = [("rest", pose.still()), ("stand", stand())]
    poses += [(f"walk{i}", f) for i, f in enumerate(clips["walk"])]
    poses += [(f"idle{i}", f) for i, f in enumerate(clips["idle"]) if i % 8 == 0]
    poses += [(n, pose.look(base=stand(), **k)) for n, k in (
        ("left", dict(yaw=70)), ("right", dict(yaw=-70)), ("up", dict(pitch=-40)), ("down", dict(pitch=30)),
        ("tilt_l", dict(roll=30)), ("tilt_r", dict(roll=-30)))]
    gap = normal_gap = 0.0
    folded, crossed = {}, {}
    leans = {"stand": [], "walk": [], "idle": []}
    chests = {"walk": [], "idle": []}
    for name, p in poses:
        ((cb, nb), (ch, nh)), place = man.skinned(p)
        gap = max(gap, np.linalg.norm(cb[ring_b] - ch[ring_h], axis=1).max())
        normal_gap = max(normal_gap, np.linalg.norm(nb[ring_b] - nh[ring_h], axis=1).max())
        kind = name.rstrip("0123456789")
        if kind in leans:
            leans[kind].append(lean(place))
        if kind in chests:
            chests[kind].append(chest(place))
        co = np.concatenate([cb, ch])
        sub = [faces[i] for i in near]
        fn = []
        for f in sub:
            q = co[f]
            n = sum(np.cross(q[k], q[(k + 1) % len(f)]) for k in range(len(f)))
            fn.append(n / max(np.linalg.norm(n), 1e-12))
        by_edge = {}
        for i, f in enumerate(sub):
            for k in range(len(f)):
                by_edge.setdefault(frozenset((f[k], f[(k + 1) % len(f)])), []).append(i)
        folds = sum(1 for pair in by_edge.values() if len(pair) == 2 and np.dot(fn[pair[0]], fn[pair[1]]) < -0.5)
        folded[name] = folds
        if kind not in ("walk", "idle") or int(name[len(kind):]) % 8 == 0:
            tree = BVHTree.FromPolygons([Vector(v) for v in co], sub)
            crossed[name] = sum(1 for a, b in tree.overlap(tree) if a < b and not set(sub[a]) & set(sub[b]))
    check(gap < 1e-6, f"{sex}: ring points together in {len(poses)} poses (widest {gap * 1000:.4f} mm)")
    check(normal_gap < 1e-3, f"{sex}: ring shades the same on both models (normals differ {normal_gap:.1e})")
    for what, found in (("folded edges", folded), ("faces cutting each other", crossed)):
        bad = {k: v for k, v in found.items() if v}
        worst = dict(sorted(bad.items(), key=lambda kv: -kv[1])[:6])
        check(not bad, f"{sex}: no {what} in the neck{'' if not bad else f': {len(bad)} poses, worst {worst}'}")
    mean = {k: sum(v) / len(v) for k, v in leans.items()}
    print(f"LEAN {sex} wave two: standing {mean['stand']:.1f}, walk {mean['walk']:.1f} "
          f"({min(leans['walk']):.1f} to {max(leans['walk']):.1f}), idle {mean['idle']:.1f} degrees forward; "
          f"chest walk {sum(chests['walk']) / len(chests['walk']):.1f}")
    if one and stem == sex:
        rig, body, head, clips = load(f"{one}/{sex}.blend", sex)
        old = pose.Posable([body, head], rig)
        out = {"standing": lean(old.skinned(pose.still())[1])}
        for n in ("walk", "idle"):
            v = [lean(old.skinned(f)[1]) for f in clips[n]]
            out[n] = sum(v) / len(v)
        print(f"LEAN {sex} wave one: " + ", ".join(f"{k} {v:.1f}" for k, v in out.items()))
print(f"CHECK DONE: {len(failed)} failed")
if failed:
    sys.exit(1)
