class_name HospitalMap
extends GameMap
## The hospital mission's own map (S325): Hôpital Saint-Lazare built at true size from its plan
## (scripts/world/plans/hospital.json, MapPlan) by PlanBuilder, the rue de l'Hôpital in front of
## it and the houses round it; dressed with the element library (gurneys in the wards, counters,
## shelving, the genset in the court, lamps and barricades in the street, the helipad on the roof).
## Minimal and dark: night, few lamps, low values. The doors between sections are library doors a
## player opens (PropPart) until points buy them (S324). Zombies find their way on one grid per
## floor and up the stairs by each stair's own path.

const PLAN := "hospital"
const PAD_AT := Vector3(21.0, 0.0, 10.0)   ## the helipad's middle on the roof (y: the roof)
const DOOR_IID := 100                      ## the doors to buy take iids from here, in the plan's order

var plan: MapPlan
var builder: PlanBuilder
var navs: Array = []
var build_ms := 0
var set_props: Array = []
var pad := Vector3.ZERO          ## where the helicopter sets down (the helipad's deck)
var _stairs: Array = []          ## [{ lower, upper, path: [Vector3] }]
var _b: MeshKit.Builder          ## GDScript props (cars, the canopy) beside the builder's own


func _init() -> void:
	var t0 := Time.get_ticks_msec()
	name = "hospital"
	outdoor = true
	all_weapons = false
	nav_refresh = 0.3
	plan = MapPlan.load_plan(PLAN)
	root = Node3D.new()
	root.name = "Hospital"
	builder = PlanBuilder.new(plan)
	builder.build()
	navs = builder.navs
	_b = builder.b
	root.add_child(builder.body)
	for l: Dictionary in plan.links:
		_stairs.append({ "lower": l.a, "upper": l.b, "path": builder.stair_path(l.a) })
	_entrance()
	_street()
	_furnish()
	_doors()
	var y_roof := 2.0 * plan.floor_height
	pad = PAD_AT + Vector3(0, y_roof + HospitalSet.PAD_UP, 0)
	set_props.append({ "name": "helipad", "at": PAD_AT + Vector3(0, y_roof + HospitalSet.PAD_UP, 0), "yaw": PI * 0.5 })
	var holder := Node3D.new()
	holder.name = "Buildings"
	root.add_child(holder)
	for tile: MeshInstance3D in MeshKit.tiles(builder.b.instance(null, true), Config.AREA_TILE * 0.5):
		holder.add_child(tile)
	root.add_child(builder.glow.instance(MeshKit.emissive(Color("ffe2b8"), 2.2), false))
	_lights()
	use_data(_mission_data())
	build_ms = Time.get_ticks_msec() - t0


# --- GameMap ------------------------------------------------------------------------------

func player_spawn() -> Vector3:
	return spawns[0].at if not spawns.is_empty() else Vector3(6, 0.1, -6)


func floor_of(y: float) -> int:
	return builder.floor_of(y)


func ground_y(p: Vector3) -> float:
	return floor_of(p.y) * plan.floor_height


func is_walkable(p: Vector3) -> bool:
	return data.in_bounds(p) and not (navs[floor_of(p.y)] as NavGrid).is_blocked(p)


func is_direct(from: Vector3, to: Vector3) -> bool:
	return floor_of(from.y) == floor_of(to.y) and (navs[floor_of(from.y)] as NavGrid).is_direct(from, to)


