class_name PlaceRack
extends Node3D
## A sample of the whole element library placed on a street as map data, the way a map places it
## (`--place-rack`): the smallest element of every family in a row down both pavements, their
## states in turn, a door a right-click would open, and scattered rows (lamps, bollards, cones)
## that become chunked MultiMeshes. `sample()` is the data; tests/test_placement.gd holds it to
## `Config.BUDGET.place_rack`.
##   --place-rack [--cam=x,y,z,yaw,pitch]

const SKIP := ["kit"]              ## families left out: the kit's board is a test sheet, not a thing
const STREET_HALF := 6.0           ## metres from the street's middle to each row
const GAP := 1.5                   ## metres between neighbours in a row
const LAMP_EVERY := 14.0
const BOLLARD_EVERY := 3.0

var camera: Camera3D


## The smallest element (by footprint) of every family but SKIP, by family name.
static func picks() -> Dictionary:
	var best := {}
	for e: String in Elements.ALL:
		var fam: String = Elements.ALL[e].family
		if SKIP.has(fam):
			continue
		var s := PropModel.load_model(e).size()
		if not best.has(fam) or s.x * s.z < best[fam][1]:
			best[fam] = [e, s.x * s.z]
	var out := {}
	for fam: String in best:
		out[fam] = best[fam][0]
	return out


## The street as map data: `props` down both sides, `scatter` along the kerbs and over the middle.
static func sample() -> Dictionary:
	var props := []
	var x := [0.0, 0.0] # how far each row has got
	var fams := picks().keys()
	fams.sort()
	for i in fams.size():
		var e: String = picks()[fams[i]]
		var s := PropModel.load_model(e).size()
		var side := i % 2
		var states: Array = Elements.ALL[e].states
		var at := Vector3(x[side] + s.x * 0.5, 0, (STREET_HALF + s.z * 0.5) * (1.0 if side == 1 else -1.0))
		props.append({ "name": e, "at": at, "yaw": 0.0 if side == 1 else PI, "state": states[i % states.size()] })
		x[side] += s.x + GAP
	var length := maxf(x[0], x[1])
	props.append({ "name": "door_wood", "at": Vector3(-4.0, 0, -STREET_HALF - 1.0), "use": "leaf", "iid": 1 })
	return { "name": "place_rack", "seed": 247, "props": props, "scatter": [
		{ "name": "lamp_post", "line": [Vector3(0, 0, 0), Vector3(length, 0, 0)], "every": LAMP_EVERY, "side": STREET_HALF - 1.0 },
		{ "name": "lamp_post", "line": [Vector3(0, 0, 0), Vector3(length, 0, 0)], "every": LAMP_EVERY, "side": -(STREET_HALF - 1.0), "yaw": PI },
		{ "name": "bollard", "line": [Vector3(0, 0, 0), Vector3(length, 0, 0)], "every": BOLLARD_EVERY, "side": STREET_HALF - 2.0, "skip": 0.15 },
		{ "name": "traffic_cone", "area": [Vector2(4, -2), Vector2(length - 4, -2), Vector2(length - 4, 2), Vector2(4, 2)],
			"count": 20, "gap": 1.0, "state": "abandoned" },
	] }


## Where the sample is judged from (Budget.surfaces_in_view): eye height at each end and the middle, both ways.
static func views() -> Array:
	var length := 0.0
	for p: Dictionary in sample().props:
		length = maxf(length, (p.at as Vector3).x)
	var out := []
	for x: float in [-6.0, length * 0.5, length + 6.0]:
		for yaw: float in [PI * 0.5, -PI * 0.5]:
			out.append(Transform3D(Basis(Vector3.UP, yaw), Vector3(x, Config.EYE_HEIGHT, 0)))
	return out


func setup(args: Dictionary) -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.36, 0.37, 0.39)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.78, 0.8, 0.84)
	env.ambient_light_energy = 0.55
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var key := DirectionalLight3D.new()
	key.rotation_degrees = Vector3(-48, -35, 0)
	key.shadow_enabled = true
	add_child(key)
	var floor_mesh := PlaneMesh.new()
	floor_mesh.size = Vector2(600, 600)
	var fl := MeshInstance3D.new()
	fl.mesh = floor_mesh
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.44, 0.44, 0.45)
	fl.material_override = mat
	add_child(fl)
	var placer := PropPlacer.new()
	add_child(placer.build(PropPlacer.resolve(MapData.new(sample()), func(_p: Vector3) -> float: return 0.0)))
	camera = Camera3D.new()
	camera.fov = 60.0
	camera.far = 600.0
	add_child(camera)
	camera.make_current()
	var v: Transform3D = views()[0]
	camera.transform = Transform3D(Basis(Vector3.UP, v.basis.get_euler().y) * Basis(Vector3.RIGHT, deg_to_rad(-8.0)), v.origin + Vector3(0, 2.0, 0))
	if args.has("cam"):
		var c := String(args.cam).split_floats(",")
		if c.size() >= 5:
			camera.transform = Transform3D(Basis.from_euler(Vector3(deg_to_rad(c[4]), deg_to_rad(c[3]), 0)), Vector3(c[0], c[1], c[2]))
