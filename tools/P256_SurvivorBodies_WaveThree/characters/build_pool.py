"""Builds the pool (S100) in Unreal: every pool/P*.json through build_hero.py. No window.
    tools/unreal.ps1 -Hero -HeroScript build_pool.py
Env: POOL_ONLY=P001,P002 builds just those; POOL_CLOUD=1 also runs the cloud steps and the MetaHuman build (needs the Epic
sign-in, NOTES.md); HERO_STAGES overrides the stage list."""
import os
import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
only = [x for x in os.environ.get('POOL_ONLY', '').split(',') if x]
files = sorted((HERE / 'pool').glob('P*.json'))
if only:
    files = [f for f in files if f.stem in only]
os.environ['HERO_SPECS'] = ';'.join(str(f) for f in files)
if 'HERO_STAGES' not in os.environ and not os.environ.get('POOL_CLOUD'):
    os.environ['HERO_STAGES'] = 'create,face,body,skin,eyes,groom'
runpy.run_path(str(HERE / 'build_hero.py'), run_name='__main__')
