class_name PlanBuilder
extends RefCounted
## Builds a compact map's plan (MapPlan) in 3D, at true size (S325): every wall line walked once
## and cut where the plan opens it, floors and slabs per room, switchback stairs, windows on the
## outside, parapets on the roof, the court's wall, the houses round it as solid masses with their
## fronts, and a navigation grid per floor. Minimal and dark: few forms, each one deliberate
## (plinth, dado, sills, lintels, cornices), plaster and paint in low values.
##
## Every wall line is classified by what lies either side of it (a room inside, a room outdoors,
## a house, nothing) and built for that: inside | inside an inner wall, inside | anything an outer
## wall with windows, a yard | nothing the court's wall, a roof | nothing a parapet, an outdoor
## stair | anything a railing.

const IN := 0
const OUT := 1
const MASS := 2
const NONE := 3

var plan: MapPlan
var b: MeshKit.Builder          ## walls, floors, everything solid
var glow: MeshKit.Builder       ## lit windows and lamps
var body: StaticBody3D
var navs: Array = []            ## NavGrid per floor
var lo := Vector2.ZERO          ## the map's corner (x, z)
var hi := Vector2.ZERO
var lights: Array = []          ## [{ at, color, energy, reach }] for the map to make
var _rng := RandomNumberGenerator.new()
var H := 4.0


func _init(p: MapPlan) -> void:
	plan = p
	H = p.floor_height
	_rng.seed = hash(p.name)
	b = MeshKit.Builder.new()
	glow = MeshKit.Builder.new()
	body = StaticBody3D.new()
	body.name = "PlanBody"
	body.collision_layer = Config.LAYER_WORLD
	body.collision_mask = 0
	var first := true
	for r: Dictionary in p.rooms:
		var rc := p.rect_of(r)
		lo = rc.position if first else lo.min(rc.position)
		hi = rc.end if first else hi.max(rc.end)
		first = false
	for m: Dictionary in p.masses:
		var rc := p.rect_of(m)
		lo = lo.min(rc.position)
		hi = hi.max(rc.end)
	lo -= Vector2(4, 4)
	hi += Vector2(4, 4)


func build() -> void:
	for f: int in plan.floors():
		var nav := NavGrid.new(lo, hi, Config.PLAN_NAV_CELL)
		for i in nav.solid.size():
			nav.solid[i] = 1
		navs.append(nav)
	_ground()
	for r: Dictionary in plan.rooms:
		_room_floor(r)
		_open_nav(r)
	for l: Dictionary in plan.links:
		_stair(l)
	_walls()
	for m: Dictionary in plan.masses:
		_mass(m)
	for k: Dictionary in plan.blocks:
		_block(k)
	for nav: NavGrid in navs:
		nav.finish()


# --- What lies where ---------------------------------------------------------------------

func _side(f: int, p: Vector2) -> int:
	for r: Dictionary in plan.rooms:
		if int(r.floor) == f and plan.rect_of(r).has_point(p):
			return OUT if _outdoor(r) else IN
	for m: Dictionary in plan.masses:
		if f >= int(m.get("from_floor", 0)) and f < int(m.floors) and plan.rect_of(m).has_point(p):
			return MASS
	return NONE


func _room_at(f: int, p: Vector2) -> Dictionary:
	for r: Dictionary in plan.rooms:
		if int(r.floor) == f and plan.rect_of(r).has_point(p):
			return r
	return {}


static func _outdoor(r: Dictionary) -> bool:
	return r.kind == "yard" or r.kind == "roof" or r.get("outdoor", false)


func floor_of(y: float) -> int:
	return clampi(floori((y + 0.5) / H), 0, navs.size() - 1)


# --- Ground and floors ----------------------------------------------------------------------

func _ground() -> void:
	var size := Vector3(hi.x - lo.x, 1.0, hi.y - lo.y)
	var c := Vector3((lo.x + hi.x) * 0.5, -0.5, (lo.y + hi.y) * 0.5)
	b.box(size, c, Look.GROUND)
	_collide(c, size)


