"""The hero's look, tried in steps (S099): face blend, skin tone, hair and body of her spec changed one person at a time, drawn by
pool_sheet.py (a face picture and a body picture each) beside the reference.

    tools/unreal.ps1 -Hero -HeroRender -HeroScript hero_variants.py     (env SHEET_OUT, SHEET_BODIES, SHEET_WAIT)

pool_sheet.py draws whatever `generate.generate` returns, so a stand-in `generate` is put in its place: hero_female.json with the
changes of each line of VARIANTS. Env HERO_ONLY (V1,V3) draws only those."""
import copy
import json
import os
import runpy
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = json.loads((HERE / 'hero_female.json').read_text(encoding='utf-8'))

FACES = {'A': {'Tuya': .5, 'Jelena': .25, 'Celeste': .25}, 'B': {'Tuya': .6, 'Lani': .2, 'Aera': .2},
         'C': {'Jelena': .5, 'Tuya': .5}, 'D': {'Ada': .4, 'Tuya': .4, 'Aera': .2}}
SKINS = {'S1': (.15, .93), 'S2': (.40, .93), 'S3': (.65, .93)}
HAIRS = {'H1': 'WI_Hair_M_SideSweptFringe', 'H2': 'WI_Hair_M_BobStraight', 'H3': 'WI_Hair_M_BobBangs'}
BODIES = {'B1': {'Masculine/Feminine': 1.0, 'Chest': 86.0, 'Underbust': 71.0, 'Waist': 62.0, 'Hip': 94.0, 'Thigh': 52.0, 'Fat': -0.2, 'Muscularity': -0.7},
          'B2': {'Masculine/Feminine': 1.0, 'Chest': 88.0, 'Underbust': 72.0, 'Waist': 64.0, 'Hip': 96.0, 'Thigh': 53.0, 'Fat': 0.0, 'Muscularity': -0.8}}
# id: face, skin, hair, body
VARIANTS = {'V1': 'A S1 H1 B1', 'V2': 'A S2 H1 B1', 'V3': 'A S3 H1 B1', 'V4': 'B S2 H2 B1',
            'V5': 'C S2 H3 B1', 'V6': 'D S2 H1 B2', 'V7': 'A S2 H2 B2', 'V8': 'A S2 H3 B1'}
# second round (HERO_SET=faces2): the pale skin (S1 read right), her hair and body, only the face blend changes; a negative weight
# pushes the face away from that preset (the weights are divided by their sum, so they stay at 1 together)
SKINS['S4'] = (.20, .93)
FACES.update({'W1': {'Tuya': .6, 'Jelena': .2, 'Lani': .1, 'Aera': .1}, 'W2': {'Tuya': .5, 'Ada': .3, 'Jelena': .2},
              'W3': {'Tuya': 1.4, 'Aera': -.2, 'Lani': -.2}, 'W4': {'Jelena': .5, 'Ada': .5},
              'W5': {'Tuya': .5, 'Celeste': .25, 'Ada': .25}, 'W6': {'Tuya': .7, 'Etta': .3},
              'W7': {'Tuya': 1.0}, 'W8': {'Tuya': .6, 'Sunita': .2, 'Lani': .2}})
if os.environ.get('HERO_SET') == 'faces2':
    VARIANTS = {k.replace('W', 'U'): '%s S4 H1 B1' % k for k in ('W1', 'W2', 'W3', 'W4', 'W5', 'W6', 'W7', 'W8')}
ONLY = [x for x in os.environ.get('HERO_ONLY', '').split(',') if x] or list(VARIANTS)


def generate(seed, count, package, prefix):
    people = []
    for vid in ONLY:
        f, s, h, b = VARIANTS[vid].split()
        p = copy.deepcopy(SPEC)
        pid = '%s_%s' % (vid, VARIANTS[vid].replace(' ', ''))
        p['id'], p['name'], p['package'], p['sex'], p['age'] = pid, prefix + pid, package, 'female', 25
        p['face'] = {'presets': FACES[f], 'head_scale': 1.0}
        p['skin']['u'], p['skin']['v'] = SKINS[s]
        p['groom']['hair'] = HAIRS[h]
        p['body']['constraints'].update(BODIES[b])
        p['body']['bmi'] = 20.0
        p['build'] = {'pipeline': 'OPTIMIZED', 'quality': 'MEDIUM', 'path': package + '/Built/' + pid, 'common': package + '/Built/Common'}
        people.append(p)
    return people


fake = types.ModuleType('generate')
fake.generate = generate
sys.modules['generate'] = fake
runpy.run_path(str(HERE / 'pool_sheet.py'), run_name='__main__')
