"""S104, in Blender: her sewn garments (sew.py) come down to how she stands, take the skin's weights and go out as FBX
on her skeleton.

  blender -b --factory-startup --python tools/P258_Clothes_WaveThree/characters/dice/dress.py -- <models/dice> <out folder>

The garment solver drapes with the arms swung out (garments/arrange.py, Fit), with an arm line of its own that is not
her skeleton's. So its pose is made again here, and undone on the cloth, point by point. Then the cloth is tidied (the
crumpled ring where a sleeve joins; tops go outside the bottoms), and her boots are made here: they are not sewn.

Out: <out>/SK_<garment>.fbx, one skeletal mesh each, in centimetres as Unreal reads them (survivors/rig.py), and
<out>/her_<garment>_normal.png: the sewn fold map without its garbage. The sewn shadow (AO) maps are not used: they
painted the lower part of every top black.
"""
import glob
import heapq
import math
import os
import shutil
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

dice, out = sys.argv[sys.argv.index("--") + 1:][:2]
MALE = os.environ.get("DICE_WHO") == "male"  # S117: the man (his.blend), the same work
P = "his" if MALE else "her"
os.makedirs(out, exist_ok=True)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "garments"))
import arrange  # noqa: E402
import body  # noqa: E402

SIDES = (1, -1)  # her left (+x), her right
WAVE2_TOPS = ("tee2", "henley2", "flannel2", "polo2")  # S118 step 3
TOP_TILE_M = {"tee2": 0.06, "henley2": 0.04, "flannel2": 0.04, "polo2": 0.03}  # their fabric's tile (jersey, rib, flannel, pique: make.py)
BOTTOMS = ("jeans", "jeans2", "skirt")  # jeans2: S118, wave 2's, with its hardware as a second material (metal)
ON_JEANS2 = ("hoodie", "jacket_work", "jacket_leather")  # wave 1's tops that wave 2 still wears: each also as <name>_j2, over the jeans2
OPEN_JACKETS = ("jacket_work", "jacket_leather")
UNDER = ("tee2", "henley2", "flannel2")  # worn under those, each also as <name>_u


def only(objs):
    for o in bpy.data.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[-1]


def carry(source, cloth):
    """Each of the cloth's points takes the vertex groups of the skin nearest to it."""
    cloth.vertex_groups.clear()
    for g in source.vertex_groups:
        cloth.vertex_groups.new(name=g.name)
    move = cloth.modifiers.new("weights", "DATA_TRANSFER")
    move.object = source
    move.use_vert_data = True
    move.data_types_verts = {"VGROUP_WEIGHTS"}
    move.vert_mapping = "POLYINTERP_NEAREST"
    only([cloth])
    bpy.ops.object.datalayout_transfer(modifier=move.name)
    bpy.ops.object.modifier_apply(modifier=move.name)


def welded(mesh):
    """The mesh with points that share a place (UV seams) taken as one: each point's number there, and who is beside whom."""
    places = {}
    at = [places.setdefault(tuple(round(c, 5) for c in v.co), len(places)) for v in mesh.vertices]
    near = [set() for _ in places]
    for e in mesh.edges:
        a, b = at[e.vertices[0]], at[e.vertices[1]]
        if a != b:
            near[a].add(b)
            near[b].add(a)
    return at, near


def smoothed(mesh, value, rounds):
    """A value per point, evened out over the surface."""
    at, near = welded(mesh)
    held = [0.0] * len(near)
    for i, w in zip(at, value):
        held[i] = w
    for _ in range(rounds):
        held = [0.5 * h + 0.5 * sum(held[j] for j in near[i]) / len(near[i]) if near[i] else h for i, h in enumerate(held)]
    return np.array([held[i] for i in at])


def tree(mesh):
    return BVHTree.FromPolygons([v.co.copy() for v in mesh.vertices], [list(f.vertices) for f in mesh.polygons])


def body_tree(mesh):
    """The mesh's cloth without its hardware (second material: rivets, buttons), for what must go over the garment and not over its buttons."""
    return BVHTree.FromPolygons([v.co.copy() for v in mesh.vertices], [list(f.vertices) for f in mesh.polygons if f.material_index == 0])


def relax(mesh, share, rounds, skin_tree, gap):
    """Even out the surface where share > 0, never letting it nearer the skin than the gap."""
    at, near = welded(mesh)
    co = [None] * len(near)
    how = [0.0] * len(near)
    for v in mesh.vertices:
        co[at[v.index]] = v.co.copy()
        how[at[v.index]] = max(how[at[v.index]], share[v.index])
    moving = [i for i in range(len(co)) if how[i] > 0 and near[i]]
    for _ in range(rounds):
        mean = {i: sum((co[j] for j in near[i]), Vector()) / len(near[i]) for i in moving}
        for i in moving:
            co[i] = co[i].lerp(mean[i], 0.6 * how[i])
            point, normal, _, _ = skin_tree.find_nearest(co[i])
            out = (co[i] - point).dot(normal)
            if out < gap:
                co[i] += normal * (gap - out)
    for v in mesh.vertices:
        v.co = co[at[v.index]]
    mesh.update()


def fill_pits(mesh, share, rounds):
    """Smooth the front of the belly where share > 0, never letting a point back past where it was: pits and creases fill,
    and what sticks out over the trousers stays. The skin's own normals are no use here: they meet inside the navel."""
    at, near = welded(mesh)
    co = [None] * len(near)
    held = [False] * len(near)
    for v in mesh.vertices:
        co[at[v.index]] = v.co.copy()
        held[at[v.index]] |= share[v.index] > 0
    moving = [i for i in range(len(co)) if held[i] and near[i]]
    start = {i: co[i].y for i in moving}
    for _ in range(rounds):
        for i in moving:
            co[i] = co[i].lerp(sum((co[j] for j in near[i]), Vector()) / len(near[i]), 0.6)
            co[i].y = min(co[i].y, start[i])  # her front is -y
    for v in mesh.vertices:
        v.co = co[at[v.index]]
    mesh.update()


