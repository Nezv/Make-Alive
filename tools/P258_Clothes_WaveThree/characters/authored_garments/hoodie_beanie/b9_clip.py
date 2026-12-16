"""Writes assets/garments/wave3/beanie/beanie_<SEX>_hairclip.json: the data the Mutable crown-hair clip needs (metres, character space, Z up, -Y front)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from hkit import WORK, OUTA
sex = os.environ.get("SEX", "F")
with bpy.data.libraries.load(os.path.join(WORK, f"beanie_{sex}_geo.blend")) as (src, dst):
    dst.objects = ["garment"]
m = json.loads(dst.objects[0]["meta"])
out = {
    "about": "Crown-hair clip for the beanie. Hair vertices/strands whose height is above rim_z[azimuth] and inside the cap are pulled toward the scalp "
             "to scalp+compress_offset (smoothly over fade_m above the rim); hair below the rim is untouched, so side/back locks hang out under the cuff. "
             "The beanie's HairClip vertex colour carries the same mask (R=1 under the cap, G=0 at the rim to 1 at fade_m above it, B=1 on the cuff).",
    "units": "metres, character space, Z up, front = -Y (x100 for Unreal cm)",
    "head_centre": m["centre"], "head_top": m["head_top"],
    "azimuth_deg_0_front_90_left": m["rim_azimuth_deg"], "rim_z": m["rim_z"],
    "fade_m": 0.025, "compress_offset": 0.0045, "knit_offset_from_skull": m["off_cap"], "cuff_offset_from_skull": m["off_cuff"], "cuff_height": m["cuff_h"],
    "bone": "head",
}
json.dump(out, open(os.path.join(OUTA, f"beanie_{sex}_hairclip.json"), "w"), indent=1)
print("clip json", sex)
