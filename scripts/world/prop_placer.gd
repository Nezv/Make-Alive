class_name PropPlacer
extends RefCounted
## Puts the element library (assets/models/props, PropModel) into a map from its data's `props`
## and `scatter` (map_data.gd has the format). `resolve(data, ground)` turns both into placements,
## the same on every peer (the scatter is seeded by the data); `build(placements)` makes them:
##   - few copies of an element in one state are PropModel instances (their parts on pivots, open
##     as the data says); `PROP_MULTIMESH_FROM` or more at rest share one MultiMesh per LOD piece,
##     cut into `PROP_CHUNK` squares so each square's LOD bands and culling work on their own;
##   - collision comes from the element's own meshes (one ConcavePolygonShape3D per copy: its
##     middle LOD at rest, LOD 0's parts when something is open), none for what is lower than
##     `PROP_COLLIDE_MIN`;
##   - `close` (the map's `close_cells`) is told every box of the body's footprint, turned and placed,
##     so the map's walkers go round it;
##   - an entry with `use` becomes a PropPart: an Interactable whose part a right-click opens.
## A placement is { name, state, t: Transform3D, open: { part: t }, use, iid, solid, price, label }
## (`price` > 0: a door bought with points, S324).

var root := Node3D.new()
var body := StaticBody3D.new()      ## every fixed copy's collision
var interactables: Array = []       ## the PropParts made
var counts := {}                    ## element -> copies placed
var close := Callable()             ## (centre: Vector3, size: Vector3, basis: Basis) -> void, world space


func _init() -> void:
	root.name = "Props"
	body.name = "PropBodies"
	body.collision_layer = Config.LAYER_WORLD
	body.collision_mask = 0
	root.add_child(body)


# --- From data to placements -----------------------------------------------------------

## Every placement the data asks for: its `props` as written, then each `scatter` rule's copies.
static func resolve(data: MapData, ground: Callable) -> Array:
	var out := []
	for e: Dictionary in data.props:
		var at: Vector3 = e.at
		out.append(_placement(e, Transform3D(Basis(Vector3.UP, float(e.get("yaw", 0.0))), at)))
	for i in data.scatter.size():
		var rule: Dictionary = data.scatter[i]
		var rng := RandomNumberGenerator.new()
		rng.seed = hash([data.seed, i, rule.name])
		var spots: Array = _along(rule, rng) if rule.has("line") else _over(rule, rng)
		for t: Transform3D in spots:
			t.origin.y = ground.call(t.origin)
			out.append(_placement(rule, t))
	return out


static func _placement(e: Dictionary, t: Transform3D) -> Dictionary:
	var open := {}
	var o: Variant = e.get("open", 0.0)
	if o is Dictionary:
		open = o
	elif float(o) > 0.0:
		for part: String in Elements.ALL[e.name].parts:
			open[part] = float(o)
	var use: Variant = e.get("use", "")
	var uses: Array = use if use is Array else ([] if String(use) == "" else [use])
	return { "name": e.name, "state": e.get("state", ""), "t": t, "open": open,
		"use": uses, "iid": int(e.get("iid", -1)), "solid": bool(e.get("solid", true)),
		"price": int(e.get("price", 0)), "label": String(e.get("label", "")) }


## A copy every `every` metres along the line, the first half a step in, facing along it.
static func _along(rule: Dictionary, rng: RandomNumberGenerator) -> Array:
	var line: Array = rule.line
	var every := float(rule.every)
	var out := []
	var d := every * 0.5
	var start := 0.0
	for k in range(1, line.size()):
		var a: Vector3 = line[k - 1]
		var b: Vector3 = line[k]
		var length := Vector2(b.x - a.x, b.z - a.z).length()
		if length < 1e-4:
			continue
		var dir := Vector3(b.x - a.x, 0, b.z - a.z) / length
		var right := Vector3(-dir.z, 0, dir.x)
		while d <= start + length:
			var p := a.lerp(b, (d - start) / length) + right * float(rule.get("side", 0.0))
			var jitter := float(rule.get("jitter", 0.0))
			var skip := rng.randf() < float(rule.get("skip", 0.0))
			p += Vector3(rng.randf_range(-jitter, jitter), 0, rng.randf_range(-jitter, jitter))
			if not skip:
				out.append(Transform3D(Basis(Vector3.UP, atan2(-dir.x, -dir.z) + float(rule.get("yaw", 0.0))), p))
			d += every
		start += length
	return out


## `count` copies inside the area, at least `gap` metres apart; turned at random unless `yaw` says.
static func _over(rule: Dictionary, rng: RandomNumberGenerator) -> Array:
	var poly := PackedVector2Array(rule.area)
	var box := Rect2(poly[0], Vector2.ZERO)
	for p: Vector2 in poly:
		box = box.expand(p)
	var gap := float(rule.get("gap", 0.0))
	var out := []
	var got: Array[Vector2] = []
	for n in int(rule.count):
		for attempt in Config.PROP_SCATTER_TRIES:
			var p := box.position + Vector2(rng.randf(), rng.randf()) * box.size
			var yaw := float(rule.yaw) if rule.has("yaw") else rng.randf() * TAU
			if not Geometry2D.is_point_in_polygon(p, poly):
				continue
			if got.any(func(q: Vector2) -> bool: return q.distance_to(p) < gap):
				continue
			got.append(p)
			out.append(Transform3D(Basis(Vector3.UP, yaw), Vector3(p.x, 0, p.y)))
			break
	return out


