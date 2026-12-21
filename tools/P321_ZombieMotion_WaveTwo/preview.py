"""Textured preview GIFs of the crawler clips from Blender's evaluated skin (dump.py), in real time, with a ground grid that
scrolls at each clip's own speed: a planted paw that slides shows against it. Adapted from P321 WaveOne preview.py.
python tools/P321_ZombieMotion_WaveTwo/preview.py [--sheet] [clip ...]"""
from pathlib import Path
import sys, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy.spatial.transform import Rotation
root = Path(__file__).resolve().parents[2]


# raster, tangent, unit and dot: the same as tools/P035_ZombieLook_WaveFour/boots/project.py (that module reads a reference
# model when it is imported, so its helpers are copied here).
def dot(a, b):
    return (a * b).sum(-1, keepdims=True)


def unit(a):
    return a / np.maximum(1.e-10, np.linalg.norm(a, axis=-1, keepdims=True))


def tangent(p, t, n):
    a, b = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    (u, v), (r, s) = (t[:, 1] - t[:, 0]).T, (t[:, 2] - t[:, 0]).T
    sign = np.sign(u * s - r * v)[:, None]
    x = (a * s[:, None] - b * v[:, None]) * sign
    x = unit(x - n * dot(n, x))
    return x, np.cross(n, x) * sign


def raster(uv):
    """One bounding box per triangle, in batches of similar size."""
    lo = np.ceil(uv.min(1)).astype(int)
    wh = np.maximum(np.floor(uv.max(1)).astype(int) - lo + 1, 0)
    for i in range(0, len(uv), 220):
        ids = np.arange(i, min(i + 220, len(uv)))
        w, h = wh[ids].T
        count = w * h
        t = np.repeat(ids, count)
        j = np.arange(len(t)) - np.repeat(count.cumsum() - count, count)
        x, y = lo[t].T
        x += j % wh[t, 0]
        y += j // wh[t, 0]
        p, q, r = uv[t].transpose(1, 2, 0)
        a, b = q - p
        c, d = r - p
        e, g = np.array([x, y]) - p
        det = a * d - b * c
        l = (d * e - c * g) / np.where(det != 0, det, 1)
        m = (a * g - b * e) / np.where(det != 0, det, 1)
        mask = (l >= 0) & (m >= 0) & (l + m <= 1) & (det != 0)
        yield t[mask], x[mask], y[mask], np.stack([1 - l - m, l, m], 1)[mask, :, None]


tmp = root / 'work/crawltest'
out = root / 'work/gated/crawler_motion'
tex = root / 'work/gated/slow_walkers'
geo = np.load(tmp / 'geo.npz')
info = json.loads((out / 'clips.json').read_text())
maps0 = [np.asarray(Image.open(tex / ('T_Walker' + m + '.png')).convert('RGB')) for m in ['Color', 'Normal']]
maps1 = [np.asarray(Image.open(tex / 'T_WalkerLower.png').convert('RGB'))]
views = [(geo['f'][geo['mat'] == i], maps, geo['uv'][geo['mat'] == i]) for i, maps in enumerate([maps0, maps1])]
light = unit(np.array([-.44, .72, .59]))
fill = unit(np.array([.71, .35, .47]))
rim = unit(np.array([.75, .48, -.54]))
W, H, SCALE, LIFT = 440, 300, 1.75, 38
font = ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf', 18)
mono = ImageFont.truetype('C:/Windows/Fonts/consolab.ttf', 14)


def project(p, rot):
    q = (p[..., [0, 2, 1]] * [1, 1, -1] - [0, LIFT, 0]) @ rot.T
    return q[..., :2] * [SCALE, -SCALE] + [W * .5, H * .5], q[..., 2]


def backdrop(rot, shift, label, note):
    im = Image.new('RGB', (W, H), (26, 31, 35))
    mask = Image.new('L', im.size)
    ImageDraw.Draw(mask).ellipse((W * .14, H * .74, W * .86, H * .9), fill=190)
    im.paste((8, 10, 12), (0, 0, W, H), mask.filter(ImageFilter.GaussianBlur(12)))
    draw = ImageDraw.Draw(im)
    for y in np.arange(-200, 201, 25):  # lines across the path: they scroll with the ground
        a, _ = project(np.array([[-120, y + shift % 25, 0], [120, y + shift % 25, 0]]), rot)
        draw.line(tuple(a.ravel()), fill=(48, 56, 60))
    for x in np.arange(-100, 101, 25):
        a, _ = project(np.array([[x, -200, 0], [x, 200, 0]]), rot)
        draw.line(tuple(a.ravel()), fill=(40, 47, 50))
    draw.text((14, 10), label, font=font, fill='#e9ede2')
    draw.text((14, H - 24), note, font=mono, fill='#bfc698')
    return im


