"""S013 · Collision meshes for one building, named for Godot's scene import (`-colonly`: a static body, no mesh).

    add_collision(building) -> {group: object}       (Blender; building as build.build_one returns it)

In lot space, Blender axes, like everything else. One object per group, `<id>_col_<group>-colonly`:
  walls   the outer shell as built (exterior.py's `<id>_walls`): real holes at every opening, parapets included.
          Glass, frames and door leaves are not copied: doorways stay open, windows can be shot and climbed through.
  roof    the roof deck, stair box, penthouse, hip roof and roof clutter (`<id>_roof`)
  slabs   every floor slab, the roof slab included, holed over the stairs (interior.py's `<id>_int_floor_*`)
  inner   partitions and core walls, with their doorways open (`<id>_int_walls_*`)
  stairs  one smooth ramp per flight and the half landings: the player has no step-up, so steps would stop him
  steps   a ramp from the road's level up to floor 0 in front of every street-floor door (1.4 m out)
Godot's editor import turns each into a static body; tools and the game that load a glb at run time
(street.gd) do the same by the name: any mesh whose name ends in `-colonly` becomes a concave shape.
"""
import math

import bpy

SUFFIX = "-colonly"
GROUPS = ("walls", "roof", "slabs", "inner", "stairs", "steps")
PAVEMENT_Z = -0.30   # exterior.PAVEMENT_Z
ROAD_Z = -0.45       # exterior.ROAD_Z
STEP_RUN = 1.4       # how far the ramp in front of a street door reaches out
RAMP_T = 0.25        # thickness of a stair ramp under its walking face


class _Soup:
    """Faces gathered from several places into one mesh."""

    def __init__(self):
        self.verts, self.faces = [], []

    def add_mesh(self, obj):
        me = obj.data
        mw = obj.matrix_basis  # before parent_up: every part is in lot space
        base = len(self.verts)
        self.verts += [tuple(mw @ v.co) for v in me.vertices]
        self.faces += [[base + i for i in p.vertices] for p in me.polygons]

    def prism(self, low, high):
        """A closed solid between two loops of the same length (any winding)."""
        n = len(low)
        base = len(self.verts)
        self.verts += [tuple(p) for p in low] + [tuple(p) for p in high]
        self.faces.append([base + i for i in reversed(range(n))])
        self.faces.append([base + n + i for i in range(n)])
        for i in range(n):
            j = (i + 1) % n
            self.faces.append([base + i, base + j, base + n + j, base + n + i])

    def make(self, name, collection):
        if not self.faces:
            return None
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.verts, [], self.faces)
        me.validate()
        me.update()
        ob = bpy.data.objects.new(name, me)
        collection.objects.link(ob)
        return ob


def _stairs(spec, graph, soup):
    """Ramps over the flights of interior.build_stair, from the same layout."""
    st = graph.get("stair") if isinstance(graph, dict) else None
    if not st:
        return
    k = 1 if st["axis"] == "y" else 0
    o = 1 - k
    box, zone = st["box"], st["zone"]
    width = zone[o + 2] - zone[o]
    land, length, lane = st["landing"], st["length"], st["lane"]

    def point(s, w, z):
        a = box[k] + s if st["end"] == "lo" else box[k + 2] - s
        b = zone[o] + w
        return (b, a, z) if k == 1 else (a, b, z)

    def ramp(s0, z0, s1, z1, w0, w1):
        top = [(s0, z0), (s1, z1), (s1, z1 - RAMP_T), (s0, z0 - RAMP_T)]
        soup.prism([point(s, w0, z) for s, z in top], [point(s, w1, z) for s, z in top])

    def base(level):
        return 0.0 if level == 0 else spec["ground_h"] + (level - 1) * spec["floor_h"]

    for level, f in enumerate(st["floors"]):
        z0, z1 = base(level), base(level + 1)
        n, rise, go, up = f["risers"], f["rise"], f["going"], f["up"]
        down = n - up
        zh = z0 + up * rise
        s1 = land + (up - 1) * go
        s2 = land + (down - 1) * go
        ramp(max(0.0, land - 0.5 * go), z0, s1, zh, 0.0, lane)
        ramp(s2 + 0.5 * go, zh, land, z1, width - lane, width)
        # the half landing across both lanes
        ring = [(s1, 0.0), (length, 0.0), (length, width), (s1, width)]
        soup.prism([point(s, w, zh - 0.18) for s, w in ring], [point(s, w, zh) for s, w in ring])


