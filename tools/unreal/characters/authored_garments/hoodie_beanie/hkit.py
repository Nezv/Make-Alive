"""P162 Wave 3 open zip hoodie + ribbed beanie: shared kit. Reuses the polo kit. Env GARMENT=hoodie|beanie."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "polo"))
from pkit import *  # noqa: F401,F403,E402
import pkit  # noqa: E402

G = os.environ.get("GARMENT", "hoodie")
ROOT = pkit.ROOT
OUTA = os.path.join(ROOT, "assets", "garments", "wave3", G)
OUTG = os.path.join(ROOT, "library", "gated", "S127")
WORK = os.path.join(OUTG, "hoodie_beanie_work")
os.makedirs(OUTA, exist_ok=True)
os.makedirs(WORK, exist_ok=True)

CFG = {
    "hoodie": dict(sleeve="long", sleeve_frac=1.0, hem_dz=-0.072, quads=4300,
                   neck_gap_side=0.036, neck_gap_front=0.014, neck_gap_back=0.016, rib_w=0.020,
                   ease_chest=0.030, ease_waist=0.033, ease_hem=0.0215, ease_arm=0.019, tile=0.06, hem_h=0.072, end_h=0.058,
                   lods=(None, 6500, 3000, 1100)),
    "beanie": dict(tile=0.05, hem_h=0.0, end_h=0.0, lods=(None, 2600, 1100, 420)),
}[G]


def rig_skin_points(sex):
    import bpy
    import numpy as np
    with bpy.data.libraries.load(pkit.RIGS[sex]) as (src, dst):
        dst.objects = [n for n in src.objects if n.endswith("_skin")]
    ob = dst.objects[0]
    me = ob.data
    V = np.array([v.co[:] for v in me.vertices])
    F = [tuple(p.vertices) for p in me.polygons]
    return V, F
