"""The garments this pipeline makes, and which one a run is for (P258, Wave Four).

Every script here reads the item from the environment variable P258_ITEM (default: jacket):

    set P258_ITEM=sweatshirt            (PowerShell: $env:P258_ITEM = 'sweatshirt')
    python tools/unreal/live.py run tools/P258_Clothes_WaveFour/garment/import_ue.py P258_ITEM=sweatshirt

Plain Python: Blender, Unreal and the system Python all import it.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

ITEMS = {
    'jacket': dict(
        title='Bomber jacket',
        source='library/references/ref_3D_woman_jacket.glb',
        turn=-19.5,             # degrees about z in prep.py: the source stands turned; its mirror image fits itself best here
        scale=0.68,             # source units to metres: neck top to cuff 0.65 m, hem 0.28 m wide, on a 165 cm woman
        copy=None,              # the source holds one jacket
        triangles=50000,        # LOD0's
        segment='form',         # a dress form inside: segment.py
        delight=0.6,            # bake.py: how much of the light Tripo painted into the colour is taken out
        lift=0.85,              # m, the mesh's z = 0 above the floor in shots_ue.py: the cuffs
    ),
    'sweatshirt': dict(
        title='Hooded sweatshirt',
        source='library/references/ref_3D_sweatshirt.glb',
        turn=-18.5,             # degrees about z in prep.py: the source stands turned, like the jacket's
        scale=2.2,              # source units to metres: hem to hood top 0.81 m, hem band 0.27 m wide, hood 0.26 m wide
        copy=None,              # Tripo made two takes side by side; the reference keeps only the one at -x (12-18)
        triangles=50000,        # LOD0's
        segment='shell',        # double-walled cloth, no form: sides.py, then segment.py
        delight=0.95,
        roughness=(0.72, 0.95), # bake.py: Tripo's map (median 0.32) drew cotton as satin
        specular=0.2,           # import_skm.py (the engine's default is 0.5): the New Game screen's lamps drew it as satin still
        lift=0.9,               # m: the hem
    ),
    'zippered': dict(
        title='Zippered jacket',
        source='library/references/ref_3D_zippered.glb',
        turn=90,                # degrees about z in prep.py: the source faces -x with its arms along y
        scale=1.15,             # source units to metres: collar top to hem 0.67 m, hem 0.37 m wide
        copy=None,              # one closed garment
        triangles=50000,        # LOD0's
        segment='shell',        # double-walled cloth like the sweatshirt
        delight=0.9,
        specular=0.35,
        albedo=0.05,            # bake.py: the colour's middle, linear: worn charcoal leather, where Tripo's was silver
        roughness=(0.5, 0.75),  # bake.py: worn leather
        metallic=0.0,           # bake.py: cap; the source's 0.07-0.4 metallic over the whole cloth darkened it
        lift=0.9,
    ),
}

# fit.py: how each garment sits on the MetaHuman bodies. ease: its chest's girth against the body's (just under the
# arms; girth: the garment's half-width and half-depth there, where they cannot be measured); lift: m its armpit sits above the body's; scale_F / scale_M: a fixed scale instead of the ease's.
FITS = {
    'jacket': dict(ease=1.28, lift=0.0, girth=(0.165, 0.149), fused=0.12, hide_trim=0.06),
    'sweatshirt': dict(ease=1.30, lift=0.0, pit_below=0.05, hood=True),  # the hood would rest on the shoulders: hung by the armpit
    'zippered': dict(ease=1.28, lift=0.0),
}
for _name, _fit in FITS.items():
    ITEMS[_name]['fit'] = _fit

NAME = os.environ.get('P258_ITEM', 'jacket')
if NAME not in ITEMS:
    raise SystemExit(f'P258_ITEM={NAME}: not one of {sorted(ITEMS)}')
ITEM = ITEMS[NAME]
CAP = NAME[:1].upper() + NAME[1:]
OUT = ROOT / f'work/gated/P258_{NAME}'          # what publish.py links into library/outputs/P258_Clothes/WaveFour
CACHE = OUT / 'cache'
TEX = OUT / 'textures'
SOURCE = ROOT / ITEM['source']
UE_DIR = f'/Game/Authored/Clothes/{CAP}'
UE_MESH = f'SM_{CAP}'
UE_MATERIAL = f'MI_{CAP}'
