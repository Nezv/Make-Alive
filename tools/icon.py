"""The game's icon: a faceted zombie head in the style of the models (V brow over glowing eye
slits, a sunk downturned mouth with teeth), on a night sky lit by fires from below.

    python tools/icon.py      -> assets/icon/icon.png (256 px, the window icon) and icon.ico
                                 (16..256 px, the desktop shortcut), preview references/shots/icon.png
Colours from tools/models/measured.json, like the bodies.
"""
import json
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
S = 1024  # drawn at this size, then scaled down

COL = json.loads((ROOT / "tools/models/measured.json").read_text())["colours"]


def hexc(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(4))


def mirror(pts):
    return [(S - x, y) for x, y in pts]


def background():
    img = Image.new("RGBA", (S, S))
    top, bottom = hexc("#1c2536"), hexc("#07090e")
    px = img.load()
    for y in range(S):
        row = mix(top, bottom, y / S)
        for x in range(S):
            px[x, y] = row
    # fires over the town: an ember glow rising from the bottom edge
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(glow)
    d.ellipse((-150, 760, S + 150, 1400), fill=(200, 70, 30, 150))
    d.ellipse((150, 860, 900, 1250), fill=(255, 140, 50, 120))
    glow = glow.filter(ImageFilter.GaussianBlur(110))
    img = Image.alpha_composite(img, glow)
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, S - 1, S - 1), radius=200, fill=255)
    img.putalpha(mask)
    return img


# the head's outline, left half then mirrored: crown, temple, cheekbone, sunken cheek, jaw, chin
HALF = [(512, 150), (390, 175), (300, 245), (250, 350), (238, 470), (262, 590), (300, 690),
        (360, 790), (430, 860), (512, 885)]
OUTLINE = HALF + mirror(HALF[1:-1])[::-1]


def head(img):
    skin, lit, shade = hexc(COL["skin"]), hexc(COL["skin_lit"]), hexc(COL["skin_shade"])
    d = ImageDraw.Draw(img)
    # dark rim so the head reads against the sky at 16 px
    d.polygon(OUTLINE, fill=(8, 9, 13, 255))
    rim = Image.new("L", (S, S), 0)
    ImageDraw.Draw(rim).polygon(OUTLINE, fill=255)
    rim = rim.filter(ImageFilter.MaxFilter(25))
    dark = Image.new("RGBA", (S, S), (8, 9, 13, 255))
    img.paste(dark, (0, 0), rim)
    d.polygon(OUTLINE, fill=skin)  # under the facets, so no gap between them shows the rim
    # facets: a fan from inner points, each lit by how it faces a light up and to the left
    inner = [(512, 300), (400, 330), (340, 430), (360, 600), (430, 720), (512, 760)]
    inner = inner + mirror(inner[1:-1])[::-1]
    light = (-0.6, -0.8)
    n = len(OUTLINE)
    tris = []
    for i in range(n):
        a, b = OUTLINE[i], OUTLINE[(i + 1) % n]
        j = min(range(len(inner)), key=lambda k: math.dist(inner[k], ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)))
        tris.append((a, b, inner[j]))
    for k in range(len(inner)):
        tris.append((inner[k], inner[(k + 1) % len(inner)], (512, 520)))
    for i in range(n):  # fill the gaps between the outer fan and the inner ring
        a, b = OUTLINE[i], OUTLINE[(i + 1) % n]
        ja = min(range(len(inner)), key=lambda k: math.dist(inner[k], a))
        jb = min(range(len(inner)), key=lambda k: math.dist(inner[k], b))
        if ja != jb:
            tris.append((b, inner[ja], inner[jb]))
    tris.sort(key=lambda t: -math.dist((512, 520), ((t[0][0] + t[1][0] + t[2][0]) / 3, (t[0][1] + t[1][1] + t[2][1]) / 3)))
    for t in tris:
        cx = (t[0][0] + t[1][0] + t[2][0]) / 3 - 512
        cy = (t[0][1] + t[1][1] + t[2][1]) / 3 - 520
        r = math.hypot(cx, cy) or 1.0
        facing = (cx * light[0] + cy * light[1]) / r * min(1.0, r / 300)
        c = mix(skin, lit, facing) if facing > 0 else mix(skin, shade, -facing * 1.2)
        d.polygon(t, fill=c)
    # cheek hollows under the cheekbones
    for side in (lambda p: p, mirror):
        d.polygon(side([(282, 610), (372, 618), (402, 690), (318, 694)]), fill=mix(shade, skin, 0.4))


