class_name PlanBuilder
extends RefCounted
## Builds a compact map's plan (MapPlan) in 3D, at true size (S325), finished in its style and the
## state it is in (S326): every wall line walked once and cut where the plan opens it, each face of
## it dressed in the layers of the room's style (WallStack: skirting, tiles or panels, rails, paint,
## cornice), windows cut through the outer walls with their frames, reveals and sills; floors,
## ceilings and lamps by the style (FinishKit); switchback stairs at true proportions with their
## balustrade and the cage's walls raking with the flights (StairKit); what lies about, the blood,
## the lamps that still work (Condition); parapets on the roof, the court's wall, the houses round
## it as solid masses with their fronts, and a navigation grid per floor.
##
## Every wall line is classified by what lies either side of it (a room inside, a room outdoors,
## a house, nothing) and built for that: inside | inside an inner wall, inside | anything an outer
## wall with windows, a yard | nothing the court's wall, a roof | nothing a parapet, an outdoor
## stair | anything a railing.

const IN := 0
const OUT := 1
const MASS := 2
const NONE := 3

## The command line's --style, --power, --condition (main.gd): they win over the plan's own.
static var overrides := {}

var plan: MapPlan
var b: MeshKit.Builder          ## walls, floors, everything solid
var glow: MeshKit.Builder       ## lit lamps
var glass: MeshKit.Builder      ## window panes, glass balustrades: see-through
var body: StaticBody3D
var navs: Array = []            ## NavGrid per floor
var lo := Vector2.ZERO          ## the map's corner (x, z)
var hi := Vector2.ZERO
var lights: Array = []          ## [{ at, color, energy, reach, priority }] for the map to make, the most wanted first
var finish: BuildStyle.Finish   ## which style each room wears
var cond: Condition             ## the power and the state the building is in
var kit: FinishKit
var lamps: Array = []           ## [{ at, state, kind, room }] every lamp
var flickers: Array = []        ## [{ mesh, at, colour, energy, key, glow }] lamps on failing power, for `Flicker`
var clutter: Array = []         ## placements of library elements lying about ({ name, at, yaw, state, solid })
var ruin := { "stains": 0, "tiles_missing": 0, "holes": 0 }
var dressed := 0                ## wall faces dressed in layers
var _rng := RandomNumberGenerator.new()
var _gaps := {}                 ## "f|axis|coord" -> [[from, to, top, bottom]] every opening cut in that wall line
var _layouts := {}              ## a stair chain's bottom room id -> StairKit.Layout
var H := 4.0


func _init(p: MapPlan, over := {}) -> void:
	plan = p
	H = p.floor_height
	_rng.seed = hash(p.name)
	var o: Dictionary = overrides.duplicate()
	o.merge(over, true)
	finish = BuildStyle.Finish.new(p, String(o.get("style", "")))
	cond = Condition.new(String(o.get("power", p.state.get("power", "on"))), String(o.get("condition", p.state.get("condition", "intact"))),
		absi(hash(p.name)))
	b = MeshKit.Builder.new()
	b.use_patterns()
	glow = MeshKit.Builder.new()
	glass = MeshKit.Builder.new()
	kit = FinishKit.new(b, glow, cond, ruin)
	lamps = kit.lamps
	flickers = kit.flickers
	lights = kit.lights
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
	_walls()
	for r: Dictionary in plan.rooms:
		_room_finish(r)
	for chain: Array in _chains():
		_cage(chain)
	for m: Dictionary in plan.masses:
		_mass(m)
	for k: Dictionary in plan.blocks:
		_block(k)
	for nav: NavGrid in navs:
		nav.finish()
	lights.sort_custom(func(p: Dictionary, q: Dictionary) -> bool: return float(p.priority) > float(q.priority))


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


func _indoor(r: Dictionary) -> bool:
	return not r.is_empty() and not _outdoor(r)


func floor_of(y: float) -> int:
	return clampi(floori((y + 0.5) / H), 0, navs.size() - 1)


## Nothing stands within 1.6 m of a doorway of its room, nor within 2.5 m of where zombies come in.
func _clear_of_doors(r: Dictionary, p: Vector2) -> bool:
	for o: Dictionary in plan.openings:
		if (o.a == r.id or o.b == r.id) and Vector2(float(o.at[0]), float(o.at[1])).distance_to(p) < 1.6:
			return false
	for k: Dictionary in plan.spawns:
		if k.room == r.id and Vector2(float(k.at[0]), float(k.at[1])).distance_to(p) < Config.SPAWN_CLEAR:
			return false
	return true


# --- Ground, floors, ceilings ----------------------------------------------------------------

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
		if _outdoor(r):
			b.flat(band.size, Vector3(band.get_center().x, y + 0.01, band.get_center().y), colour)
		else: # the bottom of a cage is floored right across, under the flights and the well
			kit.floor_finish(rc if _chain_bottom(r).id == r.id else band, y, finish.look_of(_chain_bottom(r)))
		return
	if f > 0:
		_slab(rc, y)
	if not _outdoor(r):
		kit.floor_finish(rc, y, finish.look_of(r))
		return
	if r.kind == "roof":
		_roof(r, rc, y)
		return
	if r.id == "street":
		_street(rc)
		return
	b.flat(rc.size, Vector3(rc.get_center().x, y + 0.012, rc.get_center().y), colour)