func _room_floor(r: Dictionary) -> void:
	var rc := plan.rect_of(r)
	var f := int(r.floor)
	var y := f * H
	var colour: Color = Look.FLOORS.get(r.get("id"), Look.FLOORS.get(r.kind, Look.LINO))
	if r.kind == "stair":
		var band := _stair_band(r)
		if f > 0:
			_slab(band, y)
		b.flat(band.size, Vector3(band.get_center().x, y + 0.01, band.get_center().y), colour)
		return
	if f > 0:
		_slab(rc, y)
	b.flat(rc.size, Vector3(rc.get_center().x, y + 0.012, rc.get_center().y), colour)
	if r.id == "street": # pavements both sides, the carriageway between, kerbs
		var walk := Config.PLAN_PAVEMENT
		for z: float in [rc.position.y + walk * 0.5, rc.end.y - walk * 0.5]:
			var p := Rect2(rc.position.x, z - walk * 0.5, rc.size.x, walk)
			b.box(Vector3(p.size.x, 0.15, p.size.y), Vector3(p.get_center().x, 0.075, p.get_center().y), Look.PAVEMENT)
			_collide(Vector3(p.get_center().x, 0.075, p.get_center().y), Vector3(p.size.x, 0.15, p.size.y))
		for x in range(int(rc.position.x) + 3, int(rc.end.x) - 3, 6): # the dashes down the middle
			b.flat(Vector2(3.0, 0.15), Vector3(x, 0.02, rc.get_center().y), Look.PAINT)
	elif not _outdoor(r): # skirting round an indoor room
		pass
	# Ceiling lights: a panel in each indoor room, one in three lit, all of them in the start.
	if not _outdoor(r) and r.kind != "stair":
		var lit: bool = r.section == plan.start or _rng.randf() < 0.35
		var at := Vector3(rc.get_center().x, y + H - 0.32, rc.get_center().y)
		var panel := Vector3(1.2, 0.04, 0.3) if r.kind == "corridor" else Vector3(1.2, 0.04, 0.6)
		(glow if lit else b).box(panel, at, Look.PANEL_LIT if lit else Look.PANEL_DEAD)
		if lit and (r.kind != "corridor" or rc.size.x > 14.0 or rc.size.y > 14.0):
			lights.append({ "at": at - Vector3(0, 0.4, 0), "color": Look.LIGHT_COLD if r.section != plan.start else Look.LIGHT_WARM,
				"energy": 0.9, "reach": maxf(rc.size.x, rc.size.y) * 0.75 })


func _slab(rc: Rect2, y: float) -> void:
	var size := Vector3(rc.size.x, Config.PLAN_SLAB, rc.size.y)
	var c := Vector3(rc.get_center().x, y - Config.PLAN_SLAB * 0.5, rc.get_center().y)
	b.box(size, c, Look.CEILING)
	_collide(c, size)


func _open_nav(r: Dictionary) -> void:
	var nav: NavGrid = navs[int(r.floor)]
	var rc := plan.rect_of(r) if r.kind != "stair" else _stair_band(r)
	for z in range(maxi(0, floori((rc.position.y - lo.y) / nav.cell)), mini(nav.h, ceili((rc.end.y - lo.y) / nav.cell))):
		for x in range(maxi(0, floori((rc.position.x - lo.x) / nav.cell)), mini(nav.w, ceili((rc.end.x - lo.x) / nav.cell))):
			var c := Vector2(lo.x + (x + 0.5) * nav.cell, lo.y + (z + 0.5) * nav.cell)
			if rc.has_point(c):
				nav.solid[z * nav.w + x] = 0


# --- Stairs --------------------------------------------------------------------------------

## The stair's front: the strip along the short edge its doors are on (the floor at either level).
func _stair_band(r: Dictionary) -> Rect2:
	var rc := plan.rect_of(r)
	var front := _stair_front(r)
	var band := Config.PLAN_STAIR_BAND
	match front:
		0: return Rect2(rc.position.x, rc.position.y, rc.size.x, band)            # -z edge
		1: return Rect2(rc.position.x, rc.end.y - band, rc.size.x, band)          # +z edge
		2: return Rect2(rc.position.x, rc.position.y, band, rc.size.y)            # -x edge
		_: return Rect2(rc.end.x - band, rc.position.y, band, rc.size.y)          # +x edge


## Which short edge is the front: 0 -z, 1 +z, 2 -x, 3 +x (the one nearest the stair's openings).
func _stair_front(r: Dictionary) -> int:
	var rc := plan.rect_of(r)
	var along_z := rc.size.y >= rc.size.x # the flights run along the long side
	var pts: Array[Vector2] = []
	var ids := [r.id]
	for l: Dictionary in plan.links:
		if l.a == r.id:
			ids.append(l.b)
		elif l.b == r.id:
			ids.append(l.a)
	for o: Dictionary in plan.openings:
		if ids.has(o.a) or ids.has(o.b):
			pts.append(Vector2(float(o.at[0]), float(o.at[1])))
	var mean := rc.get_center()
	if not pts.is_empty():
		mean = Vector2.ZERO
		for p: Vector2 in pts:
			mean += p
		mean /= pts.size()
	if along_z:
		return 0 if mean.y < rc.get_center().y else 1
	return 2 if mean.x < rc.get_center().x else 3


## The way up a stair from its lower room `id`: the front band, the first flight's middle, the
## landing, the second flight's middle, the upper band (world points, where the feet are).
func stair_path(id: String) -> Array:
	var r := plan.room(id)
	var rc := plan.rect_of(r)
	var y := int(r.floor) * H
	var g := _stair_geometry(r)
	return [Vector3(g.band.x, y, g.band.y), _lift(g.f1.lerp(g.mid1, 0.5), y + H * 0.25), Vector3(g.landing.x, y + H * 0.5, g.landing.y),
		_lift(g.f2.lerp(g.mid2, 0.5), y + H * 0.75), Vector3(g.band.x, y + H, g.band.y)]


