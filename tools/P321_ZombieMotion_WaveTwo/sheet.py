"""Quick point-cloud contact sheet of the crawler clips (side, front-quarter and top views), for tuning.
python tools/P321_ZombieMotion_WaveTwo/sheet.py [clip ...]"""
import sys
import numpy as np
from PIL import Image, ImageDraw
from pathlib import Path
root = Path(__file__).resolve().parents[2]
tmp = root / 'work/crawltest'
clips = sys.argv[1:] or ['CrawlerIdle', 'CrawlerCrawl', 'CrawlerGallop', 'CrawlerPounce', 'CrawlerGetUp', 'CrawlerDrop']
cols, cell = 8, 190
views = [(np.radians(90), 0), (np.radians(35), 0), (np.radians(90), 1)]  # yaw from the front, top-down flag
pic = Image.new('RGB', (cols * cell, len(clips) * len(views) * cell // 1), '#16202b')
draw = ImageDraw.Draw(pic)
row = 0
for clip in clips:
    v = np.load(tmp / (clip + '.npy'))
    pick = np.linspace(0, len(v) - 1, cols).round().astype(int)
    for yaw, top in views:
        for i, k in enumerate(pick):
            x, y, z = v[k].T
            ox, oy = i * cell + cell // 2, row * cell + cell - 20
            if top:
                a, b, depth = x, y, z
                oy = row * cell + cell // 2
            else:
                a = -y * np.sin(yaw) + x * np.cos(yaw)
                b = z
                depth = y * np.cos(yaw) + x * np.sin(yaw)
            s = .9
            draw.line((i * cell, oy, i * cell + cell, oy), '#445') if not top else None
            for j in np.argsort(-depth)[::3]:
                c = int(np.clip(150 - depth[j] * 1.4, 50, 255))
                draw.point((ox + a[j] * s, oy - b[j] * s if not top else oy + b[j] * s), (c, c, c))
            draw.text((i * cell + 4, row * cell + 2), f'{clip[7:]} {k}', fill='#bfc698')
        row += 1
pic.save(tmp / 'sheet.png')
print(tmp / 'sheet.png')
