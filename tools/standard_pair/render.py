# usage: -- mesh.npz out_prefix [views=front,side,back,quarter] [wire]
import bpy, bmesh, numpy as np, sys, math
from mathutils import Vector
a = sys.argv[sys.argv.index("--")+1:]
d = np.load(a[0], allow_pickle=True)
V, F = d["V"], [list(map(int,f)) for f in d["F"]]
views = a[2].split(",") if len(a)>2 else ["front","side","back","quarter"]
wire = "wire" in a
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc = bpy.context.scene
me = bpy.data.meshes.new("b"); me.from_pydata(V.tolist(), [], F); me.update()
ob = bpy.data.objects.new("b", me); sc.collection.objects.link(ob)
def mat(n,c,e=False):
    m = bpy.data.materials.new(n); m.use_nodes=True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value=c; b.inputs["Roughness"].default_value=0.6
    return m
me.materials.append(mat("c",(0.42,0.42,0.43,1)))
if wire:
    me.materials.append(mat("w",(0.01,0.01,0.01,1)))
    w = ob.modifiers.new("w","WIREFRAME"); w.thickness=0.0022; w.use_replace=False; w.material_offset=1; w.use_even_offset=False
sc.render.engine="CYCLES"; sc.cycles.samples=24; sc.cycles.use_denoising=True
sc.view_settings.view_transform="Standard"
w = bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True
bg = w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value=(0.8,0.8,0.82,1); bg.inputs["Strength"].default_value=0.45
sc.render.film_transparent=False
cam = bpy.data.cameras.new("c"); cam.type="ORTHO"; cam.ortho_scale=1.75
co = bpy.data.objects.new("c",cam); sc.collection.objects.link(co); sc.camera=co
sun = bpy.data.lights.new("s","SUN"); sun.energy=2.2; sun.angle=0.2
so = bpy.data.objects.new("s",sun); sc.collection.objects.link(so)
sc.render.resolution_x=600; sc.render.resolution_y=1000
ang = {"front":0,"quarter":35,"side":90,"back":180}
zc = (V[:,2].max()+V[:,2].min())/2
for n in views:
    t = math.radians(ang[n])
    co.location = (3*math.sin(t), -3*math.cos(t), zc); co.rotation_euler=(math.radians(90),0,t)
    so.rotation_euler=(math.radians(50),0,t-math.radians(40))
    sc.render.filepath = a[1]+"_"+n+".png"; bpy.ops.render.render(write_still=True)
    print("rendered", n)