static func _lift(p: Vector2, y: float) -> Vector3:
	return Vector3(p.x, y, p.y)


## Points (x, z) of a stair's layout: band centre, each flight's start (f1, f2) and end (mid1, mid2), the landing.
func _stair_geometry(r: Dictionary) -> Dictionary:
	var rc := plan.rect_of(r)
	var front := _stair_front(r)
	var band := Config.PLAN_STAIR_BAND
	var land := Config.PLAN_STAIR_LANDING
	var along_z := front <= 1
	var length := rc.size.y if along_z else rc.size.x
	var width := rc.size.x if along_z else rc.size.y
	var sign := 1.0 if front == 0 or front == 2 else -1.0 # from the front inward
	var start := (rc.position.y if front == 0 else rc.end.y) if along_z else (rc.position.x if front == 2 else rc.end.x)
	var side0 := rc.position.x if along_z else rc.position.y
	var q := func(along: float, across: float) -> Vector2:
		var a := start + sign * along
		var c := side0 + across
		return Vector2(c, a) if along_z else Vector2(a, c)
	return { "band": q.call(band * 0.5, width * 0.5), "f1": q.call(band, width * 0.25), "mid1": q.call(length - land, width * 0.25),
		"landing": q.call(length - land * 0.5, width * 0.5), "f2": q.call(length - land, width * 0.75), "mid2": q.call(band, width * 0.75),
		"width": width, "along_z": along_z, "run": length - land - band }


func _stair(l: Dictionary) -> void:
	var lower := plan.room(l.a)
	if int(plan.room(l.b).floor) < int(lower.floor):
		lower = plan.room(l.b)
	var y := int(lower.floor) * H
	var g := _stair_geometry(lower)
	var half: float = g.width * 0.5 - 0.1
	_flight(g.f1, g.mid1, y, y + H * 0.5, half)
	_flight(g.f2, g.mid2, y + H * 0.5, y + H, half)
	# the landing at the back, the well's wall between the flights
	var land := Config.PLAN_STAIR_LANDING
	var lsize := Vector3(g.width, Config.PLAN_SLAB, land) if g.along_z else Vector3(land, Config.PLAN_SLAB, g.width)
	var lc := Vector3(g.landing.x, y + H * 0.5 - Config.PLAN_SLAB * 0.5, g.landing.y)
	b.box(lsize, lc, Look.CONCRETE)
	_collide(lc, lsize)
	var mid: Vector2 = (g.f1 + g.f2) * 0.5
	var end: Vector2 = (g.mid1 + g.mid2) * 0.5
	var wall_len := mid.distance_to(end)
	var wc := (mid + end) * 0.5
	var wsize := Vector3(0.15, H, wall_len) if g.along_z else Vector3(wall_len, H, 0.15)
	b.box(wsize, Vector3(wc.x, y + H * 0.5, wc.y), Look.WALL_IN)
	_collide(Vector3(wc.x, y + H * 0.5, wc.y), wsize)


## One flight: a ramp underfoot (collision) drawn as steps, from (x, z) `a` at height y0 to `e` at y1.
func _flight(a: Vector2, e: Vector2, y0: float, y1: float, half_width: float) -> void:
	var run := a.distance_to(e)
	var dir := (e - a) / run
	var yaw := atan2(-dir.x, -dir.y)
	var slope := atan2(y1 - y0, run)
	var basis := Basis(Vector3.UP, yaw) * Basis(Vector3.RIGHT, slope)
	var t := 0.2
	var mid := Vector3((a.x + e.x) * 0.5, (y0 + y1) * 0.5, (a.y + e.y) * 0.5) - basis.y * (t * 0.5)
	_collide(mid, Vector3(half_width, t, sqrt(run * run + (y1 - y0) * (y1 - y0))), basis)
	var steps := maxi(2, ceili((y1 - y0) / Config.PLAN_STEP))
	var flat_basis := Basis(Vector3.UP, yaw)
	for i in steps:
		var top := y0 + (y1 - y0) * (i + 1) / steps
		var c := a.lerp(e, (i + 0.5) / steps)
		var h := top - y0 + 0.05
		b.box(Vector3(half_width, h, run / steps + 0.01), Vector3(c.x, y0 - 0.05 + h * 0.5, c.y),
			Look.STEP if i % 2 == 0 else Look.STEP.darkened(0.06), flat_basis)


# --- Walls ---------------------------------------------------------------------------------

## Every room edge, merged into lines, walked in short steps, built piece by piece for what lies either side.
func _walls() -> void:
	var lines := {} # "f|axis|coord" -> [[from, to], ...]
	for r: Dictionary in plan.rooms:
		var rc := plan.rect_of(r)
		var f := int(r.floor)
		_add_line(lines, f, 0, rc.position.y, rc.position.x, rc.end.x)
		_add_line(lines, f, 0, rc.end.y, rc.position.x, rc.end.x)
		_add_line(lines, f, 1, rc.position.x, rc.position.y, rc.end.y)
		_add_line(lines, f, 1, rc.end.x, rc.position.y, rc.end.y)
	for key: String in lines:
		var parts := key.split("|")
		var f := int(parts[0])
		var axis := int(parts[1]) # 0: a line of constant z (runs along x), 1: constant x
		var coord := float(parts[2])
		for span: Array in _merge(lines[key]):
			_line(f, axis, coord, float(span[0]), float(span[1]))


