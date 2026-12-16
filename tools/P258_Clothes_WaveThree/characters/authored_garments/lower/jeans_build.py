"""S127 M1, jeans step 1 (inside Blender): the 2D pattern laid round the body and the boots, the solver's input.

  blender -b --python .../lower/jeans_build.py -- <F|M> <out_in.npz> [h] [close] [drape] [refine]

The pattern is `jeans3.json` (next to this file); the cloth machinery is wave 2's (tools/P258_Clothes_WaveThree/characters/garments: body.py,
arrange.py, sim.py, panels.py), read only. The boots' surface (assets/garments/wave3/boots/boots_<sex>_master.blend, LOD0) is added to
the collision samples, so the hem lands on the boot instead of the skin underneath it.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
GAR = os.path.join(ROOT, "tools", "P258_Clothes_WaveThree", "characters", "garments")
sys.path.insert(0, GAR)
import bpy
import numpy as np

import arrange
import body as B
import panels as P
import sim

BODIES = {"F": os.path.join(ROOT, "models", "dice", "her.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his.blend")}
SEXN = {"F": "female", "M": "male"}


def boot_samples(sex):
    path = os.path.join(ROOT, "assets", "garments", "wave3", "boots", f"boots_{sex}_master.blend")
    with bpy.data.libraries.load(path) as (src, dst):
        dst.meshes = [n for n in src.meshes if n == f"SKM_boots_{sex}_LOD0"]
    me = dst.meshes[0]
    mat_ok = set(range(len(me.materials)))  # laces, eyelets and hooks too: the denim must not sink into them
    V = np.array([v.co[:] for v in me.vertices])
    P0, N0 = [], []
    for p in me.polygons:
        if p.material_index not in mat_ok:
            continue
        for k in range(len(p.vertices)):  # corner points and the centre
            pass
        c = np.mean(V[list(p.vertices)], axis=0)
        P0.append(c)
        N0.append(np.array(p.normal[:]))
        for vi in p.vertices:
            P0.append(V[vi])
            N0.append(np.array(me.vertices[vi].normal[:]))
    return np.array(P0), np.array(N0)


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    sex, out = a[0], a[1]
    h = float(a[2]) if len(a) > 2 else 0.016
    close = int(a[3]) if len(a) > 3 else 300
    drape = int(a[4]) if len(a) > 4 else 700
    refine = int(a[5]) if len(a) > 5 else 2
    bd = B.Body.load(BODIES[sex], 1, SEXN[sex])
    fit = arrange.Fit(bd)
    pattern = P.load_pattern(os.path.join(HERE, "jeans3.json"))
    fab = json.load(open(os.path.join(GAR, "fabrics.json")))[pattern["fabric"]]
    g = sim.Garment.build(fit, pattern, fab, h)
    g.export(out, close, drape, refine)
    d = dict(np.load(out, allow_pickle=True))
    bp, bn = boot_samples(sex)
    d["BP"] = np.vstack([d["BP"], bp])
    d["BN"] = np.vstack([d["BN"], bn])
    np.savez(out, **d)
    print("wrote", out, "collision samples", len(d["BP"]), "boot samples", len(bp))
    print("MEASURES", json.dumps({k: float(v) for k, v in bd.m.items() if isinstance(v, (int, float))}))


main()
