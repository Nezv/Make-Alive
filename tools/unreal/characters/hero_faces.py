"""The hero's face candidates: one picture of each feminine MetaHuman preset on her body, hair and skin, beside each other (S099).

    $env:SHEET_OUT = 'library/gated/S099/faces'; $env:SHEET_BODIES = '0'
    tools/unreal.ps1 -Hero -HeroRender -HeroScript hero_faces.py

pool_sheet.py draws whatever `generate.generate` returns, so this puts a stand-in `generate` in its place: her own spec
(hero_female.json) with the face replaced by one preset at a time. Env HERO_PRESETS (comma list) overrides the presets."""
import copy
import json
import os
import runpy
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC = json.loads((HERE / 'hero_female.json').read_text(encoding='utf-8'))
INFO = json.loads((HERE / 'presets_info.json').read_text(encoding='utf-8'))
FEMININE = [n for n, v in INFO.items() if v['body']['Masculine/Feminine'] >= 0.3] if 'body' in next(iter(INFO.values())) else []
if not FEMININE:
    FEMININE = [n for n, v in INFO.items() if v['Masculine/Feminine'] >= 0.3]
NAMES = [x for x in os.environ.get('HERO_PRESETS', '').split(',') if x] or FEMININE


def generate(seed, count, package, prefix):
    people = []
    for i, preset in enumerate(NAMES):
        p = copy.deepcopy(SPEC)
        pid = 'F%02d_%s' % (i + 1, preset.replace('-', ''))
        p['id'], p['name'], p['package'], p['sex'], p['age'] = pid, prefix + pid, package, 'female', 25
        p['face'] = {'presets': {preset: 1.0}, 'head_scale': 1.0}
        p['body']['bmi'] = 20.0
        p['build'] = {'pipeline': 'OPTIMIZED', 'quality': 'MEDIUM', 'path': package + '/Built/' + pid, 'common': package + '/Built/Common'}
        people.append(p)
    return people


fake = types.ModuleType('generate')
fake.generate = generate
sys.modules['generate'] = fake
runpy.run_path(str(HERE / 'pool_sheet.py'), run_name='__main__')