func _add_line(lines: Dictionary, f: int, axis: int, coord: float, a: float, e: float) -> void:
	var key := "%d|%d|%.2f" % [f, axis, coord]
	if not lines.has(key):
		lines[key] = []
	(lines[key] as Array).append([a, e])


static func _merge(spans: Array) -> Array:
	spans.sort_custom(func(p: Array, q: Array) -> bool: return p[0] < q[0])
	var out: Array = []
	for s: Array in spans:
		if not out.is_empty() and float(s[0]) <= float(out[-1][1]) + 0.01:
			out[-1][1] = maxf(float(out[-1][1]), float(s[1]))
		else:
			out.append([float(s[0]), float(s[1])])
	return out


## Walk one merged line in steps; build each run of the same kind of wall.
func _line(f: int, axis: int, coord: float, a: float, e: float) -> void:
	var step := 0.25
	var run_from := a
	var run_kind := -1
	var t := a
	while t < e - 0.01:
		var kind := _wall_kind(f, axis, coord, minf(t + step * 0.5, (t + e) * 0.5))
		if kind != run_kind:
			if run_kind >= 0:
				_wall_run(f, axis, coord, run_from, t, run_kind)
			run_from = t
			run_kind = kind
		t += step
	if run_kind >= 0:
		_wall_run(f, axis, coord, run_from, e, run_kind)


## What wall stands at `s` along the line: 0 none, 1 inner, 2 outer (side is +1 or -1 for which side is in),
## 3 court wall, 4 parapet, 5 railing, 6 the street's end.
func _wall_kind(f: int, axis: int, coord: float, s: float) -> int:
	var off := 0.12
	var pa := Vector2(s, coord - off) if axis == 0 else Vector2(coord - off, s)
	var pb := Vector2(s, coord + off) if axis == 0 else Vector2(coord + off, s)
	var ka := _side(f, pa)
	var kb := _side(f, pb)
	if ka == IN and kb == IN:
		return 1 if _room_at(f, pa) != _room_at(f, pb) else 0
	if ka == IN:
		return 20 # outer wall, the inside at -
	if kb == IN:
		return 21 # outer wall, the inside at +
	var ra := _room_at(f, pa)
	var rb := _room_at(f, pb)
	var room := ra if not ra.is_empty() else rb
	if (ka == OUT and kb == NONE) or (kb == OUT and ka == NONE):
		if room.get("id") == "street":
			return 6
		if room.kind == "roof":
			return 4
		if room.kind == "stair":
			return 5
		return 3
	if ka == OUT and kb == OUT and ra != rb and (ra.get("kind") == "stair" or rb.get("kind") == "stair"):
		return 5
	return 0


func _wall_run(f: int, axis: int, coord: float, a: float, e: float, kind: int) -> void:
	if kind == 0:
		return
	var y := f * H
	var gaps: Array = [] # [from, to, top] along the line
	for o: Dictionary in plan.openings:
		if int(plan.room(o.a).floor) != f:
			continue
		var p := Vector2(float(o.at[0]), float(o.at[1]))
		var on := absf((p.y if axis == 0 else p.x) - coord) < 0.05
		var s := p.x if axis == 0 else p.y
		if on and s >= a - 0.01 and s <= e + 0.01:
			var w := _door_width(o)
			gaps.append([s - w * 0.5, s + w * 0.5, Config.PLAN_DOOR_H if float(o.width) < 3.0 else H])
	match kind:
		1:
			_wall_pieces(axis, coord, a, e, y, H, Config.PLAN_WALL, Look.WALL_IN, gaps, f)
			_dado(axis, coord, a, e, y, gaps, 0)
		20, 21:
			var inside := -1.0 if kind == 20 else 1.0
			_wall_pieces(axis, coord, a, e, y, H, Config.PLAN_WALL_OUT, Look.PLASTER, gaps, f)
			_inner_face(axis, coord + inside * (Config.PLAN_WALL_OUT * 0.5 + 0.011), a, e, y, gaps)
			_dado(axis, coord, a, e, y, gaps, int(inside))
			_windows(f, axis, coord, a, e, -inside, gaps)
			if f == 0:
				_plinth(axis, coord - inside * (Config.PLAN_WALL_OUT * 0.5 + 0.04), a, e, gaps)
			if f == plan.floors().size() - 2 or (f == 0 and _side(1, _probe(axis, coord, (a + e) * 0.5, -inside)) == NONE):
				_cornice(axis, coord - inside * (Config.PLAN_WALL_OUT * 0.5), a, e, y + H)
		3:
			_wall_pieces(axis, coord, a, e, y, Config.PLAN_COURT_WALL, 0.35, Look.PLASTER.darkened(0.15), gaps, f)
			_cornice(axis, coord, a, e, y + Config.PLAN_COURT_WALL, 0.5)
			_gates(f, axis, coord, a, e)
		4:
			_wall_pieces(axis, coord, a, e, y, Config.PLAN_PARAPET, 0.3, Look.PLASTER, gaps, f)
			_cornice(axis, coord, a, e, y + Config.PLAN_PARAPET, 0.42)
		5:
			for span: Array in _between(a, e, gaps):
				_rail(axis, coord, span[0], span[1], y)
				_unseen(axis, coord, span[0], span[1], y, 1.1, f)
		6:
			_unseen(axis, coord, a, e, y, 6.0, f) # the street's ends: barricades stand in front (HospitalMap)