def over(cloth, under, skin_tree, gap=0.008, reach=0.045, straight_from=None):
    """Where the two overlap, the cloth goes outside what is under it, easing off around the overlap.

    straight_from (a tree of the body, S118's tops): every push goes straight out from it, and faces of what is under that do not face
    out (a waistband's rim, a fold) push nothing. Pushed along those faces' own normals, a point just above the skirt's rim went
    down and sideways, and the spread of the pushes carried that into a crumpled notch on the belly of her tops (12-09)."""
    below = body_tree(under.data)
    outward = 0
    for face in list(under.data.polygons)[::7]:
        point = skin_tree.find_nearest(face.center)[0]
        outward += 1 if face.normal.dot(face.center - point) > 0 else -1
    side = 1.0 if outward > 0 else -1.0
    top = max(v.co.z for v in under.data.vertices) + 0.02
    at, near = welded(cloth.data)
    need = [Vector() for _ in near]
    for v in cloth.data.vertices:
        if v.co.z > top:
            continue
        point, normal, _, far = below.find_nearest(v.co)
        if far > reach:
            continue
        normal = normal * side
        out = (v.co - point).dot(normal)
        if out >= gap:
            continue
        if straight_from is None:
            need[at[v.index]] = normal * (gap - out)
            continue
        straight = straight_from.find_nearest(v.co)[1]
        facing = normal.dot(straight)
        if facing > 0.3:
            need[at[v.index]] = straight * ((gap - out) / facing)
    push = list(need)
    for _ in range(14):
        for i, beside in enumerate(near):
            if beside:
                mean = sum((push[j] for j in beside), Vector()) / len(beside)
                push[i] = mean if mean.length > need[i].length else need[i]
    for v in cloth.data.vertices:
        v.co += push[at[v.index]]
    cloth.data.update()


def tuck_under(cloth, jackets, trousers, skin_tree, keep_above, gap=0.004, margin=0.05):
    """Where an open jacket lies over the cloth, the cloth comes in under it, easing off around, and never into the skin or
    the trousers. What every jacket covers more than `margin` in from its edges is cut away, so nothing of it can come
    through. Not above `keep_above`: the shoulders move more than the jackets over them, and her skin showed through.
    Returns which points are left."""
    above = [body_tree(j.data) for j in jackets]
    below = [body_tree(t.data) for t in trousers]
    at, near = welded(cloth.data)
    need = [0.0] * len(near)  # how far in each point has to come
    room = {}                 # which way is out there, and how far in it may
    covered = [True] * len(near)
    place = [None] * len(near)
    for v in cloth.data.vertices:
        point, normal, _, _ = skin_tree.find_nearest(v.co)
        out = (v.co - point).dot(normal)
        place[at[v.index]] = v.co.copy()
        least = 0.0015
        for t in below:
            hit = t.ray_cast(point + normal * 0.05, -normal, 0.05)[0]  # from outside in: the trousers' outer face
            if hit is not None:
                least = max(least, (hit - point).dot(normal) + 0.0025)
        room[v.index] = (normal, max(0.0, out - least))
        for t in above:
            hit, _, _, far = t.ray_cast(point, normal, 0.08)  # from the skin out: the jacket's inner face
            if hit is not None:
                need[at[v.index]] = max(need[at[v.index]], min(room[v.index][1], out - (hit - point).dot(normal) + gap))
            if hit is None or far > 0.035:  # farther off is not over this spot: the far side of the neckline
                covered[at[v.index]] = False
    push = list(need)
    for _ in range(10):
        push = [max(need[i], sum(push[j] for j in beside) / len(beside)) if beside else need[i] for i, beside in enumerate(near)]
    for v in cloth.data.vertices:
        normal, far = room[v.index]
        v.co -= normal * min(push[at[v.index]], far)
    # how far along the cloth each covered point is from one that shows
    from_open = [0.0 if not c else margin + 1.0 for c in covered]
    queue = [(0.0, i) for i, c in enumerate(covered) if not c]
    while queue:
        far, i = heapq.heappop(queue)
        if far > from_open[i]:
            continue
        for j in near[i]:
            step = far + (place[j] - place[i]).length
            if step < min(from_open[j], margin):
                from_open[j] = step
                heapq.heappush(queue, (step, j))
    hidden = [from_open[at[v.index]] > margin and v.co.z < keep_above for v in cloth.data.vertices]
    was = cloth.data.attributes.new("was", "INT", "POINT")
    was.data.foreach_set("value", np.arange(len(hidden), dtype=np.int32))
    bm = bmesh.new()
    bm.from_mesh(cloth.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(hidden[v.index] for v in f.verts)], context="FACES")
    bm.to_mesh(cloth.data)
    bm.free()
    left = np.zeros(len(cloth.data.vertices), np.int32)
    cloth.data.attributes["was"].data.foreach_get("value", left)
    cloth.data.attributes.remove(cloth.data.attributes["was"])
    cloth.data.update()
    print("DRESS %s: %d of %d points left under the jackets" % (cloth.name, len(left), len(hidden)))
    return left


def smoothstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def add_collar(cloth, skin_tree):
    """A shirt collar on a top's neckline: a stand round the neck and a fall folded over the shoulders, back and chest, built from the
    neckline's own loop (a simulated collar either stood in flat flaps or lay down). It starts and ends at the bottom of the V and
    tapers to nothing there, which leaves the collar points apart. Its plaid is the shirt's (UV0 at the back panel's scale, lined up at the
    centre back; v runs up the stand and on over the fold, 12-09: v measured straight from the neckline folded back on itself and squeezed
    the plaid into stripes); its fold and detail maps (UV1) are read from one plain spot of the back panel."""
    mesh = cloth.data
    mesh.update()
    at, near = welded(mesh)
    pos, nrm = {}, {}
    for v in mesh.vertices:
        pos[at[v.index]] = v.co.copy()
        nrm[at[v.index]] = nrm.get(at[v.index], Vector()) + v.normal
    count = {}
    for f in mesh.polygons:
        ids = [at[i] for i in f.vertices]
        for a, b in zip(ids, ids[1:] + ids[:1]):
            if a != b:
                key = (min(a, b), max(a, b))
                count[key] = count.get(key, 0) + 1
    beside = {}
    for (a, b), n in count.items():
        if n == 1:
            beside.setdefault(a, []).append(b)
            beside.setdefault(b, []).append(a)
    seen, loops = set(), []
    for start in beside:
        if start in seen:
            continue
        loop, cur, prev = [start], start, None
        seen.add(start)
        while True:
            go = [j for j in beside[cur] if j != prev and j not in seen]
            if not go:
                break
            prev, cur = cur, go[0]
            seen.add(cur)
            loop.append(cur)
        loops.append(loop)
    ids = max(loops, key=lambda lp: sum(pos[i].z for i in lp) / len(lp))
    cx = sum(pos[i].x for i in ids) / len(ids)
    cy = sum(pos[i].y for i in ids) / len(ids)
    first = min(range(len(ids)), key=lambda k: abs(pos[ids[k]].x - cx) + (0.0 if pos[ids[k]].y < cy else 1.0))
    ids = ids[first:] + ids[:first]
    ids.append(ids[0])
    up = Vector((0.0, 0.0, 1.0))
    pts, nor, rad, tap = [], [], [], []
    for i in ids:
        p = pos[i]
        n = nrm[i].normalized()
        if n.dot(skin_tree.find_nearest(p)[1]) < 0:
            n = -n
        pts.append(p)
        nor.append(n)
        rad.append(Vector((p.x - cx, p.y - cy, 0.0)).normalized())
        tap.append(smoothstep(0.012, 0.05, abs(p.x - cx)) if p.y < cy else 1.0)
    stand_h = 0.03
    ring = [[], [], []]
    for p, n, r, t in zip(pts, nor, rad, tap):
        fall_w = 0.036 + 0.028 * smoothstep(0.0, 0.06, cy - p.y)  # the points at the front are the longest
        stand = (up + 0.18 * r).normalized()
        td = (-up) - (-up).dot(n) * n
        tr = r - r.dot(n) * n
        td = td.normalized() if td.length > 1e-4 else tr.normalized()
        tr = tr.normalized() if tr.length > 1e-4 else td
        w = smoothstep(0.5, 0.9, abs(r.dot(n)))
        fall = ((1 - w) * tr + w * td).normalized()
        a = p + n * 0.0015
        b = a + stand * stand_h * t + n * 0.002 * t
        ring[0].append(a)
        ring[1].append(b)
        ring[2].append(b + fall * fall_w * t + n * 0.003 * t)
    below = tree(mesh)

    def clear(q, gap):
        q = q.copy()
        for _ in range(2):
            sn = skin_tree.find_nearest(q)[1]
            loc, nc, _, _ = below.find_nearest(q)
            if loc is not None:
                if nc.dot(sn) < 0:
                    nc = -nc
                out = (q - loc).dot(nc)
                if out < gap:
                    q += nc * (gap - out)
            sp, sn, _, _ = skin_tree.find_nearest(q)
            out = (q - sp).dot(sn)
            if out < 0.006:
                q += sn * (0.006 - out)
        return q

    count = len(pts)
    for k in (1, 2):
        ring[k] = [clear(q, 0.003 + 0.001 * k) for q in ring[k]]
        for _ in range(4):
            ring[k] = [ring[k][0]] + [(ring[k][j - 1] + 2 * ring[k][j] + ring[k][j + 1]) / 4 for j in range(1, count - 1)] + [ring[k][-1]]
        ring[k] = [clear(q, 0.003 + 0.001 * k) for q in ring[k]]
    lying = []  # the fall lies on the shirt: it must not float above a shoulder that slopes away
    for q in ring[2]:
        loc, nc, _, _ = below.find_nearest(q)
        if loc is None:
            lying.append(q)
            continue
        if nc.dot(skin_tree.find_nearest(q)[1]) < 0:
            nc = -nc
        lying.append(loc + nc * 0.0045)
    ring[2] = lying
    for _ in range(3):
        ring[2] = [ring[2][0]] + [(ring[2][j - 1] + 2 * ring[2][j] + ring[2][j + 1]) / 4 for j in range(1, count - 1)] + [ring[2][-1]]
    ring[2] = [clear(q, 0.004) for q in ring[2]]
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    flat = bm.loops.layers.uv[0]  # UV0: the flat pattern in metres, M_Garment's weave and plaid
    atlas = bm.loops.layers.uv[1] if len(bm.loops.layers.uv) > 1 else None  # UV1: the fold and detail maps
    ztop = max(p.z for p in pts)
    # the back panel's own UV per metre, across (u) and down (v): the collar's plaid is the shirt's, at the shirt's size
    su, sv = [], []
    for f in bm.faces:
        c = f.calc_center_median()
        if f.material_index or c.y < cy + 0.03 or not ztop - 0.3 < c.z < ztop - 0.08 or abs(c.x - cx) > 0.12:
            continue
        loops = list(f.loops)[:3]
        e1, e2 = loops[1].vert.co - loops[0].vert.co, loops[2].vert.co - loops[0].vert.co
        n = e1.cross(e2)
        if n.length < 1e-9:
            continue
        across = Vector((0.0, 0.0, 1.0)).cross(n).normalized()
        down = n.normalized().cross(across)
        a3 = np.array([[e1.dot(across), e2.dot(across)], [e1.dot(down), e2.dot(down)]])
        if abs(np.linalg.det(a3)) < 1e-9:
            continue
        d1, d2 = loops[1][flat].uv - loops[0][flat].uv, loops[2][flat].uv - loops[0][flat].uv
        jac = np.array([[d1.x, d2.x], [d1.y, d2.y]]) @ np.linalg.inv(a3)
        su.append(math.hypot(jac[0, 0], jac[1, 0]))
        sv.append(math.hypot(jac[0, 1], jac[1, 1]))
    su = float(np.median(su)) if su else 1.0
    sv = float(np.median(sv)) if sv else 1.0
    # the centre back of the neckline: the collar's plaid lines up with the back panel's there
    jcb = max(range(count), key=lambda j: pts[j].y - abs(pts[j].x - cx))
    hold = min(bm.verts, key=lambda v: (v.co - pts[jcb]).length)
    u0, v0 = hold.link_loops[0][flat].uv if hold.link_loops else (0.0, 0.0)
    # one plain spot of the atlas for the whole collar: no stitch, no seam, no fold under it
    a0 = (0.0, 0.0)
    if atlas is not None:
        spots = [lp[atlas].uv.copy() for v in bm.verts if v.co.y > cy and ztop - 0.3 < v.co.z < ztop - 0.08 and abs(v.co.x - cx) < 0.12
                 for lp in list(v.link_loops)[:1]]
        maps = [os.path.join(out, f"{P}_{cloth.name}_{kind}.png") for kind in ("detail", "normal")]
        busy = [0.0] * len(spots)
        for path in maps:
            if not os.path.exists(path):
                continue
            image = bpy.data.images.load(path)
            w, h = image.size
            px = np.empty(w * h * 4, np.float32)
            image.pixels.foreach_get(px)
            bpy.data.images.remove(image)
            px = px.reshape(h, w, 4)
            off = np.abs(px[..., 0] - 0.5) + np.abs(px[..., 1] - 0.5) + (px[..., 2] if "detail" in path else 0.0)
            for k, uv in enumerate(spots):
                x, y = int(uv.x * (w - 1)), int(uv.y * (h - 1))
                if not (6 <= x < w - 6 and 6 <= y < h - 6):
                    busy[k] += 9.0
                    continue
                busy[k] += float(off[y - 6:y + 7, x - 6:x + 7].max())
        if spots:
            a0 = tuple(spots[min(range(len(spots)), key=lambda k: busy[k])])
    # u runs along each ring (the fall's edge is longer than the neckline: a collar is cut curved), v across the stand and over the fold
    arc = []
    for k in range(3):
        run = [0.0]
        for j in range(1, count):
            run.append(run[-1] + (ring[k][j] - ring[k][j - 1]).length)
        arc.append([r - run[jcb] for r in run])
    across = [[0.0] * count, [(ring[1][j] - ring[0][j]).length for j in range(count)]]
    across.append([across[1][j] + (ring[2][j] - ring[1][j]).length for j in range(count)])
    print("DRESS %s collar: UV0 %.3f across, %.3f down per metre (the back panel's), atlas spot (%.3f, %.3f)" % (cloth.name, su, sv, *a0))
    made = {}

    def vert(j, k):
        if (j, k) not in made:
            made[(j, k)] = bm.verts.new(ring[k][j])
        return made[(j, k)]

    for j in range(count - 1):
        if tap[j] < 0.02 and tap[j + 1] < 0.02:
            continue
        for k in (0, 1):
            corners = [(j, k), (j + 1, k), (j + 1, k + 1), (j, k + 1)]
            co = [ring[kk][jj] for jj, kk in corners]
            if (co[1] - co[0]).cross(co[3] - co[0]).dot(rad[j] if k == 0 else nor[j]) < 0:
                corners.reverse()
            try:
                face = bm.faces.new([vert(jj, kk) for jj, kk in corners])
            except ValueError:
                continue
            face.material_index = 0
            face.smooth = True
            for lp, (jj, kk) in zip(face.loops, corners):
                lp[flat].uv = (u0 + su * arc[kk][jj], v0 + sv * across[kk][jj])
                if atlas is not None:
                    lp[atlas].uv = a0
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def snap(cloth, tag):
    """DRESS_DEBUG=<folder>: pictures of the neck into the folder, to try a collar without Unreal."""
    out = os.environ.get("DRESS_DEBUG")
    if not out or not os.path.isdir(out):
        return
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = scene.render.resolution_y = 560
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "OBJECT"
    for o in bpy.data.objects:
        o.hide_render = o not in (skin, cloth)
    skin.color = (0.85, 0.65, 0.55, 1.0)
    cloth.color = (0.55, 0.42, 0.28, 1.0)
    cam = bpy.data.objects.get("dbgcam") or bpy.data.objects.new("dbgcam", bpy.data.cameras.new("dbgcam"))
    if cam.name not in scene.objects:
        scene.collection.objects.link(cam)
    cam.data.lens = 60
    scene.camera = cam
    ztop = max(v.co.z for v in cloth.data.vertices if abs(v.co.x) < 0.12)
    target = Vector((0.0, 0.0, ztop - 0.04))
    for k, off in enumerate([(0.0, -0.55, 0.03), (0.4, -0.4, 0.1), (0.55, 0.0, 0.04), (-0.4, 0.4, 0.12)]):
        cam.location = target + Vector(off)
        cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(out, f"{tag}_{P}_{k}.png")
        bpy.ops.render.render(write_still=True)


