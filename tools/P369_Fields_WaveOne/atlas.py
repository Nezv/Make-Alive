"""P369: one picture for every part of every crop (assets/textures/crops/T_Crop_Atlas.png, colour and cutout) and
where each part lies in it (atlas.json, pixels). Leaves and ears are cut out of the CC0 photo atlases fetch.py got;
stalks, petals' colour, the sunflower's face, pumpkin skin, straw and husk are drawn here. Also copies the soil photos.

    python -I tools/P369_Fields_WaveOne/atlas.py
"""
import json
import random
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
DL = ROOT / "work/gated/P369/dl"
OUT = ROOT / "assets/textures/crops"
SIZE = 2048


def parts(atlas, count, turn=0):
    """The count largest cutouts of an ambientCG atlas, left to right then top to bottom, turned by `turn` degrees."""
    folder = DL / atlas
    colour = Image.open(next(folder.glob("*_Color.png"))).convert("RGB")
    opacity = Image.open(next(folder.glob("*_Opacity.png"))).convert("L")
    mask = np.array(opacity) > 100
    labels, n = ndimage.label(ndimage.binary_closing(mask, iterations=2))
    sizes = ndimage.sum(mask, labels, range(1, n + 1))
    keep = sorted(np.argsort(sizes)[::-1][:count] + 1)
    boxes = ndimage.find_objects(labels)
    keep.sort(key=lambda i: (boxes[i - 1][0].start // 400, boxes[i - 1][1].start))
    out = []
    for i in keep:
        ys, xs = boxes[i - 1]
        rgba = colour.crop((xs.start, ys.start, xs.stop, ys.stop)).convert("RGBA")
        alpha = np.array(opacity.crop((xs.start, ys.start, xs.stop, ys.stop)))
        alpha[labels[ys, xs] != i] = 0
        rgba.putalpha(Image.fromarray(alpha))
        if turn:
            rgba = rgba.rotate(turn, expand=True, resample=Image.BICUBIC)
            rgba = rgba.crop(rgba.getchannel("A").point(lambda v: 255 if v > 60 else 0).getbbox())
        out.append(rgba)
    if not out:
        raise RuntimeError(f"{atlas}: nothing cut out")
    return out


def tone(image, rgb, keep=0.75):
    """The photo's shading (its brightness about the mean) on another mean colour: keep is how much contrast stays."""
    a = np.array(image).astype(np.float32)
    mask = a[..., 3] > 100
    lum = a[..., :3] @ np.array([0.3, 0.59, 0.11], np.float32)
    mean = max(float(lum[mask].mean()), 1.0) if mask.any() else 128.0
    shade = 1.0 + (lum / mean - 1.0) * keep
    own = a[..., :3] - lum[..., None]                      # a little of the photo's own hue (spots, veins)
    a[..., :3] = np.clip(np.array(rgb, np.float32) * shade[..., None] + own * 0.35, 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def straighten(image, w=128, h=1024, pinch=0.3):
    """A curved blade laid straight down the middle of its strip, tip at the top: the mesh does the bending, and a
    leaf as wide as its card hides what is behind it."""
    a = np.array(image.convert("RGBA")).astype(np.float32)
    rows = [y for y in range(a.shape[0]) if (a[y, :, 3] > 100).sum() >= 2]
    out = np.zeros((h, w, 4), np.float32)
    for oy in range(h):
        t = oy / (h - 1)
        y = rows[int(t * (len(rows) - 1))]
        xs = np.nonzero(a[y, :, 3] > 100)[0]
        half = 0.5 * w * min(1.0, 0.12 + (t / pinch) ** 0.75 * 0.88) * (1.0 if t < 0.92 else 1.0 - (t - 0.92) * 3.0)
        columns = np.arange(int(w / 2 - half), int(w / 2 + half))
        if len(columns) == 0:
            continue
        source = np.linspace(xs.min(), xs.max(), len(columns))
        for c in range(3):
            out[oy, columns, c] = np.interp(source, xs, a[y, xs, c])
        out[oy, columns, 3] = 255
        out[oy, int(w / 2), :3] = np.minimum(out[oy, int(w / 2), :3] * 1.25 + 12, 255)          # the midrib
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def noise(w, h, scale, rng):
    small = np.array([[rng.random() for _ in range(max(2, w // scale))] for _ in range(max(2, h // scale))])
    return np.array(Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)).astype(np.float32) / 255.0


def solid(w, h, rgb, rng, streaks=0.0, blotch=0.15):
    """An opaque strip: a colour with blotches and, for stalks and husks, streaks along it."""
    shade = 1.0 + (noise(w, h, 12, rng) - 0.5) * blotch * 2.0
    if streaks:
        line = np.array([rng.random() for _ in range(w)], np.float32)
        line = ndimage.gaussian_filter1d(line, 0.8)
        shade = shade + (line[None, :] - 0.5) * streaks
    a = np.zeros((h, w, 4), np.uint8)
    a[..., :3] = np.clip(np.array(rgb, np.float32) * shade[..., None], 0, 255).astype(np.uint8)
    a[..., 3] = 255
    return Image.fromarray(a, "RGBA")


def straw_mat(w, h, rng):
    """Packed straw, for the bales."""
    image = Image.new("RGBA", (w, h), (120, 96, 52, 255))
    draw = ImageDraw.Draw(image)
    for _ in range(2600):
        x, y = rng.random() * w, rng.random() * h
        length, lean = 14 + rng.random() * 30, (rng.random() - 0.5) * 0.7
        light = 0.6 + rng.random() * 0.75
        colour = (min(255, int(188 * light)), min(255, int(152 * light)), min(255, int(80 * light)), 255)
        draw.line((x, y, x + length, y + length * lean), fill=colour, width=rng.choice((1, 2, 2, 3)))
    return image


def disk_face(n, rng):
    """A sunflower's face: seeds in a spiral, dark in the middle, a yellow-brown rim."""
    image = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    c = n / 2
    draw.ellipse((2, 2, n - 3, n - 3), fill=(74, 52, 20, 255))
    for i in range(520):
        r = (i / 520) ** 0.5 * (c - 8)
        t = i * 2.39996
        x, y = c + r * np.cos(t), c + r * np.sin(t)
        rim = i / 520
        base = np.array((38, 26, 14) if rim < 0.55 else ((70, 46, 18) if rim < 0.85 else (128, 98, 22)), np.float32)
        base *= 0.75 + rng.random() * 0.55
        draw.ellipse((x - 3.6, y - 3.6, x + 3.6, y + 3.6), fill=tuple(int(v) for v in base) + (255,))
    return image


def bleed(image):
    """Colour carried outwards under the cutout, so the smaller mips get no dark rim."""
    a = np.array(image)
    hole = a[..., 3] < 8
    if hole.any() and (~hole).any():
        _, index = ndimage.distance_transform_edt(hole, return_indices=True)
        a[..., :3] = a[..., :3][index[0], index[1]]
    return Image.fromarray(a, "RGBA")


def main():
    rng = random.Random(369)
    OUT.mkdir(parents=True, exist_ok=True)
    corn = parts("Foliage008", 7, turn=-90)      # long blades, base at the bottom after the turn
    straw = parts("Foliage001", 8)
    ears = parts("Foliage004", 11)
    panicles = parts("Foliage002", 4)
    soy = parts("LeafSet014", 6)
    cabbage = parts("LeafSet009", 6)
    heart = parts("LeafSet023", 6, turn=90)
    palmate = parts("LeafSet025", 9)
    dry = parts("LeafSet006", 6, turn=90)
    lance = parts("LeafSet022", 6)

    regions = {}
    pieces = []

    def place(name, image, x, y, w, h):
        regions[name] = [x, y, w, h]
        pieces.append((image.resize((w, h), Image.LANCZOS), x, y))

    # the long parts (1024 high)
    for i in range(4):
        place(f"corn_leaf{i}", straighten(tone(corn[i], (84, 112, 40))), i * 128, 0, 128, 1024)
    for i in range(2):
        place(f"corn_dry{i}", straighten(tone(corn[4 + i], (164, 138, 78))), 512 + i * 128, 0, 128, 1024)
    for i in range(4):
        place(f"wheat_ear{i}", tone(ears[i], (192, 164, 104), 0.9), 768 + i * 96, 0, 96, 512)
    for i in range(3):
        place(f"sorghum_head{i}", tone(panicles[i], (130, 62, 30), 1.0), 1152 + i * 128, 0, 128, 512)
    for i in range(4):
        place(f"straw{i}", straighten(tone(straw[i], (176, 150, 94)), 48, 512), 1536 + i * 48, 0, 48, 512)
    place("stalk_green", solid(64, 512, (96, 118, 46), rng, streaks=0.5), 1728, 0, 64, 512)
    place("stalk_straw", solid(64, 512, (178, 156, 102), rng, streaks=0.5), 1792, 0, 64, 512)
    place("stalk_dry", solid(64, 512, (142, 112, 66), rng, streaks=0.6, blotch=0.3), 1856, 0, 64, 512)
    place("husk", solid(64, 512, (150, 148, 78), rng, streaks=0.8), 1920, 0, 64, 512)
    place("bark", solid(64, 512, (78, 62, 48), rng, streaks=0.9, blotch=0.4), 1984, 0, 64, 512)
    for i in range(2):
        place(f"tassel{i}", tone(panicles[i + 2], (188, 160, 96), 0.8), 768 + i * 128, 512, 128, 512)
    for i in range(2):
        place(f"straw_green{i}", straighten(tone(straw[4 + i], (106, 128, 46)), 48, 512), 1024 + i * 48, 512, 48, 512)
    place("apple_red", solid(128, 128, (164, 40, 28), rng, blotch=0.35), 1152, 512, 128, 128)
    place("apple_green", solid(128, 128, (146, 160, 46), rng, blotch=0.25), 1280, 512, 128, 128)
    skin = solid(256, 256, (206, 106, 18), rng, blotch=0.2)
    place("pumpkin_skin", skin, 1408, 512, 256, 256)
    place("cabbage_core", solid(128, 128, (150, 178, 122), rng, blotch=0.25), 1664, 512, 128, 128)
    place("pumpkin_stem", solid(128, 128, (112, 112, 56), rng, streaks=0.6), 1792, 512, 128, 128)
    place("disk", disk_face(256, rng), 1152, 768, 256, 256)
    place("straw_mat", straw_mat(512, 256, rng), 1408, 768, 512, 256)
    for i in range(2):
        place(f"petal{i}", tone(lance[1 + i], (240, 180, 12), 0.45), 1920 + i * 64, 512, 64, 192)

    # the broad leaves (256 square)
    broad = [("sun_leaf0", tone(heart[0], (86, 118, 40))), ("sun_leaf1", tone(heart[2], (100, 130, 44))),
             ("soy_leaf0", tone(soy[0], (90, 122, 42))), ("soy_leaf1", tone(soy[3], (116, 140, 52))),
             ("cab_leaf0", tone(cabbage[0], (112, 146, 104), 0.9)), ("cab_leaf1", tone(cabbage[2], (138, 168, 116), 0.9)),
             ("pump_leaf0", tone(palmate[0], (62, 100, 34))), ("pump_leaf1", tone(palmate[4], (92, 124, 42))),
             ("dry_leaf0", tone(dry[0], (150, 112, 60))), ("dry_leaf1", tone(dry[2], (124, 96, 54))),
             ("tree_leaf0", tone(soy[1], (70, 104, 34))), ("tree_leaf1", tone(soy[4], (98, 128, 46))),
             ("sorghum_leaf0", None), ("sorghum_leaf1", None)]
    x, y = 0, 1024
    for name, image in broad:
        if image is None:
            continue
        place(name, image, x, y, 256, 256)
        x += 256
        if x >= SIZE:
            x, y = 0, y + 256
    # an apple tree's and a soy plant's cluster: several small leaves on one card, so a card reads as foliage
    def cluster(name, leaves, count, x, y, n=512, scale=(0.22, 0.34)):
        sheet = Image.new("RGBA", (n, n), (0, 0, 0, 0))
        for i in range(count):
            leaf = leaves[rng.randrange(len(leaves))]
            s = int(n * rng.uniform(*scale))
            small = leaf.copy()
            small.thumbnail((s, s), Image.LANCZOS)
            small = small.rotate(rng.uniform(0, 360), expand=True, resample=Image.BICUBIC)
            r, t = rng.random() ** 0.6 * (n / 2 - s * 0.55), rng.random() * 6.283
            at = (int(n / 2 + r * np.cos(t) - small.width / 2), int(n / 2 + r * np.sin(t) - small.height / 2))
            sheet.alpha_composite(small, (max(0, min(n - small.width, at[0])), max(0, min(n - small.height, at[1]))))
        place(name, sheet, x, y, n, n)

    cluster("tree_cluster", [tone(soy[1], (68, 102, 34)), tone(soy[4], (96, 126, 44)), tone(soy[2], (80, 112, 38))], 70, 0, 1536)
    cluster("soy_cluster", [tone(soy[0], (88, 120, 42)), tone(soy[3], (114, 138, 52)), tone(soy[5], (102, 128, 40))], 38,
            512, 1536, scale=(0.28, 0.40))

    def tuft(name, x, y, w=256, h=512):
        """A sheaf of wheat on one card: many stalks and ears, so a few cards read as a standing crop."""
        sheet = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(sheet)
        for i in range(30):
            foot = w / 2 + rng.uniform(-0.2, 0.2) * w
            tip = w / 2 + rng.uniform(-0.40, 0.40) * w
            top = rng.uniform(0.02, 0.24) * h
            light = rng.uniform(0.7, 1.15)
            colour = (int(min(255, 180 * light)), int(152 * light), int(96 * light), 255)
            neck = top + 0.16 * h
            mid = ((foot + tip) / 2 + rng.uniform(-8, 8), (h + neck) / 2)
            draw.line((foot, h, mid[0], mid[1], tip, neck), fill=colour, width=rng.choice((3, 4, 4, 5)), joint="curve")
            ear = tone(ears[rng.randrange(4)], (min(255, 196 * light), 167 * light, 104 * light), 0.9)
            ear = ear.resize((int(w * rng.uniform(0.11, 0.16)), int(h * rng.uniform(0.2, 0.27))), Image.LANCZOS)
            ear = ear.rotate((foot - tip) / w * 45, expand=True, resample=Image.BICUBIC)
            sheet.alpha_composite(ear, (max(0, min(w - ear.width, int(tip - ear.width / 2))), int(top)))
        for i in range(12):                       # dry leaves low down
            leaf = tone(straw[rng.randrange(4)], (166, 144, 96))
            leaf = leaf.resize((int(w * 0.07), int(h * rng.uniform(0.3, 0.55))), Image.LANCZOS)
            leaf = leaf.rotate(rng.uniform(-38, 38), expand=True, resample=Image.BICUBIC)
            sheet.alpha_composite(leaf, (rng.randrange(0, max(1, w - leaf.width)), h - leaf.height))
        place(name, sheet, x, y, w, h)

    tuft("wheat_tuft0", 1024, 1536)
    tuft("wheat_tuft1", 1280, 1536)

    atlas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    for image, px, py in pieces:
        atlas.paste(bleed(image), (px, py))
    atlas.save(OUT / "T_Crop_Atlas.png", optimize=True)
    (OUT / "atlas.json").write_text(json.dumps({"size": SIZE, "regions": regions}, indent=1), encoding="utf-8")

    for source, target in (("brown_mud_02_Diffuse", "soil_colour"), ("brown_mud_02_nor_dx", "soil_normal"),
                           ("farm_soil_Diffuse", "crust_colour"), ("farm_soil_nor_dx", "crust_normal")):
        shutil.copyfile(DL / f"{source}.jpg", OUT / f"{target}.jpg")
    (OUT / "sources.json").write_text(json.dumps({
        "T_Crop_Atlas.png": {"from": [f"https://ambientcg.com/view?id={n}" for n in
                                      ("Foliage001", "Foliage002", "Foliage004", "Foliage008", "LeafSet006", "LeafSet009",
                                       "LeafSet014", "LeafSet022", "LeafSet023", "LeafSet025")],
                             "author": "ambientCG (Lennart Demes)", "licence": "CC0 1.0",
                             "note": "cut out, recoloured and packed by tools/P369_Fields_WaveOne/atlas.py"},
        "soil_colour.jpg, soil_normal.jpg": {"from": "https://polyhaven.com/a/brown_mud_02", "author": "Poly Haven",
                                             "licence": "CC0 1.0"},
        "crust_colour.jpg, crust_normal.jpg": {"from": "https://polyhaven.com/a/farm_soil", "author": "Poly Haven",
                                               "licence": "CC0 1.0"},
    }, indent=1), encoding="utf-8")
    print("ATLAS", len(regions), "parts")


if __name__ == "__main__":
    main()