## On one floor its grid; between floors the nearest stair that goes the right way, then up (or
## down) the stair's own path, a point at a time.
func nav_target(from: Vector3, to: Vector3, lane := 0.0) -> Vector3:
	var on_stair := _stair_under(from)
	var ff := floor_of(from.y)
	var ft := floor_of(to.y)
	if not on_stair.is_empty():
		var path: Array = on_stair.path
		var going_up := to.y > from.y + 0.5
		var going_down := to.y < from.y - 0.5
		if going_up or going_down:
			var order := path if going_up else path.duplicate()
			if going_down:
				order.reverse()
			for p: Vector3 in order:
				if (going_up and p.y > from.y + 0.3) or (going_down and p.y < from.y - 0.3):
					return p
	if ff == ft:
		var p := (navs[ff] as NavGrid).nav_target(from, to, lane)
		p.y = ff * plan.floor_height
		return p
	var best: Dictionary = {}
	var best_d := INF
	for s: Dictionary in _stairs:
		var low := int(plan.room(s.lower).floor)
		if (ft > ff and low == ff) or (ft < ff and low == ff - 1):
			var entry: Vector3 = (s.path as Array)[0] if ft > ff else (s.path as Array)[-1]
			var d := Vector2(entry.x - from.x, entry.z - from.z).length()
			if d < best_d:
				best_d = d
				best = s
	if best.is_empty():
		return to
	var path: Array = best.path
	var entry: Vector3 = path[0] if ft > ff else path[-1]
	if best_d < 1.0:
		return path[1] if ft > ff else path[-2]
	var p := (navs[ff] as NavGrid).nav_target(from, entry, lane)
	p.y = ff * plan.floor_height
	return p


func _stair_under(p: Vector3) -> Dictionary:
	for s: Dictionary in _stairs:
		var r := plan.room(s.lower)
		var y0 := int(r.floor) * plan.floor_height
		if plan.rect_of(r).has_point(Vector2(p.x, p.z)) and p.y > y0 + 0.4 and p.y < y0 + plan.floor_height - 0.4:
			return s
	return {}


## A placed element stands here: its cells close on its own floor.
func close_cells(center: Vector3, size: Vector3, basis: Basis) -> void:
	var f := floor_of(center.y - (Config.PROP_BLOCK_LOW + Config.PROP_BLOCK_HIGH) * 0.5)
	(navs[f] as NavGrid).block_rect(Vector2(center.x, center.z), Vector2(size.x, size.z) * 0.5, basis.get_euler().y, Config.PLAN_NAV_MARGIN)


func use_data(dict: Dictionary) -> void:
	dict = dict.duplicate()
	var props: Array = (dict.get("props", []) as Array).duplicate()
	props.append_array(set_props)
	dict.props = props
	super.use_data(dict)


func stair_path(lower: String) -> Array:
	return builder.stair_path(lower)


func route_to(zone_id: String) -> Array:
	return []


# --- The mission ---------------------------------------------------------------------------

func _mission_data() -> Dictionary:
	var spawns_at := []
	for row in 2: # two rows of four in the corridor behind the hall, facing it
		for i in 4:
			spawns_at.append({ "at": Vector3(1.5 + i * 2.6, 0.1, 9.4 + row * 1.2), "yaw": 0.0 })
	var closets := []
	for i in plan.spawns.size():
		var k: Dictionary = plan.spawns[i]
		if k.section != plan.start:
			continue # the other sections wake when their doors are bought (S324)
		closets.append({ "id": "%s%d" % [k.section, i], "at": _inside(k), "radius": 0.8 })
	var ids: Array = closets.map(func(c: Dictionary) -> String: return c.id)
	var roof := plan.rect_of(plan.room("roof"))
	var y2 := 2.0 * plan.floor_height
	return {
		"name": "hospital",
		"sky": "night",
		"bounds": [builder.lo, Vector2(builder.hi.x, builder.lo.y), builder.hi, Vector2(builder.lo.x, builder.hi.y)],
		"player_spawns": spawns_at,
		"zombie_closets": closets,
		"zones": [
			{ "id": "urgences", "kind": "trigger", "box": [Vector3(21, 1.5, -5), Vector3(56, 3.0, 22)] },
			{ "id": "roof", "kind": "extraction", "box": [Vector3(roof.get_center().x, y2 + 2.5, roof.get_center().y), Vector3(roof.size.x, 5.0, roof.size.y)] },
		],
		"heli": { "at": pad + Vector3(0, 0.72, 0), "yaw": 0.0, "floor": pad.y + 0.02 },
		"objectives": [
			{ "id": "hold", "kind": "survive", "zone": "urgences", "text": "Hold the forecourt until the helicopter comes", "heli": 90.0,
				"waves": [
					{ "size": 8, "types": { "walker": 0.8, "runner": 0.2 }, "closets": ids },
					{ "size": 12, "gap": 12.0, "types": { "walker": 0.6, "runner": 0.35, "leaper": 0.05 }, "closets": ids },
					{ "size": 16, "gap": 12.0, "types": { "walker": 0.5, "runner": 0.4, "leaper": 0.1 }, "closets": ids },
				] },
			{ "id": "board", "kind": "extract", "zone": "roof", "seconds": 5.0, "text": "Through the hospital, up to the roof: board the helicopter" },
		],
	}