## A flat roof in the building's finish: gravel, a strip of slabs along its edges, and on the
## biggest one the plant (air handlers, vents) along its long edges, clear of its middle where
## the helipad stands.
func _roof(r: Dictionary, rc: Rect2, y: float) -> void:
	var rf: Dictionary = finish.building_look().roof
	b.pat(String(rf.get("pattern", "gravel")))
	b.flat(rc.size, Vector3(rc.get_center().x, y + 0.012, rc.get_center().y), rf.colour)
	b.pat("stone")
	var inner := rc.grow(-0.15)
	var w := Config.ROOF_EDGE
	var edge: Color = rf.get("edge", rf.colour)
	for e: Rect2 in [Rect2(inner.position, Vector2(inner.size.x, w)), Rect2(inner.position.x, inner.end.y - w, inner.size.x, w),
			Rect2(inner.position, Vector2(w, inner.size.y)), Rect2(inner.end.x - w, inner.position.y, w, inner.size.y)]:
		b.flat(e.size, Vector3(e.get_center().x, y + 0.02, e.get_center().y), edge)
	b.pat("none")
	for o: Dictionary in plan.rooms:
		if o.kind == "roof" and plan.rect_of(o).get_area() > rc.get_area():
			return # the plant stands on the biggest roof only
	var kit := MeshKit.surf(rf.get("kit", Look.IRON), MeshKit.METAL)
	var x := rc.position.x + 2.5
	var k := 0
	while x < rc.end.x - 2.0:
		if absf(x - rc.get_center().x) > rc.size.x * Config.ROOF_PLANT_CLEAR:
			var z := rc.end.y - 1.6 if k % 2 == 0 else rc.position.y + 1.6
			var at := Vector3(x, y, z)
			if k % 3 == 2: # a vent stack
				b.rcyl(0.18, 0.9, at + Vector3(0, 0.45, 0), kit)
				b.lathe(PackedVector2Array([Vector2(0.0, 0.0), Vector2(0.3, 0.0), Vector2(0.0, 0.12)]), at + Vector3(0, 0.95, 0), kit, 10)
				_collide(at + Vector3(0, 0.5, 0), Vector3(0.4, 1.0, 0.4))
			else: # an air handler on its kerb, its fan on top, its duct going down
				b.rbox(Vector3(1.8, 0.15, 1.1), at + Vector3(0, 0.075, 0), edge, 0.01)
				b.rbox(Vector3(1.6, 1.0, 0.9), at + Vector3(0, 0.65, 0), kit, 0.03)
				b.cyl(0.32, 0.06, at + Vector3(0.35, 1.18, 0), Color(0.04, 0.04, 0.045), 12)
				b.tube(PackedVector3Array([at + Vector3(-0.8, 0.5, 0), at + Vector3(-1.6, 0.5, 0), at + Vector3(-1.6, 0.02, 0)]), 0.1, kit, 8)
				_collide(at + Vector3(0, 0.6, 0), Vector3(1.8, 1.2, 1.1))
				(navs[int(r.floor)] as NavGrid).block_rect(Vector2(x, z), Vector2(0.9, 0.55), 0.0, Config.PLAN_NAV_MARGIN)
			k += 1
		x += Config.ROOF_PLANT_EVERY


## The street in its style: asphalt between granite kerbs and gutters of setts, pavements of
## pavers, a dashed middle line and a crossing in front of the way in.
func _street(rc: Rect2) -> void:
	var st: Dictionary = finish.street_look().street
	var walk := Config.PLAN_PAVEMENT
	var kh := float(st.get("kerb_h", 0.15))
	var kw := float(st.get("kerb_w", 0.25))
	var gw := float(st.get("gutter_w", 0.3))
	b.pat("asphalt")
	b.flat(rc.size, Vector3(rc.get_center().x, 0.012, rc.get_center().y), st.asphalt)
	b.pat("none")
	var pavers := MeshKit.surf(st.pavers, MeshKit.PAVERS)
	for side: float in [-1.0, 1.0]:
		var p := Rect2(rc.position.x, rc.position.y, rc.size.x, walk) if side < 0 else Rect2(rc.position.x, rc.end.y - walk, rc.size.x, walk)
		var kerb_z := rc.position.y + walk - kw * 0.5 if side < 0 else rc.end.y - walk + kw * 0.5
		var gutter_z := rc.position.y + walk + gw * 0.5 if side < 0 else rc.end.y - walk - gw * 0.5
		var walk_z := p.get_center().y - kw * 0.5 if side < 0 else p.get_center().y + kw * 0.5
		b.box(Vector3(p.size.x, kh, p.size.y - kw), Vector3(p.get_center().x, kh * 0.5, walk_z), pavers)
		_collide(Vector3(p.get_center().x, kh * 0.5, p.get_center().y), Vector3(p.size.x, kh, p.size.y))
		b.rbox(Vector3(rc.size.x, kh + 0.02, kw), Vector3(rc.get_center().x, (kh + 0.02) * 0.5, kerb_z), st.kerb, 0.02)
		b.pat("square")
		b.flat(Vector2(rc.size.x, gw), Vector3(rc.get_center().x, 0.016, gutter_z), st.gutter)
		b.pat("none")
	var paint := MeshKit.surf(st.paint, MeshKit.PAINT)
	for x in range(int(rc.position.x) + 3, int(rc.end.x) - 3, 6): # the dashes down the middle
		b.flat(Vector2(3.0, 0.15), Vector3(x, 0.02, rc.get_center().y), paint)
	var cross := float(plan.street.get("crossing", rc.get_center().x))
	var z := rc.position.y + walk + gw + 0.3
	while z < rc.end.y - walk - gw - 0.5: # the crossing: bands along the road, across it
		b.flat(Vector2(Config.STREET_CROSSING_W, 0.5), Vector3(cross, 0.02, z + 0.25), paint)
		z += 1.0


## An indoor room's ceiling and lamps in its style, and the mess its condition leaves on the floor.
func _room_finish(r: Dictionary) -> void:
	if not _indoor(r) or r.kind == "stair":
		return
	var rc := plan.rect_of(r)
	var y := int(r.floor) * H
	var look := finish.look_of(r)
	var priority := (100.0 if r.section == plan.start else 0.0) + rc.get_area() * 0.01
	var first_lamp := lamps.size()
	kit.ceiling(r.id, r.kind, rc, y, H, look, priority)
	var clear := func(p: Vector2) -> bool: return _clear_of_doors(r, p)
	clutter.append_array(cond.litter(r.id, r.kind, rc, y, clear))
	ruin.stains += cond.blood(b, r.id, rc, y, clear)
	for i in range(first_lamp, lamps.size()): # a smashed globe's glass under it
		var l: Dictionary = lamps[i]
		if l.state == "hanging" and l.kind == "globe":
			var at: Vector3 = l.at
			clutter.append({ "name": "shards", "at": Vector3(at.x, y, at.z), "yaw": float(i), "state": "damaged", "solid": false })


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

## The stair's front: the strip along the short edge its doors are on (the floor at either
## level), from the room's edge to where the flights begin.
func _stair_band(r: Dictionary) -> Rect2:
	var rc := plan.rect_of(r)
	var l := layout_of(r)
	var band := l.band + l.front_inset
	match l.front:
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


## The stairs linked floor to floor, each from its bottom room up: [[room, room, ...], ...].
func _chains() -> Array:
	var up := {}
	var below := {}
	for l: Dictionary in plan.links:
		var a := plan.room(l.a)
		var c := plan.room(l.b)
		var lower := a if int(a.floor) < int(c.floor) else c
		var upper := c if lower == a else a
		up[lower.id] = upper.id
		below[upper.id] = lower.id
	var out: Array = []
	for id: String in up:
		if below.has(id):
			continue
		var chain: Array = [plan.room(id)]
		while up.has((chain[-1] as Dictionary).id):
			chain.append(plan.room(up[(chain[-1] as Dictionary).id]))
		out.append(chain)
	return out