def _door_steps(spec, openings, soup):
    poly = spec["footprint"]
    street = set(spec.get("street_edges", [0]))
    for op in openings:
        if op["floor"] != 0 or op["sill"] > 0.05 or op["kind"] not in ("door", "shopfront", "garage"):
            continue
        if op["edge"] not in street and op["kind"] == "garage":
            continue
        a, b = poly[op["edge"]], poly[(op["edge"] + 1) % len(poly)]
        L = math.dist(a, b)
        dx, dy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        nx, ny = dy, -dx  # outward

        def p(u, out, z):
            return (a[0] + dx * u + nx * out, a[1] + dy * u + ny * out, z)

        u0, u1 = op["u"] - 0.2, op["u"] + op["w"] + 0.2
        # down to the road's level: the game walks its pavements at the road's height (street.gd's ground)
        side = [(0.0, 0.0), (STEP_RUN, ROAD_Z), (STEP_RUN, ROAD_Z - 0.1), (0.0, -0.1)]
        soup.prism([p(u0, out, z) for out, z in side], [p(u1, out, z) for out, z in side])


def add_collision(building):
    """Make the building's collision objects in its collection (a `collision` sub-collection). Returns them."""
    spec = building["spec"]
    bid = spec["id"]
    col = building["collection"]
    sub = bpy.data.collections.new(f"{bid}_collision")
    col.children.link(sub)
    objs = {o.name: o for role in building["objects"].values() for o in role}
    soups = {g: _Soup() for g in GROUPS}
    for name, ob in sorted(objs.items()):
        if ob.type != "MESH":
            continue
        if name == f"{bid}_walls":
            soups["walls"].add_mesh(ob)
        elif name == f"{bid}_roof":
            soups["roof"].add_mesh(ob)
        elif name.startswith(f"{bid}_int_floor_"):
            soups["slabs"].add_mesh(ob)
        elif name.startswith(f"{bid}_int_walls_"):
            soups["inner"].add_mesh(ob)
    _stairs(spec, building.get("rooms") or {}, soups["stairs"])
    _door_steps(spec, building["openings"], soups["steps"])
    out = {}
    for g in GROUPS:
        ob = soups[g].make(f"{bid}_col_{g}{SUFFIX}", sub)
        if ob is not None:
            out[g] = ob
    return out


def triangles(objs) -> int:
    return sum(len(p.vertices) - 2 for ob in objs for p in ob.data.polygons)


def roof_exit(spec, openings):
    """Where the stairs come out onto the roof: the doorway of the roof stair box (or the penthouse's way out),
    lot space: {"door": [x, y, z], "out": [nx, ny], "inside": [x, y, z]} or None (a hip roof: no way up)."""
    import exterior as X
    b = X.Building(spec, openings)
    if b.rk == "hip":
        return None
    core = X._core_rect(b)
    rect = X._penthouse_rect(b, core) if b.rk == "setback" else None
    pent = rect is not None
    if not pent:
        rect = X._stair_box_rect(b, core)
        if rect is None:
            return None
        side = X._landing_side(b, rect)
        side = X._door_side(b, rect) if side is None else side
    else:
        side = X._door_side(b, rect)
    fr = X.Outline(X._rect_pts(rect)).frames[side]
    if pent:
        # the gap in the glazing is the middle pane of that side
        u0, u1 = 0.6, fr.L - 0.6
        count = max(1, round((u1 - u0) / 1.5))
        mod = (u1 - u0) / count
        u = u0 + (count // 2 + 0.5) * mod
    else:
        u = fr.L / 2
    door = fr.p(u, 0.0, b.roof_z)
    inside = fr.p(u, -0.8, b.roof_z)
    return {"door": [round(v, 3) for v in door], "out": [round(v, 4) for v in fr.n],
            "inside": [round(v, 3) for v in inside]}
