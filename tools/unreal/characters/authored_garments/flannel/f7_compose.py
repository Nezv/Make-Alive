"""Flannel stage 7 (plain Python): compose the review sheets from the stage-6 renders.
M2_flannel_4x2.png (the gate sheet) -> library/gated/S127/; flannel_detail_4x2.png and flannel_poses_4x2.png -> flannel_work/."""
import os

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
G = os.path.join(ROOT, "library", "gated", "S127")
W = os.path.join(G, "flannel_work")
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
            s.paste(cell(os.path.join(W, p), lab), (c * CW, r * CH))
    s.save(out)
    print("wrote", out, s.size)


REFS = os.path.join(ROOT, "library", "gated", "S118", "refs", "tops", "raw")
rf = os.path.relpath(os.path.join(REFS, "c_Woman_in_plaid_shirt_feeding_goats_outside_barn.jpg"), W)
rm = os.path.relpath(os.path.join(REFS, "u_u3ZuB0dreO0.jpg"), W)
# gate sheet (5x2): real photo | front | 3/4 | side | back; F on top, M below. Old sheet kept as M2_flannel_4x2_v1.png
sheet([
    [(rf, "REF flannel shirt (hem hangs free)"), ("RF_front.png", "F front"), ("RF_q34.png", "F 3/4"), ("RF_side.png", "F side"), ("RF_back.png", "F back")],
    [(rm, "REF flannel shirt (straight fall)"), ("RM_front.png", "M front"), ("RM_q34.png", "M 3/4"), ("RM_side.png", "M side"), ("RM_back.png", "M back")],
], os.path.join(G, "M2_flannel_4x2.png"))
sheet([
    [("RF_collar_q.png", "F collar: folded leaf, 3/4"), ("RF_collar_b.png", "F collar from behind"), ("RF_pocket.png", "F pocket"), ("RF_cuff.png", "F cuff")],
    [("RM_collar_q.png", "M collar: folded leaf, 3/4"), ("RM_collar_b.png", "M collar from behind"), ("RM_pocket.png", "M pocket"), ("RM_cuff.png", "M cuff")],
], os.path.join(G, "M2_flannel_collar_4x2.png"))
sheet([
    [("RF_collar.png", "F collar front"), ("RF_pocket.png", "F pocket"), ("RF_cuff.png", "F cuff"), ("RF_wire.png", "F front, skin off + thin wire")],
    [("RM_collar.png", "M collar front"), ("RM_pocket.png", "M pocket"), ("RM_cuff.png", "M cuff"), ("RM_wire.png", "M front, skin off + thin wire")],
], os.path.join(W, "flannel_detail_4x2.png"))
sheet([
    [("RF_pose_down.png", "F arms down"), ("RF_pose_raised.png", "F arms raised 45"), ("RF_pose_stride.png", "F stride"), ("RF_wire_collar.png", "F collar wire")],
    [("RM_pose_down.png", "M arms down"), ("RM_pose_raised.png", "M arms raised 45"), ("RM_pose_stride.png", "M stride"), ("RM_wire_collar.png", "M collar wire")],
], os.path.join(W, "flannel_poses_4x2.png"))
