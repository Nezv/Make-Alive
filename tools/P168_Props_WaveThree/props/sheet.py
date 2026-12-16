"""The S107 sheet: N columns by two rows, each picture captioned with the model's name and triangles, nothing
stretched. Plain Python (Pillow), after tools/P168_Props_WaveThree/props/pictures.py:

    python tools/P168_Props_WaveThree/props/sheet.py [renders/props] [work/gated/S107/batch3_sheet.png]   (the file name says the batch)

If the nearer looks are there too (pictures.py --close), a second 3 x 2 sheet of them goes beside it, *_details.png."""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import batches  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
# batch -> the two rows of (picture, model, note), and of the nearer looks
ROWS = {
    "batch1": [[("cabinet_closed", "cabinet_closed", ""), ("shelf_full", "shelf_full", ""), ("armchair", "armchair", "")],
               [("cabinet_open", "cabinet_open", ""), ("shelf_empty", "shelf_empty", ""),
                ("armchair_back", "armchair", ", from behind")]],
    "batch2": [[("drawers_closed", "drawers_closed", ""), ("desk_closed", "desk_closed", ""),
                ("office_chair", "office_chair", "")],
               [("drawers_open", "drawers_open", ""), ("desk_open", "desk_open", ""),
                ("office_chair_back", "office_chair", ", from behind")]],
    "batch3": [[("sideboard_closed", "sideboard_closed", ""), ("sofa", "sofa", ""), ("coffee_table", "coffee_table", "")],
               [("sideboard_open", "sideboard_open", ""), ("sofa_back", "sofa", ", from behind"),
                ("coffee_table_high", "coffee_table", ", from higher up")]],
}
DETAILS = {
    "batch1": [["cabinet_closed_close_1", "shelf_full_close_1", "armchair_close_1"],
               ["cabinet_open_close_1", "shelf_full_close_2", "armchair_close_2"]],
    "batch2": [["drawers_closed_close_1", "desk_closed_close_1", "office_chair_close_1"],
               ["drawers_open_close_1", "desk_open_close_1", "office_chair_close_2"]],
    "batch3": [["sideboard_closed_close_1", "sofa_close_1", "coffee_table_close_1"],
               ["sideboard_open_close_1", "sofa_close_2", "coffee_table_close_2"]],
}
# the later batches: the picture names are pictures.py's, the nearer looks its two for a model with none written down
NOTES = {"_back": ", from behind", "_high": ", from higher up", "_side": ", from the side"}
for _batch, _top, _bottom in (
        ("batch4", "fridge_closed stove_closed kitchen_base_closed", "fridge_open stove_open kitchen_base_open"),
        ("batch5", "kitchen_wall_closed dining_table dining_chair",
         "kitchen_wall_open dining_table_high dining_chair_back"),
        ("batch6", "bed wardrobe_closed nightstand_closed", "bed_high wardrobe_open nightstand_open"),
        ("batch7", "toilet washbasin_closed bathtub", "toilet_side washbasin_open bathtub_high"),
        ("batch8", "floor_lamp tv cardboard_box_closed", "floor_lamp_high tv_back cardboard_box_open"),
        ("batch9", "kitchen_sink_closed washing_machine_closed filing_cabinet_closed",
         "kitchen_sink_open washing_machine_open filing_cabinet_open"),
        *[(f"batch{n}", *(" ".join(row) for row in batches.rows(n))) for n in batches.MORE]):
    ROWS[_batch] = []
    for _names in (_top, _bottom):
        _row = []
        for _name in _names.split():
            _end = next((e for e in NOTES if _name.endswith(e)), "")
            _row.append((_name, _name[:len(_name) - len(_end)], NOTES.get(_end, "")))
        ROWS[_batch].append(_row)
    _a, _b = ([pid for _, pid, _ in row] for row in ROWS[_batch])
    DETAILS[_batch] = [[f"{p}_close_1" for p in _a], [f"{q}_close_{2 if p == q else 1}" for p, q in zip(_a, _b)]]
CAPTION = 52
GAP = 4
BACK = (22, 22, 24)
SIDE = 640


def font(size):
    for f in ("arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "renders" / "props"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "work" / "gated" / "S107" / "batch3_sheet.png"
    info = {e["id"]: e for e in json.loads((ROOT / "assets" / "props" / "props.json").read_text(encoding="utf-8"))}
    batch = out.stem.split("_")[0]
    rows, details = ROWS[batch], DETAILS[batch]
    w, h = Image.open(src / f"{rows[0][0][0]}.png").size
    sheet = Image.new("RGB", (len(rows[0]) * (w + GAP) - GAP, 2 * (h + CAPTION) + GAP), BACK)
    draw = ImageDraw.Draw(sheet)
    for r, row in enumerate(rows):
        for k, (picture, pid, note) in enumerate(row):
            x, y = k * (w + GAP), r * (h + CAPTION + GAP)
            sheet.paste(Image.open(src / f"{picture}.png").convert("RGB"), (x, y))
            text = f"{pid}{note}  ·  {info[pid]['triangles']:,} triangles"
            f = font(25)
            draw.text((x + (w - draw.textlength(text, font=f)) / 2, y + h + 11), text, fill=(232, 232, 232), font=f)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, optimize=True)
    print(f"sheet: {out} ({sheet.width}x{sheet.height})")
    if all((src / f"{n}.png").exists() for row in details for n in row):
        close = Image.new("RGB", (len(details[0]) * (SIDE + GAP) - GAP, 2 * SIDE + GAP), BACK)
        for r, row in enumerate(details):
            for k, n in enumerate(row):
                im = Image.open(src / f"{n}.png").convert("RGB").resize((SIDE, SIDE), Image.LANCZOS)
                close.paste(im, (k * (SIDE + GAP), r * (SIDE + GAP)))
        path = out.with_name(out.stem.replace("_sheet", "") + "_details.png")
        close.save(path, optimize=True)
        print(f"sheet: {path} ({close.width}x{close.height})")


if __name__ == "__main__":
    main()
