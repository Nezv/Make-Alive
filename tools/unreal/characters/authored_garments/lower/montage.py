"""montage.py out.png cols cell_w cell_h img1 img2 ... : quick contact sheet (system Python + Pillow)."""
import sys
from PIL import Image, ImageDraw
out, cols, cw, ch = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
files = sys.argv[5:]
rows = (len(files) + cols - 1) // cols
sh = Image.new("RGB", (cols * cw, rows * ch), (8, 8, 10))
d = ImageDraw.Draw(sh)
for i, f in enumerate(files):
    im = Image.open(f).convert("RGB").resize((cw, ch), Image.LANCZOS)
    sh.paste(im, ((i % cols) * cw, (i // cols) * ch))
    d.text(((i % cols) * cw + 8, (i // cols) * ch + 6), f.split("/")[-1].split("\\")[-1], fill=(220, 220, 210))
sh.save(out)
