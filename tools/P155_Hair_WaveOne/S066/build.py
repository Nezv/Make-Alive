"""Builds the three female hair variants (S066) into models/wardrobe/S066/, inside Blender, no window:
    blender -b --factory-startup --python-exit-code 1 --python tools/P155_Hair_WaveOne/S066/build.py [-- key=value ...]
keys: wave=baseline|1|2 (the face), s063=1 (wave two's lower head), stretch=1.12x0.92 (the body).
Each variant is placed on the head through the head standard (S069) and its hanging part laid over the body:
female_hair_<name>.glb (its own object, in the body's space) and hair.blend with all three."""
import os
import sys

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hair  # noqa: E402
import head_standard as hs  # noqa: E402
import scene as setup  # noqa: E402

how = dict(a.split("=") for a in sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else {}
OUT = os.path.join(hs._root(), "models", "wardrobe", "S066")
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
builder = hair.Builder()
pieces = {name: builder.build(name) for name in hair.VARIANTS}
stretch = tuple(float(v) for v in how["stretch"].split("x")) if "stretch" in how else (1.0, 1.0)
body, at, arrays = setup.body(stretch, setup.S063_AT if how.get("s063") else None)
wave = how.get("wave", "baseline")
head = hs.load("female", wave if wave == "baseline" else int(wave), at=at)
under = hair.Obstacle([(*arrays, False)])
made = []
for name, piece in pieces.items():
    obj, _, _ = setup.dress(name, head, under, piece)
    made.append(obj)
    print(f"BUILT {obj.name}: {piece.triangles} triangles")
for o in list(bpy.data.objects):
    if o not in made:
        bpy.data.objects.remove(o)
for obj in made:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, obj.name + ".glb"), use_selection=True,
                              export_format="GLB", export_apply=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "hair.blend"), compress=True)
print("SAVED", OUT)
