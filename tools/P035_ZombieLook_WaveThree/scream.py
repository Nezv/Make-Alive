"""The snarling scream (P318): HeroMale's face rig posed, saved as neutral and posed positions per mesh.

    python tools/P035_ZombieLook_WaveThree/scream.py

Writes work/gated/zombie_mh/scream_heromale.npz (DNA coordinates: cm, Y up, face +Z). Any MetaHuman head shares
these meshes' UVs, so `posed - neutral` is applied to another head by UV correspondence.
"""
from pathlib import Path

import numpy as np

from dna import DNA

ROOT = Path(__file__).resolve().parents[2]
RIG = ROOT / 'unreal/Content/Characters/Hero/MetaHumans/MHC_HeroMale/Face/SKM_MHC_HeroMale_FaceMesh_DNA.uasset'
OUT = ROOT / 'work/gated/zombie_mh'
MESHES = ('head_lod1_mesh', 'teeth_lod1_mesh', 'eyeLeft_lod1_mesh', 'eyeRight_lod1_mesh')

# name (L and R where the rig has both) -> weight
BOTH = {'browDown': 1.0, 'browLateral': 0.7, 'eyeSquintInner': 0.35, 'noseWrinkle': 1.0, 'noseWrinkleUpper': 0.8,
        'noseNostrilDilate': 0.6, 'noseNasolabialDeepen': 0.8, 'mouthUpperLipRaise': 1.0, 'mouthLowerLipDepress': 0.7,
        'mouthStretch': 0.45, 'neckStretch': 1.0, 'neckMastoidContract': 0.8}
ONE = {'jawOpen': 1.0, 'jawOpenExtreme': 0.5, 'jawFwd': 0.15, 'tongueDown': 1.0, 'tongueIn': 0.5}


def controls(rig):
    names = set(rig.raw_controls)
    out = {f'CTRL_expressions.{n}{side}': w for n, w in BOTH.items() for side in 'LR'}
    out.update({f'CTRL_expressions.{n}': w for n, w in ONE.items()})
    missing = sorted(set(out) - names)
    assert not missing, f'no such control: {missing}'
    return out


def main():
    rig = DNA(RIG)
    pose = controls(rig)
    save = {}
    for name in MESHES:
        m = rig.meshes[name]
        posed = rig.posed(name, pose)
        sizes = np.array([len(f) for f in m['faces']])
        tongue = [j for j, n in enumerate(rig.joints) if 'Tongue' in n]
        save[f'{name}/tongue'] = np.array([w[np.isin(j, tongue)].sum() for w, j in m['weights']])
        save.update({f'{name}/neutral': m['positions'], f'{name}/posed': posed, f'{name}/uvs': m['uvs'],
                     f'{name}/layout_pos': m['layout_pos'], f'{name}/layout_uv': m['layout_uv'],
                     f'{name}/face_sizes': sizes, f'{name}/face_layouts': np.concatenate(m['faces'])})
        move = np.linalg.norm(posed - m['positions'], axis=1)
        print(f'SCREAM {name}: {len(posed)} verts, {int((move > 0.1).sum())} moved, max {move.max():.2f} cm')
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / 'scream_heromale.npz', **save)


if __name__ == '__main__':
    main()