func _chain_bottom(r: Dictionary) -> Dictionary:
	var cur := r
	var moved := true
	while moved:
		moved = false
		for l: Dictionary in plan.links:
			var other := ""
			if l.a == cur.id:
				other = l.b
			elif l.b == cur.id:
				other = l.a
			if other != "" and int(plan.room(other).floor) < int(cur.floor):
				cur = plan.room(other)
				moved = true
				break
	return cur


func _links_up(r: Dictionary) -> bool:
	for l: Dictionary in plan.links:
		var other: String = l.b if l.a == r.id else (l.a if l.b == r.id else "")
		if other != "" and int(plan.room(other).floor) > int(r.floor):
			return true
	return false


## The switchback of a stair room's chain, inside its walls (those of the chain's bottom floor).
func layout_of(r: Dictionary) -> StairKit.Layout:
	var bottom := _chain_bottom(r)
	if _layouts.has(bottom.id):
		return _layouts[bottom.id]
	var rc := plan.rect_of(bottom)
	var f := int(bottom.floor)
	var tl := _half_t(f, 1, rc.position.x, rc.get_center().y)
	var tr := _half_t(f, 1, rc.end.x, rc.get_center().y)
	var tt := _half_t(f, 0, rc.position.y, rc.get_center().x)
	var tb := _half_t(f, 0, rc.end.y, rc.get_center().x)
	var inner := Rect2(rc.position.x + tl, rc.position.y + tt, rc.size.x - tl - tr, rc.size.y - tt - tb)
	var front := _stair_front(bottom)
	var l := StairKit.Layout.new(inner, front, H)
	l.front_inset = [tt, tb, tl, tr][front]
	_layouts[bottom.id] = l
	return l


## Half the thickness of the wall standing on a line at `s` along it.
func _half_t(f: int, axis: int, coord: float, s: float) -> float:
	match _wall_kind(f, axis, coord, s):
		1: return Config.PLAN_WALL * 0.5
		20, 21: return Config.PLAN_WALL_OUT * 0.5
		3: return 0.175
		4: return 0.15
	return 0.0


## The way up a stair from its lower room `id`: the front band, the first flight's middle, the
## landing, the second flight's middle, the upper band (world points, where the feet are).
func stair_path(id: String) -> Array:
	var r := plan.room(id)
	return layout_of(r).path(int(r.floor) * H)


## A stair from its bottom room up: the flights of every level (ramps underfoot, steps drawn),
## the landings, the unseen wall in the well and along the top band's edge, the cage's walls dressed.
func _cage(chain: Array) -> void:
	var bottom: Dictionary = chain[0]
	var l := layout_of(bottom)
	var outdoor := _outdoor(bottom)
	var look: Dictionary = finish.look_of(bottom)
	if outdoor: # a fire escape: steel posts and rails, no wall rail
		look = look.duplicate(true)
		look.stair.balustrade = { "kind": "posts", "colour": MeshKit.surf(Look.IRON, MeshKit.METAL), "rail": MeshKit.surf(Look.IRON, MeshKit.METAL), "rail_r": 0.024 }
		look.stair.erase("wall_rail")
	var sk := StairKit.new(b, glass, look)
	for k in chain.size() - 1:
		var y := int((chain[k] as Dictionary).floor) * H
		sk.flights(l, y, k == 0, k == chain.size() - 2)
		_ramp(l.at3(l.band, l.flight * 0.5, y), l.at3(l.band + l.run, l.flight * 0.5, y + H * 0.5), l.flight)
		_ramp(l.at3(l.band + l.run, l.width - l.flight * 0.5, y + H * 0.5), l.at3(l.band, l.width - l.flight * 0.5, y + H), l.flight)
		var lc := l.at3(l.band + l.run + l.landing * 0.5, l.width * 0.5, y + H * 0.5 - Config.PLAN_SLAB * 0.5)
		_collide(lc, Vector3(l.width, Config.PLAN_SLAB, l.landing) if l.along_z else Vector3(l.landing, Config.PLAN_SLAB, l.width))
		var wc := l.at3(l.band + l.run * 0.5, l.width * 0.5, y + H * 0.5)
		_collide(wc, Vector3(l.well - 0.04, H, l.run) if l.along_z else Vector3(l.run, H, l.well - 0.04))
	# the top band's edge over the void, from the wall to the well's far side
	var ytop := int((chain[-1] as Dictionary).floor) * H
	var span := l.width - l.flight
	var ec := l.at3(l.band + 0.05, span * 0.5, ytop + Config.STAIR_BALUSTRADE_BLOCK * 0.5)
	_collide(ec, Vector3(span, Config.STAIR_BALUSTRADE_BLOCK, 0.1) if l.along_z else Vector3(0.1, Config.STAIR_BALUSTRADE_BLOCK, span))
	if not outdoor:
		_cage_walls(chain, l, look)
		_cage_lamps(chain, l, look)


## Collision under a flight: a ramp from (x, y, z) `a` to `e`, `width` wide.
func _ramp(a: Vector3, e: Vector3, width: float) -> void:
	var flat := Vector2(e.x - a.x, e.z - a.z)
	var run := flat.length()
	var dir := flat / run
	var yaw := atan2(-dir.x, -dir.y)
	var slope := atan2(e.y - a.y, run)
	var basis := Basis(Vector3.UP, yaw) * Basis(Vector3.RIGHT, slope)
	var t := 0.2
	var mid := (a + e) * 0.5 - basis.y * (t * 0.5)
	_collide(mid, Vector3(width, t, sqrt(run * run + (e.y - a.y) * (e.y - a.y))), basis)


## The wall line one side of a cage stands on: [axis, coord] (which: a, b, front, back).
func _cage_edge(chain_bottom: Dictionary, l: StairKit.Layout, which: String) -> Array:
	var rc := plan.rect_of(chain_bottom)
	if l.along_z:
		match which:
			"a": return [1, rc.position.x]
			"b": return [1, rc.end.x]
			"front": return [0, rc.position.y if l.front == 0 else rc.end.y]
			_: return [0, rc.end.y if l.front == 0 else rc.position.y]
	match which:
		"a": return [0, rc.position.y]
		"b": return [0, rc.end.y]
		"front": return [1, rc.position.x if l.front == 2 else rc.end.x]
		_: return [1, rc.end.x if l.front == 2 else rc.position.x]


