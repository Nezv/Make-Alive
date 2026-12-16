"""Step 1 of a garment (inside Blender): measure the body, lay the pattern's panels around it, write the solver's input.

  blender -b --factory-startup --python tools/P258_Clothes_WaveThree/characters/garments/build.py -- <sex> <pattern> <out.npz> [h] [close] [drape]

Then `python xpbd.py <out.npz> <result.npz>` drapes it, and `show.py` draws it. `garment.py` runs all three.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
import body as B
import arrange
import sim


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    sex, pat, out = a[0], a[1], a[2]
    h = float(a[3]) if len(a) > 3 else 0.01
    close = int(a[4]) if len(a) > 4 else 300
    drape = int(a[5]) if len(a) > 5 else 500
    refine = int(a[6]) if len(a) > 6 else 0
    bd = B.Body.load(os.environ.get("GARMENT_BODY") or os.path.join(ROOT, "models", "standard_survivor", f"{sex}.blend"), 1, sex)
    fit = arrange.Fit(bd)
    import panels as P
    pattern = P.load_pattern(os.path.join(HERE, pat + ".json"))
    fab = json.load(open(os.path.join(HERE, "fabrics.json")))[pattern['fabric']]
    g = sim.Garment.build(fit, pattern, fab, h)
    g.export(out, close, drape, refine)
    print("wrote", out)


main()