## A spawn a metre into its room from the wall it is on, on its floor.
func _inside(k: Dictionary) -> Vector3:
	var r := plan.room(k.room)
	var c := plan.rect_of(r).get_center()
	var p := Vector2(float(k.at[0]), float(k.at[1]))
	var into := (c - p)
	into = Vector2(signf(into.x) if absf(p.x - plan.rect_of(r).position.x) < 0.05 or absf(p.x - plan.rect_of(r).end.x) < 0.05 else 0.0,
		signf(into.y) if absf(p.y - plan.rect_of(r).position.y) < 0.05 or absf(p.y - plan.rect_of(r).end.y) < 0.05 else 0.0)
	var y := int(r.floor) * plan.floor_height
	var q := (navs[int(r.floor)] as NavGrid).nearest_free(Vector3(p.x + into.x, y, p.y + into.y) + Vector3(into.x, 0, into.y) * (3.5 if r.kind == "yard" else 0.0))
	return Vector3(q.x, y + 0.1, q.z)


# --- The doors to buy -------------------------------------------------------------------------

## A library door in every opening with a price, opened by a right-click (PropPart) for now.
func _doors() -> void:
	var iid := DOOR_IID
	for i: int in plan.bought_doors():
		var o: Dictionary = plan.openings[i]
		var elem := PlanBuilder.door_element(o)
		var a := plan.rect_of(plan.room(o.a))
		var at := Vector2(float(o.at[0]), float(o.at[1]))
		var along_x := absf(at.y - a.position.y) < 0.05 or absf(at.y - a.end.y) < 0.05
		var y := int(plan.room(o.a).floor) * plan.floor_height
		var leaves: Variant = ["leaf_l", "leaf_r"] if elem == "door_double" else "leaf"
		set_props.append({ "name": elem, "at": Vector3(at.x, y, at.y), "yaw": 0.0 if along_x else PI * 0.5,
			"state": "abandoned", "use": leaves, "iid": iid })
		iid += 1


# --- Outside: the entrance, the street ----------------------------------------------------------

## The emergency entrance: a canopy on posts over the sliding doors, URGENCES lit red, the name on the front.
func _entrance() -> void:
	var c := Vector3(6.0, 3.3, -2.2)
	_b.box(Vector3(10.0, 0.3, 4.6), c, PlanBuilder.Look.STONE)
	_b.box(Vector3(10.2, 0.12, 4.8), c + Vector3(0, 0.2, 0), PlanBuilder.Look.PLINTH)
	for x: float in [1.4, 10.6]:
		_b.box(Vector3(0.22, 3.2, 0.22), Vector3(x, 1.6, -4.2), PlanBuilder.Look.IRON)
		_collide(Vector3(x, 1.6, -4.2), Vector3(0.22, 3.2, 0.22))
	_label("URGENCES", Vector3(6.0, 3.32, -4.52), 64, Color("ff3b2a"))
	_label("HÔPITAL SAINT-LAZARE", Vector3(24.0, 6.6, -0.24), 72, Color("c9c2b2"), false)


