"""Step 3 (inside Blender): the solver's result and the body, as pictures.

  blender -b --factory-startup --python tools/P258_Clothes_WaveThree/characters/garments/show.py -- <sex> <in.npz> <result.npz> <out prefix> [views]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
import numpy as np
import body as B
import arrange
import sim
import view


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    sex, inp, res, prefix = a[:4]
    views = tuple(a[4].split(",")) if len(a) > 4 else ("front", "side", "back", "three")
    d = np.load(inp, allow_pickle=True)
    R = np.load(res)
    X = R['X']
    F = R['F'] if 'F' in R else d['F']
    bd = B.Body.load(os.path.join(ROOT, "models", "standard_survivor", f"{sex}.blend"), 1, sex)
    fit = arrange.Fit(bd)
    bo = sim.mk_object("bodyshow", fit.v, fit.rest.t)
    view.color(bo, (0.62, 0.50, 0.44))
    g = sim.mk_object("g", X, F)
    view.color(g, (0.55, 0.62, 0.72))
    view.shoot([bo, g], prefix, views=views, size=600)


main()