## A cage wall's inside face on floor `f`: u along it from the layout's corner, d into the cage.
func _cage_face(chain_bottom: Dictionary, l: StairKit.Layout, which: String, f: int) -> WallStack.Face:
	var al := l.dir_along()
	var ac := l.dir_across()
	var o: Vector3
	var a: Vector3
	var n: Vector3
	match which:
		"a":
			o = l.at3(0, 0, 0)
			a = al
			n = ac
		"b":
			o = l.at3(0, l.width, 0)
			a = al
			n = -ac
		"front":
			o = l.at3(0, 0, 0)
			a = ac
			n = al
		_:
			o = l.at3(l.length, 0, 0)
			a = ac
			n = -al
	var edge := _cage_edge(chain_bottom, l, which)
	var rc := plan.rect_of(chain_bottom)
	var s := rc.get_center().x if int(edge[0]) == 0 else rc.get_center().y
	var f0 := int(chain_bottom.floor)
	o += n * (_half_t(f, edge[0], edge[1], s) - _half_t(f0, edge[0], edge[1], s))
	return WallStack.Face.new(o, a, Vector3.UP, n)


## The openings cut in a cage wall on floor `f`, as Rect2 (u, y) on `face`.
func _cage_gaps(face: WallStack.Face, edge: Array, f: int, length: float) -> Array:
	var out: Array = []
	for g: Array in _gaps.get("%d|%d|%.2f" % [f, edge[0], edge[1]], []):
		var pa := Vector3(g[0], 0, edge[1]) if int(edge[0]) == 0 else Vector3(edge[1], 0, g[0])
		var pb := Vector3(g[1], 0, edge[1]) if int(edge[0]) == 0 else Vector3(edge[1], 0, g[1])
		var ua := (pa - face.o).dot(face.a)
		var ub := (pb - face.o).dot(face.a)
		var u0 := minf(ua, ub)
		var u1 := maxf(ua, ub)
		if u1 > -0.3 and u0 < length + 0.3:
			out.append(Rect2(u0, f * H + float(g[3]), u1 - u0, float(g[2]) - float(g[3])))
	return out


## A flight's line on a cage's side wall (what its skirting sits on): the band at `y`, up the
## flight a little under its nosings, the landing. `k` 1: flight 1 from the floor at `y`;
## 2: flight 2 of the level at `y`, coming back to the band at y + H.
func _flight_line(l: StairKit.Layout, y: float, k: int) -> PackedVector2Array:
	var drop := Config.STAIR_WALL_LINE
	var g := l.going
	var a := l.band
	var e := l.band + l.run
	var band_y := y if k == 1 else y + H
	var mid := y + H * 0.5
	return PackedVector2Array([Vector2(0, band_y), Vector2(a, band_y), Vector2(a + g, l.nosing(k, y, a + g) - drop),
		Vector2(e - g, l.nosing(k, y, e - g) - drop), Vector2(e + 0.1, mid), Vector2(l.length, mid)])


## A line as a ceiling for what is below it: dropped by the thickness of what it carries; past its
## own ends, the cage's top.
static func _as_ceiling(line: PackedVector2Array, length: float, top: float) -> PackedVector2Array:
	var out := WallStack.shift(line, -Config.STAIR_SOFFIT_DROP)
	if line[line.size() - 1].x < length - 0.02:
		out.append(Vector2(line[line.size() - 1].x + 0.01, top))
		out.append(Vector2(length, top))
	return out


## The cage's four walls dressed in the style's layers, every layer on the line of what you walk
## on along it: the bands, up the flights, the landings; each kept under whatever passes above.
func _cage_walls(chain: Array, l: StairKit.Layout, look: Dictionary) -> void:
	var bottom: Dictionary = chain[0]
	var m := chain.size() - 1
	var floors: Array = chain.map(func(r: Dictionary) -> int: return int(r.floor))
	var ys: Array = floors.map(func(f: int) -> float: return f * H)
	var top := (int(floors[-1]) + 1) * H - Config.PLAN_SLAB
	var lines := { "a": [], "b": [], "front": [], "back": [] } # each [line, floor]
	for k in m + 1:
		var y: float = ys[k]
		if k < m:
			lines.a.append([_flight_line(l, y, 1), floors[k]])
		else:
			lines.a.append([PackedVector2Array([Vector2(0, y), Vector2(l.band, y)]), floors[k]])
		if k == 0:
			lines.b.append([WallStack.flat(0, l.length, y), floors[k]])
		else:
			lines.b.append([_flight_line(l, ys[k - 1], 2), floors[k]])
		lines.front.append([WallStack.flat(0, l.width, y), floors[k]])
		if k == 0:
			lines.back.append([WallStack.flat(0, l.width, y), floors[k]])
		if k < m:
			lines.back.append([WallStack.flat(0, l.width, y + H * 0.5), floors[k]])
	var field: Dictionary = look.field
	for which: String in lines:
		var length := l.length if which == "a" or which == "b" else l.width
		var edge := _cage_edge(bottom, l, which)
		for f: int in floors: # the paint, floor by floor (each floor's wall may stand back differently)
			var face := _cage_face(bottom, l, which, f)
			var y0 := f * H
			b.pat(field.get("pattern", "none"))
			WallStack.sheet(b, face, WallStack.flat(0, length, y0), WallStack.flat(0, length, minf(y0 + H, top)),
				_cage_gaps(face, edge, f, length), Config.WALL_FIELD_D, field.colour, false)
			b.pat("none")
		var ls: Array = lines[which]
		for i in ls.size():
			var line: PackedVector2Array = ls[i][0]
			var f: int = ls[i][1]
			var ceiling := WallStack.flat(0, length, top)
			for j in range(i + 1, ls.size()):
				ceiling = WallStack.min_line(ceiling, _as_ceiling(ls[j][0], length, top))
			var face := _cage_face(bottom, l, which, f)
			WallStack.dress(b, face, line, WallStack.sub(ceiling, line[0].x, line[line.size() - 1].x), _cage_gaps(face, edge, f, length), look, false)
			dressed += 1


