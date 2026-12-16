"""Stage 1 (Blender, background): toile -> cloth drape -> work/polo_<sex>_sim.blend (garment + collision body + loops)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import kit, polo

sex = os.environ.get("SEX", "F")
OUT = os.environ["OUT"]
body = kit.Body(sex)
m = polo.measure(body)
asm = polo.assemble(body, m)
ob, rep = polo.to_mesh(asm, "polo")
polo.relax_toile(body, ob)
col = kit.collision_body(body)
n = len(ob.data.vertices)
V = np.array([v.co[:] for v in ob.data.vertices])
part = np.zeros(len(ob.data.polygons), int)
ob.data.attributes["part"].data.foreach_get("value", part)
pin = np.zeros(n)
sh = np.zeros(n)
for i, v in enumerate(V):
    if v[2] > m["zN"] - 0.068 and abs(v[0]) < m["xS"] + 0.01:
        pin[i] = 1.0
for p_, poly in zip(part, ob.data.polygons):
    for vi in poly.vertices:
        if p_ in (2, 3):
            pin[vi] = 1.0
        elif p_ == 0:
            sh[vi] = max(sh[vi], 1.0)
        elif p_ == 1:
            sh[vi] = max(sh[vi], 0.6)
for p_, poly in zip(part, ob.data.polygons):
    if p_ in (2, 3):
        for vi in poly.vertices:
            sh[vi] = 0.0
kit.group(ob, "pin", 1.0 - pin)
kit.group(ob, "shrink", sh)
kit.simulate(ob, frames=int(os.environ.get("FRAMES", "60")), shrink="shrink", shrink_amount=float(os.environ.get("SHR", "-0.06")), pin="pin")
loops = {k: [rep(i) for i in v] for k, v in asm["loops"].items()}
ob["loops"] = json.dumps(loops)
ob["measure"] = json.dumps({k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in m.items()})
bpy.data.objects.remove(col)
bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/polo_{sex}_sim.blend")
print("SAVED", ob.name, len(ob.data.vertices))
