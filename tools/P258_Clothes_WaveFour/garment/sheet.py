"""The LOD sheet of a garment from the Unreal pictures (P258, Wave Four). Plain Python with Pillow.

    python tools/P258_Clothes_WaveFour/garment/sheet.py [angle=30]          (P258_ITEM: items.py)

Reads work/gated/P258_<item>/shots/ (shots_ue.py) and <item>_lods.txt (lods.py). Writes
work/gated/P258_<item>/<item>_lods_<angle>.jpg: one column per LOD, lit above and wireframe below, each labelled with
its triangle count. Unreal draws a movable mesh's wireframe in a faint purple; the sheet stretches those lines to light grey
(brightness only, nothing drawn in).
"""
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from items import ITEM, NAME, OUT  # noqa: E402

ANGLE = sys.argv[1] if len(sys.argv) > 1 else '30'
CELL_W, CELL_H = 560, 644
FONT = 'C:/Windows/Fonts/'

counts = {}
for line in (OUT / f'{NAME}_lods.txt').read_text(encoding='utf8').splitlines():
    m = re.match(r'LOD(\d)\s+(\d+) triangles', line)
    if m:
        counts[int(m.group(1))] = int(m.group(2))
lods = sorted(counts)
sheet = Image.new('RGB', (CELL_W * len(lods) + 40, CELL_H * 2 + 250), '#181d21')
draw = ImageDraw.Draw(sheet)


def text(xy, s, size, colour='#e3e3de', face='segoeuib'):
    draw.text(xy, s, font=ImageFont.truetype(FONT + face + '.ttf', size), fill=colour)


text((26, 22), 'MAKE ALIVE   /   P258 CLOTHES   /   WAVE 04', 20, '#bfc698', 'consolab')
text((24, 52), f'{ITEM["title"]}, LOD0-LOD{lods[-1]}  ·  Unreal 5.8, forced LOD, view {ANGLE}°', 40)
draw.line((26, 118, sheet.width - 26, 118), '#535c5e', 2)
for col, i in enumerate(lods):
    x = 20 + col * CELL_W
    for row, suffix in enumerate(('', '_wire')):
        pic = Image.open(OUT / f'shots/lod{i}_{ANGLE}{suffix}.png').convert('RGB')
        if suffix:
            lines = np.asarray(pic).max(axis=2).astype(float)
            top = np.percentile(lines[lines > 3], 99.5) if (lines > 3).any() else 255.0
            grey = np.clip(lines * (235.0 / top), 0, 255)
            pic = Image.fromarray(np.stack([grey * 0.92, grey * 0.94, grey * 0.86], axis=2).astype(np.uint8))
        pic.thumbnail((CELL_W - 12, CELL_H - 12), Image.Resampling.LANCZOS)
        sheet.paste(pic, (x + (CELL_W - pic.width) // 2, 130 + row * CELL_H))
    text((x + 14, 130 + 2 * CELL_H + 4), f'LOD{i}', 34)
    text((x + 14, 130 + 2 * CELL_H + 52), f'{counts[i]:,} triangles', 24, '#bfc698', 'consola')
target = OUT / f'{NAME}_lods_{ANGLE}.jpg'
sheet.save(target, quality=92, subsampling=0)
print('SHEET', target)