# --- Building ---------------------------------------------------------------------------

## Make every placement under `root` (returned).
func build(placements: Array) -> Node3D:
	var groups := {} # "name|state" -> [placement, ...] of copies at rest, for MultiMeshes
	for p: Dictionary in placements:
		var model := PropModel.load_model(p.name)
		if model == null:
			continue
		counts[p.name] = counts.get(p.name, 0) + 1
		var at_rest: bool = (p.open as Dictionary).is_empty() and (p.use as Array).is_empty()
		if at_rest:
			var key := "%s|%s" % [p.name, p.state]
			if not groups.has(key):
				groups[key] = []
			(groups[key] as Array).append(p)
		elif not (p.use as Array).is_empty():
			_part(model, p)
		else:
			_single(model, p)
		if p.solid:
			_block(model, p.t)
	for key: String in groups:
		var list: Array = groups[key]
		var model := PropModel.load_model(list[0].name)
		if list.size() < Config.PROP_MULTIMESH_FROM:
			for p: Dictionary in list:
				_single(model, p)
		else:
			_many(model, list)
	return root


func _single(model: PropModel, p: Dictionary) -> void:
	var node := model.instance(p.state)
	node.transform = p.t
	root.add_child(node)
	for part: String in p.open:
		PropModel.set_open(node, part, float(p.open[part]))
	if p.solid:
		_collide(model, p.t, node, p.open)


func _part(model: PropModel, p: Dictionary) -> void:
	var it := PropPart.new()
	it.setup(model.name, p.state, p.use)
	it.iid = p.iid
	it.price = int(p.get("price", 0))
	it.label = String(p.get("label", ""))
	it.transform = p.t
	root.add_child(it)
	interactables.append(it)
	var open := (p.open as Dictionary).duplicate()
	for u: String in p.use:
		open.erase(u)
	for part: String in open:
		PropModel.set_open(it.element, part, float(open[part]))
	if p.solid:
		_collide(model, p.t, it.element, open, p.use)


## Many copies at rest: one MultiMesh set per `PROP_CHUNK` square they stand in.
func _many(model: PropModel, list: Array) -> void:
	var chunks := {}
	for p: Dictionary in list:
		var o: Vector3 = (p.t as Transform3D).origin
		var key := Vector2i(floori(o.x / Config.PROP_CHUNK), floori(o.z / Config.PROP_CHUNK))
		if not chunks.has(key):
			chunks[key] = [] as Array[Transform3D]
		(chunks[key] as Array[Transform3D]).append(p.t)
		if p.solid:
			_collide(model, p.t, null, {})
	for key: Vector2i in chunks:
		var node := model.multimesh(chunks[key], list[0].state)
		node.name = "%s_many_%d_%d" % [model.name, key.x, key.y]
		root.add_child(node)


## Collision for one copy. At rest its middle LOD goes into the shared body; with parts open (or a
## part a player moves) each part of LOD 0 collides where it is, a moving one on its own node.
func _collide(model: PropModel, t: Transform3D, node: Node3D, open: Dictionary, moving: Array = []) -> void:
	if model.size().y < Config.PROP_COLLIDE_MIN:
		return
	if open.is_empty() and moving.is_empty():
		_shape(body, model.faces(mini(1, model.lods.size() - 1)), t)
		return
	for piece: Dictionary in model.lods[0]:
		var part: String = piece.name
		var pn := PropModel.part(node, part)
		var faces := PackedVector3Array()
		var rest_inv := (piece.at as Transform3D).affine_inverse()
		for v: Vector3 in model.faces(0, part):
			faces.append(rest_inv * v) # in the part's own space
		if moving.has(part):
			var own := StaticBody3D.new()
			own.collision_layer = Config.LAYER_WORLD | Config.LAYER_INTERACT
			own.collision_mask = 0
			pn.add_child(own)
			_shape(own, faces, Transform3D.IDENTITY)
		else:
			_shape(body, faces, t * pn.transform)


func _shape(on: StaticBody3D, faces: PackedVector3Array, t: Transform3D) -> void:
	if faces.is_empty():
		return
	var shape := ConcavePolygonShape3D.new()
	shape.set_faces(faces)
	shape.backface_collision = true # thin sheets (zinc, a sign's plate) are hit from either side
	var cs := CollisionShape3D.new()
	cs.shape = shape
	cs.transform = t
	on.add_child(cs)


## Tell the map which ground the copy's body stands on.
func _block(model: PropModel, t: Transform3D) -> void:
	if not close.is_valid():
		return
	for box: Array in model.footprint():
		close.call(t * (box[0] as Vector3), box[1], t.basis)
