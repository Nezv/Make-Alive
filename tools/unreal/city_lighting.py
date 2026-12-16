"""Unreal editor (commandlet): the lighting plugin's master materials - the rig's window, lamp glass and pole, the
glass and the building master - into /MALighting/Materials. No map is needed. tools\\city.ps1 runs it (step
"lighting"); the old street makes the same materials while it places its lamps (S089/place.py).
"""
import sys
from pathlib import Path

import unreal

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS / "P245_Lighting_WaveOne" / "S089"))
sys.path.insert(0, str(TOOLS / "unreal"))
import materials  # noqa: E402
import world_materials  # noqa: E402

made = materials.make()
made["building"] = world_materials.master()
if not all(made.values()):
    raise RuntimeError(f"lighting materials missing: {made}")
unreal.log(f"CITYLIGHT built: {sorted(made)}")
