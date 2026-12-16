# head off at the neck, closed; a low-poly version by un-subdividing (the base's own quad loops)
import bpy, bmesh, numpy as np
d=np.load("shaped.npz",allow_pickle=True)
def make(iters):
    me=bpy.data.meshes.new("b"); me.from_pydata(d["V"].tolist(),[],[list(map(int,f)) for f in d["F"]]); me.update()
    o=bpy.data.objects.new("b%d"%iters,me); bpy.context.scene.collection.objects.link(o)
    if iters:
        m=o.modifiers.new("u","DECIMATE"); m.decimate_type="UNSUBDIV"; m.iterations=iters
        me=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bm=bmesh.new(); bm.from_mesh(me)
    top=[f for f in bm.faces if f.calc_center_median().z>1.38 and abs(f.calc_center_median().x)<0.2]
    geom=list({g for f in top for g in (f,*f.edges,*f.verts)})
    bmesh.ops.bisect_plane(bm,geom=geom,plane_co=(0,0,1.455),plane_no=(0,-.20,.980),clear_outer=True,dist=1e-5)
    left=set(bm.faces); pieces=[]
    while left:
        st=[left.pop()]; p=[]
        while st:
            f=st.pop(); p.append(f)
            for e in f.edges:
                for n in e.link_faces:
                    if n in left: left.remove(n); st.append(n)
        pieces.append(p)
    pieces.sort(key=len)
    for p in pieces[:-1]:
        bmesh.ops.delete(bm,geom=list({v for f in p for v in f.verts if v.is_valid}),context="VERTS")
    loose=[v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm,geom=loose,context="VERTS")
    rim=[e for e in bm.edges if len(e.link_faces)==1]
    bmesh.ops.holes_fill(bm,edges=rim,sides=0)
    bm.verts.index_update()
    V=np.array([v.co for v in bm.verts]); F=[[v.index for v in f.verts] for f in bm.faces]
    print("iters",iters,"verts",len(V),"faces",len(F),"tris",sum(len(f)-2 for f in F),"open",sum(len(e.link_faces)!=2 for e in bm.edges))
    np.savez_compressed("body%d.npz"%iters,V=V,F=np.array(F,dtype=object))
for i in (0,1,2): make(i)
