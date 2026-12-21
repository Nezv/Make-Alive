"""Stick-figure contact sheet of the retargeted clips (side and 3/4 views), one PNG per clip + sheet.png, for checking
the poses against the floor. Reads work/gated/P337/dump.
python tools/P337_ZombieAnim_WaveOne/sheet.py [clip ...]
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parents[2]
tmp = root / 'work/gated/P337/dump'
out = root / 'work/gated/P337'
info = json.loads((root / 'assets/zombies/anim/clips.json').read_text())
bone_info = json.loads((tmp / 'bones.json').read_text())
names, parents = bone_info['bones'], bone_info['parents']
clips = sys.argv[1:] or list(info)
cols, cell = 8, 190
SCALE = cell / 205.0  # cm -> px
font = ImageFont.truetype('C:/Windows/Fonts/consolab.ttf', 11)

# One line per bone: its head to its tail (or to the reference child's head when it has one).
LINES = []
refs = json.loads((root / 'work/gated/P337/map.json').read_text()).get('direction_ref', {}) if (root / 'work/gated/P337/map.json').exists() else {}
for i, n in enumerate(names):
    if n == 'root':
        continue
    LINES.append((i, i))  # head -> tail (joints store head, tail)


def draw_view(draw, joints, frame, x0, y0, yaw_deg, tilt_deg=8.0):
    yaw, tilt = np.radians(yaw_deg), np.radians(tilt_deg)
    r = np.array([[np.cos(yaw), -np.sin(yaw), 0], [np.sin(yaw), np.cos(yaw), 0], [0, 0, 1]])
    p = np.array([[np.cos(tilt), 0, np.sin(tilt)], [0, 1, 0], [-np.sin(tilt), 0, np.cos(tilt)]])
    ox, oy = x0 + cell // 2, y0 + cell - 24
    # floor
    draw.line((x0, oy, x0 + cell, oy), '#3b4750')
    items = []
    for bi, j in joints.items():
        head = (j[:3] - [0, 0, 0]) @ r.T
        tail = (j[3:6]) @ r.T
        items.append((head, tail))
    # project: side view looks from +X (character's left): screen x = -y (forward is -y -> right), screen y = z
    for head, tail in items:
        hx, hy, hz = head[0], head[1], head[2]
        tx, ty, tz = tail[0], tail[1], tail[2]
        sx = lambda X, Y: (X * np.sin(yaw) * -1 if False else X)
        # after yaw rotation: screen right = -Y' (so facing -Y is to the right), up = Z, depth = X'
        a0, b0, d0 = -hy, hz, hx
        a1, b1, d1 = -ty, tz, tx
        lum = int(np.clip(235 - (d0 + d1) * .5 * 1.3, 80, 255))
        draw.line((ox + a0 * SCALE, oy - b0 * SCALE, ox + a1 * SCALE, oy - b1 * SCALE), (lum, lum, lum), 2)
        R = 2.2
        draw.ellipse((ox + a1 * SCALE - R, oy - b1 * SCALE - R, ox + a1 * SCALE + R, oy - b1 * SCALE + R), fill=(255, 190, 120))


def sheet_for(clip):
    act = np.load(tmp / (clip + '_joints.npy'))
    c = info.get(clip, {})
    views = [(38, '3/4'), (0, 'side')]
    pick = np.linspace(0, len(act) - 1, cols).round().astype(int)
    pic = Image.new('RGB', (cols * cell, len(views) * cell + 20), '#16202b')
    draw = ImageDraw.Draw(pic)
    draw.text((6, 4), '%s  %d frames  %.2f s  %s  <- %s' % (clip, c.get('frames', len(act)), c.get('seconds', 0),
              'loop' if c.get('loop') else 'one-shot', c.get('source_action', '?')), fill='#e9ede2', font=font)
    for vi, (yaw, vname) in enumerate(views):
        for ci, k in enumerate(pick):
            joints = {i: act[k, i] for i in range(len(act[k]))}
            x0, y0 = ci * cell, 20 + vi * cell
            draw.text((x0 + 4, y0 + 2), 'f%d %s' % (k, vname), fill='#bfc698', font=font)
            draw_view(draw, joints, k, x0, y0, yaw)
    pic.save(out / ('sheet_%s.png' % clip))
    return pic


pics = [sheet_for(c) for c in clips]
w, h = pics[0].size
allp = Image.new('RGB', (w, h * len(pics)), '#11161a')
for i, p in enumerate(pics):
    allp.paste(p, (0, i * h))
allp.save(out / 'sheet.png')
print(out / 'sheet.png')
