"""Blender Studio's realistic male base mesh (Human Base Meshes bundle, CC0) written out as numpy,
as it is, for base_shape.py. Blender, no window.

    blender -b --factory-startup --disable-autoexec --python tools/P256_SurvivorBodies_WaveOne/standard_body/base_dump.py --
            --blend <human_base_meshes_bundle.blend> --out models/standard_body/base_raw.npz

The bundle (not in git): https://download.blender.org/demo/asset-bundles/human-base-meshes/
human-base-meshes-bundle-v1.4.1.zip
"""
import os
import sys

import bpy
import numpy as np

LEVEL = 2                       # of the sculpt's 3: about 170,000 points, every muscle there


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    a = {a[i].lstrip("-"): a[i + 1] for i in range(0, len(a), 2)}
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    with bpy.data.libraries.load(os.path.abspath(a["blend"]), link=False) as (src, dst):
        dst.objects = ["GEO-body_male_realistic"]
    obj = dst.objects[0]
    bpy.context.scene.collection.objects.link(obj)
    obj.location = (0, 0, 0)
    for m in obj.modifiers:
        if m.type == "MULTIRES":
            m.levels = LEVEL
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    me.calc_loop_triangles()
    verts = np.array([p.co for p in me.vertices], np.float32)
    tris = np.array([t.vertices[:] for t in me.loop_triangles], np.int32)
    edges = np.array([e.vertices[:] for e in me.edges], np.int32)
    out = os.path.abspath(a["out"])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    np.savez_compressed(out, verts=verts, tris=tris, edges=edges, sharp=60.0)
    print("base dumped: %d points, %d triangles" % (len(verts), len(tris)), flush=True)


if __name__ == "__main__":
    main()
