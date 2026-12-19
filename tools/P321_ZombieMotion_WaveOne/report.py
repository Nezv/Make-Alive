"""Summarize just this run and collect the original Unreal captures for the output thread."""
from pathlib import Path
from collections import Counter
import re,json,sys,shutil
root=Path(__file__).resolve().parents[2]
out=root/'work/gated/slow_walkers'
run=Path(sys.argv[1])
log=(run/'game.log').read_text(encoding='utf8',errors='replace')
frames=json.loads((root/'work/slowtest/animation_checks.json').read_text())
changes=re.findall(r'LogMAZombie: Walker (\w+) AS_(\w+) speed=([\d.]+)',log)
counts=Counter(label for actor,label,speed in changes)
print('Transitions',counts)
population=[s.split('CITY WALKERS ')[1] for s in log.splitlines() if 'CITY WALKERS seeded ' in s]
print(population)
views=[s.split('VERIFY walkers ')[1] for s in log.splitlines() if 'VERIFY walkers ' in s]
print(views)
errors=[s[:260] for s in log.splitlines() if 'Fatal error' in s or 'Ensure condition failed' in s or ': Error:' in s or ('LoadErrors:' in s and 'SlowWalker' in s)]
print('Game errors',len(errors),errors[:3])
assert 'VERIFY end: done' in log and counts.keys()>=frames.keys() and views and all(not v.startswith('0 ') for v in views)
assert not any('SlowWalker' in s or 'Fatal error' in s for s in errors)
summary={'population':population,'views':views,'state_entries':counts,'blender_checks':frames,'game_errors':errors}
(out/'Checks.json').write_text(json.dumps(summary,indent=2))
for path in run.glob('[3-9]_*.png'):
 shutil.copyfile(path,out/('City_'+path.name[2:]))