func _probe(axis: int, coord: float, s: float, side: float) -> Vector2:
	return Vector2(s, coord + side * 0.3) if axis == 0 else Vector2(coord + side * 0.3, s)


## The parts of [a, e] left between the gaps.
static func _between(a: float, e: float, gaps: Array) -> Array:
	var cuts := gaps.duplicate()
	cuts.sort_custom(func(p: Array, q: Array) -> bool: return p[0] < q[0])
	var out: Array = []
	var at := a
	for g: Array in cuts:
		if float(g[0]) - at > 0.05:
			out.append([at, minf(e, float(g[0]))])
		at = maxf(at, float(g[1]))
	if e - at > 0.05:
		out.append([at, e])
	return out


## A bought door's gap is its element's width; an open doorway its own.
func _door_width(o: Dictionary) -> float:
	if int(o.get("price", 0)) > 0:
		return PropModel.load_model(door_element(o)).size().x
	return float(o.width)


static func door_element(o: Dictionary) -> String:
	return "door_double" if float(o.width) >= 1.6 else "door_fire"


## Wall boxes along [a, e] with the gaps cut out, a lintel over each gap lower than the wall.
func _wall_pieces(axis: int, coord: float, a: float, e: float, y: float, h: float, t: float, colour: Color,
		gaps: Array, f: int) -> void:
	var cuts: Array = []
	for g: Array in gaps:
		cuts.append(g)
	cuts.sort_custom(func(p: Array, q: Array) -> bool: return p[0] < q[0])
	var at := a
	for g: Array in cuts:
		_piece(axis, coord, at, maxf(at, float(g[0])), y, h, t, colour, f)
		if float(g[2]) < h:
			_piece(axis, coord, maxf(a, float(g[0])), minf(e, float(g[1])), y + float(g[2]), h - float(g[2]), t, colour, f, false)
		at = maxf(at, float(g[1]))
	_piece(axis, coord, at, e, y, h, t, colour, f)


func _piece(axis: int, coord: float, a: float, e: float, y: float, h: float, t: float, colour: Color, f: int, blocks := true) -> void:
	if e - a < 0.02:
		return
	var c := Vector3((a + e) * 0.5, y + h * 0.5, coord) if axis == 0 else Vector3(coord, y + h * 0.5, (a + e) * 0.5)
	var size := Vector3(e - a, h, t) if axis == 0 else Vector3(t, h, e - a)
	b.box(size, c, colour)
	_collide(c, size)
	if blocks:
		(navs[f] as NavGrid).block_rect(Vector2(c.x, c.z), Vector2(size.x, size.z) * 0.5, 0.0, Config.PLAN_NAV_MARGIN)


## Unseen: collision and closed cells only (behind barricades, along a railing).
func _unseen(axis: int, coord: float, a: float, e: float, y: float, h: float, f: int) -> void:
	var c := Vector3((a + e) * 0.5, y + h * 0.5, coord) if axis == 0 else Vector3(coord, y + h * 0.5, (a + e) * 0.5)
	var size := Vector3(e - a, h, 0.3) if axis == 0 else Vector3(0.3, h, e - a)
	_collide(c, size)
	(navs[f] as NavGrid).block_rect(Vector2(c.x, c.z), Vector2(size.x, size.z) * 0.5, 0.0, Config.PLAN_NAV_MARGIN)


## The paint inside an outer wall (the outside is plaster, the inside the rooms' own colour).
func _inner_face(axis: int, coord: float, a: float, e: float, y: float, gaps: Array) -> void:
	var at := a
	var cuts := gaps.duplicate()
	cuts.sort_custom(func(p: Array, q: Array) -> bool: return p[0] < q[0])
	cuts.append([e, e, 0.0])
	for g: Array in cuts:
		var to := minf(e, float(g[0]))
		if to - at > 0.02:
			var c := Vector3((at + to) * 0.5, y + H * 0.5, coord) if axis == 0 else Vector3(coord, y + H * 0.5, (at + to) * 0.5)
			b.box(Vector3(to - at, H, 0.02) if axis == 0 else Vector3(0.02, H, to - at), c, Look.WALL_IN)
		at = maxf(at, float(g[1]))


