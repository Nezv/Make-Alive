"""Crop the head from the full reference statue for side-by-side gates."""
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
refs = ROOT / 'library/gated/characters/zombie_face_ref/refs'
refs.mkdir(parents=True, exist_ok=True)
im = Image.open(ROOT / 'library/reference/ref_body_zombie.jpg')
print('full size', im.size)
# head+neck+shoulder region measured from the 736x905 image
crop = im.crop((118, 55, 415, 430))
crop.save(refs / 'ref_head_crop.jpg', quality=92)
print('crop', crop.size, '->', refs / 'ref_head_crop.jpg')