## The rue de l'Hôpital: lamps down both pavements, bollards along the forecourt, a few cars left
## where they stopped, an ambulance in the bay, the street shut at both ends by barricades.
func _street() -> void:
	var street := plan.rect_of(plan.room("street"))
	var rng := RandomNumberGenerator.new()
	rng.seed = 18600512
	for x in range(int(street.position.x) + 6, int(street.end.x) - 4, 16):
		set_props.append({ "name": "lamp_post", "at": Vector3(x, 0.15, street.end.y - 0.6), "yaw": PI, "state": "abandoned" })
		set_props.append({ "name": "lamp_post", "at": Vector3(x + 8, 0.15, street.position.y + 0.6), "yaw": 0.0, "state": "abandoned" })
	for x in range(-4, 47, 3):
		if absf(x - 6.0) > 6.0 and absf(x - 30.0) > 5.0: # the bay's two ways in stay open
			set_props.append({ "name": "bollard", "at": Vector3(x, 0.15, street.end.y + 0.25), "state": "abandoned" })
	set_props.append({ "name": "bin_hoop", "at": Vector3(-2, 0.15, street.end.y - 1.2), "state": "abandoned" })
	set_props.append({ "name": "bench_double", "at": Vector3(38, 0.15, street.end.y - 1.4), "yaw": PI, "state": "abandoned" })
	for end: float in [street.position.x + 1.5, street.end.x - 1.5]: # barricades across each end
		for k in 6:
			set_props.append({ "name": "barrier_concrete" if k % 3 != 1 else "water_barrier",
				"at": Vector3(end + rng.randf_range(-0.3, 0.3), 0.0, street.position.y + 1.2 + k * 2.0),
				"yaw": PI * 0.5 + rng.randf_range(-0.1, 0.1), "state": "damaged" })
		set_props.append({ "name": "works_barrier", "at": Vector3(end + (2.5 if end < 0 else -2.5), 0.0, street.get_center().y), "yaw": PI * 0.5, "state": "abandoned" })
	for c: Array in [[-18.0, -20.5, 0.15], [42.0, -22.0, PI - 0.3], [60.0, -18.0, 0.4]]:
		var t := Transform3D(Basis(Vector3.UP, c[2]), Vector3(c[0], 0, c[1]))
		_put(RoadProps.hatchback(_b, t, RoadProps.PAINTS[rng.randi() % RoadProps.PAINTS.size()].darkened(0.4), rng.randi_range(0, 2)), t)
	var amb := Transform3D(Basis(Vector3.UP, 0.25), Vector3(20.0, 0, -7.5))
	_put(Props.ambulance(_b, amb), amb)
	# The shops across the street: a front at the foot of each house that has one, the tabac's sign.
	for m: Dictionary in plan.masses:
		if m.get("shop", false):
			var rc := plan.rect_of(m)
			set_props.append({ "name": "shopfront", "at": Vector3(rc.get_center().x, 0.15, rc.end.y), "yaw": PI, "state": "damaged" })
	set_props.append({ "name": "sign_tabac", "at": Vector3(22.4, 3.0, -26.0), "yaw": PI, "state": "abandoned" })
	set_props.append({ "name": "sign_pharmacy", "at": Vector3(1.0, 3.2, -26.0), "yaw": PI, "state": "damaged" })


func _put(colliders: Array, t: Transform3D) -> void:
	for c: Array in colliders:
		var size: Vector3 = c[1]
		var at := t * (c[0] as Vector3)
		_collide(at, size, t.basis)
		close_cells(at + Vector3(0, 1.0, 0), size, t.basis)


# --- Inside: what each room holds ----------------------------------------------------------------

