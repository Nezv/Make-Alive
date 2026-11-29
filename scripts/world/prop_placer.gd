class_name PropPlacer
extends RefCounted
## Puts elements of the library (assets/models/props, `PropModel`) into a map (S247). Collect
## with `add(name, transform, state, open)`, then `build()` makes one node: an element placed
## many times at rest in one state is one MultiMesh per piece and LOD (`PropModel.multimesh`);
## one placed once, or with a part open (a car's door, a lid), is its own instance with the part
## set (`PropModel.set_open`). Every element's LODs keep their visibility ranges from
## `Elements.ALL`. What it blocks is the element's bounding box (`solid`), for the map to turn
## into collision and closed nav cells its own way (CityMap._put / _put_free, `collision()` here).
##
## The same list on every peer gives the same town: the callers place by seeded rules or by the
## map data's `props` list ({ name, at, yaw, state, open: { part: 0..1 } }, MapData).

const MULTI_MIN := 1      ## copies of one element and state before they become a MultiMesh

var placed: Array = []    ## [{ name, t, state, open }]


## Whether the element exists as a built model (a map falls back to its own boxes if not).
static func available(elem: String) -> bool:
	return Elements.ALL.has(elem) and PropModel.load_model(elem) != null


## The element's bounding box at rest as [centre, size] in its own space (from its .json).
static func solid(elem: String) -> Array:
	var model := PropModel.load_model(elem)
	if model == null:
		return []
	var size := model.size()
	var lo: Array = model.info.get("min", [-size.x / 2, 0.0, -size.z / 2])
	var low := Vector3(lo[0], lo[1], lo[2])
	return [low + size * 0.5, size]


func add(elem: String, t: Transform3D, state := "", open := {}) -> void:
	placed.append({ "name": elem, "t": t, "state": state, "open": open })


## Adds the map data's `props` list (MapData.props).
func add_data(list: Array) -> void:
	for e: Dictionary in list:
		var at: Vector3 = e.at
		var t := Transform3D(Basis(Vector3.UP, deg_to_rad(float(e.get("yaw", 0.0)))), at)
		add(e.name, t, e.get("state", ""), e.get("open", {}))


## How many of each element were placed (for tests and budgets).
func counts() -> Dictionary:
	var out := {}
	for p: Dictionary in placed:
		out[p.name] = out.get(p.name, 0) + 1
	return out


## The nodes: an instance for each with a part open (the first `Config.PROPS_OPEN_MAX`: each
## costs a draw per part near it; the rest lie shut), a MultiMesh per element and state for the
## rest.
func build() -> Node3D:
	var root := Node3D.new()
	root.name = "Props"
	var groups := {}
	var opened := 0
	for p: Dictionary in placed:
		var model := PropModel.load_model(p.name)
		if model == null:
			continue
		var state: String = p.state if p.state != "" else String(model.states()[0])
		if not (p.open as Dictionary).is_empty() and opened < Config.PROPS_OPEN_MAX:
			opened += 1
			root.add_child(_instance(model, p, state))
			continue
		var key := "%s/%s" % [p.name, state]
		if not groups.has(key):
			groups[key] = []
		(groups[key] as Array).append(p)
	for key: String in groups:
		var list: Array = groups[key]
		var first: Dictionary = list[0]
		var model := PropModel.load_model(first.name)
		var state := key.get_slice("/", 1)
		if list.size() < MULTI_MIN:
			root.add_child(_instance(model, first, state))
			continue
		var ts: Array[Transform3D] = []
		for p: Dictionary in list:
			ts.append(p.t)
		var many := model.multimesh(ts, state)
		many.name = "%s_%s_many" % [first.name, state]
		root.add_child(many)
	return root


func _instance(model: PropModel, p: Dictionary, state: String) -> Node3D:
	var node := model.instance(state)
	node.transform = p.t
	var open: Dictionary = p.open
	for part: String in open:
		PropModel.set_open(node, part, float(open[part]))
	return node


## One StaticBody3D with a box per placed element (for maps without their own collision
## builder), on the world layer, tagged as `kind` for bullets (Surface).
func collision(kind := Surface.Kind.METAL) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.name = "PropCollision"
	body.collision_layer = Config.LAYER_WORLD
	body.collision_mask = 0
	for p: Dictionary in placed:
		var box := solid(p.name)
		if box.is_empty():
			continue
		var shape := CollisionShape3D.new()
		var b := BoxShape3D.new()
		b.size = box[1]
		shape.shape = b
		shape.transform = (p.t as Transform3D) * Transform3D(Basis.IDENTITY, box[0])
		body.add_child(shape)
	Surface.tag(body, kind)
	return body