## A lamp under each band's slab and a long one hanging into the well from the top.
func _cage_lamps(chain: Array, l: StairKit.Layout, look: Dictionary) -> void:
	var top_room: Dictionary = chain[-1]
	var top := (int(top_room.floor) + 1) * H - Config.PLAN_SLAB
	var cage := Rect2(l.rect.position, l.rect.size)
	kit._paint(cage, top, look.ceiling.colour)
	for k in chain.size():
		var r: Dictionary = chain[k]
		var y := int(r.floor) * H
		if k < chain.size() - 1:
			var under := (int(r.floor) + 1) * H - Config.PLAN_SLAB
			var bc := l.point(l.band * 0.5, l.width * 0.5)
			kit._paint(_stair_band(chain[k + 1]), under, look.ceiling.colour)
			if kit.lamp(r.id, 0, Vector3(bc.x, under, bc.y), look, y):
				lights.append({ "at": Vector3(bc.x, under - 0.8, bc.y), "color": look.lamp.light, "energy": float(look.lamp.get("energy", 1.0)),
					"reach": Config.LAMP_REACH, "priority": 1.0 })
	var wc := l.point(l.band + l.run * 0.5, l.width * 0.5)
	if kit.lamp(top_room.id, 1, Vector3(wc.x, top, wc.y), look, int(top_room.floor) * H, 1.4):
		lights.append({ "at": Vector3(wc.x, top - 2.5, wc.y), "color": look.lamp.light, "energy": float(look.lamp.get("energy", 1.0)),
			"reach": Config.LAMP_REACH * 1.4, "priority": 2.0 })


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
	var step := Config.WALL_SEGMENT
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
	var gaps: Array = [] # [from, to, top, bottom] along the line, heights from the floor
	for o: Dictionary in plan.openings:
		if int(plan.room(o.a).floor) != f:
			continue
		var p := Vector2(float(o.at[0]), float(o.at[1]))
		var on := absf((p.y if axis == 0 else p.x) - coord) < 0.05
		var s := p.x if axis == 0 else p.y
		if on and s >= a - 0.01 and s <= e + 0.01:
			var w := _door_width(o)
			gaps.append([s - w * 0.5, s + w * 0.5, Config.PLAN_DOOR_H if float(o.width) < 3.0 else H, 0.0])
	match kind:
		1:
			_wall_pieces(axis, coord, a, e, y, H, Config.PLAN_WALL, Look.WALL_IN, gaps, f)
			_record(f, axis, coord, gaps)
			for side: float in [-1.0, 1.0]:
				_dress(f, axis, coord, a, e, side, Config.PLAN_WALL, gaps)
			_reveals(f, axis, coord, gaps, Config.PLAN_WALL)
		20, 21:
			var inside := -1.0 if kind == 20 else 1.0
			var spots := _window_spots(f, axis, coord, a, e, -inside, gaps)
			var all := gaps.duplicate()
			for w: Dictionary in spots:
				all.append([w.s - Config.PLAN_WINDOW_W * 0.5, w.s + Config.PLAN_WINDOW_W * 0.5,
					Config.PLAN_WINDOW_SILL + Config.PLAN_WINDOW_H, Config.PLAN_WINDOW_SILL])
			_wall_pieces(axis, coord, a, e, y, H, Config.PLAN_WALL_OUT, Look.PLASTER, all, f)
			_record(f, axis, coord, all)
			_dress(f, axis, coord, a, e, inside, Config.PLAN_WALL_OUT, all)
			for w: Dictionary in spots:
				_window(f, axis, coord, w.s, y, -inside, w.boarded)
			var top := f == plan.floors().size() - 2 or (f == 0 and _side(1, _probe(axis, coord, (a + e) * 0.5, -inside)) == NONE)
			_facade(f, axis, coord, a, e, -inside, Config.PLAN_WALL_OUT, all, top)
		3:
			_wall_pieces(axis, coord, a, e, y, Config.PLAN_COURT_WALL, 0.35, Look.PLASTER.darkened(0.15), gaps, f)
			_low_wall(f, axis, coord, a, e, Config.PLAN_COURT_WALL, 0.35, gaps)
			_gates(f, axis, coord, a, e)
		4:
			_wall_pieces(axis, coord, a, e, y, Config.PLAN_PARAPET, 0.3, Look.PLASTER, gaps, f)
			_low_wall(f, axis, coord, a, e, Config.PLAN_PARAPET, 0.3, gaps)
		5:
			for span: Array in _between(a, e, gaps):
				_rail(axis, coord, span[0], span[1], y)
				_unseen(axis, coord, span[0], span[1], y, 1.1, f)
		6:
			_unseen(axis, coord, a, e, y, 6.0, f) # the street's ends: barricades stand in front (HospitalMap)


func _record(f: int, axis: int, coord: float, gaps: Array) -> void:
	var key := "%d|%d|%.2f" % [f, axis, coord]
	if not _gaps.has(key):
		_gaps[key] = []
	(_gaps[key] as Array).append_array(gaps)


func _probe(axis: int, coord: float, s: float, side: float) -> Vector2:
	return Vector2(s, coord + side * 0.3) if axis == 0 else Vector2(coord + side * 0.3, s)


## A wall line's face on `side` (+1: toward +z or +x), for a wall `t` thick: u is x or z.
static func _face(axis: int, coord: float, side: float, t: float) -> WallStack.Face:
	if axis == 0:
		return WallStack.Face.new(Vector3(0, 0, coord + side * t * 0.5), Vector3.RIGHT, Vector3.UP, Vector3(0, 0, side))
	return WallStack.Face.new(Vector3(coord + side * t * 0.5, 0, 0), Vector3.BACK, Vector3.UP, Vector3(side, 0, 0))


## Dress the face on `side` of a wall run, room by room, each in its own style's layers (stair
## cages are dressed with their flights, by `_cage_walls`).
func _dress(f: int, axis: int, coord: float, a: float, e: float, side: float, t: float, gaps: Array) -> void:
	var y := f * H
	var step := Config.WALL_SEGMENT
	var runs: Array = [] # [room id, from, to]
	var s := a
	while s < e - 0.01:
		var r := _room_at(f, _probe(axis, coord, minf(s + step * 0.5, (s + e) * 0.5), side))
		var id: String = r.id if _indoor(r) and r.kind != "stair" else ""
		if runs.is_empty() or runs[-1][0] != id:
			runs.append([id, s, minf(s + step, e)])
		else:
			runs[-1][2] = minf(s + step, e)
		s += step
	var face := _face(axis, coord, side, t)
	for run: Array in runs:
		if run[0] == "":
			continue
		var r := plan.room(run[0])
		var look := finish.look_of(r)
		var u0: float = run[1]
		var u1: float = run[2]
		var cy := FinishKit.ceiling_y(look, y, H)
		var rects: Array = []
		for g: Array in gaps:
			if float(g[1]) > u0 and float(g[0]) < u1:
				rects.append(Rect2(float(g[0]), y + float(g[3]), float(g[1]) - float(g[0]), float(g[2]) - float(g[3])))
		WallStack.dress(b, face, WallStack.flat(u0, u1, y), WallStack.flat(u0, u1, cy), rects, look)
		dressed += 1
		_ruin_face(face, u0, u1, y, cy, look, rects, "%d|%d|%.2f|%.1f|%d" % [f, axis, coord, u0, int(side)])