def trim(obj, height, drop_above):
    """Cut the mesh level at a height and throw away one side."""
    cut = bmesh.new()
    cut.from_mesh(obj.data)
    bmesh.ops.bisect_plane(cut, geom=list(cut.verts) + list(cut.edges) + list(cut.faces), plane_co=(0, 0, height),
                           plane_no=(0, 0, 1), clear_outer=drop_above, clear_inner=not drop_above)
    cut.to_mesh(obj.data)
    cut.free()


def folds(name, source):
    """The garment's fold map, flat wherever it holds noise (steeper than a fold is). No source: all flat."""
    image = bpy.data.images.load(source) if source else bpy.data.images.new("flat", 4, 4, alpha=True)
    image.colorspace_settings.name = "Non-Color"
    width, height = image.size
    pixels = np.full(width * height * 4, 1.0, np.float32)
    if source:
        image.pixels.foreach_get(pixels)
    pixels = pixels.reshape(height, width, 4)
    tilt = np.hypot(pixels[..., 0] * 2 - 1, pixels[..., 1] * 2 - 1)
    bad = np.clip((tilt - 0.3) / 0.15, 0, 1) if source else np.ones((height, width))
    for _ in range(6 if source else 0):  # a little around the noise too
        bad = np.maximum(bad, (np.roll(bad, 1, 0) + np.roll(bad, -1, 0) + np.roll(bad, 1, 1) + np.roll(bad, -1, 1)) / 4)
    pixels[..., :3] += (np.array((0.5, 0.5, 1.0), np.float32) - pixels[..., :3]) * bad[..., None].astype(np.float32)
    image.pixels.foreach_set(pixels.ravel())
    image.filepath_raw, image.file_format = f"{out}/{P}_{name}_normal.png", "PNG"
    image.save()
    bpy.data.images.remove(image)


