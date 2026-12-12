"""Stage 7 (plain Python): compose the review sheets from the stage-6 renders. Run: python p7_compose.py"""
import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
OUTG = os.path.join(ROOT, "library", "gated", "characters", "M1_polo")
W = os.path.join(OUTG, "work")
REF = os.path.join(ROOT, "library", "gated", "S118", "refs", "polo")
CW, CH = 600, 675


def cell(path, label):
    im = Image.open(path).convert("RGB")
    if im.size != (CW, CH):
        r = min(CW / im.width, CH / im.height)
        im2 = im.resize((int(im.width * r), int(im.height * r)), Image.LANCZOS)
        c = Image.new("RGB", (CW, CH), (24, 24, 26))
        c.paste(im2, ((CW - im2.width) // 2, (CH - im2.height) // 2))
        im = c
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 8 + 7 * len(label), 20], fill=(0, 0, 0))
    d.text((4, 4), label, fill=(255, 255, 255))
    return im


def sheet(rows, out):
    n = len(rows[0])
    s = Image.new("RGB", (CW * n, CH * len(rows)), (24, 24, 26))
    for r, row in enumerate(rows):
        for c, (p, lab) in enumerate(row):
            s.paste(cell(p, lab), (c * CW, r * CH))
    s.save(out)
    print("wrote", out, s.size)


w = lambda n: os.path.join(W, n)
sheet([
    [(os.path.join(REF, "ref_polo_2_front.jpg"), "REF front"), (w("SF_front.png"), "F front"), (w("SF_q34.png"), "F 3/4"), (w("SF_collar_q.png"), "F collar/placket")],
    [(os.path.join(REF, "ref_polo_2_side.jpg"), "REF side"), (w("SM_front.png"), "M front"), (w("SM_q34.png"), "M 3/4"), (w("SM_collar_q.png"), "M collar/placket")],
], os.path.join(OUTG, "polo_vs_ref_4x2.png"))
sheet([
    [(w("SF_side.png"), "F side"), (w("SF_back.png"), "F back"), (w("SF_wire.png"), "F wire LOD0"), (w("SF_pose_arms_raised_45.png"), "F arms raised 45")],
    [(w("SM_side.png"), "M side"), (w("SM_back.png"), "M back"), (w("SM_wire.png"), "M wire LOD0"), (w("SM_pose_stride.png"), "M stride")],
], os.path.join(OUTG, "polo_angles_4x2.png"))
sheet([
    [(w("SF_pose_arms_down.png"), "F arms down"), (w("SF_pose_arms_raised_45.png"), "F raised 45"), (w("SF_pose_stride.png"), "F stride"), (w("SF_pose_arms_raised_45_collar.png"), "F raised: collar")],
    [(w("SM_pose_arms_down.png"), "M arms down"), (w("SM_pose_arms_raised_45.png"), "M raised 45"), (w("SM_pose_stride.png"), "M stride"), (w("SM_pose_arms_raised_45_collar.png"), "M raised: collar")],
], os.path.join(OUTG, "polo_poses_4x2.png"))
sheet([
    [(w("SF_front.png"), "F front"), (w("SF_side.png"), "F side"), (w("SF_q34.png"), "F 3/4")],
    [(w("SF_back.png"), "F back"), (w("SF_collar.png"), "F collar front"), (w("SF_collar_q.png"), "F collar 3/4")],
], w("gate1_F_polo.png"))
