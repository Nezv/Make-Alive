import numpy as np
from collections import defaultdict
d=np.load("base.npz",allow_pickle=True); V=d["V"].astype(float); F=[list(map(int,f)) for f in d["F"]]
H0=1.30                      # base neck top
HOUT=1.46                    # final floor to neck cut, metres
N=len(V)
adj=[set() for _ in range(N)]
for f in F:
    for i,a in enumerate(f):
        b=f[i-1]; adj[a].add(b); adj[b].add(a)
# base arm joints (x for the +x side)
S=np.array((.119,1.195)); E=np.array((.227,.994)); W=np.array((.320,.845)); T=np.array((.330,.670))
def arm_mask(sign):
    ax=(E-S)/np.linalg.norm(E-S)
    p=np.stack([V[:,0]*sign, V[:,2]],1)
    s=(p-S)@ax
    near=np.full(N,9.)
    for a0,b0 in ((S,E),(E,W),(W,T)):
        dd=b0-a0; t=np.clip((p-a0)@dd/(dd@dd),0,1); near=np.minimum(near,np.linalg.norm(p-(a0+t[:,None]*dd),axis=1))
    start=int(np.argmin(((p-W)**2).sum(1)))
    seen={start}; st=[start]
    while st:
        i=st.pop()
        for j in adj[i]:
            if j not in seen and s[j]>-0.025 and near[j]<.075: seen.add(j); st.append(j)
    m=np.zeros(N,bool); m[list(seen)]=True
    return m, s
armR=arm_mask(1); armL=arm_mask(-1)
arm=armR[0]|armL[0]
print("arm verts",armR[0].sum(),armL[0].sum())
# heights: base u -> reference u
ub=[0,.044,.327,.569,.75,.84,.88,.958,1.008,1.3]
ur=[0,.062,.352,.610,.780,.857,.888,.945,1.0,1.29]
def zmap(z): return np.interp(z/H0,ub,ur)*HOUT
# reference, pixels of ref_body_female_proportions_2 (front): neck top y30, floor y644, middle x197
def U(y): return (644-y)/614
torso=[(30,12),(45,13),(100,43),(113,42),(125,40),(140,37),(158,33),(172,33),(185,35),(200,40),(215,47),(230,53),(248,59),(262,63),(272,65)]
legs=[(272,131,196),(285,130,189),(320,135,188),(347,142,186),(374,149,182),(401,153,180),(428,153.5,178.5),(455,150,179),(482,150,180),(509,153,177),(536,158.5,175.5),(563,161.5,175.5),(590,162,176.5)]
tu=np.array([U(y) for y,_ in torso])[::-1]; tw=np.array([w/614 for _,w in torso])[::-1]
lu=np.array([U(y) for y,_,_ in legs])[::-1]
lo=np.array([(197-a)/614 for _,a,_ in legs])[::-1]; li=np.array([(197-b)/614 for _,_,b in legs])[::-1]
Z=zmap(V[:,2]); u=Z/HOUT
body=~arm
crotch=.610
P=V.copy(); P[:,2]=Z
def slices(mask, us, half=.012):
    out=[]
    for q in us:
        s=mask&(np.abs(u-q)<half)
        out.append(s)
    return out
def smooth(a,k=2):
    for _ in range(k):
        b=a.copy(); b[1:-1]=(a[:-2]+2*a[1:-1]+a[2:])/4; a=b
    return a
# torso: width and depth per height
q=np.linspace(.585,1.0,50)
bw=[];cy=[]
for s in slices(body,q):
    bw.append(np.abs(V[s,0]).max()); cy.append((V[s,1].max()+V[s,1].min())/2)
bw=smooth(np.array(bw),1); cy=smooth(np.array(cy),4)
ref=np.interp(q,tu,tw)*HOUT
rx=ref/bw
kk=np.clip((q-.80)/.06,0,1)
rx=(1-kk)*rx+kk*np.interp(q,[.86,.91,.94,.965,1.0],[.90,.95,.90,.82,.82])*(HOUT/H0)/1.12
rx=smooth(rx,4)
ry=smooth(np.interp(q,[.585,.66,.72,.78,.85,.9,.95,1.0],[.86,.84,.84,.82,.88,.88,.88,.90])*HOUT/H0*.92,3)
tx=V[:,0]*np.interp(u,q,rx)
tyc=np.interp(u,q,cy)
ty=tyc+(V[:,1]-tyc)*np.interp(u,q,ry)
# legs: each leg's inner and outer edge onto the reference's
ql=np.linspace(.07,.60,45)
bo=[];bi=[];ly=[]
for s in slices(body,ql):
    s=s&(V[:,0]>0)
    bo.append(V[s,0].max()); bi.append(V[s,0].min()); ly.append((V[s,1].max()+V[s,1].min())/2)
bo=smooth(np.array(bo)); bi=smooth(np.array(bi)); ly=smooth(np.array(ly),3)
ro=np.interp(ql,lu,lo)*HOUT; ri=np.maximum(np.interp(ql,lu,li)*HOUT,.002)
bc=(bo+bi)/2; bh=(bo-bi)/2; rc=(ro+ri)/2; rh=(ro-ri)/2
ratio=smooth(rh/bh)
ax=np.abs(V[:,0]); sg=np.sign(V[:,0])
c0=np.interp(u,ql,bc); c1=np.interp(u,ql,rc); r=np.interp(u,ql,ratio)
lx=sg*np.maximum(c1+(ax-c0)*r, 0)
yc=np.interp(u,ql,ly); lyy=yc+(V[:,1]-yc)*(r*.5+.5*np.interp(u,[.07,.4,.6],[.92,.88,.86]))
# feet: smaller, around the ankle
foot=u<.07
fx=sg*(rc[0]+(ax-bc[0])*.82); fy=ly[0]+(V[:,1]-ly[0])*.86
def sm(a,b,x):
    t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