def soften(cloth, share, rounds):
    """Hanging cloth does not follow the one bit of skin under it: even out the weights where share > 0."""
    at, near = welded(cloth.data)
    held = [None] * len(near)
    how = [0.0] * len(near)
    for v in cloth.data.vertices:
        held[at[v.index]] = {g.group: g.weight for g in v.groups}
        how[at[v.index]] = max(how[at[v.index]], share[v.index])
    for _ in range(rounds):
        new = list(held)
        for i, beside in enumerate(near):
            if how[i] > 0 and beside:
                keep = 1 - 0.6 * how[i]
                mix = {g: w * keep for g, w in held[i].items()}
                for j in beside:
                    for g, w in held[j].items():
                        mix[g] = mix.get(g, 0.0) + w * (1 - keep) / len(beside)
                new[i] = mix
        held = new
    for group in cloth.vertex_groups:
        group.remove(range(len(cloth.data.vertices)))
    for v in cloth.data.vertices:
        for g, w in held[at[v.index]].items():
            if w > 0.001:
                cloth.vertex_groups[g].add([v.index], w, "REPLACE")


def collar_on_shirt(cloth, mask):
    """Tops v3: the collar moves as the shirt under it does, not as the skin nearest it. That skin is the neck, and in game the
    shoulders come down from the rest pose while the neck stays: the collar, held by the neck, stood up beside it. Each collar
    point takes the weights of the nearest shirt point (the neckline under the stand, the chest and shoulders under the fall)."""
    from mathutils.kdtree import KDTree
    shirt = [v.index for v, c in zip(cloth.data.vertices, mask) if not c]
    kd = KDTree(len(shirt))
    for i in shirt:
        kd.insert(cloth.data.vertices[i].co, i)
    kd.balance()
    held = {v.index: [(g.group, g.weight) for g in v.groups] for v in cloth.data.vertices}
    groups = cloth.vertex_groups
    moved = 0
    for v, c in zip(cloth.data.vertices, mask):
        if not c:
            continue
        _, src, _ = kd.find(v.co)
        for g, _w in held[v.index]:
            groups[g].remove([v.index])
        for g, w in held[src]:
            groups[g].add([v.index], w, "REPLACE")
        moved += 1
    print("DRESS %s: %d collar points move with the shirt" % (cloth.name, moved))


def irises():
    """Her iris picture in the other eye colours (dark brown, blue, green, grey: the game's order), fibres and pupil kept."""
    colours = ((62, 34, 18), (52, 72, 92), (60, 74, 44), (76, 80, 82))
    for side in "LR":
        source = bpy.data.images.load(os.path.join(out, "iris_%s.png" % side))
        width, height = source.size
        pixels = np.empty(width * height * 4, dtype=np.float32)
        source.pixels.foreach_get(pixels)
        pixels = pixels.reshape(-1, 4)
        light = pixels[:, :3] @ np.array([0.30, 0.59, 0.11], dtype=np.float32)
        shade = (light / light[light > 0.04].mean()) ** 1.3  # a little more contrast in the fibres
        for number, colour in enumerate(colours, 1):
            made = pixels.copy()
            made[:, :3] = np.clip(shade[:, None] * (np.array(colour, dtype=np.float32) / 255.0), 0.0, 1.0)
            picture = bpy.data.images.new("iris", width, height, alpha=True)
            picture.pixels.foreach_set(made.ravel())
            picture.filepath_raw = os.path.join(out, "her_iris_%s_%d.png" % (side, number))
            picture.file_format = "PNG"
            picture.save()
            bpy.data.images.remove(picture)
    print("DRESS irises made")


