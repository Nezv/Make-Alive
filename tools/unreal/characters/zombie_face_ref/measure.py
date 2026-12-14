"""Anatomy measurements of ZombieFaceRef (mm). Writes anatomy_measurements.json in gated refs.
Run: blender -b --factory-startup --python-exit-code 1 --python measure.py"""
import json
from pathlib import Path
import bpy
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
GATE = ROOT / 'library/gated/characters/zombie_face_ref'
bpy.ops.wm.open_mainfile(filepath=str(ROOT / 'assets/characters/zombie_face_ref/ZombieFaceRef.blend'))
obj = bpy.data.objects['SKM_ZombieFaceRef']
me = obj.data
kb = me.shape_keys.key_blocks
states = {}
for name in ('Basis', 'CloseJaw'):
    states[name] = np.array([v.co[:] for v in kb[name].data], dtype=np.float64) * 1000.0

def nearest(pts, target):
    d = np.linalg.norm(pts - np.array(target, dtype=np.float64), axis=1)
    i = int(np.argmin(d))
    return [round(float(v), 1) for v in pts[i]]

landmarks = {
    'glabella': (0, -135, 1745), 'brow_r': (32, -125, 1738), 'brow_l': (-32, -125, 1738),
    'eye_r': (32, -120, 1719), 'eye_l': (-32, -120, 1719),
    'nose_tip': (0, -150, 1675), 'subnasale': (0, -125, 1655),
    'upper_lip': (0, -130, 1645), 'mouth_corner_r': (47, -115, 1627),
    'lower_lip': (0, -115, 1585), 'chin': (0, -95, 1560),
    'ear_canal_r': (84, 10, 1705), 'jaw_angle_r': (60, -10, 1600),
}
out = {"landmarks_mm": {}, "extrema": {}}
for st, pts in states.items():
    out["landmarks_mm"][st] = {k: nearest(pts, v) for k, v in landmarks.items()}
    x, y, z = pts.T
    head = (z > 1500) & (np.abs(x) < 140)
    chinmask = (np.abs(x) < 18) & (z < 1605) & (z > 1450) & (y < -60)
    out["extrema"][st] = {
        "head_top_z": round(float(z[head].max()), 1),
        "bizygomatic_width": round(float(2 * np.abs(x[(z > 1660) & (z < 1720) & (y > -90) & (y < -25)]).max()), 1),
        "nose_tip_frontmost_y": round(float(y[(np.abs(x) < 12) & (z > 1630) & (z < 1720)].min()), 1),
        "pogonion_frontmost_chin": [round(float(v), 1) for v in pts[chinmask][np.argmin(y[chinmask])]],
        "gnathion_lowest_chin_z": round(float(z[(np.abs(x) < 20) & (z > 1500) & (z < 1605) & (y < -60)].min()), 1),
        "mouth_width_mm": round(float(2 * abs(out["landmarks_mm"][st]["mouth_corner_r"][0])), 1),
    }

# Derived closed-state (anatomy) ratios: thirds from hairline proxy (forehead top of face)
c = out["landmarks_mm"]["CloseJaw"]
top = out["extrema"]["CloseJaw"]["head_top_z"]
chin_z = c["chin"][2]
brow_z = (c["brow_r"][2] + c["brow_l"][2]) / 2
nosebase_z = c["subnasale"][2]
face_top = brow_z + (brow_z - nosebase_z)  # upper third extrapolated = hairline proxy
thirds = [face_top - brow_z, brow_z - nosebase_z, nosebase_z - chin_z]
out["derived_closed"] = {
    "head_height_top_to_chin_mm": round(top - chin_z, 1),
    "eye_line_midpoint_error_mm": round(((top + chin_z) / 2) - (c["eye_r"][2] + c["eye_l"][2]) / 2, 1),
    "thirds_brow_nosebase_chin_mm": [round(float(v), 1) for v in thirds],
    "interpupillary_mm": round(abs(c["eye_r"][0] - c["eye_l"][0]), 1),
    "bizygomatic_to_headheight": round(out["extrema"]["CloseJaw"]["bizygomatic_width"] / (top - chin_z), 3),
    "ear_expected_top_z_brow": round(float(brow_z), 1),
    "ear_expected_bottom_z_nosebase": round(float(nosebase_z), 1),
}
refs = GATE / 'refs'
refs.mkdir(parents=True, exist_ok=True)
(refs / 'anatomy_measurements.json').write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
