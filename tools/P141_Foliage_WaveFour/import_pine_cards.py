"""Unreal editor (full editor: the LODs need its mesh editor subsystem): the P335 pine card trees (pine_01_a/b/c)
into /Game/CityKit/Trees, using the pine card atlas (assets/trees/cards/T_Pine_Cards_CA/N.png, T_Pine_Bark_C.png).

    python tools/unreal/live.py run tools/P141_Foliage_WaveFour/import_pine_cards.py [ONLY=pine_01_a,pine_01_b]

Reuses tools/P141_Foliage_WaveThree/import_cards.py's material recipe, textures and import_card_tree() unchanged except
for the textures/materials it builds: M_PineNeedles (masked, two-sided, pine atlas + normal map, inner crown shade) and
M_PineTrunk (pine bark, the trunk's own Poly Haven UVs, tiling 1:1), both with the WaveOne wind code.
Only trees.json entries whose "atlas" is "T_Pine_Cards" are imported; existing trees are left alone.
P347: distant wind cost is bounded at run time by HISM WorldPositionOffsetDisableDistance per corridor tier
(MACityCorridorProps.cpp); the materials keep their wind code so near trees still sway.
"""
import json
import os
import runpy
from pathlib import Path

import unreal

ROOT = Path(__file__).resolve().parents[2]
BASE = runpy.run_path(str(ROOT / "tools/P141_Foliage_WaveThree/import_cards.py"))
BASE["_MADE"].clear()


def pine_materials():
    """{slot: material} from the pine atlas (made once a run); replaces import_cards.materials for this module."""
    if not BASE["_MADE"]:
        atlas = BASE["texture"]("T_Pine_Cards_CA.png")
        atlas_n = BASE["texture"]("T_Pine_Cards_N.png", normal=True)
        bark = BASE["texture"]("T_Pine_Bark_C.png")
        BASE["_MADE"]["needles"] = BASE["material"]("M_PineNeedles", atlas, atlas_n, masked=True)
        # the Poly Haven trunk keeps its own 0..1 UVs: one bark picture, no metre tiling
        BASE["_MADE"]["trunk"] = BASE["material"]("M_PineTrunk", bark, tiling=(1.0, 1.0))
    return BASE["_MADE"]


BASE["materials"] = pine_materials


def run():
    only = [s for s in os.environ.get("ONLY", "").split(",") if s]
    species = json.loads((ROOT / "assets/trees/trees.json").read_text(encoding="utf-8"))
    done = [BASE["import_card_tree"](s) for s in species
            if s.get("atlas") == "T_Pine_Cards" and (not only or s["id"] in only)]
    unreal.log(f"PINETREES imported {len(done)}")


if __name__ == "__main__":
    run()
