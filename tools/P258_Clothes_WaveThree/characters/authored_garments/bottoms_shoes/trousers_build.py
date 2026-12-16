"""P163 step 1 (inside Blender): a pattern of this folder laid round the body (and the boots), the solver's input.

  blender -b --python .../trousers_build.py -- <F|M> <cargo4|leggings4> <out_in.npz> [h] [close] [drape] [refine]

Same machinery as lower/jeans_build.py (wave 2's body/arrange/sim/panels, read only). Boots are collision for the cargo
trousers only (they hang over them); the leggings end at the ankle, inside any footwear.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
GAR = os.path.join(ROOT, "tools", "P258_Clothes_WaveThree", "characters", "garments")
sys.path.insert(0, GAR)
sys.path.insert(0, os.path.join(HERE, "..", "lower"))
import bpy
import numpy as np

import arrange
import body as B
import panels as P
import sim

BODIES = {"F": os.path.join(ROOT, "models", "dice", "her.blend"), "M": os.path.join(ROOT, "models", "dice_male", "his.blend")}
SEXN = {"F": "female", "M": "male"}
FABRIC = {  # per pattern: the base fabric of fabrics.json and what is changed
    "cargo4": ("twill", {"xp_bend": 0.30, "xp_smooth": 8, "density": 0.32, "tile_m": 0.14}),
    "leggings4": ("jersey2", {}),
}
WITH_BOOTS = {"cargo4": True, "leggings4": False}


def boot_samples(sex):
    path = os.path.join(ROOT, "assets", "garments", "wave3", "boots", f"boots_{sex}_master.blend")
    with bpy.data.libraries.load(path) as (src, dst):
        dst.meshes = [n for n in src.meshes if n == f"SKM_boots_{sex}_LOD0"]
    me = dst.meshes[0]
    V = np.array([v.co[:] for v in me.vertices])
    P0, N0 = [], []
    for p in me.polygons:
        P0.append(np.mean(V[list(p.vertices)], axis=0))
        N0.append(np.array(p.normal[:]))
        for vi in p.vertices:
            P0.append(V[vi])
            N0.append(np.array(me.vertices[vi].normal[:]))
    return np.array(P0), np.array(N0)


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    sex, name, out = a[0], a[1], a[2]
    h = float(a[3]) if len(a) > 3 else 0.016
    close = int(a[4]) if len(a) > 4 else 300
    drape = int(a[5]) if len(a) > 5 else 700
    refine = int(a[6]) if len(a) > 6 else 2
    bd = B.Body.load(BODIES[sex], 1, SEXN[sex])
    fit = arrange.Fit(bd)
    pattern = P.load_pattern(os.path.join(HERE, name + ".json"))
    base, over = FABRIC[name]
    fab = dict(json.load(open(os.path.join(GAR, "fabrics.json")))[base])
    fab.update(over)
    g = sim.Garment.build(fit, pattern, fab, h)
    g.export(out, close, drape, refine)
    d = dict(np.load(out, allow_pickle=True))
    nb = 0
    if WITH_BOOTS[name]:
        bp, bn = boot_samples(sex)
        d["BP"] = np.vstack([d["BP"], bp])
        d["BN"] = np.vstack([d["BN"], bn])
        nb = len(bp)
    np.savez(out, **d)
    print("wrote", out, "collision samples", len(d["BP"]), "boot samples", nb)
    print("MEASURES", json.dumps({k: float(v) for k, v in bd.m.items() if isinstance(v, (int, float))}))


main()