## What the condition does to a face: plaster knocked off above the wainscot, blood thrown on it.
func _ruin_face(face: WallStack.Face, u0: float, u1: float, y: float, cy: float, look: Dictionary, gaps: Array, key: String) -> void:
	if u1 - u0 < 1.8:
		return
	var high := 0.0 # the top of the wall's sheets (tiles, panels, wainscot)
	for layer: Dictionary in look.walls:
		if layer.layer == "panel" or layer.layer == "raised":
			high = maxf(high, float(layer.get("to", 0.0)))
	var clear := func(u: float, h: float) -> bool:
		return not gaps.any(func(g: Rect2) -> bool: return u > g.position.x - 0.8 and u < g.end.x + 0.8 and h > g.position.y - 0.6 and h < g.end.y + 0.6)
	if cond.has_hole(key):
		var u := lerpf(u0 + 0.8, u1 - 0.8, cond.roll("hu|" + key))
		var h := lerpf(y + high + 0.5, cy - 0.5, cond.roll("hy|" + key))
		if h > y + high + 0.4 and clear.call(u, h):
			cond.hole(b, face, u, h, y, key, look.field.colour)
			ruin.holes += 1
	if cond.roll("wb|" + key) < float(cond.c.stains) * 0.35:
		var u := lerpf(u0 + 0.5, u1 - 0.5, cond.roll("wu|" + key))
		var h := y + 0.8 + 0.7 * cond.roll("wy|" + key)
		var d := Config.WALL_FIELD_D
		for layer: Dictionary in look.walls:
			if layer.layer == "panel" and h - y >= float(layer.get("from", 0.0)) and h - y <= float(layer.get("to", 0.0)):
				d = maxf(d, float(layer.get("d", 0.01)))
			if layer.layer == "raised" and h - y <= float(layer.get("to", 0.0)):
				d = maxf(d, 0.02)
		if clear.call(u, h):
			cond.wall_blood(b, face, u, h, d + 0.0015, key)
			ruin.stains += 1


## A doorway's reveals lined in each side's paint, and its head.
func _reveals(f: int, axis: int, coord: float, gaps: Array, t: float) -> void:
	var y := f * H
	for g: Array in gaps:
		var a := float(g[0])
		var e := float(g[1])
		var top := y + float(g[2])
		for side: float in [-1.0, 1.0]:
			var r := _room_at(f, _probe(axis, coord, (a + e) * 0.5, side))
			if not _indoor(r):
				continue
			var col: Color = finish.look_of(r).field.colour
			var across := func(s: float, h: float, d: float) -> Vector3:
				return Vector3(s, h, coord + d) if axis == 0 else Vector3(coord + d, h, s)
			var along := Vector3.RIGHT if axis == 0 else Vector3.BACK
			var d1 := side * t * 0.5
			for end: Array in [[a + 0.003, 1.0], [e - 0.003, -1.0]]:
				var s := float(end[0])
				b._quad(across.call(s, y, 0.0), across.call(s, y, d1), across.call(s, top, d1), across.call(s, top, 0.0), along * float(end[1]), col)
			if top < y + H - 0.01:
				b._quad(across.call(a, top - 0.003, 0.0), across.call(e, top - 0.003, 0.0), across.call(e, top - 0.003, d1),
					across.call(a, top - 0.003, d1), Vector3.DOWN, col)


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


## Wall boxes along [a, e] with the gaps cut out, a lintel over each gap lower than the wall, a
## sill wall under each gap that starts above the floor (a window).
func _wall_pieces(axis: int, coord: float, a: float, e: float, y: float, h: float, t: float, colour: Color,
		gaps: Array, f: int) -> void:
	var cuts: Array = []
	for g: Array in gaps:
		cuts.append(g)
	cuts.sort_custom(func(p: Array, q: Array) -> bool: return p[0] < q[0])
	var at := a
	for g: Array in cuts:
		_piece(axis, coord, at, maxf(at, float(g[0])), y, h, t, colour, f)
		var ga := maxf(a, float(g[0]))
		var ge := minf(e, float(g[1]))
		if float(g[2]) < h:
			_piece(axis, coord, ga, ge, y + float(g[2]), h - float(g[2]), t, colour, f, false)
		if g.size() > 3 and float(g[3]) > 0.0:
			_piece(axis, coord, ga, ge, y, float(g[3]), t, colour, f)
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


## Where windows go along an outer wall: every PLAN_WINDOW_EVERY, clear of doors, none onto a house
## and none behind a stair's landing; boarded where the plan has zombies come in.
func _window_spots(f: int, axis: int, coord: float, a: float, e: float, out: float, gaps: Array) -> Array:
	var spots: Array = []
	if _side(f, _probe(axis, coord, (a + e) * 0.5, out)) == MASS:
		return spots
	var inside := _room_at(f, _probe(axis, coord, (a + e) * 0.5, -out))
	if inside.get("kind", "") == "stair" and _links_up(inside):
		return spots
	var every := Config.PLAN_WINDOW_EVERY
	var n := floori((e - a) / every)
	if n < 1:
		return spots
	var start := a + ((e - a) - (n - 1) * every) * 0.5
	for i in n:
		var s := start + i * every
		if gaps.any(func(g: Array) -> bool: return s > float(g[0]) - 1.0 and s < float(g[1]) + 1.0):
			continue
		var boarded := plan.spawns.any(func(k: Dictionary) -> bool:
			return int(plan.room(k.room).floor) == f and Vector2(float(k.at[0]), float(k.at[1])).distance_to(
				Vector2(s, coord) if axis == 0 else Vector2(coord, s)) < every * 0.5)
		spots.append({ "s": s, "boarded": boarded })
	return spots


