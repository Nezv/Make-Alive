"""Plain Python: the 4x2 review sheet from the stage-6 renders. Run: python i7_compose.py"""
import os
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
OUTG = os.path.join(ROOT, "library", "gated", "S127")
W = os.path.join(OUTG, "M2_work")
CW, CH = 600, 675


def cell(path, label):
    im = Image.open(path).convert("RGB")
    r = min(CW / im.width, CH / im.height)
    im2 = im.resize((int(im.width * r), int(im.height * r)), Image.LANCZOS)
    c = Image.new("RGB", (CW, CH), (24, 24, 26))
    c.paste(im2, ((CW - im2.width) // 2, (CH - im2.height) // 2))
    d = ImageDraw.Draw(c)
    d.rectangle([0, 0, 8 + 7 * len(label), 20], fill=(0, 0, 0))
    d.text((4, 4), label, fill=(255, 255, 255))
    return c


def sheet(rows, out):
    n = len(rows[0])
    s = Image.new("RGB", (CW * n, CH * len(rows)), (24, 24, 26))
    for r, row in enumerate(rows):
        for c, (p, lab) in enumerate(row):
            s.paste(cell(p, lab), (c * CW, r * CH))
    s.save(out)
    print("wrote", out, s.size)


w = lambda n: os.path.join(W, n)
REFS = os.path.join(ROOT, "library", "gated", "S118", "refs", "tops", "raw")
ref_tee = os.path.join(REFS, "u_RX9XLCLGM5E.jpg")
ref_hen = os.path.join(REFS, "c_Sawyer_Henley_shirt.jpg")
if __name__ == "__main__":
    sheet([
        [(ref_tee, "REF tee (fitted)"), (w("vv_tee_F_front.png"), "tee F front"), (w("vv_tee_F_neck_q.png"), "tee F neck"), (w("vv_tee_M_front.png"), "tee M front")],
        [(ref_hen, "REF henley (placket)"), (w("vv_henley_F_front.png"), "henley F front"), (w("vv_henley_F_placket_q.png"), "henley F placket (top open)"), (w("vv_henley_M_front.png"), "henley M front")],
    ], os.path.join(OUTG, "M2_inner_tops_4x2.png"))
    sheet([
        [(w("vv_tee_F_q34.png"), "tee F 3/4"), (w("vv_tee_M_neck_q.png"), "tee M neck"), (w("vv_tee_F_side.png"), "tee F side"), (w("vv_tee_M_back.png"), "tee M back")],
        [(w("vv_henley_F_q34.png"), "henley F 3/4"), (w("vv_henley_M_placket_q.png"), "henley M placket"), (w("vv_henley_F_wrist.png"), "henley F cuff"), (w("vv_henley_M_back.png"), "henley M back")],
    ], os.path.join(OUTG, "M2_inner_tops_angles_4x2.png"))
