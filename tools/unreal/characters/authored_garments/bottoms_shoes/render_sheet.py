"""P163: compose library/gated/S127/M2_bottoms_shoes_4x2.png (4 columns x 2 rows) from the work renders.  python render_sheet.py  (system Python + Pillow)"""
import os
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), *[".."] * 5))
W = os.path.join(ROOT, "library", "gated", "S127", "work")
OUT = os.path.join(ROOT, "library", "gated", "S127", "M2_bottoms_shoes_4x2.png")
CW, CH = 560, 700
cells = [
    ("cargo_F_q34.png", "Cargo trousers F + combat boots"), ("cargo_M_sn_q34.png", "Cargo trousers M + sneakers"),
    ("leggings_F_sn_q34.png", "Leggings F tucked into sneakers"), ("skirt_F_bt_q34.png", "Pleated A-line skirt F + boots, dark tights"),
    ("cargo_F_pocket.png", "Cargo pocket: bellows, flap, button"), ("@sneakers", "High-top sneakers F | M"),
    ("hem_cargo_M_ms_a.png", "Cargo hem over sneakers"), ("hem_leggings_F_sn_a.png", "Leggings hem inside the collar"),
]
try:
    font = ImageFont.truetype("arial.ttf", 22)
except Exception:
    font = ImageFont.load_default()
sheet = Image.new("RGB", (CW * 4, CH * 2), (52, 52, 58))
d = ImageDraw.Draw(sheet)

def fit(im, w, h):
    s = min(w / im.width, h / im.height)
    return im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)

def crop_tall(im):                      # the full-figure renders: crop to the garment's band so it fills the cell
    return im
for k, (f, cap) in enumerate(cells):
    x0, y0 = (k % 4) * CW, (k // 4) * CH
    area = (CW - 8, CH - 44)
    if f == "@sneakers":
        a = Image.open(os.path.join(W, "sneakers_F_close.png")).convert("RGB"); b = Image.open(os.path.join(W, "sneakers_M_close.png")).convert("RGB")
        a = fit(a, area[0], area[1] // 2); b = fit(b, area[0], area[1] // 2)
        sheet.paste(a, (x0 + 4, y0 + 4)); sheet.paste(b, (x0 + 4, y0 + 4 + area[1] // 2))
    else:
        im = Image.open(os.path.join(W, f)).convert("RGB")
        if k < 4:                       # figure shots: lower body only (waist down) at the cell's aspect
            w, h = im.size; im = im.crop((int(w * 0.18), int(h * 0.16), int(w * 0.82), int(h * 0.94)))
        im = fit(im, *area)
        sheet.paste(im, (x0 + 4 + (area[0] - im.width) // 2, y0 + 4))
    d.text((x0 + 10, y0 + CH - 36), cap, fill=(235, 235, 235), font=font)
sheet.save(OUT)
print("wrote", OUT, sheet.size)
