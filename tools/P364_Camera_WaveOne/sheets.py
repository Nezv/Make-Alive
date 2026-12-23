#!/usr/bin/env python3
"""P364, P366: the pictures for reports/pictures from two runs of camera_probe.py, the old camera and the new.

    python tools\\P364_Camera_WaveOne\\sheets.py <before run> <after run>

camera_before_after.jpg (the same places, old left, new right), camera_door_walk.jpg (8 frames sprinting through a front
door) and camera_views.jpg (first person, G). The pictures are as the game drew them: noon and the flashlight.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[2] / "reports" / "pictures"
W, H = 480, 270


def shot(run, name, label):
    picture = Image.open(run / f"{name}.png").convert("RGB").resize((W, H), Image.LANCZOS)
    draw = ImageDraw.Draw(picture)
    font = ImageFont.load_default(size=16)
    draw.rectangle([0, 0, draw.textlength(label, font=font) + 12, 22], fill=(0, 0, 0))
    draw.text((6, 2), label, fill=(255, 220, 90), font=font)
    return picture


def board(tiles, columns, path):
    rows = (len(tiles) + columns - 1) // columns
    sheet = Image.new("RGB", (W * columns + 4 * (columns - 1), H * rows + 4 * (rows - 1)), (255, 255, 255))
    for i, tile in enumerate(tiles):
        sheet.paste(tile, ((W + 4) * (i % columns), (H + 4) * (i // columns)))
    sheet.save(path, quality=82)
    print(path)


def main():
    before, after = Path(sys.argv[1]), Path(sys.argv[2])
    places = [("01b_sprint", "sprinting"), ("01c_crouch", "crouched in the open"), ("15_surrounded", "five zombies round"),
              ("02b_wall_back", "back to a wall"), ("07_crouched", "low ceiling"), ("16_corner", "at a corner"),
              ("13_companion", "companion behind"), ("06b_stairs_walk", "up the stairs"), ("14_edge", "at a high edge"),
              ("17_cover", "behind low cover")]
    board([shot(run, name, f"{label}: {age}") for name, label in places for run, age in ((before, "before"), (after, "now"))],
          4, OUT / "camera_before_after.jpg")
    board([shot(after, f"sprintdoor_{i}", f"sprinting in, {i + 1}") for i in range(8)], 4, OUT / "camera_door_walk.jpg")
    board([shot(after, name, label) for name, label in (
        ("09_first_person", "first person (T)"), ("09c_first_person_aim", "first person, aiming"),
        ("09d_first_person_scope", "first person, scope"), ("09b_first_person_down", "first person, looking down"),
        ("08_aim_room", "aiming indoors"), ("10_focus_off", "G not held"),
        ("11_focus_half", "G held 0.3 s"), ("11_focus_on", "G held"))], 4, OUT / "camera_views.jpg")

if __name__ == "__main__":
    main()
