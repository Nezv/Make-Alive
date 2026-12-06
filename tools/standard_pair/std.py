# both bodies toward one standard: mass nearer each other, arms at the same angle
import numpy as np
from scipy import sparse
ANGLE=10.5   # degrees the arm hangs out from vertical, both
def sm(a,b,x):
    t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def run(V,tris,S,E,W,T,reach,zt,ft,zl,fl,fa,crotch,turn=True):
    n=len(V); adj=[set() for _ in range(n)]
    for f in tris:
        for i,a in enumerate(f):
            b=f[i-1]; adj[a].add(b); adj[b].add(a)
    P=V.copy(); arms=[]
    for sign in (1,-1):
        J=[np.array((j[0]*sign,j[1],j[2])) for j in (S,E,W,T)]
        near=np.full(n,9.)
        for a,b in zip(J,J[1:]):
            d=b-a; t=np.clip((V-a)@d/(d@d),0,1); near=np.minimum(near,np.linalg.norm(V-(a+t[:,None]*d),axis=1))
        ax=(J[1]-J[0])/np.linalg.norm(J[1]-J[0]); s=(V-J[0])@ax
        start=int(np.argmin(((V-J[2])**2).sum(1))); seen={start}; st=[start]
        while st:
            i=st.pop()
            for j in adj[i]:
                if j not in seen and s[j]>.095 and near[j]<reach: seen.add(j); st.append(j)
        core=np.zeros(n,bool); core[list(seen)]=True
        free=(~core)&(s>-.04)&(s<.13)&(near<reach*.9)&(V[:,0]*sign>abs(S[0])-.045)
        pairs=np.array([(i,j) for i in np.where(free)[0] for j in adj[i]])
        deg=np.array([max(len(a),1) for a in adj],float)
        M_=sparse.csr_matrix((1/deg[pairs[:,0]],(pairs[:,0],pairs[:,1])),shape=(n,n))
        w_=core.astype(float)
        for _ in range(1500): w_=np.where(free,M_@w_,w_)
        arms.append((sign,core|free,J,s,w_))
    arm=(arms[0][4]>.5)|(arms[1][4]>.5)
    # trunk and legs: scaled about their own middles
    z=V[:,2]; ax_=np.abs(V[:,0]); sg=np.sign(V[:,0])
    q=np.linspace(.08,min(zt[-1],V[:,2].max()-.04),80); yc=[]; lc=[]; ly=[]
    for h in q:
        s_=(~arm)&(np.abs(z-h)<.02)
        yc.append((V[s_,1].max()+V[s_,1].min())/2)
        leg=s_&(V[:,0]>.002)
        lc.append((V[leg,0].max()+V[leg,0].min())/2); ly.append((V[leg,1].max()+V[leg,1].min())/2)
    def smooth(a):
        a=np.array(a)
        for _ in range(8): a[1:-1]=(a[:-2]+2*a[1:-1]+a[2:])/4
        return a
    yc,lc,ly=map(smooth,(yc,lc,ly))
    f=np.interp(z,zt,ft)
    tor=np.stack([V[:,0]*f, np.interp(z,q,yc)+(V[:,1]-np.interp(z,q,yc))*f, z],1)
    g=np.interp(z,zl,fl); c=np.interp(z,q,lc); cy=np.interp(z,q,ly)
    legs=np.stack([sg*np.maximum(c+(ax_-c)*g, np.minimum(ax_,.0025)), cy+(V[:,1]-cy)*g, z],1)
    k=sm(crotch-.07,crotch+.07,z)[:,None]
    P=(1-k)*legs+k*tor
    for sign,m,J,s,w_ in arms:
        S_,E_,W_,T_=J
        # thickness about each bone
        dist=[]; new=[]
        for (a,b),(f0,f1) in zip(((S_,E_),(E_,W_),(W_,T_)),((fa[0],fa[1]),(fa[1],fa[2]),(1,1))):
            d=b-a; t=np.clip((V-a)@d/(d@d),0,1); p=a+t[:,None]*d
            dist.append(np.linalg.norm(V-p,axis=1)); new.append(p+(V-p)*(f0+(f1-f0)*t)[:,None])
        dist=np.array(dist); w=1/(dist+.004)**8; w/=w.sum(0)
        A=(np.array(new)*w[:,:,None]).sum(0)
        # turn to the shared angle about the shoulder, and follow the trunk's width
        now=np.degrees(np.arctan2(abs(W[0])-abs(S[0]), S[2]-W[2]))
        th=np.radians(ANGLE-now if turn else 0)*w_
        dx=(A[:,0]-S_[0])*sign; dz=A[:,2]-S_[2]
        A[:,0]=S_[0]+sign*(dx*np.cos(th)-dz*np.sin(th)); A[:,2]=S_[2]+dx*np.sin(th)+dz*np.cos(th)
        A[:,0]+=sign*abs(S[0])*(np.interp(S[2],zt,ft)-1)*(1 if turn else .5)
        wa=w_[:,None]
        P[m]=((1-wa)*tor+wa*A)[m]
    return P
# female (the full base, before the neck cut)
d=np.load("shaped.npz",allow_pickle=True); V=d["V"].astype(float); F=[list(map(int,x)) for x in d["F"]]
def R(dx,y): return (dx/614*1.46, (644-y)/614*1.46)
S=(.1226,.0,1.345); e=R(83,158); w=R(117,247)
E=(e[0],.0,e[1]); W=(w[0],-.01,w[1])
hand=np.radians(35); T=(W[0]+.12*np.sin(hand),-.02,W[2]-.12*np.cos(hand))
y_=lambda j:(j[0], float(np.median(V[(np.abs(V[:,0]-j[0])<.02)&(np.abs(V[:,2]-j[2])<.02),1])) if ((np.abs(V[:,0]-j[0])<.02)&(np.abs(V[:,2]-j[2])<.02)).any() else j[1], j[2])
S,E,W,T=y_(S),y_(E),y_(W),y_(T)
P=run(V,F,S,E,W,T,.065,
      [.9,1.0,1.14,1.25,1.35,1.46,1.8],[1.035,1.05,1.075,1.055,1.045,1.06,1.06],
      [.05,.10,.30,.51,.70,.90],[1.0,1.08,1.11,1.07,1.07,1.045],(1.14,1.13,1.08),.89)
np.savez_compressed("shaped_std.npz",V=P,F=d["F"])
# male (his parked dense mesh)
d=np.load("../s029-standard/models/standard_body/male_dense.npz"); V=d["verts"].astype(float); tr=d["tris"]
P=run(V,tr.tolist(),(.208,.038,1.425),(.250,.048,1.152),(.272,-.024,.905),(.285,-.05,.76),.10,
      [.9,1.0,1.10,1.35,1.43,1.55,1.7],[.965,.96,.955,.94,.935,.93,.93],
      [.05,.10,.30,.49,.70,.88],[1.0,.95,.93,.95,.935,.955],(.90,.88,.93),.87,turn=False)
np.savez_compressed("male_std.npz",verts=P,tris=tr,sharp=d["sharp"])
