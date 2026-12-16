import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "polo"))
from pkit import *
for sex in "FM":
    b = Body(sex)
    print(sex, "n skin", b.n, "fco", b.nf, "ffaces", len(b.ffaces))
    z = b.fco[:,2]
    print(" z range fco", z.min(), z.max(), "head pts z>neck", int((z>b.j['neck_02'][2]+0.03).sum()))
    print(" bones", [k for k in b.j if 'head' in k or 'neck' in k], b.j['head'], b.j['neck_02'], b.j['pelvis'], b.j['spine_05'])
    hp = b.fco[z>1.45]
    print(" head bbox", hp.min(0), hp.max(0))
    # plain mesh faces count above neck