kf=sm(.05,.09,u)
lx=kf*lx+(1-kf)*fx; lyy=kf*lyy+(1-kf)*fy
# blend legs -> torso around the crotch
kt=sm(.56,.66,u)
seam=np.where(ax<.004,0,1)
P[body,0]=((1-kt)*lx*seam+kt*tx)[body]
P[body,1]=((1-kt)*lyy+kt*ty)[body]
# arms: bone by bone, from where the torso puts the shoulder, blended over a diffused band
def g(v,c,w): return np.exp(-((v-c)/w)**2)
def relax(sel,n,lam,axes=(0,1,2),taubin=False):
    ids=np.where(sel)[0]
    for it in range(n):
        l=lam if not taubin or it%2==0 else -lam*1.04
        avg=np.array([P[list(adj[i])].mean(0) for i in ids])
        for k in axes: P[ids,k]+=l*(avg[:,k]-P[ids,k])
def R(dx,uu): return np.array((dx/614*HOUT, U(uu)*HOUT))
S1=np.array((S[0]*1.03, float(zmap(S[1]))+.006))
E1=R(83,158); W1=R(117,247)
hand=(T-W); hand=hand/np.linalg.norm(hand)
a=np.radians(32); hand=np.array((hand[0]*np.cos(a)-hand[1]*np.sin(a), hand[0]*np.sin(a)+hand[1]*np.cos(a)))
T1=W1+hand*np.linalg.norm(T-W)*.96
B=[(S,E,S1,E1,.90,.76),(E,W,E1,W1,.78,.80),(W,T,W1,T1,.88,.88)]
TOR=np.stack([tx,ty,Z],1)
for m,s,sign in ((armR[0],armR[1],1),(armL[0],armL[1],-1)):
    side=(V[:,0]*sign>0.02)
    near_S=np.linalg.norm(np.stack([V[:,0]*sign-S[0],V[:,2]-S[1]],1),axis=1)<.085
    free=side&((m&(s<.075))|((~m)&near_S&(np.abs(V[:,0])>.078)))
    w=np.where(m,1.0,0.0)
    ids=np.where(free)[0]; nb=[np.array(list(adj[i])) for i in ids]
    for it in range(500):
        w[ids]=np.array([w[n].mean() for n in nb])
    idx=np.where(m|free)[0]
    p=np.stack([V[idx,0]*sign,V[idx,2]],1)
    dist=[];new=[];yy=[]
    for a0,b0,a1,b1,k0,k1 in B:
        d0=b0-a0; L0=np.linalg.norm(d0); d0/=L0; n0=np.array((-d0[1],d0[0]))
        d1=b1-a1; L1=np.linalg.norm(d1); d1/=L1; n1=np.array((-d1[1],d1[0]))
        t=(p-a0)@d0; h=(p-a0)@n0; tc=np.clip(t,0,L0)
        dist.append(np.linalg.norm(p-(a0+tc[:,None]*d0),axis=1))
        k=k0+(k1-k0)*tc/L0
        along=np.where(t<0,t,np.where(t>L0 , L1+(t-L0), t*L1/L0))
        new.append(a1+along[:,None]*d1+(h*k)[:,None]*n1); yy.append(V[idx,1]*k)
    dist=np.array(dist); wb=1/(dist+.004)**8; wb/=wb.sum(0)
    n=(np.array(new)*wb[:,:,None]).sum(0); y=(np.array(yy)*wb).sum(0)
    A=np.stack([n[:,0]*sign,y,n[:,1]],1)
    base_=np.where(m[idx][:,None], TOR[idx], P[idx])
    P[idx]=(1-w[idx][:,None])*base_+w[idx][:,None]*A
# ease the joins, square the shoulders a little, soften the middle groove, round the bust
relax((~arm)&(u>.54)&(u<.66),6,.35)
ax_=np.abs(P[:,0])
P[:,2]+=.016*g(ax_,.12,.05)*g(P[:,2],1.34,.06)
relax((ax_>.06)&(ax_<.19)&(P[:,2]>1.19)&(P[:,2]<1.40),5,.5)
ax_=np.abs(P[:,0])
relax((ax_<.03)&(P[:,2]>.93)&(P[:,2]<1.40),10,.45,(1,))
front=(P[:,1]<-.015)&~arm
relax(front&(np.abs(P[:,0])<.11)&(P[:,2]>1.13)&(P[:,2]<1.32),60,.55,taubin=True)
relax(front&(np.abs(P[:,0])<.11)&(P[:,2]>1.15)&(P[:,2]<1.28),6,.4)
front=(P[:,1]<-.015)&~arm
P[:,1]-=.036*g(np.abs(P[:,0]),.053,.033)*g(P[:,2],1.228,.028+.022*(P[:,2]>1.228))*front
np.savez_compressed("shaped.npz",V=P,F=d["F"])
relax((P[:,1]<-.03)&~arm&(np.abs(P[:,0])<.10)&(P[:,2]>1.17)&(P[:,2]<1.29),4,.35)
np.savez_compressed("shaped.npz",V=P,F=d["F"])
