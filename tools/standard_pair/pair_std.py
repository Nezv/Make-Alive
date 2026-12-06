import bpy, numpy as np, math
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc=bpy.context.scene
m=bpy.data.materials.new("c"); m.use_nodes=True
b=m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value=(0.42,0.42,0.43,1); b.inputs["Roughness"].default_value=0.6
def add(name,V,F,sharp=None):
    me=bpy.data.meshes.new(name); me.from_pydata(V.tolist(),[],F); me.update()
    if sharp:
        me.polygons.foreach_set("use_smooth",np.ones(len(me.polygons),bool)); me.set_sharp_from_angle(angle=math.radians(sharp))
    me.materials.append(m); o=bpy.data.objects.new(name,me); sc.collection.objects.link(o); return o
import sys
kind=sys.argv[sys.argv.index("--")+1]
if kind=="smooth":
    d=np.load("male_std.npz"); male=add("male",d["verts"],d["tris"].tolist(),float(d["sharp"]))
    d=np.load("std0.npz",allow_pickle=True); fem=add("female",d["V"],[list(map(int,f)) for f in d["F"]],50)
else:
    d=np.load("male_low.npz"); male=add("male",d["verts"],d["tris"].tolist())
    d=np.load("std2.npz",allow_pickle=True); fem=add("female",d["V"],[list(map(int,f)) for f in d["F"]])
sc.render.engine="CYCLES"; sc.cycles.samples=32; sc.cycles.use_denoising=True; sc.view_settings.view_transform="Standard"
w=bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True
bg=w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value=(0.8,0.8,0.82,1); bg.inputs["Strength"].default_value=0.45
cam=bpy.data.cameras.new("c"); cam.type="ORTHO"; cam.ortho_scale=1.72
co=bpy.data.objects.new("c",cam); sc.collection.objects.link(co); sc.camera=co
sun=bpy.data.lights.new("s","SUN"); sun.energy=2.2; sun.angle=0.2
so=bpy.data.objects.new("s",sun); sc.collection.objects.link(so)
sc.render.resolution_x=1000; sc.render.resolution_y=1100
co.location=(0,-3,0.82); co.rotation_euler=(math.radians(90),0,0); so.rotation_euler=(math.radians(50),0,math.radians(-40))
for name,deg,gap in (("front",0,0.38),("quarter",35,0.36),("side",90,0.25),("back",180,0.38)):
    for o,x in ((male,-gap),(fem,gap)):
        o.rotation_euler=(0,0,math.radians(-deg)); o.location=(x,0,0)
    sc.render.filepath=kind+"_"+name+".png"; sc.render.filepath=bpy.path.abspath("//") + sc.render.filepath if bpy.data.filepath else __import__("os").path.abspath(kind+"_"+name+".png")
    bpy.ops.render.render(write_still=True)