def boots(skin):
    """Closed smooth boots around her feet: the shape of each foot and ankle wrapped, joined and rounded."""
    made = []
    for s in SIDES:
        whole = bmesh.new()
        for low, high in ((-1.0, 0.075), (0.045, 0.2)):
            hull = bmesh.new()
            for v in skin.data.vertices:
                if v.co.x * s > 0 and low < v.co.z < high:
                    hull.verts.new(v.co)
            found = bmesh.ops.convex_hull(hull, input=list(hull.verts))
            bmesh.ops.delete(hull, geom=[g for g in found["geom_interior"] if isinstance(g, bmesh.types.BMVert)], context="VERTS")
            bmesh.ops.recalc_face_normals(hull, faces=list(hull.faces))
            hull.normal_update()
            for v in hull.verts:
                v.co += v.normal * 0.009
            part = bpy.data.meshes.new("part")
            hull.to_mesh(part)
            hull.free()
            whole.from_mesh(part)
        mesh = bpy.data.meshes.new(f"boot{s}")
        whole.to_mesh(mesh)
        whole.free()
        boot = bpy.data.objects.new(f"boot{s}", mesh)
        bpy.context.scene.collection.objects.link(boot)
        only([boot])
        one = boot.modifiers.new("one", "REMESH")
        one.mode, one.voxel_size = "VOXEL", 0.004
        bpy.ops.object.modifier_apply(modifier=one.name)
        round_ = boot.modifiers.new("round", "SMOOTH")
        round_.factor, round_.iterations = 0.5, 12
        bpy.ops.object.modifier_apply(modifier=round_.name)
        few = boot.modifiers.new("few", "DECIMATE")
        few.ratio = min(1.0, 4000 / max(1, 2 * len(boot.data.polygons)))
        bpy.ops.object.modifier_apply(modifier=few.name)
        trim(boot, 0.165, drop_above=True)
        for v in boot.data.vertices:
            if v.co.z < 0.008:
                v.co.z = -0.008  # a flat sole
        made.append(boot)
    only(made)
    bpy.ops.object.join()
    pair = bpy.context.view_layer.objects.active
    pair.name = pair.data.name = "boots"
    for polygon in pair.data.polygons:
        polygon.use_smooth = True
    for name in ("UVMap", "UVMap.001"):
        pair.data.uv_layers.new(name=name)
    pair.data.materials.clear()
    pair.data.materials.append(bpy.data.materials["cloth"])
    folds("boots", None)
    return pair


# The solver's pose of her: where every point of the skin went, and so how far round each was swung.
measured = body.Body.load(f"{dice}/{P}.blend")
fit = arrange.Fit(measured)
rest, swung, joint, angle = measured.v.copy(), fit.v.copy(), fit.joint, math.radians(fit.arm_deg)

bpy.ops.wm.open_mainfile(filepath=f"{dice}/{P}_rig.blend")
rig = bpy.data.objects["root"]
skin = bpy.data.objects[P + "_skin"]
K = max(v.co.z for v in skin.data.vertices) / 1.698  # the heights below were found on her, 1.70 m tall
count = len(skin.data.vertices)  # her.blend is the body's points, then the face's
apart = max((v.co - Vector(rest[v.index])).length for v in skin.data.vertices)
if apart > 0.001:
    raise RuntimeError(f"{P}.blend and {P}_rig.blend are not the same body ({apart:.3f} m apart)")

posed = skin.copy()
posed.data = skin.data.copy()
bpy.context.scene.collection.objects.link(posed)
posed.modifiers.clear()
posed.data.vertices.foreach_set("co", swung[:count].astype(np.float32).ravel())
posed.data.update()
posed.vertex_groups.clear()
for s in SIDES:
    J = joint[s]
    was = np.arctan2(rest[:count, 0] - J[0], rest[:count, 2] - J[2])
    now = np.arctan2(swung[:count, 0] - J[0], swung[:count, 2] - J[2])
    turned = np.angle(np.exp(1j * (now - was)))
    share = np.where(rest[:count, 0] * s > 0, np.clip(-turned / (s * angle), 0, 1), 0)
    group = posed.vertex_groups.new(name=f"swing{s}")
    for i, w in enumerate(share):
        group.add([i], float(w), "REPLACE")

grow = Matrix.Scale(100, 4)
skin_tree = tree(skin.data)
# the skin the tops are relaxed over, its navel and creases filled: cloth bridges them
sleek = skin.copy()
sleek.data = skin.data.copy()
bpy.context.scene.collection.objects.link(sleek)
sleek.modifiers.clear()
fill = sleek.modifiers.new("fill", "SMOOTH")
fill.factor, fill.iterations = 0.6, 30
only([sleek])
bpy.ops.object.modifier_apply(modifier=fill.name)
sleek_tree = tree(sleek.data)
bpy.data.objects.remove(sleek)
cloth_material = bpy.data.materials.new("cloth")
metal_material = bpy.data.materials.new("metal")
shoulders = []  # where each sleeve joins: a little way down the upper arm
for name in ("l", "r"):
    top = rig.data.bones[f"upperarm_{name}"].head_local
    shoulders.append(top + (rig.data.bones[f"lowerarm_{name}"].head_local - top).normalized() * 0.075)
made = []
collared = {}  # a shaped top's name: which of its points are the collar
found = {os.path.basename(path)[len(P + "_"):-len("_game.glb")]: path for path in glob.glob(f"{dice}/finished/{P}/{P}_*_game.glb")}
for name in WAVE2_TOPS:  # a top that was never sewn (the polo) is only its shaped .blend
    if os.path.exists(f"{dice}/finished/{P}/{P}_{name}_top.blend"):
        found.setdefault(name, None)
