"""P159 Wave 3 inner tops (tee, henley): shared kit. Reuses the polo kit (Body, studio, shoot, helpers). Env GARMENT=tee|henley."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "polo"))
from pkit import *  # noqa: F401,F403,E402
import pkit  # noqa: E402

G = os.environ.get("GARMENT", "tee")
ROOT = pkit.ROOT
OUTA = os.path.join(ROOT, "assets", "garments", "wave3", G)
OUTG = os.path.join(ROOT, "library", "gated", "S127")
WORK = os.path.join(OUTG, "M2_work")
os.makedirs(OUTA, exist_ok=True)
os.makedirs(WORK, exist_ok=True)

# per garment measurements (metres), from library/gated/S118/refs/tops/REF.md and the Sawyer henley / fitted tee photos
CFG = {
    "tee": dict(sleeve="short", sleeve_frac=0.50, hem_dz=-0.060, quads=3100,
                neck_gap_side=0.020, neck_gap_front=0.012, neck_gap_back=0.012, rib_w=0.0165,
                ease_chest=0.0075, ease_waist=0.0115, ease_hem=0.016, ease_arm=0.0085, tile=0.05, hem_h=0.0185, end_h=0.0125),
    "henley": dict(sleeve="long", sleeve_frac=1.0, hem_dz=-0.068, quads=2900,
                   neck_gap_side=0.020, neck_gap_front=0.008, neck_gap_back=0.012, rib_w=0.0165,
                   ease_chest=0.0075, ease_waist=0.0115, ease_hem=0.016, ease_arm=0.0070, tile=0.05, hem_h=0.0185, end_h=0.052),
}[G]


def rig_skin_points(sex):
    """The rig's skin mesh (rest pose) as (verts, polys) numpy/lists, read without opening the rig scene."""
    import bpy
    import numpy as np
    with bpy.data.libraries.load(pkit.RIGS[sex]) as (src, dst):
        dst.objects = [n for n in src.objects if n.endswith("_skin")]
    ob = dst.objects[0]
    me = ob.data
    V = np.array([v.co[:] for v in me.vertices])
    F = [tuple(p.vertices) for p in me.polygons]
    return V, F
