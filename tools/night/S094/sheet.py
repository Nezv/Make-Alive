"""S094: the picture sheet and the GIF, from models/night/S094/out/ into library/gated/S094/. Plain Python + PIL."""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "models/night/S094/out"
GATED = ROOT / "library/gated/S094"

ORDER = [("street_day", "street, rain, day"), ("street_night", "street, rain, night"),
         ("lightning", "a strike"), ("drips", "drips off the edges, night"),
         ("drips_day", "drips off the edges, day"), ("splashes", "splashes on the ground"),
         ("indoor_night", "indoors: dry"), ("indoor_day", "indoors: dry, day"),
         ("facade", "wet facade, night"), ("roof", "roof, from above")]


def sheet():
    GATED.mkdir(parents=True, exist_ok=True)
    tiles = [(label, Image.open(OUT / f"{name}.png").convert("RGB")) for name, label in ORDER if (OUT / f"{name}.png").exists()]
    if not tiles:
        print("no pictures")
        return
    w = 480
    h = tiles[0][1].height * w // tiles[0][1].width
    cols = 2
    rows = (len(tiles) + cols - 1) // cols
    img = Image.new("RGB", (cols * w, rows * (h + 22)), (14, 16, 20))
    d = ImageDraw.Draw(img)
    for i, (label, pic) in enumerate(tiles):
        x, y = (i % cols) * w, (i // cols) * (h + 22)
        img.paste(pic.resize((w, h), Image.LANCZOS), (x, y + 22))
        d.text((x + 6, y + 5), label, fill=(220, 225, 235))
    img.save(GATED / "sheet.png")
    print("sheet", GATED / "sheet.png")


def gif():
    frames = sorted(OUT.glob("film_*.png"))
    if not frames:
        return
    pics = [Image.open(f).convert("RGB").resize((640, 360), Image.LANCZOS) for f in frames]
    pics = [p.quantize(colors=96, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for p in pics]
    pics[0].save(GATED / "rain.gif", save_all=True, append_images=pics[1:], duration=int(1000 / 26), loop=0, optimize=True)
    print("gif", GATED / "rain.gif", len(pics), "frames")


def plan():
    """The cover map and the drip points, from cover.bin: what the rain sees from above."""
    import array
    f = OUT / "cover.bin"
    if not f.exists():
        return
    a = array.array("f")
    a.frombytes(f.read_bytes())
    side, drips, minx, miny, size = int(a[0]), int(a[1]), a[2], a[3], a[4]
    heights = a[5:5 + side * side]
    img = Image.new("RGB", (side, side), (10, 12, 16))
    px = img.load()
    for y in range(side):
        for x in range(side):
            z = heights[y * side + x]
            if z > -1000:
                v = max(0, min(255, int(40 + z / 2200 * 215)))
                px[x, y] = (v, v, v)
    for i in range(drips):
        dx, dy = a[5 + side * side + i * 4], a[5 + side * side + i * 4 + 1]
        u, v = int((dx - minx) / size * side), int((dy - miny) / size * side)
        if 0 <= u < side and 0 <= v < side:
            px[u, v] = (80, 190, 255)
    scale = max(1, 900 // side)
    img.resize((side * scale, side * scale), Image.NEAREST).save(GATED / "cover_plan.png")
    print("plan", GATED / "cover_plan.png")


if __name__ == "__main__":
    sheet()
    gif()
    plan()