for name in sorted(found, key=lambda n: n + "_game.glb"):
    path = found[name]
    if name == "boots":
        continue
    shaped = f"{dice}/finished/{P}/{P}_{name}_top.blend"
    if name in WAVE2_TOPS and os.path.exists(shaped):
        # S118 tops v2: shaped on the body at rest by tops.py (its own collar, over the jeans2, no solver's pose to undo)
        with bpy.data.libraries.load(shaped) as (src, dst):
            dst.objects = list(src.objects)
        cloth = dst.objects[0]
        bpy.context.scene.collection.objects.link(cloth)
        me = cloth.data
        if "collar_v" in me.attributes:  # tops v3: the collar's points, read before the attributes go (see collar_on_shirt)
            lifted = np.zeros(len(me.vertices))
            me.attributes["collar_v"].data.foreach_get("value", lifted)
            collared[name] = lifted > 1e-6
        for a in [a.name for a in me.attributes if a.domain == "POINT" and a.name != "position" and not a.name.startswith(".")]:
            me.attributes.remove(me.attributes[a])
        # Unreal keeps a skeletal mesh's UVs in 16 bits: at 1 to 2 m of flat pattern that is 1 mm steps, a jersey stitch, and the
        # weave came out in rings. Each piece of the flat pattern (an island: its faces joined where they share a vertex and its
        # place in the pattern) moves by whole tiles of its fabric (garments/fabric/make.py) to sit around 0
        tile = TOP_TILE_M[name]
        flat = np.zeros(len(me.loops) * 2)
        me.uv_layers["UV_flat"].data.foreach_get("uv", flat)
        flat = flat.reshape(-1, 2)
        sizes = np.zeros(len(me.polygons), np.int64)
        me.polygons.foreach_get("loop_total", sizes)
        face_of = np.repeat(np.arange(len(me.polygons)), sizes)
        vert_of = np.zeros(len(me.loops), np.int64)
        me.loops.foreach_get("vertex_index", vert_of)
        root = list(range(len(me.polygons)))

        def find(f):
            while root[f] != f:
                root[f] = root[root[f]]
                f = root[f]
            return f
        key = np.round(flat * 1e5).astype(np.int64)
        first = {}
        for l in range(len(me.loops)):
            k = (int(vert_of[l]), int(key[l, 0]), int(key[l, 1]))
            if k in first:
                a, b = find(first[k]), find(int(face_of[l]))
                if a != b:
                    root[a] = b
            else:
                first[k] = int(face_of[l])
        of_loop = np.array([find(int(f)) for f in face_of])
        for p in np.unique(of_loop):
            at = of_loop == p
            flat[at] -= np.round(flat[at].mean(0) / tile) * tile
        me.uv_layers["UV_flat"].data.foreach_set("uv", flat.ravel())
        print("DRESS %s: flat pattern within %.2f m of 0" % (name, np.abs(flat).max()))
        me.attributes.remove(me.attributes["panel"])  # the face's panel number: in the corners' colour too
        me.color_attributes["panel.001"].name = "panel"
        me.color_attributes.active_color_index = me.color_attributes.render_color_index = 0
        cloth.name = me.name = name
        slots = len(me.materials)
        me.materials.clear()
        me.materials.append(cloth_material)
        if slots > 1:
            me.materials.append(metal_material)
        folds(name, f"{dice}/finished/{P}/{P}_{name}_normal.png")
        shutil.copyfile(f"{dice}/finished/{P}/{P}_{name}_detail.png", f"{out}/{P}_{name}_detail.png")
        made.append(cloth)
        print("DRESS %s from %s" % (name, shaped))
        continue
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    cloth = next(o for o in new if o.type == "MESH")
    world = cloth.matrix_world.copy()
    cloth.parent = None
    cloth.matrix_world = world
    only([cloth])
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in new:
        if o != cloth:
            bpy.data.objects.remove(o)
    cloth.name = cloth.data.name = name
    slots = len(cloth.data.materials)
    cloth.data.materials.clear()
    cloth.data.materials.append(cloth_material)
    if slots > 1:  # S118: rivets and buttons (finish.py), a slot of their own
        cloth.data.materials.append(metal_material)
    # down from the solver's pose
    carry(posed, cloth)
    for s in SIDES:
        index = cloth.vertex_groups[f"swing{s}"].index
        share = np.array([next((g.weight for g in v.groups if g.group == index), 0.0) for v in cloth.data.vertices])
        share = smoothed(cloth.data, share, 8)
        J = joint[s]
        for v, w in zip(cloth.data.vertices, share):
            if w > 0 and v.co.x * s > 0:
                turn = -s * angle * w
                dx, dz = v.co.x - J[0], v.co.z - J[2]
                v.co.x = J[0] + dx * math.cos(turn) - dz * math.sin(turn)
                v.co.z = J[2] + dx * math.sin(turn) + dz * math.cos(turn)
    if cloth.data.has_custom_normals:  # they point as the raised arms did
        only([cloth])
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    folds(name, f"{dice}/finished/{P}/{P}_{name}_normal.png")
    detail = f"{dice}/finished/{P}/{P}_{name}_detail.png"  # S118: the stitches, seams and pockets, on the same atlas
    if os.path.exists(detail):
        shutil.copyfile(detail, f"{out}/{P}_{name}_detail.png")
    made.append(cloth)

boot = boots(skin)
by_name = {o.name: o for o in made}
shaped = {o.name for o in made if o.name in WAVE2_TOPS and os.path.exists(f"{dice}/finished/{P}/{P}_{o.name}_top.blend")}
for cloth in made:
    if cloth.name not in BOTTOMS and cloth.name not in shaped:
        share = [max(min(1.0, max(0.0, (0.125 - (v.co - c).length) / 0.045)) for c in shoulders) for v in cloth.data.vertices]
        relax(cloth.data, share, 60, skin_tree, 0.008)
        belly = [0.8 if 0.9 * K < v.co.z < 1.14 * K and abs(v.co.x) < 0.2 else 0.0 for v in cloth.data.vertices]
        relax(cloth.data, belly, 40, sleek_tree, 0.008)  # not the shoulders: smoothing sinks what sticks out
