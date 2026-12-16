"""Replacement dentition and soft tissue. Closed occlusion is modelled in mm.
Open the lower arch as one unit about the condyles. All parts share one material.
"""
import bmesh
from math import cos, sin, pi, exp, copysign
import numpy as np


def rebuild(obj, ids, master_ids):
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    provenance = bm.verts.layers.int.new('Origin')
    for k,v in enumerate(bm.verts):
        v[provenance] = int(master_ids[k])
    lining = set(bm.verts[int(k)] for k in np.flatnonzero((ids>=32460)&(ids<33040)))
    seam = set()
    for v in lining:
        for f in v.link_faces:
            for e in f.edges:
                if all(w not in lining for w in e.verts):
                    seam.add(e)
    adj = {}
    for e in seam:
        a,b = e.verts
        adj.setdefault(a,[]).append(b)
        adj.setdefault(b,[]).append(a)
    print('Lip seam',len(adj),len(seam),flush=True)
    assert all(len(v)==2 for v in adj.values())
    ring = [min(adj,key=lambda v:v.index)]
    while True:
        nxt = next(v for v in adj[ring[-1]] if len(ring)==1 or v!=ring[-2])
        if nxt==ring[0]: break
        ring.append(nxt)
    assert len(ring)==len(adj)
    obsolete = np.flatnonzero((ids>=44561)&(ids<48341))
    # Remove only disconnected interior parts, never the lip or mouth lining.
    old = [bm.verts[int(k)] for k in obsolete]
    domain = set(old)
    assert all(e.other_vert(v) in domain for v in old for e in v.link_edges)
    bmesh.ops.delete(bm, geom=old+list(lining), context='VERTS')

    bone = obj.vertex_groups['head'].index
    weights = bm.verts.layers.deform.verify()
    morph = bm.verts.layers.float_vector['Bite']
    uv0,uv1 = [bm.loops.layers.uv[name] for name in ('MetaHuman','Wave2')]
    parts = []
    def vertex(x,y,z,amount=0, lift=0):
        angle = amount*.43
        h,k = y+10,z-1666
        oy = -10+h*cos(angle)-k*sin(angle)+amount*4
        oz = 1666+h*sin(angle)+k*cos(angle)+lift+3*amount
        v = bm.verts.new((x*.001,oy*.001,oz*.001))
        v[provenance] = -1
        v[weights][bone] = 1.
        v[morph] = (0,(y-oy)*.001,(z-oz)*.001)
        return v

    # Extend the actual vermilion border into the vestibule, then around
    # the dental arcades and back to the pharynx in both jaw positions.
    rings = [ring]
    for t in (.08,.18,.36,.58,.77,.91,1.):
        row = []
        for src in ring:
            pair = []
            opened = src.co*1000
            theta = np.arctan2((opened.z-1610)/36,opened.x/34)
            for shut in (False,True):
                point = opened + (src[morph]*1000 if shut else 0*opened)
                base = 1633 if shut else 1610
                depth = -15 if shut else -12
                fraction = min(1,t*4.5)
                blend = fraction*(2-fraction)
                taper = 1-.50*max(0,(t-.50)*2)**2
                radius = (32 if shut else 34)*taper
                h = (21 if shut else 42)*taper
                x = point.x*(1-blend)+radius*cos(theta)*blend
                y = point.y*(1-t)+depth*t
                z = point.z*(1-blend)+(base+h*sin(theta))*blend
                pair.append(np.array([x,y,z])*.001)
            v = bm.verts.new(pair[0])
            v[morph] = pair[1]-pair[0]
            v[weights][bone] = 1.
            v[provenance] = -1
            row.append(v)
        rings.append(row)
    lining_faces = []
    for a,b in zip(rings,rings[1:]):
        for j in range(len(a)):
            lining_faces.append(bm.faces.new([a[j-1],a[j],b[j],b[j-1]]))
    lining_faces.append(bm.faces.new(rings[-1]))
    # Orient the lining towards the air inside the mouth.
    bm.normal_update()
    if lining_faces[-1].normal.y>0:
        for f in lining_faces: f.normal_flip()
    for f in lining_faces:
        f.smooth = True
        for l in f.loops:
            p = l.vert.co
            l[uv0].uv = (.5+4*p.x,.5+3*(p.z-1.62))
            l[uv1].uv = ((900+p.x*200)/2048,(125+(p.z-1.62)*800)/2048)
    parts.extend(lining_faces)

    def loft(rows,n,fn,swatch):
        loops = [[vertex(*fn(t,2*pi*j/n)) for j in range(n)] for t in rows]
        faces = []
        for i in range(len(loops)-1):
            for j in range(n):
                a,b = loops[i],loops[i+1]
                faces.append(bm.faces.new([a[j-1],a[j],b[j],b[j-1]]))
        for row in (loops[0],loops[-1]):
            faces.append(bm.faces.new(row))
        bmesh.ops.recalc_face_normals(bm,faces=faces)
        for f in faces:
            f.smooth = True
            for l in f.loops:
                p = l.vert.co
                l[uv0].uv = (.5+4*p.x,.5+3*(p.z-1.62))
                l[uv1].uv = ((swatch+p.x*200)/2048,(125+(p.z-1.62)*800)/2048)
        parts.extend(faces)

    def arch(t,lo):
        return (27-3*lo)*sin(t), -120+7*lo+39*(1-cos(t))

    # Separate maxillary and mandibular gingiva. Scallop the free margins.
    for low in (0,1):
        direction = 1-2*low
        def gum(t,r):
            x,y = arch(t,low)
            bulge = (4.7+.8*cos(16*t))*cos(r)
            return (x+sin(t)*bulge,y-cos(t)*bulge,
                    (1617 if low else 1646)+direction*(5.6*sin(r)-2*cos(t)+.7*cos(17*t)),low)
        loft(np.linspace(-1.54,1.54,59),12,gum,715)
        for side in (-1,1):
            # Crown cross sections progress from root to biting edge.
            for i,t in enumerate([.166,.475,.758,1.006,1.23,1.445]):
                angle = side*t
                cx,cy = arch(angle,low)
                canine = i==2
                wide = [4.65,3.95,4.4,3.7,3.6,3.6][i]*(.89 if low else 1)
                length = ([11,10,13,10,9,8] if low else [13,12,22,12,11,10])[i]+sin(13*i+side)*1.55
                base = (1618 if low else 1643)+direction*(1.5*sin(t)+.9*cos(7*t+side))
                def crown(f,r):
                    taper = np.interp(f,[0,.23,.53,.82,1],[.64,1,.98,.89,.76] if not canine else [.68,1,.8,.47,.075])
                    def box(v):
                        return copysign(abs(v)**(.67 if not canine else .95),v)
                    along = wide*box(cos(r))*taper+side*(.45-f*.8)
                    out = (3.35 if i<3 else 4)*box(sin(r))*taper*(1-.72*f**4)+1.4*sin(pi*f)-2.8*f*f
                    return (cx+along*cos(t)+out*sin(angle),cy+along*sin(angle)-out*cos(t),
                            base-direction*(length*f+(.9*side*cos(r)+.35*sin(3*r))*f**3),low)
                loft([0,.22,.5,.77,.95,1],12,crown,1100)
    # The dorsum curls up from the oral floor, with a shallow median sulcus.
    def tongue(t,r):
        width = 20*(max(.0001,1-t*t)**.42)
        x = width*cos(r)
        return (x+1.4*sin(t*3), -67+36*t,
                1616+1*t+11*sin(r)*max(.001,1-t*t)**.52-1.9*exp(-(x/3)**2)*max(0,sin(r)),
                .94, 4-3*t+2*sin(5*t))
    loft(np.linspace(-.999,.999,32),28,tongue,845)
    # Lingual fold under the lifted tongue and a separate upper labial fold.
    def lingual(t,r):
        return (1.4*cos(r)*(1-.5*t),-91+7*sin(r)+5*t,1612+10*t,1,8*t)
    loft(np.linspace(0,1,8),10,lingual,795)
    def labial(t,r):
        return (1.1*cos(r),-123-3*t+1.8*sin(r),1642+6*t,0,2*t)
    loft(np.linspace(0,1,6),10,labial,795)
    bmesh.ops.triangulate(bm,faces=parts)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    source = np.array([v.value for v in mesh.attributes['Origin'].data])
    mesh.attributes.remove(mesh.attributes['Origin'])
    return source

