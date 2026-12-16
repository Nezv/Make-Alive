"""S119: the pictures of one pose set, 5 columns by 2 rows with the names under (plain Python with Pillow).

    python tools/P259_NewGame_WaveTwo/characters/poses/sheet.py <folder with <id>.png ...> <poses_x.json> <out.png> [title]
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw


def main():
    folder, doc, out = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()), Path(sys.argv[3])
    title = sys.argv[4] if len(sys.argv) > 4 else doc["set"]
    start = int(sys.argv[5]) if len(sys.argv) > 5 else 0  # numbering continues across the three sets: 0, 10, 20
    poses = doc["poses"]
    cols, cell = 5, (360, 520)  # the figure is in the middle of its square picture: the sides are cut, no empty band under it
    rows = (len(poses) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell[0], rows * (cell[1] + 40) + 36), (30, 30, 34))
    d = ImageDraw.Draw(sheet)
    d.text((10, 10), title, fill=(230, 230, 225))
    for i, p in enumerate(poses):
        f = next(iter(sorted(folder.glob(p["id"] + "*.png"))), None)
        x, y = (i % cols) * cell[0], 36 + (i // cols) * (cell[1] + 40)
        if f:
            im = Image.open(f).convert("RGB")
            if im.width == im.height:
                k = im.width / 700.0
                im = im.crop((int(100 * k), int(10 * k), int(600 * k), int(690 * k)))
            im.thumbnail(cell)
            sheet.paste(im, (x + (cell[0] - im.width) // 2, y))
        d.text((x + 8, y + cell[1] + 6), "%d  %s" % (start + i + 1, p["name"]), fill=(230, 230, 225))
    sheet.save(out)
    print("SHEET", out)


if __name__ == "__main__":
    main()
