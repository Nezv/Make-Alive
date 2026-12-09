"""S118: the construction's detail map of one finished garment (plain Python, no Blender).

    python detail.py <construction.json> <out detail.png> [px]

`finish.py` writes `<name>_construction.json` (where each panel sits in the atlas, and the pattern's construction features
worked out in each panel's flat coordinates). This draws them with `construction.py` into one RGBA picture on the atlas:
R, G the stitches', seams' and pockets' detail normal; B where the thread is; A the cavity beside a seam.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import construction


def main():
    src, dest = sys.argv[1], sys.argv[2]
    data = json.load(open(src))
    size = int(sys.argv[3]) if len(sys.argv) > 3 else 2048
    panels = {k: (np.array(v[0]), v[1], np.array(v[2])) for k, v in data["panels"].items()}
    maps = construction.render(data["features"], lambda p: panels[p], size)
    # one pixel is this many millimetres of cloth (the atlas's scale is the same for every panel)
    scale = next(iter(panels.values()))[1]
    rgba = construction.pack(maps, size, 1000.0 / (scale * size))
    Image.fromarray(rgba, "RGBA").save(dest)
    print("DETAIL", dest, "%d px, %.2f mm a pixel" % (size, 1000.0 / (scale * size)),
          "thread %.1f%%" % (100 * (maps["thread"] > 0.2).mean()))


main()