func _furnish() -> void:
	for r: Dictionary in plan.rooms:
		var rc := plan.rect_of(r)
		var y := int(r.floor) * plan.floor_height
		var put := func(elem: String, x: float, z: float, yaw := 0.0, state := "abandoned") -> void:
			if _clear_of_doors(r, Vector2(x, z)):
				set_props.append({ "name": elem, "at": Vector3(x, y, z), "yaw": yaw, "state": state })
		match String(r.id):
			"lobby":
				put.call("reception_counter", rc.get_center().x, rc.position.y + 5.5, PI)
				put.call("beam_seating", rc.position.x + 1.0, rc.position.y + 2.5, -PI * 0.5)
				put.call("beam_seating", rc.end.x - 1.0, rc.position.y + 2.5, PI * 0.5)
			"waiting":
				for row in 3:
					put.call("beam_seating", rc.position.x + 3.0 + row * 3.0, rc.position.y + 4.5, PI * 0.5)
			"pharmacy", "stock", "shop":
				for k in int(rc.size.x / 1.4) - 1:
					put.call("shelving", rc.position.x + 1.0 + k * 1.3, (rc.position.y + 0.35) if r.id != "shop" else (rc.position.y + 0.35), 0.0, "damaged")
				if r.id == "shop":
					put.call("reception_counter", rc.get_center().x, rc.end.y - 2.2, 0.0, "damaged")
			"morgue":
				for k in 3:
					put.call("gurney", rc.position.x + 2.0 + k * 3.5, rc.end.y - 2.0, 0.0)
				put.call("body_bag", rc.position.x + 4.0, rc.position.y + 4.5, PI * 0.5)
			"nurses":
				put.call("desk", rc.get_center().x, rc.end.y - 1.5, PI)
				put.call("office_chair", rc.get_center().x, rc.end.y - 2.4, 0.3)
				put.call("filing_cabinet", rc.end.x - 0.6, rc.end.y - 0.5, PI)
			"dayroom":
				for k in 6:
					put.call("plastic_chair", rc.position.x + 2.0 + (k % 3) * 2.5, rc.position.y + 3.0 + (k / 3) * 2.5, k * 1.1)
			"triage":
				for k in 3:
					put.call("gurney", rc.position.x + 2.0 + k * 3.8, rc.end.y - 2.2, 0.0, "damaged")
				put.call("iv_stand", rc.position.x + 3.8, rc.end.y - 1.0)
			"court":
				put.call("genset", 24.0, 34.0, 0.0)
				put.call("fuel_tank", 27.5, 34.5, 0.0)
				set_props.append({ "name": "plane_tree", "at": Vector3(12.0, y + 0.6, 29.0), "state": "abandoned" })
			_:
				if r.kind == "ward":
					for k in 3:
						put.call("gurney", rc.position.x + 2.0 + k * 3.8, rc.position.y + 1.4, PI, "abandoned")
					put.call("iv_stand", rc.position.x + 3.8, rc.position.y + 0.6)
				elif r.kind == "corridor" and rc.size.x > 14.0:
					put.call("wheelchair", rc.position.x + rc.size.x * 0.7, rc.position.y + 0.6, 1.2)


## Nothing stands within 1.6 m of a doorway of its room.
func _clear_of_doors(r: Dictionary, p: Vector2) -> bool:
	for o: Dictionary in plan.openings:
		if (o.a == r.id or o.b == r.id) and Vector2(float(o.at[0]), float(o.at[1])).distance_to(p) < 1.6:
			return false
	return true


# --- Light -------------------------------------------------------------------------------------

## Dark: the moon, the start section's warm panels, a cold one here and there, the red of the
## URGENCES sign; only the canopy's lamp and one street lamp cast shadows.
func _lights() -> void:
	var made := 0
	for l: Dictionary in builder.lights:
		if made >= Config.HOSPITAL_LIGHTS:
			break
		var o := OmniLight3D.new()
		o.position = l.at
		o.light_color = l.color
		o.light_energy = l.energy
		o.omni_range = l.reach
		root.add_child(o)
		made += 1
	var canopy := OmniLight3D.new()
	canopy.position = Vector3(6.0, 3.0, -2.5)
	canopy.light_color = Color("ff6a4a")
	canopy.light_energy = 2.2
	canopy.omni_range = 14.0
	canopy.shadow_enabled = true
	root.add_child(canopy)
	var lamp := OmniLight3D.new()
	lamp.position = Vector3(30.0, 3.4, -24.5)
	lamp.light_color = Color("ffae5a")
	lamp.light_energy = 2.6
	lamp.omni_range = 20.0
	lamp.shadow_enabled = true
	root.add_child(lamp)


func _label(text: String, pos: Vector3, size: int, color: Color, lit := true) -> void:
	var l := Label3D.new()
	l.text = text
	l.font_size = size
	l.pixel_size = 0.01
	l.modulate = color
	l.outline_size = 0
	l.position = pos
	l.rotation.y = PI # read from the street (-z)
	l.shaded = not lit
	root.add_child(l)


func _collide(center: Vector3, size: Vector3, basis := Basis.IDENTITY) -> void:
	var cs := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	shape.size = size
	cs.shape = shape
	cs.transform = Transform3D(basis, center)
	builder.body.add_child(cs)
