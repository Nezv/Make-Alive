import bpy, sys
for n in ("overcoat","jeans","polo"):
    for s in "FM":
        p = f"C:/Users/Nez/Desktop/GitHub/Make Alive/assets/garments/wave3/{n}/{n}_{s}_master.blend"
        with bpy.data.libraries.load(p) as (src, dst):
            print("NAMES", n, s, list(src.objects), list(src.materials))
