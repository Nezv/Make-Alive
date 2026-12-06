"""Pictures of one master .npz (keys V or X, F) on its body (inside Blender).

  blender -b --factory-startup --python tools/unreal/characters/garments/shownp.py -- <sex> <npz> <out prefix> [views] [rgb]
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
    sex, npz, prefix = a[:3]
    views = tuple(a[3].split(",")) if len(a) > 3 else ("front", "three")
    d = np.load(npz, allow_pickle=True)
    V = d['V'] if 'V' in d else d['X']
    bd = B.Body.load(os.path.join(ROOT, "models", "standard_survivor", f"{sex}.blend"), 1, sex)
    bo = sim.mk_object("bodyshow", bd.v, bd.t)
    view.color(bo, (0.62, 0.50, 0.44))
    g = sim.mk_object("g", V, d['F'])
    view.color(g, (0.30, 0.22, 0.17), 0.45)
    view.shoot([bo, g], prefix, views=views, size=600, focus=((0, 0, 0.2), 0.5))


main()
