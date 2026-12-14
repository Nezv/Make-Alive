"""Contact sheet: reference crop | our roar | front | closed | profile."""
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
GATE = ROOT / 'library/gated/characters/zombie_face_ref'
rh = 620

def fit(p):
    im = Image.open(p).convert('RGB')
    w, h = im.size
    return im.resize((int(w * rh / h), rh))

panels = [
    ('HUMAN MALE REF (buzz, 3 views)', GATE / 'refs/ref_male_buzz_haircut.jpg'),
    ('STATUE ZOMBIE (crop)', GATE / 'refs/ref_head_crop.jpg'),
    ('ZombieFaceRef roar', GATE / 'match_roar.png'),
    ('anatomy front closed', GATE / 'anatomy_front_closed.png'),
    ('anatomy profile closed', GATE / 'anatomy_profile_closed.png'),
]
imgs = [fit(p) for _, p in panels]
label_h = 28
W = sum(i.width for i in imgs) + 8 * (len(imgs) + 1)
sheet = Image.new('RGB', (W, rh + label_h), (18, 18, 18))
d = ImageDraw.Draw(sheet)
x = 8
for (label, _), im in zip(panels, imgs):
    sheet.paste(im, (x, label_h))
    d.text((x + 6, 8), label, fill=(230, 230, 230))
    x += im.width + 8
out = GATE / 'contact_sheet.png'
sheet.save(out)
print('saved', out, sheet.size)
