"""Background Blender: which side of the fabric each part of a double-walled garment is (P258, Wave Four).

    python tools/night/turn.py -- <blender> -b --factory-startup --python-exit-code 1
        --python tools/P258_Clothes_WaveFour/garment/sides.py          (items whose `segment` is 'shell')

Some Tripo garments (the hooded sweatshirt) are a closed surface round the cloth itself: an outer wall, an inner wall a
few millimetres behind it, the two joined round the hem, the cuffs and the hood's opening. The inner wall is the
"detailed inside" that goes. For SAMPLES faces picked at random, the face straight behind it (along -normal, the other
wall) is found, and each of the two sends RAYS rays into the half-space in front of it: the share that gets out of the
garment's bounding box is how open that side is. The outer wall faces the world, the inner one the body's cavity, which
lets out only through the openings, so of two faces back to back the more open one is outside. segment.py turns these
votes into whole regions.

Reads cache/source.blend. Writes cache/sides.npz, per sampled face: face (source triangle index), gap (distance to the
other wall, inf if none within REACH), mine and theirs (the two openness shares).
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from items import CACHE  # noqa: E402

SAMPLES = 200000
RAYS = 24
REACH = 0.012           # source units: how far behind a face the other wall may be (the walls are ~0.002 apart)

bpy.ops.wm.open_mainfile(filepath=str(CACHE / 'source.blend'))
bm = bmesh.new()
bm.from_mesh(bpy.data.objects['source'].data)
bm.faces.ensure_lookup_table()
tree = BVHTree.FromBMesh(bm)
co = np.array([v.co[:] for v in bm.verts])
span = float(np.linalg.norm(co.max(0) - co.min(0)))
rng = np.random.default_rng(0)
u, w = rng.random(RAYS), rng.random(RAYS)               # cosine-weighted directions round +z
dirs = np.stack([np.sqrt(u) * np.cos(2 * math.pi * w), np.sqrt(u) * np.sin(2 * math.pi * w), np.sqrt(1 - u)], 1)


def openness(f):
    n = f.normal
    t = n.orthogonal().normalized()
    b = n.cross(t)
    origin = f.calc_center_median() + n * 1e-5
    out = 0
    for x, y, z in dirs:
        if tree.ray_cast(origin, t * x + b * y + n * z, span)[0] is None:
            out += 1
    return out / RAYS


picked = rng.choice(len(bm.faces), size=min(SAMPLES, len(bm.faces)), replace=False)
gap = np.full(len(picked), np.inf)       # how far behind the face the other wall is (inf: none within REACH)
mine = np.zeros(len(picked))             # the face's openness
theirs = np.full(len(picked), np.nan)    # the other wall's
for i, k in enumerate(picked):
    f = bm.faces[int(k)]
    mine[i] = openness(f)
    hit = tree.ray_cast(f.calc_center_median() - f.normal * 1e-5, -f.normal, REACH)
    if hit[0] is None:
        continue
    g = bm.faces[hit[2]]
    if g.normal.dot(f.normal) > -0.5:                  # not the other wall facing away
        continue
    gap[i] = hit[3]
    theirs[i] = openness(g)
paired = np.isfinite(gap)
print(f'SIDES {len(picked)} sampled faces, {paired.sum()} with another wall behind them '
      f'(median gap {np.median(gap[paired]):.4f} source units)')
np.savez(CACHE / 'sides.npz', face=picked.astype(np.int64), gap=gap, mine=mine, theirs=theirs)