## A window through an outer wall: the pane (seen through), its frame in the inside room's style,
## the reveal lined and a sill board inside, a stone sill and lintel outside; planks across it
## where zombies come in.
func _window(f: int, axis: int, coord: float, s: float, y: float, out: float, boarded: bool) -> void:
	var w := Config.PLAN_WINDOW_W
	var h := Config.PLAN_WINDOW_H
	var sill := y + Config.PLAN_WINDOW_SILL
	var t := Config.PLAN_WALL_OUT
	var p := func(along: float, up: float, across: float) -> Vector3:
		return Vector3(s + along, up, coord + across) if axis == 0 else Vector3(coord + across, up, s + along)
	var sz := func(along: float, up: float, across: float) -> Vector3:
		return Vector3(along, up, across) if axis == 0 else Vector3(across, up, along)
	var room := _room_at(f, _probe(axis, coord, s, -out))
	var look: Dictionary = finish.look_of(room) if _indoor(room) else {}
	var wl: Dictionary = look.get("window", { "kind": "steel_grid", "cols": 2, "rows": 2, "colour": Look.FRAME, "sill": Look.STONE, "reveal": Look.WALL_IN })
	var plane := out * (t * 0.5 - 0.1) # the glass: 10 cm in from the outside face
	var inner := -out * t * 0.5
	var normal := Vector3(0, 0, out) if axis == 0 else Vector3(out, 0, 0)
	var along := Vector3.RIGHT if axis == 0 else Vector3.BACK
	# the pane, seen from both sides, and what stops anyone going through it
	var pane := Color("63747a").srgb_to_linear()
	var c0: Vector3 = p.call(-w * 0.5, sill, plane)
	var c1: Vector3 = p.call(w * 0.5, sill, plane)
	var c2: Vector3 = p.call(w * 0.5, sill + h, plane)
	var c3: Vector3 = p.call(-w * 0.5, sill + h, plane)
	glass._quad(c0, c1, c2, c3, normal, pane)
	glass._quad(c0, c3, c2, c1, -normal, pane)
	_collide(p.call(0, sill + h * 0.5, plane), sz.call(w, h, 0.06))
	# outside: a stone sill and a lintel
	var fc: Dictionary = finish.building_look().facade
	b.rbox(sz.call(w + 0.3, 0.07, 0.16), p.call(0, sill - 0.035, out * (t * 0.5 + 0.05)), fc.get("sill", Look.STONE), 0.012)
	_frame(wl, p, sz, w, h, sill, plane)
	# inside: the reveal lined from the glass to the room, a sill board
	var rev: Color = wl.reveal
	var lining_in := inner - out * 0.002
	for end: Array in [[-w * 0.5 + 0.003, 1.0], [w * 0.5 - 0.003, -1.0]]:
		var u := float(end[0])
		b._quad(p.call(u, sill, plane), p.call(u, sill + h, plane), p.call(u, sill + h, lining_in), p.call(u, sill, lining_in), along * float(end[1]), rev)
	b._quad(p.call(-w * 0.5, sill + h - 0.003, plane), p.call(w * 0.5, sill + h - 0.003, plane), p.call(w * 0.5, sill + h - 0.003, lining_in),
		p.call(-w * 0.5, sill + h - 0.003, lining_in), Vector3.DOWN, rev)
	var depth := absf(inner - plane) + 0.05
	b.rbox(sz.call(w + 0.12, 0.035, depth), p.call(0, sill - 0.0175 + 0.004, (plane + inner) * 0.5 - out * 0.025), wl.sill, 0.008)
	if boarded: # planks nailed across, inside and out
		for k in 3:
			var up := sill + h * (0.2 + 0.3 * k)
			var tilt := Basis(Vector3.BACK if axis == 0 else Vector3.RIGHT, _rng.randf_range(-0.12, 0.12))
			b.box(sz.call(w + 0.3, 0.16, 0.04), p.call(0, up, out * (t * 0.5 + 0.05)), Look.WOOD, tilt)
			b.box(sz.call(w + 0.3, 0.16, 0.04), p.call(0, up, -out * (t * 0.5 + 0.05)), Look.WOOD, tilt)


## A window's frame in the glass's plane: steel glazing bars on a grid, a heavy aluminium frame,
## or wooden sashes with their meeting rail.
func _frame(wl: Dictionary, p: Callable, sz: Callable, w: float, h: float, sill: float, plane: float) -> void:
	var kind: String = wl.get("kind", "steel_grid")
	var col: Color = MeshKit.surf(wl.colour, MeshKit.METAL if kind != "sash" else MeshKit.PAINT)
	var pw := 0.045
	var bw := 0.018
	var depth := 0.045
	match kind:
		"alu":
			pw = 0.07
			bw = 0.06
			depth = 0.075
		"sash":
			pw = 0.07
			bw = 0.022
			depth = 0.06
	# the outer frame
	b.rbox(sz.call(w, pw, depth), p.call(0, sill + pw * 0.5, plane), col, 0.006)
	b.rbox(sz.call(w, pw, depth), p.call(0, sill + h - pw * 0.5, plane), col, 0.006)
	for side: float in [-1.0, 1.0]:
		b.rbox(sz.call(pw, h, depth), p.call(side * (w * 0.5 - pw * 0.5), sill + h * 0.5, plane), col, 0.006)
	var cols := int(wl.get("cols", 2))
	var rows := int(wl.get("rows", 2))
	if kind == "sash": # two sashes, the meeting rail at half height
		b.rbox(sz.call(w, 0.05, depth + 0.02), p.call(0, sill + h * 0.5, plane), col, 0.006)
	for i in range(1, cols):
		var u := -w * 0.5 + pw + (w - 2.0 * pw) * i / cols
		b.rbox(sz.call(bw, h - 2.0 * pw, depth * 0.8), p.call(u, sill + h * 0.5, plane), col, 0.003)
	for j in range(1, rows):
		var v := sill + pw + (h - 2.0 * pw) * j / rows
		b.rbox(sz.call(w - 2.0 * pw, bw, depth * 0.8), p.call(0, v, plane), col, 0.003)


## An outer wall's outside face on floor `f`, in the building's facade: its render (or brick),
## a plinth at the foot of the ground floor, a band at every floor above, the cornice under the
## roof line (`top`), a surround round every window.
func _facade(f: int, axis: int, coord: float, a: float, e: float, out: float, t: float, gaps: Array, top: bool) -> void:
	var fc: Dictionary = finish.building_look().facade
	var y := f * H
	var face := _face(axis, coord, out, t)
	var rects := _rects(gaps, y, a, e)
	WallStack.dress(b, face, WallStack.flat(a, e, y), WallStack.flat(a, e, y + H), rects, _facade_look(fc, f == 0, f > 0, top))
	dressed += 1
	if fc.has("surround"):
		var prof := WallStack.profile(String(fc.surround.profile))
		for r: Rect2 in rects:
			if r.position.y > y + 0.05:
				WallStack.surround(b, face, r, prof, fc.surround.colour)