def render(v, im, rot):
    im = np.array(im)
    depth = np.full((H, W), -999.)
    for t, maps, uvs in views:
        p = ((v[:, [0, 2, 1]] * [1, 1, -1] - [0, LIFT, 0]) @ rot.T).astype('f')
        tri = p[t]
        normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        weighted = np.zeros_like(p)
        for ii in t.T:
            np.add.at(weighted, ii, normal)
        n = unit(weighted)
        visible = normal[:, 2] > 0
        tri, tt, uv3 = tri[visible], t[visible], uvs[visible]
        screen = tri[:, :, :2] * [SCALE, -SCALE] + [W * .5, H * .5]
        ids, x, y, w = [np.concatenate(chunks) for chunks in zip(*raster(screen))]
        z = (tri[ids, :, 2] * w[:, :, 0]).sum(1)
        sel = (x >= 0) & (x < W) & (y >= 0) & (y < H)
        x, y, z, w, ids = x[sel], y[sel], z[sel], w[sel], ids[sel]
        np.maximum.at(depth, (y, x), z)
        sel = depth[y, x] == z
        x, y, w, ids = x[sel], y[sel], w[sel], ids[sel]
        uv = (uv3[ids] * w).sum(1)
        a, b = maps[0].shape[:2]
        ij = tuple(((uv[:, ::-1] * [-a, b]) % [a, b]).astype(int).T)
        c = maps[0][ij].astype('f')
        nor = unit((n[tt[ids]] * w).sum(1))
        if len(maps) > 1:
            ref = maps[1][ij] / 127.5 - 1
            u, bitangent = tangent(tri[ids], uv3[ids], nor)
            nor = unit(nor + u * ref[:, :1] * .72 + bitangent * ref[:, 1:2] * .72)
        def lambert(l):
            return np.maximum(dot(nor, l), 0)
        shade = .31 + 1.25 * lambert(light) * [1.08, 1, .93] + .42 * lambert(fill) * [.7, .8, 1]
        color = c * shade ** .55 + lambert(rim) ** 1.5 * [66, 78, 86] + lambert(light) ** 18 * 14
        im[y, x] = color.clip(0, 255).astype('B')
    return Image.fromarray(im)


ORDER = ['CrawlerIdle', 'CrawlerCrawl', 'CrawlerGallop', 'CrawlerPounce', 'CrawlerGetUp', 'CrawlerDrop']
YAW = {'CrawlerIdle': -58, 'CrawlerGetUp': -62, 'CrawlerDrop': -55, 'CrawlerPounce': -66}


VIEW = {'CrawlerDrop': (1.2, 80)}  # scale, height of the view's centre (cm): the drop starts standing


def clip_frames(clip, yaw=None, tilt=10):
    global SCALE, LIFT
    SCALE, LIFT = VIEW.get(clip, (1.75, 38))
    v = np.load(tmp / (clip + '.npy'))
    c = info[clip]
    speed = c['speed_cm_s'] or 0
    rot = Rotation.from_euler('yx', [YAW.get(clip, -78) if yaw is None else yaw, tilt], degrees=True).as_matrix()
    count = len(v) - 1 if c['loop'] else len(v)
    note = f"{c['seconds']:.2f} s" + (f"  {speed:.0f} cm/s" if speed else '') + ('  loop' if c['loop'] else '')
    return [render(v[i], backdrop(rot, speed * i / 30, clip.replace('Crawler', 'Crawler '), note), rot) for i in range(count)]


def save(frames, path, fps=30, hold=0):
    delay = [10 * (round(100 * (i + 1) / fps) - round(100 * i / fps)) for i in range(len(frames))]
    if hold:
        delay[-1] += hold
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=delay, loop=0, disposal=2)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    clips = args or ORDER
    made = {}
    for clip in clips:
        frames = clip_frames(clip)
        made[clip] = frames
        save(frames, out / (clip + '.gif'), hold=0 if info[clip]['loop'] else 600)
        frames[len(frames) // 3].save(tmp / (clip + '_still.png'))
        print('GIF', clip, len(frames), flush=True)
    if '--sheet' in sys.argv:
        # All six together, at 15 fps over 4.6 s: loops repeat, one-shots play once and hold their end.
        fps, length = 15, 4.6
        frames = []
        for k in range(int(fps * length)):
            t = k / fps
            sheet = Image.new('RGB', (W * 3, H * 2), (20, 24, 27))
            for j, clip in enumerate(ORDER):
                f = made[clip]
                i = int(t * 30) % len(f) if info[clip]['loop'] else min(len(f) - 1, int(t * 30))
                sheet.paste(f[i], ((j % 3) * W, (j // 3) * H))
            frames.append(sheet.resize((W * 3 * 3 // 4, H * 2 * 3 // 4), Image.LANCZOS))
        save(frames, out / 'CrawlerClips.gif', fps=fps)
        print('GIF CrawlerClips', len(frames), flush=True)
