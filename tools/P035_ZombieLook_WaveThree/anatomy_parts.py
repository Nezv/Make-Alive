"""Plain Python: the bones, muscles and skin of BodyParts3D as one npz (P318). Reads the OBJs straight out of the zip.

    python -I tools/P035_ZombieLook_WaveThree/anatomy_parts.py

BodyParts3D, (c) The Database Center for Life Science, licensed under CC Attribution 4.0 International.
Download (into work/gated/zombie_mh/anatomy/download/): https://dbarchive.biosciencedbc.jp/en/bodyparts3d/download.html
    isa_BP3D_4.0_obj_99.zip, isa_element_parts.txt
"""
import collections
import csv
import json
import re
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / 'work/gated/zombie_mh/anatomy'
# the big muscles and the sternum are filed by their parts, outside the two organ concepts
BY_NAME = {'muscle': r'(pectoralis major|deltoid|trapezius|latissimus|rectus abdominis)$|'
                     r'head of .*(biceps|triceps|gastrocnemius|pronator teres)|(rectus femoris|vastus \w+)$',
           'bone': r'manubrium|body of sternum|xiphoid process'}
KINDS = {'bone': 'bone organ', 'cartilage': 'cartilage organ', 'muscle': 'muscle organ', 'skin': 'skin', 'tooth': 'tooth'}


def read_obj(text):
    verts, tris = [], []
    for line in text.splitlines():
        if line.startswith('v '):
            verts.append(line.split()[1:4])
        elif line.startswith('f '):
            f = [int(x.split('/')[0]) - 1 for x in line.split()[1:]]
            tris += [(f[0], f[k], f[k + 1]) for k in range(1, len(f) - 1)]
    return np.array(verts, np.float32), np.array(tris, np.int32)


def main():
    rows = list(csv.reader(open(FOLDER / 'download/isa_element_parts.txt', encoding='utf-8'), delimiter='\t'))[1:]
    members, names = collections.defaultdict(set), {}
    for concept, name, element in rows:
        members[concept].add(element)
        names[concept] = name
    kind, best = {}, {}
    for label, concept_name in KINDS.items():
        for concept, name in names.items():
            if name == concept_name:
                for element in members[concept]:
                    kind[element] = label
    for concept, elements in members.items():       # the most specific concept names the part
        for element in elements:
            if element not in best or len(elements) < len(members[best[element]]):
                best[element] = concept
    for element, concept in best.items():
        for label, pattern in BY_NAME.items():
            if element not in kind and re.search(pattern, names[concept]) and not re.search('arter|vein|nerve|branch', names[concept]):
                kind[element] = label
    save, index = {}, []
    with zipfile.ZipFile(FOLDER / 'download/isa_BP3D_4.0_obj_99.zip') as z:
        files = {Path(n).stem: n for n in z.namelist() if n.endswith('.obj')}
        for element in sorted(kind):
            if element not in files:
                continue
            verts, tris = read_obj(z.read(files[element]).decode('utf-8', 'replace'))
            save[f'{element}/v'], save[f'{element}/t'] = verts, tris
            index.append({'id': element, 'kind': kind[element], 'name': names[best[element]]})
    np.savez_compressed(FOLDER / 'parts.npz', **save)
    (FOLDER / 'parts.json').write_text(json.dumps(index, indent=1), encoding='utf-8')
    print('PARTS', dict(collections.Counter(p['kind'] for p in index)), 'of', len(kind))


main()