if "jeans" in by_name:
    trim(by_name["jeans"], 0.095, drop_above=False)  # they pooled on the floor: end them at the ankle, over the boot
    over(by_name["jeans"], boot, skin_tree)
if "jeans2" in by_name:
    over(by_name["jeans2"], boot, skin_tree)  # cut to the ankle by the pattern: no trim
    # behind the knees the cloth hung in one long soft crease (Nez, 12-09: "wool"): evened out there, never nearer the skin than 6 mm
    relax(by_name["jeans2"].data, [max(0.0, 1.0 - abs(v.co.z - 0.47 * K) / (0.14 * K)) for v in by_name["jeans2"].data.vertices], 60, skin_tree, 0.006)
# The jeans2 came through wave 1's long top and jackets in game (12-10). Each gets a copy that goes over the jeans2 alone, pushed
# straight out as wave 2's tops are: the older push also left a notch on the long top's belly. The shipped three stay as they are.
copies = []
if "jeans2" in by_name:
    for name in ON_JEANS2:
        if name in by_name:
            copy = by_name[name].copy()
            copy.data = by_name[name].data.copy()
            copy.name = name + "_j2"
            bpy.context.scene.collection.objects.link(copy)
            copies.append(copy)
for cloth in made:
    if cloth.name not in BOTTOMS and cloth.name not in shaped:
        for name in BOTTOMS:
            if name in by_name and (name != "jeans2" or cloth.name in WAVE2_TOPS):  # wave 1's tops stay as shipped; wave 2's tops go over the jeans2
                over(cloth, by_name[name], skin_tree, straight_from=sleek_tree if cloth.name in WAVE2_TOPS else None)
        # the navel still showed through as a hole
        fill_pits(cloth.data, [1.0 if 0.9 * K < v.co.z < 1.14 * K and abs(v.co.x) < 0.11 and v.co.y < 0 else 0.0 for v in cloth.data.vertices],
             60)
for cloth in copies:
    over(cloth, by_name["jeans2"], skin_tree, straight_from=sleek_tree)
    if cloth.name.startswith(OPEN_JACKETS):  # on the shoulders they lay on the skin, and the shirt under them came through
        relax(cloth.data, [smoothstep(1.24 * K, 1.32 * K, v.co.z) for v in cloth.data.vertices], 12, skin_tree, 0.01)
    fill_pits(cloth.data, [1.0 if 0.9 * K < v.co.z < 1.14 * K and abs(v.co.x) < 0.11 and v.co.y < 0 else 0.0 for v in cloth.data.vertices], 60)
made += copies
# Wave 2: an open jacket has a shirt under it (SPECS 5.25). The tee, henley and flannel each get a copy for that.
jackets = [o for o in copies if o.name.startswith(OPEN_JACKETS)] or [o for o in made if o.name.startswith(OPEN_JACKETS)]
for name in UNDER:
    if name in by_name and jackets:
        copy = by_name[name].copy()
        copy.data = by_name[name].data.copy()
        copy.name = name + "_u"
        bpy.context.scene.collection.objects.link(copy)
        left = tuck_under(copy, jackets, [by_name["jeans2"]] if "jeans2" in by_name else [], skin_tree, 1.24 * K)
        if name in collared:
            collared[copy.name] = collared[name][left]
        made.append(copy)
made.append(boot)

for cloth in made:
    name = cloth.name
    if name == "flannel2" and name not in shaped:
        add_collar(cloth, skin_tree)
        snap(cloth, name)
    # and each point moves as the skin nearest to it does
    carry(skin, cloth)
    if name in collared:
        collar_on_shirt(cloth, collared[name])
    if name == "skirt":
        soften(cloth, [min(1.0, max(0.0, (0.98 * K - v.co.z) / 0.12)) for v in cloth.data.vertices], 40)
    elif name not in ("jeans", "jeans2", "boots"):
        soften(cloth, [min(1.0, max(0.0, (1.02 * K - v.co.z) / 0.12)) for v in cloth.data.vertices], 25)
    only([cloth])
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=8)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    loose = sum(1 for v in cloth.data.vertices if not v.groups)
    if loose:
        raise RuntimeError(f"{name}: {loose} points took no weight")
    top = max(v.co.z for v in cloth.data.vertices)
    if not 0.1 < top < 2.0:
        raise RuntimeError(f"{name}: not in metres (top at {top:.2f})")

bpy.data.objects.remove(posed)
# Unreal reads centimetres (survivors/rig.py). Set only now: the glTF importer reads the scene's unit.
bpy.context.scene.unit_settings.scale_length = 0.01
rig.data.transform(grow)
for cloth in made:
    cloth.data.transform(grow)
    cloth.parent = rig
    cloth.modifiers.new("rig", "ARMATURE").object = rig
    only([rig, cloth])
    bpy.ops.export_scene.fbx(filepath=f"{out}/SK_{cloth.name}.fbx", use_selection=True, object_types={"ARMATURE", "MESH"},
                             add_leaf_bones=False, use_mesh_modifiers=False, mesh_smooth_type="FACE",
                             bake_anim=False, apply_scale_options="FBX_SCALE_NONE")
    print("DRESS %s %d triangles" % (cloth.name, sum(len(p.vertices) - 2 for p in cloth.data.polygons)))

if not MALE:  # his irises are hers
    irises()