## A darker band of paint along the foot of an inside wall (both faces of an inner wall, `side` 0).
func _dado(axis: int, coord: float, a: float, e: float, y: float, gaps: Array, side: int) -> void:
	var sides: Array = [-1.0, 1.0] if side == 0 else [float(side)]
	var t := (Config.PLAN_WALL if side == 0 else Config.PLAN_WALL_OUT) * 0.5 + 0.03
	for s: float in sides:
		var at := a
		var cuts := gaps.duplicate()
		cuts.sort_custom(func(p: Array, q: Array) -> bool: return p[0] < q[0])
		cuts.append([e, e, 0.0])
		for g: Array in cuts:
			var to := minf(e, float(g[0]))
			if to - at > 0.02:
				var c := Vector3((at + to) * 0.5, y + Config.PLAN_DADO * 0.5, coord + s * t) if axis == 0 \
					else Vector3(coord + s * t, y + Config.PLAN_DADO * 0.5, (at + to) * 0.5)
				b.box(Vector3(to - at, Config.PLAN_DADO, 0.02) if axis == 0 else Vector3(0.02, Config.PLAN_DADO, to - at), c, Look.DADO)
			at = maxf(at, float(g[1]))


## Windows along an outer wall: recessed dark glass with a sill and a lintel outside, the glass
## inside too; one in five lit; boarded where the plan has zombies come in.
func _windows(f: int, axis: int, coord: float, a: float, e: float, out: float, gaps: Array) -> void:
	var beyond := _side(f, _probe(axis, coord, (a + e) * 0.5, out))
	if beyond == MASS:
		return
	var every := Config.PLAN_WINDOW_EVERY
	var n := floori((e - a) / every)
	if n < 1:
		return
	var start := a + ((e - a) - (n - 1) * every) * 0.5
	for i in n:
		var s := start + i * every
		if gaps.any(func(g: Array) -> bool: return s > float(g[0]) - 1.0 and s < float(g[1]) + 1.0):
			continue
		var boarded := plan.spawns.any(func(k: Dictionary) -> bool:
			return int(plan.room(k.room).floor) == f and Vector2(float(k.at[0]), float(k.at[1])).distance_to(
				Vector2(s, coord) if axis == 0 else Vector2(coord, s)) < every * 0.5)
		_window(axis, coord, s, f * H, out, boarded)


func _window(axis: int, coord: float, s: float, y: float, out: float, boarded: bool) -> void:
	var w := Config.PLAN_WINDOW_W
	var h := Config.PLAN_WINDOW_H
	var sill := y + Config.PLAN_WINDOW_SILL
	var t := Config.PLAN_WALL_OUT
	var p := func(along: float, up: float, across: float) -> Vector3:
		return Vector3(s + along, up, coord + across) if axis == 0 else Vector3(coord + across, up, s + along)
	var sz := func(along: float, up: float, across: float) -> Vector3:
		return Vector3(along, up, across) if axis == 0 else Vector3(across, up, along)
	var lit := not boarded and _rng.randf() < 0.18
	# the glass, set back from the outside face, and seen from inside
	(glow if lit else b).box(sz.call(w, h, 0.03), p.call(0, sill + h * 0.5, out * (t * 0.5 - 0.09)), Look.WINDOW_LIT if lit else Look.GLASS)
	b.box(sz.call(w, h, 0.03), p.call(0, sill + h * 0.5, -out * (t * 0.5 + 0.02)), Look.GLASS_IN)
	# the reveal: a frame round the recess, a sill sticking out, a lintel
	b.box(sz.call(w + 0.3, 0.08, 0.16), p.call(0, sill - 0.04, out * (t * 0.5 + 0.05)), Look.STONE)
	b.box(sz.call(w + 0.2, 0.14, 0.06), p.call(0, sill + h + 0.07, out * (t * 0.5 + 0.01)), Look.STONE)
	for side: float in [-1.0, 1.0]:
		b.box(sz.call(0.06, h, 0.1), p.call(side * (w * 0.5 + 0.03), sill + h * 0.5, out * (t * 0.5 - 0.03)), Look.FRAME)
	if boarded: # planks nailed across, inside and out
		for k in 3:
			var up := sill + h * (0.2 + 0.3 * k)
			var tilt := Basis(Vector3.BACK if axis == 0 else Vector3.RIGHT, _rng.randf_range(-0.12, 0.12))
			b.box(sz.call(w + 0.3, 0.16, 0.04), p.call(0, up, out * (t * 0.5 + 0.05)), Look.WOOD, tilt)
			b.box(sz.call(w + 0.3, 0.16, 0.04), p.call(0, up, -out * (t * 0.5 + 0.05)), Look.WOOD, tilt)


