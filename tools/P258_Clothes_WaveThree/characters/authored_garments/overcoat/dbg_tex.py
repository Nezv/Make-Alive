import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import okit
bpy.ops.wm.open_mainfile(filepath=os.path.join(okit.OUT_ASSETS, "overcoat_F_master.blend"))
for o in bpy.data.objects:
    if o.type == 'MESH' and o.name.startswith("SKM_") and not o.name.endswith("LOD0"):
        o.hide_render = True
lod = bpy.data.objects["SKM_overcoat_F_LOD0"]
skin = [o for o in bpy.data.objects if o.name.endswith("_skin")][0]
skin.data.materials.clear(); skin.data.materials.append(okit.make_mat("skin", (0.55, 0.42, 0.36), 0.6))
okit.setup_render((700, 700))
def mode(n, ao, nm):
    for m in lod.data.materials[:2]:
        nt = m.node_tree
        for nd in nt.nodes:
            if nd.type == 'NORMAL_MAP':
                for l in list(nd.outputs['Normal'].links): nt.links.remove(l)
                if nm: nt.links.new(nd.outputs['Normal'], nt.nodes['Principled BSDF'].inputs['Normal'])
            if nd.type == 'MIX':
                for l in list(nd.outputs['Result'].links): nt.links.remove(l)
                src = nd if ao else None
                if ao: nt.links.new(nd.outputs['Result'], nt.nodes['Principled BSDF'].inputs['Base Color'])
    okit.shoot(os.path.join(okit.WORK, n), (0, 0, 0.45), 20, 6, 1.6, 60, size=(900, 900))
mode("d_both.png", True, True)
