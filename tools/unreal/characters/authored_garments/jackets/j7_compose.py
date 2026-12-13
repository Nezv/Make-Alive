"""Jacket stage 7 (plain Python): compose M2_jackets_4x2.png (gate sheet) -> library/gated/S127/; detail and pose sheets -> jackets_work/."""
import os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
G = os.path.join(ROOT, "library", "gated", "S127")
W = os.path.join(G, "jackets_work")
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


def R(a, sx, tag, view):
    return f"R_{a}_{sx}{tag}_{view}.png"


wj, lj = "work_jacket", "leather_jacket"
RD = os.path.relpath(os.path.join(W, "refs"), W)
ref_w, ref_l = os.path.join(RD, "work3.png"), os.path.join(RD, "leather2.jpg")


def rows(sx, top):
    nm = "F" if sx == "F" else "M"
    out = []
    for jk, ref, lab in ((wj, ref_w, "work (canvas)"), (lj, ref_l, "leather moto")):
        out.append([(ref, "REF " + lab), (R(jk, sx, "_" + top, "front"), f"{nm} front over {top}"), (R(jk, sx, "_flannel", "q34"), f"{nm} 3/4 over flannel"),
                    (R(jk, sx, "", "side"), f"{nm} side (on skin)"), (R(jk, sx, "_" + top, "back"), f"{nm} back over {top}")])
    return out


sheet(rows("F", "tee"), os.path.join(G, "M2_jackets_4x2.png"))
sheet(rows("M", "henley"), os.path.join(G, "M2_jackets_M_4x2.png"))
sheet([
    [(R(wj, "F", "", "collar_b"), "Work F collar (back)"), (R(wj, "F", "_tee", "pocket"), "Work F chest pocket + storm edge"), (R(wj, "F", "_tee", "cuff"), "Work F cuff"), (R(wj, "M", "_henley", "back"), "Work M back")],
    [(R(lj, "F", "", "collar_b"), "Leather F collar (back)"), (R(lj, "F", "_tee", "pocket"), "Leather F zip track + pocket"), (R(lj, "F", "_tee", "cuff"), "Leather F cuff zip"), (R(lj, "M", "_henley", "back"), "Leather M back")],
], os.path.join(W, "jackets_detail_4x2.png"))
sheet([
    [(R(wj, "F", "", "pose_down"), "Work F arms down"), (R(wj, "F", "", "pose_raised"), "Work F arms raised 45"), (R(wj, "F", "", "pose_stride"), "Work F stride"), (R(wj, "F", "", "wire"), "Work F wire (skin off)")],
    [(R(lj, "F", "", "pose_down"), "Leather F arms down"), (R(lj, "F", "", "pose_raised"), "Leather F arms raised 45"), (R(lj, "F", "", "pose_stride"), "Leather F stride"), (R(lj, "F", "", "wire"), "Leather F wire (skin off)")],
], os.path.join(W, "jackets_poses_4x2.png"))