func _plinth(axis: int, coord: float, a: float, e: float, gaps: Array) -> void:
	var at := a
	var cuts := gaps.duplicate()
	cuts.sort_custom(func(p: Array, q: Array) -> bool: return p[0] < q[0])
	cuts.append([e, e, 0.0])
	for g: Array in cuts:
		var to := minf(e, float(g[0]))
		if to - at > 0.02:
			var c := Vector3((at + to) * 0.5, Config.PLAN_PLINTH * 0.5, coord) if axis == 0 else Vector3(coord, Config.PLAN_PLINTH * 0.5, (at + to) * 0.5)
			b.box(Vector3(to - at, Config.PLAN_PLINTH, 0.08) if axis == 0 else Vector3(0.08, Config.PLAN_PLINTH, to - at), c, Look.PLINTH)
		at = maxf(at, float(g[1]))


func _cornice(axis: int, coord: float, a: float, e: float, top: float, depth := 0.55) -> void:
	var c := Vector3((a + e) * 0.5, top - 0.12, coord) if axis == 0 else Vector3(coord, top - 0.12, (a + e) * 0.5)
	b.box(Vector3(e - a + 0.2, 0.24, depth) if axis == 0 else Vector3(depth, 0.24, e - a + 0.2), c, Look.STONE)


## The court's gates where zombies come in: iron bars in a darker frame, shut.
func _gates(f: int, axis: int, coord: float, a: float, e: float) -> void:
	for k: Dictionary in plan.spawns:
		var p := Vector2(float(k.at[0]), float(k.at[1]))
		var s := p.x if axis == 0 else p.y
		if int(plan.room(k.room).floor) != f or absf((p.y if axis == 0 else p.x) - coord) > 0.05 or s < a or s > e:
			continue
		var w := 2.4
		var y := f * H
		var c := Vector3(s, y + 1.3, coord) if axis == 0 else Vector3(coord, y + 1.3, s)
		b.box(Vector3(w + 0.4, 2.8, 0.42) if axis == 0 else Vector3(0.42, 2.8, w + 0.4), c, Look.PLINTH)
		for i in 11:
			var along := -w * 0.5 + w * i / 10.0
			var bc := c + (Vector3(along, 0, 0.26) if axis == 0 else Vector3(0.26, 0, along))
			b.box(Vector3(0.04, 2.5, 0.04), bc, Look.IRON)


func _rail(axis: int, coord: float, a: float, e: float, y: float) -> void:
	var c := Vector3((a + e) * 0.5, y + 1.0, coord) if axis == 0 else Vector3(coord, y + 1.0, (a + e) * 0.5)
	b.box(Vector3(e - a, 0.05, 0.05) if axis == 0 else Vector3(0.05, 0.05, e - a), c, Look.IRON)
	var n := maxi(1, ceili((e - a) / 1.2))
	for i in n + 1:
		var s := a + (e - a) * i / n
		b.box(Vector3(0.04, 1.0, 0.04), Vector3(s, y + 0.5, coord) if axis == 0 else Vector3(coord, y + 0.5, s), Look.IRON)


# --- Masses (the houses round the map) ---------------------------------------------------------

## A house: solid, its fronts that face the map with a plinth, windows with shutters floor by
## floor, a cornice and parapet; a shop at the foot where it says so.
func _mass(m: Dictionary) -> void:
	var rc := plan.rect_of(m)
	var f0 := int(m.get("from_floor", 0))
	var f1 := int(m.floors)
	var y0 := f0 * H
	var y1 := f1 * H + (0.6 if m.get("style", "") == "house" else 0.0)
	var c := Vector3(rc.get_center().x, (y0 + y1) * 0.5, rc.get_center().y)
	var size := Vector3(rc.size.x, y1 - y0, rc.size.y)
	var colour: Color = Look.HOUSES[absi(hash(m.name + str(rc.position))) % Look.HOUSES.size()]
	b.box(size, c, colour)
	_collide(c, size)
	for f in range(f0, mini(f1, navs.size())):
		(navs[f] as NavGrid).block_rect(rc.get_center(), rc.size * 0.5, 0.0, Config.PLAN_NAV_MARGIN)
	# Each face that looks onto open ground gets a front.
	var faces := [[0, rc.position.y, -1.0], [0, rc.end.y, 1.0], [1, rc.position.x, -1.0], [1, rc.end.x, 1.0]]
	for fc: Array in faces:
		var axis: int = fc[0]
		var coord: float = fc[1]
		var out: float = fc[2]
		var a := rc.position.x if axis == 0 else rc.position.y
		var e := rc.end.x if axis == 0 else rc.end.y
		var open := false
		var s := a + 0.5
		while s < e:
			var k := _side(0 if f0 == 0 else f0, _probe(axis, coord, s, out))
			if k == OUT or k == NONE and f0 > 0:
				open = true
				break
			s += 2.0
		if not open:
			continue
		_front(m, axis, coord, a, e, out, f0, f1, colour)


