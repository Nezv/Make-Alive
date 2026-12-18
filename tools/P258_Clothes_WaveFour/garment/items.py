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
        scale=0.68,             # source units to metres: neck top to cuff 0.65 m, hem 0.28 m wide, on a 165 cm woman
        copy=None,              # the source holds one jacket
        segment='form',         # a dress form inside: segment.py
        open_rims=3,            # front, neck and hem in one; two cuffs (cut.py keeps the longest this many open)
        quads=16000,            # retopo.py: QuadriFlow's target over the whole closed surface
        guide=200000,           # retopo.py: triangles of the smoothed surface QuadriFlow follows
        lift=0.85,              # m, the mesh's z = 0 above the floor in shots_ue.py: the cuffs
    ),
    'sweatshirt': dict(
        title='Hooded sweatshirt',
        source='library/references/ref_3D_woman_sweatshirt.glb',
        scale=2.2,              # source units to metres: hem to hood top 0.81 m, hem band 0.27 m wide, hood 0.26 m wide
        copy=-1,                # the source holds two closed hoodies side by side (two takes of one garment); the one
                                # at -x faces -y like the jacket and has the straighter zip
        segment='shell',        # double-walled cloth, no form: sides.py, then segment.py
        roughness=(0.72, 0.95), # bake.py: Tripo's map (median 0.32) drew cotton as satin
        openings=[(0.02, -0.03, 0.05), (0.04, -0.07, 0.58), (0.52, 0.11, 0.06), (-0.47, -0.22, 0.06)],
                                # m, after shell.py: hem, hood, cuffs (cut.py keeps the rim nearest each open; the
                                # pocket mouths and any other hole are closed)
        quads=23000,            # both walls: about 14k stay on the outside
        guide=400000,
        lift=0.9,               # m: the hem
    ),
    'zippered': dict(
        title='Zippered jacket',
        source='library/references/ref_3D_zippered.glb',
        turn=90,                # degrees about z in prep.py: the source faces -x with its arms along y
        scale=1.15,             # source units to metres: collar top to hem 0.67 m, hem 0.37 m wide
        copy=None,              # one closed garment
        segment='shell',        # double-walled cloth like the sweatshirt
        openings=[(-0.01, -0.02, 0.03), (-0.02, -0.03, 0.64), (0.52, -0.17, 0.14), (-0.55, -0.17, 0.14)],
                                # m, after shell.py: hem, neck, cuffs; the holes down the zip are closed
        quads=23000,
        guide=400000,
        metallic=0.0,           # bake.py: cap; the source's 0.07-0.4 metallic over the whole cloth darkened it
        voxel=0.003,            # retopo.py: m, the guide is remeshed in voxels this size first: the zip's channel
                                # (narrower) closes, the two walls (6 mm apart) stay apart
        lift=0.9,
    ),
}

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