def face(img):
    d = ImageDraw.Draw(img)
    shade = hexc(COL["skin_shade"])
    socket = (14, 14, 22, 255)
    for side in (lambda p: p, mirror):
        # sunk socket under the brow
        d.polygon(side([(300, 455), (488, 510), (478, 588), (420, 600), (330, 575), (296, 520)]), fill=socket)
        # the V brow overhanging it: lit top edge, dark under
        d.polygon(side([(268, 395), (512, 488), (512, 520), (300, 455), (262, 440)]), fill=hexc(COL["skin_lit"]))
        d.polygon(side([(300, 455), (512, 520), (500, 540), (300, 478)]), fill=mix(shade, socket, 0.5))
    # nose: two dark slits on a short ridge
    d.polygon([(512, 545), (548, 640), (512, 650), (476, 640)], fill=mix(shade, socket, 0.2))
    d.polygon([(482, 640), (506, 636), (504, 660), (488, 662)], fill=socket)
    d.polygon(mirror([(482, 640), (506, 636), (504, 660), (488, 662)]), fill=socket)
    # the mouth: a downturned arch, sunk, with uneven teeth along its top
    mouth = [(380, 790), (420, 715), (512, 690), (604, 715), (644, 790), (600, 775), (512, 800), (424, 775)]
    d.polygon(mouth, fill=hexc(COL["mouth"]))
    teeth = (214, 204, 172, 255)
    for x0, w, h, y0 in [(430, 26, 34, 714), (462, 28, 44, 702), (496, 30, 38, 696), (532, 26, 46, 699),
                         (564, 28, 32, 707), (595, 22, 28, 718)]:
        d.polygon([(x0, y0), (x0 + w, y0 + 2), (x0 + w - 4, y0 + h), (x0 + 4, y0 + h - 4)], fill=teeth)
    for x0, w, h in [(446, 24, 24), (500, 26, 20), (556, 24, 26)]:  # lower teeth
        y0 = 790 - (abs(x0 + w / 2 - 512) * 0.18)
        d.polygon([(x0, y0), (x0 + w, y0), (x0 + w - 4, y0 - h), (x0 + 4, y0 - h + 4)], fill=mix(teeth, (0, 0, 0, 255), 0.25))


def blood(img):
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    b, bd = hexc(COL["blood"]), hexc(COL["blood_dark"])
    # from the mouth's corner down the chin
    d.polygon([(600, 772), (640, 790), (622, 860), (606, 900), (594, 858)], fill=b)
    d.ellipse((592, 890, 618, 930), fill=b)
    d.polygon([(420, 776), (438, 782), (432, 830), (424, 846), (416, 820)], fill=bd)
    # a gash across the forehead
    d.polygon([(560, 250), (680, 300), (672, 318), (552, 272)], fill=bd)
    d.polygon([(600, 300), (614, 306), (610, 360), (600, 378), (596, 340)], fill=b)
    layer = layer.filter(ImageFilter.GaussianBlur(1.5))
    return Image.alpha_composite(img, layer)


def eyes(img):
    slit = [(326, 514), (474, 544), (466, 578), (334, 552)]
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(glow)
    for side in (lambda p: p, mirror):
        d.polygon(side(slit), fill=(150, 255, 120, 255))
    halo = glow.filter(ImageFilter.GaussianBlur(55))
    halo2 = glow.filter(ImageFilter.GaussianBlur(16))
    img = Image.alpha_composite(img, halo)
    img = Image.alpha_composite(img, halo)
    img = Image.alpha_composite(img, halo2)
    core = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(core)
    for side in (lambda p: p, mirror):
        d.polygon(side([(342, 525), (460, 549), (454, 566), (348, 545)]), fill=hexc("#effff0"))
    return Image.alpha_composite(img, core)


def draw():
    img = background()
    clip = img.getchannel("A")
    head(img)
    face(img)
    img = blood(img)
    img = eyes(img)
    img.putalpha(ImageChops.multiply(img.getchannel("A"), clip))
    return img


def main():
    img = draw()
    out = ROOT / "assets/icon"
    out.mkdir(parents=True, exist_ok=True)
    img.resize((256, 256), Image.LANCZOS).save(out / "icon.png")
    img.save(out / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    # preview: big, and the small sizes the desktop shows
    sheet = Image.new("RGBA", (512 + 16 + 256 + 16 + 128, 512), (40, 40, 40, 255))
    sheet.alpha_composite(img.resize((512, 512), Image.LANCZOS), (0, 0))
    x = 528
    for s in (256, 64, 48, 32, 16):
        sheet.alpha_composite(img.resize((s, s), Image.LANCZOS), (x, 0 if s == 256 else 270))
        if s != 256:
            x += s + 12
    shots = ROOT / "references/shots"
    shots.mkdir(parents=True, exist_ok=True)
    sheet.save(shots / "icon.png")
    print("wrote", out / "icon.png", out / "icon.ico", shots / "icon.png")


if __name__ == "__main__":
    main()