## The layers of a storey of facade: a plinth at the foot, a band at the floor line, the cornice at the top.
static func _facade_look(fc: Dictionary, plinth: bool, band: bool, cornice: bool) -> Dictionary:
	var layers := []
	if plinth and fc.has("plinth"):
		var pl: Dictionary = fc.plinth
		layers.append({ "layer": "panel", "from": 0.0, "to": float(pl.h), "d": float(pl.get("d", 0.04)), "pattern": pl.get("pattern", "none"),
			"colour": pl.colour })
	if band and fc.has("band"):
		layers.append({ "layer": "moulding", "at": 0.0, "profile": fc.band.profile, "colour": fc.band.colour })
	if cornice and fc.has("cornice"):
		layers.append({ "layer": "moulding", "at_top": 0.0, "profile": fc.cornice.profile, "colour": fc.cornice.colour })
	return { "field": fc.field, "walls": layers, "doorway": { "architrave": "none" } }


## The openings of a wall line between a and e, as Rect2 (u, y) over the floor at `y`.
static func _rects(gaps: Array, y: float, a: float, e: float) -> Array:
	var rects: Array = []
	for g: Array in gaps:
		if float(g[1]) > a and float(g[0]) < e:
			var bottom := float(g[3]) if g.size() > 3 else 0.0
			rects.append(Rect2(float(g[0]), y + bottom, float(g[1]) - float(g[0]), float(g[2]) - bottom))
	return rects


## A parapet or the court's wall: rendered on the sides people see (with a plinth outside), a
## coping along its top.
func _low_wall(f: int, axis: int, coord: float, a: float, e: float, h: float, t: float, gaps: Array) -> void:
	var fc: Dictionary = finish.building_look().facade
	var y := f * H
	var court := h > Config.PLAN_PARAPET + 0.5
	for side: float in [-1.0, 1.0]:
		var k := _side(f, _probe(axis, coord, (a + e) * 0.5, side))
		if k == NONE and court:
			continue # the court wall's far side is out of the map
		var face := _face(axis, coord, side, t)
		WallStack.dress(b, face, WallStack.flat(a, e, y), WallStack.flat(a, e, y + h), _rects(gaps, y, a, e),
			_facade_look(fc, court or k == NONE, false, false))
	for span: Array in _between(a, e, gaps):
		var len := float(span[1]) - float(span[0])
		var mid := (float(span[0]) + float(span[1])) * 0.5
		var c := Vector3(mid, y + h + 0.04, coord) if axis == 0 else Vector3(coord, y + h + 0.04, mid)
		b.rbox(Vector3(len + 0.06, 0.08, t + 0.12) if axis == 0 else Vector3(t + 0.12, 0.08, len + 0.06), c, fc.get("coping", Look.STONE), 0.015)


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
	var look := finish.house_look(String(m.name) + str(rc.position))
	b.box(size, c, WallStack.surface(look.facade.field))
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
		_front(m, axis, coord, a, e, out, f0, f1, look)


## A house's front in its own style, storey by storey: render or brick, a plinth, a band at each
## floor, the cornice under its parapet, windows with surrounds, sills and shutters (some shut, one
## hanging open), a lit one here and there; none on a shop's ground floor (its shopfront stands there).
func _front(m: Dictionary, axis: int, coord: float, a: float, e: float, out: float, f0: int, f1: int, look: Dictionary) -> void:
	var fc: Dictionary = look.facade
	var p := func(along: float, up: float, across: float) -> Vector3:
		return Vector3(along, up, coord + out * across) if axis == 0 else Vector3(coord + out * across, up, along)
	var sz := func(along: float, up: float, across: float) -> Vector3:
		return Vector3(along, up, across) if axis == 0 else Vector3(across, up, along)
	var face := _face(axis, coord, out, 0.0)
	var every := Config.PLAN_WINDOW_EVERY
	var n := floori((e - a - 1.0) / every)
	var start := a + ((e - a) - (n - 1) * every) * 0.5
	var w := Config.PLAN_WINDOW_W
	var h := Config.PLAN_WINDOW_H
	var top := f1 * H + (0.6 if m.get("style", "") == "house" else 0.0)
	var glass_c := MeshKit.surf(fc.get("glass", Look.GLASS), MeshKit.GLASS)
	var sh := MeshKit.surf(fc.get("shutter", Look.SHUTTER), MeshKit.PAINT)
	for f in range(f0, f1):
		var y := f * H
		var gaps: Array = []
		if n >= 1 and not (f == 0 and m.get("shop", false)):
			for i in n:
				var s := start + i * every
				gaps.append([s - w * 0.5, s + w * 0.5, Config.PLAN_WINDOW_SILL + h, Config.PLAN_WINDOW_SILL])
		var rects := _rects(gaps, y, a, e)
		WallStack.dress(b, face, WallStack.flat(a, e, y), WallStack.flat(a, e, y + H), rects, _facade_look(fc, f == f0 and f0 == 0, f > f0, f == f1 - 1))
		for r: Rect2 in rects:
			var s := r.get_center().x
			var sill := r.position.y
			var lit := _rng.randf() < 0.07
			(glow if lit else b)._quad(face.p(r.position.x, r.position.y, 0.002), face.p(r.end.x, r.position.y, 0.002),
				face.p(r.end.x, r.end.y, 0.002), face.p(r.position.x, r.end.y, 0.002), face.n, Look.WINDOW_LIT if lit else glass_c)
			if fc.has("surround"):
				WallStack.surround(b, face, r, WallStack.profile(String(fc.surround.profile)), fc.surround.colour)
			b.rbox(sz.call(w + 0.3, 0.07, 0.14), p.call(s, sill - 0.035, 0.07), fc.get("sill", Look.STONE), 0.012)
			var shut := _rng.randf()
			if shut < 0.55: # shutters: both shut, or one hanging open
				var leaf := w * 0.5
				b.rbox(sz.call(leaf, h, 0.04), p.call(s - leaf * 0.5, sill + h * 0.5, 0.05), sh, 0.006)
				if shut < 0.4:
					b.rbox(sz.call(leaf, h, 0.04), p.call(s + leaf * 0.5, sill + h * 0.5, 0.05), sh, 0.006)
				else:
					b.rbox(sz.call(0.04, h, leaf), p.call(s + w * 0.5 + 0.18, sill + h * 0.5, leaf * 0.5 + 0.04), sh, 0.006)
	if top > f1 * H + 0.01: # the parapet over the cornice, and its coping
		var ff: Dictionary = fc.field
		b.pat(ff.get("pattern", "none"))
		WallStack.sheet(b, face, WallStack.flat(a, e, f1 * H), WallStack.flat(a, e, top), [], Config.WALL_FIELD_D, WallStack.surface(ff), false)
		b.pat("none")
		b.rbox(sz.call(e - a + 0.1, 0.07, 0.3), p.call((a + e) * 0.5, top + 0.035, 0.1), fc.get("sill", Look.STONE), 0.012)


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