func _front(m: Dictionary, axis: int, coord: float, a: float, e: float, out: float, f0: int, f1: int, colour: Color) -> void:
	var p := func(along: float, up: float, across: float) -> Vector3:
		return Vector3(along, up, coord + out * across) if axis == 0 else Vector3(coord + out * across, up, along)
	var sz := func(along: float, up: float, across: float) -> Vector3:
		return Vector3(along, up, across) if axis == 0 else Vector3(across, up, along)
	var top := f1 * H + (0.6 if m.get("style", "") == "house" else 0.0)
	b.box(sz.call(e - a + 0.3, 0.3, 0.4), p.call((a + e) * 0.5, top - 0.6, 0.2), Look.STONE) # cornice
	b.box(sz.call(e - a, 0.18, 0.12), p.call((a + e) * 0.5, f0 * H + H - 0.1, 0.06), colour.darkened(0.12)) # a band over the ground floor
	if f0 == 0:
		b.box(sz.call(e - a, Config.PLAN_PLINTH, 0.08), p.call((a + e) * 0.5, Config.PLAN_PLINTH * 0.5, 0.04), Look.PLINTH)
	var every := Config.PLAN_WINDOW_EVERY
	var n := floori((e - a - 1.0) / every)
	if n < 1:
		return
	var start := a + ((e - a) - (n - 1) * every) * 0.5
	for f in range(f0, f1):
		if f == 0 and m.get("shop", false):
			continue
		for i in n:
			var s := start + i * every
			var sill := f * H + Config.PLAN_WINDOW_SILL
			var w := Config.PLAN_WINDOW_W
			var h := Config.PLAN_WINDOW_H
			var lit := _rng.randf() < 0.07
			(glow if lit else b).box(sz.call(w, h, 0.04), p.call(s, sill + h * 0.5, 0.01), Look.WINDOW_LIT if lit else Look.GLASS)
			b.box(sz.call(w + 0.3, 0.08, 0.16), p.call(s, sill - 0.04, 0.08), Look.STONE)
			b.box(sz.call(w + 0.16, 0.12, 0.06), p.call(s, sill + h + 0.06, 0.03), Look.STONE)
			var shut := _rng.randf()
			if shut < 0.55: # shutters: both shut, or one hanging open
				var leaf := w * 0.5
				b.box(sz.call(leaf, h, 0.05), p.call(s - leaf * 0.5, sill + h * 0.5, 0.06), Look.SHUTTER)
				if shut < 0.4:
					b.box(sz.call(leaf, h, 0.05), p.call(s + leaf * 0.5, sill + h * 0.5, 0.06), Look.SHUTTER)
				else:
					b.box(sz.call(0.05, h, leaf), p.call(s + w * 0.5 + 0.03, sill + h * 0.5, leaf * 0.5 + 0.04), Look.SHUTTER)


func _block(k: Dictionary) -> void:
	var rc := plan.rect_of(k)
	var y := int(k.floor) * H
	if k.get("walkable", false):
		return # a thing placed on it (the helipad) brings its own
	var size := Vector3(rc.size.x, 0.6, rc.size.y)
	var c := Vector3(rc.get_center().x, y + 0.3, rc.get_center().y)
	b.box(size, c, Look.STONE)
	b.flat(rc.size - Vector2(0.6, 0.6), c + Vector3(0, 0.31, 0), Look.EARTH)
	_collide(c, size)
	(navs[int(k.floor)] as NavGrid).block_rect(rc.get_center(), rc.size * 0.5, 0.0, Config.PLAN_NAV_MARGIN)


func _collide(center: Vector3, size: Vector3, basis := Basis.IDENTITY) -> void:
	var cs := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = size
	cs.shape = shape
	cs.transform = Transform3D(basis, center)
	body.add_child(cs)


## The palette: low values, a little warmth in the plaster, cold paint inside.
class Look:
	const GROUND := Color("1b1c1e")
	const PAVEMENT := Color("3a3835")
	const PAINT := Color("8e8c80")
	const PLASTER := Color("5e574c")
	const STONE := Color("6b655b")
	const PLINTH := Color("2f2d2a")
	const FRAME := Color("232425")
	const SHUTTER := Color("2d3a33")
	const IRON := Color("1a1b1c")
	const WOOD := Color("4a3a2a")
	const EARTH := Color("231d16")
	const GLASS := Color(0.05, 0.06, 0.08, 0.4)
	const GLASS_IN := Color(0.09, 0.11, 0.14, 0.4)
	const WINDOW_LIT := Color("e0b070")
	const WALL_IN := Color("4b5250")
	const DADO := Color("2f3a38")
	const CEILING := Color("3c3f40")
	const CONCRETE := Color("45443f")
	const STEP := Color("4e4c47")
	const LINO := Color("35403c")
	const PANEL_LIT := Color("d8e4e6")
	const PANEL_DEAD := Color("6c7072")
	const LIGHT_COLD := Color("b8d0d8")
	const LIGHT_WARM := Color("ffd2a0")
	const FLOORS := { "street": Color("1f2022"), "yard": Color("2c2a27"), "roof": Color("3a3a38"), "corridor": Color("39423e"),
		"lobby": Color("40403a"), "ward": Color("374440"), "room": Color("3b3f3c"), "shop": Color("4a3f33") }
	const HOUSES := [Color("57504a"), Color("4e4a45"), Color("5b5247"), Color("48484a"), Color("524a40"), Color("4a4f4c")]
