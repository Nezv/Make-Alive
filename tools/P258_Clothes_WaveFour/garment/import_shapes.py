"""Unreal editor: the survivors' body shapes (Slim, Heavy, Broad) as morph targets on the body and on every garment (P258).

  python tools/unreal/live.py run tools/P258_Clothes_WaveFour/garment/import_shapes.py [SEX=FM] [ONLY=Body,jeans,Jacket]

body_shapes.py worked out how far places on the skin move in each shape (work/gated/P258_fit/shapes_<S>.json);
UMutableGraphLib::AddShapeMorphs gives each mesh, on all its LODs, the same smooth field. build_pilot.py links them to the
parameters BodySlim, BodyHeavy and BodyBroad. The body is a copy of the MetaHuman's, /Game/Characters/Hero/Shaped/SKM_Body_<S>:
licensed like the original, so it stays out of git with it, and this script makes it again on each PC.
"""
import json
import os
import sys
import time
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from items import ROOT  # noqa: E402

BODY = '/Game/Characters/Hero/MetaHumans/MHC_Hero%s/Body/SKM_MHC_Hero%s_BodyMesh'
SHAPED = '/Game/Characters/Hero/Shaped'
MUTABLE = '/Game/Authored/Characters/Mutable'
WAVE3 = ('polo', 'overcoat', 'jeans', 'boots')
WAVE4 = ('Jacket', 'Sweatshirt', 'Zippered')
assets = unreal.EditorAssetLibrary
_fields = {}


def shape(mesh, s):
    """The three morph targets on one skeletal mesh of sex s ('F' or 'M'), saved."""
    if s not in _fields:
        d = json.loads((ROOT / f'work/gated/P258_fit/shapes_{s}.json').read_text())
        _fields[s] = ([unreal.Name(n) for n in d['names']], [unreal.Vector(*p) for p in d['points']],
                      [unreal.Vector(*p) for one in d['deltas'] for p in one])
    t = time.time()
    said = unreal.MutableGraphLib.add_shape_morphs(mesh, *_fields[s])
    if said.startswith('ERROR') or not said.endswith('3 morph targets on the mesh'):
        raise RuntimeError(f'{mesh.get_name()}: {said}')
    assets.save_loaded_asset(mesh)
    unreal.log(f'[P258 shapes] {mesh.get_name()}: {said} ({time.time() - t:.1f} s)')


if 'LIVE' in globals():
    only = [x for x in os.environ.get('ONLY', '').split(',') if x]
    for s in os.environ.get('SEX', 'FM'):
        if not only or 'Body' in only:
            sex = {'F': 'Female', 'M': 'Male'}[s]
            path = f'{SHAPED}/SKM_Body_{s}'
            if assets.does_asset_exist(path):
                assets.delete_asset(path)
            body = assets.duplicate_asset(BODY % (sex, sex), path)
            if body is None:
                raise RuntimeError(f'{path}: could not copy the MetaHuman body (tools/unreal.ps1 -Hero makes it)')
            shape(body, s)
        for folder, names in (('Wave3_M1', WAVE3), ('Wave4', WAVE4)):
            for n in names:
                if not only or n in only:
                    mesh = unreal.load_asset(f'{MUTABLE}/{folder}/SKM_{n}_{s}')
                    if mesh is None:
                        raise RuntimeError(f'{folder}/SKM_{n}_{s}: missing')
                    shape(mesh, s)
    unreal.log('[P258 shapes] done')
