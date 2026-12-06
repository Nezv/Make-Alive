"""The standard female body with a head on it, for building and checking hair (S066). The body is only something the
hanging hair lies on: where the hair sits and how big it is come from the head standard."""
import ast
import os
import re

import bpy
import numpy as np

import hair
import head_standard as hs

ROOT = hs._root()
BODY = os.path.join(ROOT, "library", "gated", "S029", "standard_pair", "female_smooth.glb")
JACKET = os.path.join(ROOT, "models", "wardrobe", "S065", "upper_jacket.glb")
S063_AT = (0.0, 0.008, 0.019)           # wave two's lower head (tools/body_head/INTEGRATE.md)


def head_at():
    """Where the face file's head sits on this body: rig.py's HEAD_AT (read, never changed)."""
    for p in ("tools/unreal/survivors/rig.py", ".worktrees/game/tools/unreal/survivors/rig.py"):
        full = os.path.join(ROOT, p)
        if os.path.exists(full):
            found = re.search(r'HEAD_AT = \{.*?"female": Vector\(\((.*?)\)\)', open(full, encoding="utf-8").read())
            return tuple(float(v) for v in ast.literal_eval("(" + found.group(1) + ")"))
    raise SystemExit("S066: rig.py is not there")


def mesh_data(o):
    me = o.data
    me.calc_loop_triangles()
    m = np.array(o.matrix_world)
    v = np.array([q.co for q in me.vertices], float) @ m[:3, :3].T + m[:3, 3]
    return v, np.array([tuple(t.vertices) for t in me.loop_triangles])


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    return [o for o in new if o.type == "MESH"]


def body(stretch=(1.0, 1.0), at=None):
    """The body (stretched: wide, tall) and where the head goes on it. -> (object, head position, (v, tris))"""
    o = import_glb(BODY)[0]
    v, t = mesh_data(o)
    top = v[:, 2].max()
    wide, tall = stretch
    v = v * np.array((wide, wide, tall))
    o.parent = None
    o.matrix_world.identity()
    o.data.vertices.foreach_set("co", v.astype(np.float32).ravel())
    o.data.update()
    at = np.array(at if at is not None else head_at(), float)
    at[2] += top * (tall - 1)                          # the head keeps its size and rides the neck
    at[1] *= wide
    return o, tuple(float(x) for x in at), (v, t)


def dress(name, head, obstacle, piece=None):
    """A variant placed on `head` and laid over `obstacle`. -> (object, points, piece)"""
    piece = piece or hair.Builder().build(name)
    placed = head.put(piece.bound)
    points = obstacle.drape(piece, placed) if obstacle else placed
    return hair.make_object(f"female_hair_{name}", piece, points), points, piece
