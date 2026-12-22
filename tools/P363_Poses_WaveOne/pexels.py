"""Pexels photos by number (free licence, no login):  python -I pexels.py <folder> <id or page url> ...    then a numbered sheet of the folder's new ones."""
import io, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw

out = Path(sys.argv[1])
ids = []
for a in sys.argv[2:]:
    m = re.search(r"(\d{3,})/?(\?.*)?$", a)
    if m and m[1] not in ids:
        ids.append(m[1])


def get(i):
    f = out / f"pexels_{i}.jpg"
    if not f.exists():
        try:
            q = urllib.request.Request(f"https://images.pexels.com/photos/{i}/pexels-photo-{i}.jpeg?auto=compress&cs=tinysrgb&w=1100", headers={"User-Agent": "Mozilla/5.0"})
            Image.open(io.BytesIO(urllib.request.urlopen(q, timeout=30).read())).convert("RGB").save(f, quality=90)
        except Exception as e:
            print(i, e)
            return None
    im = Image.open(f)
    im.thumbnail((230, 300))
    return im


with ThreadPoolExecutor(8) as ex:
    pics = list(ex.map(get, ids))
cols, rows = 10, -(-len(ids) // 10)
sheet = Image.new("RGB", (cols * 235, rows * 315), "white")
d = ImageDraw.Draw(sheet)
for n, (i, im) in enumerate(zip(ids, pics)):
    x, y = n % cols * 235, n // cols * 315
    if im:
        sheet.paste(im, (x, y))
    d.rectangle((x, y, x + 62, y + 14), fill="yellow")
    d.text((x + 3, y + 1), i, fill="black")
sheet.save(out.parent / f"{sys.argv[1].rstrip('/').split('/')[-1]}_{ids[0]}.jpg", quality=80)
print(len(ids), out.parent / f"{sys.argv[1].rstrip('/').split('/')[-1]}_{ids[0]}.jpg")
