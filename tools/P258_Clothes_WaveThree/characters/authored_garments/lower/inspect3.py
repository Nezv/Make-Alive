import bpy, numpy as np, math, sys
rig=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]
sk=[o for o in bpy.data.objects if o.type=='MESH'][0]
v=np.array([sk.data.vertices[i].co[:] for i in range(len(sk.data.vertices))])
names={g.index:g.name for g in sk.vertex_groups}
for side,sg in (('l',1),('r',-1)):
    fw=np.zeros(len(v))
    for i,vt in enumerate(sk.data.vertices):
        for g in vt.groups:
            n=names[g.group]
            if n.endswith('_'+side) and (n.startswith(('foot','ball','ankle','bigtoe','indextoe','middletoe','ringtoe','littletoe'))):
                fw[i]+=g.weight
    foot=v[fw>0.5]
    print(side,"foot verts",len(foot),"zmax",foot[:,2].max().round(3),"bbox x",foot[:,0].min().round(3),foot[:,0].max().round(3),"y",foot[:,1].min().round(3),foot[:,1].max().round(3))
    # PCA of ground-near verts
    g=foot[foot[:,2]<0.03][:,:2]
    c=g.mean(0); u,s,vt=np.linalg.svd(g-c,full_matrices=False)
    ax=vt[0]; 
    if ax[1]>0: ax=-ax
    ang=math.degrees(math.atan2(ax[0]*sg*-1,-ax[1]))
    print(side,"axis",ax.round(3),"toe-out deg",ang)
    lat=np.array([-ax[1],ax[0]])  # perpendicular
    p=(foot[:,:2]-c)@ax; q=(foot[:,:2]-c)@lat
    t0=p.min(); t1=p.max()
    print(side,"len along axis",(t1-t0).round(3))
    for t in np.linspace(t1,t0,13):  # toe(+ forward)... p max = forward? ax points to -y forward
        m=np.abs(p-t)<0.008
        if m.sum()>2: print(f"  t={t-t1:+.3f} q[{q[m].min():+.3f},{q[m].max():+.3f}] ztop={foot[m,2].max():.3f}")
    # leg slices
    for z in (0.06,0.09,0.12,0.15,0.18,0.21):
        m=(abs(v[:,2]-z)<0.004)&(v[:,0]*sg>0.03)&(fw<0.5 if z>0.12 else (v[:,2]>-1))
        pts=v[m]
        if z<0.12: continue
        print(f"leg z={z}: x[{pts[:,0].min():.3f},{pts[:,0].max():.3f}] y[{pts[:,1].min():.3f},{pts[:,1].max():.3f}] n={len(pts)}")
    if side=='l':
        # does foot weight vertices in z>0.1 (instep)
        print("foot weight verts z>0.1:", (foot[:,2]>0.1).sum())
