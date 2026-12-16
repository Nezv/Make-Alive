"""S118 step 2, inside Blender: a draped garment in grey on a body, four views, for the sheets Nez reviews.

  blender -b --factory-startup --python tools/P258_Clothes_WaveThree/characters/garments/review.py -- <body.blend> <res.npz> <out prefix> [size] [views]

The body is the first mesh of the blend (the dice's her.blend / his.blend). The garment is the solver's result
(`xpbd.py`), its sewn partners welded. Views: front, side, back, three (a three-quarter one). Everything is grey
(garment light, body dark) so only the shape reads: that is the point of the grey check.
"""
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import view  # noqa: E402


def weld(X, F, seam):
    n = len(X)
    parent = np.arange(n)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i, j in seam:
        a, b = find(i), find(j)
        if a != b:
            parent[b] = a
    roots = np.array([find(i) for i in range(n)])
    uniq, inv = np.unique(roots, return_inverse=True)
    cnt = np.bincount(inv)
    W = np.stack([np.bincount(inv, weights=X[:, k]) / cnt for k in range(3)], 1)
    F2 = inv[F]
    keep = (F2[:, 0] != F2[:, 1]) & (F2[:, 1] != F2[:, 2]) & (F2[:, 0] != F2[:, 2])
    return W, F2[keep]


def mesh(name, V, F):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(map(int, f)) for f in F])
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    blend, res, prefix = a[:3]
    size = int(a[3]) if len(a) > 3 else 700
    views = tuple(a[4].split(",")) if len(a) > 4 else ("front", "side", "back", "three")
    bpy.ops.wm.open_mainfile(filepath=blend)
    body = [o for o in bpy.data.objects if o.type == 'MESH' and 'eye' not in o.name][0]
    R = np.load(res)
    W, F = weld(R['X'], R['F'], R['seam'])
    g = mesh("garment", W, F)
    view.color(body, (0.30, 0.28, 0.27), 0.8)
    view.color(g, (0.80, 0.80, 0.78), 0.9)
    lo = np.array([body.matrix_world @ __import__("mathutils").Vector(c) for c in body.bound_box])
    top = float(W[:, 2].max())
    bot = float(W[:, 2].min())
    if os.environ.get("REVIEW_Z"):  # a closer look: REVIEW_Z=low,high (metres)
        bot, top = map(float, os.environ["REVIEW_Z"].split(","))
    # frame the garment's height, not the whole body
    c = ((lo[:, 0].min() + lo[:, 0].max()) / 2, (lo[:, 1].min() + lo[:, 1].max()) / 2, (top + bot) / 2)
    view.shoot([body, g], prefix, views=views, size=size, focus=(c, (top - bot) * (1.0 if os.environ.get("REVIEW_Z") else 1.25)))
    print("REVIEW", prefix)


main()
