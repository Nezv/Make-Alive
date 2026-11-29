extends TestCase
## Placing the element library in a map (S247): PropPlacer turns a list of placed elements into
## MultiMeshes for the many and instances for the lone and the open, the map data's `props` list
## goes through it, and the town's scattered cars and scooters are the vehicle elements.


func _t(x: float, z: float, yaw := 0.0) -> Transform3D:
	return Transform3D(Basis(Vector3.UP, yaw), Vector3(x, 0, z))


func test_many_at_rest_are_one_multimesh_the_open_one_an_instance() -> void:
	var p := PropPlacer.new()
	for i in 3:
		p.add("car_hatch", _t(i * 3.0, 0.0), "abandoned")
	p.add("car_hatch", _t(0.0, 6.0), "abandoned", { "door_l0": 1.0 })
	var root := p.build()
	add_child(root)
	var many := root.find_children("*", "MultiMeshInstance3D", true, false)
	assert_gt(many.size(), 0, "the three at rest are MultiMeshes")
	for mmi: MultiMeshInstance3D in many:
		assert_eq(mmi.multimesh.instance_count, 3, "%s holds the three" % mmi.name)
	var lone := root.get_node_or_null("car_hatch") as Node3D
	assert_true(lone != null, "the open one is an instance")
	if lone:
		var door := PropModel.part(lone, "door_l0")
		assert_true(door != null and not door.transform.is_equal_approx(door.get_meta(&"rest")), "its door stands open")
	assert_eq(p.counts().get("car_hatch", 0), 4)
	root.free()


func test_solid_is_the_elements_box_at_rest() -> void:
	var box := PropPlacer.solid("car_hatch")
	assert_eq(box.size(), 2)
	var size: Vector3 = box[1]
	var centre: Vector3 = box[0]
	assert_near(size.z, 4.2, 0.3, "a hatchback's length")
	assert_near(centre.y, size.y / 2, 0.05, "standing on the ground")
	var body := PropPlacer.new()
	body.add("van", _t(0, 0))
	var c := body.collision()
	assert_eq(c.get_child_count(), 1, "a box per placed element")
	c.free()


func test_map_data_props_are_read_and_checked() -> void:
	var d := MapData.new({ "name": "t", "props": [
		{ "name": "scooter", "at": Vector3(1, 0, 2), "yaw": 90.0, "state": "burnt" },
		{ "name": "no_such_thing", "at": Vector3.ZERO }] })
	assert_eq(d.props.size(), 1, "the known element is kept")
	assert_eq(d.errors.size(), 1, "the unknown one is an error")
	var p := PropPlacer.new()
	p.add_data(d.props)
	assert_eq(p.placed.size(), 1)
	var t: Transform3D = p.placed[0].t
	assert_true(t.origin.is_equal_approx(Vector3(1, 0, 2)), "where the data says")
	assert_near(t.basis.get_euler().y, PI / 2, 0.01, "turned as the data says")


func test_scatter_kinds_map_to_vehicle_elements() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 1
	for kind: String in ["hatchback", "car", "slid_car", "taxi", "patrol_car", "guarda_bike", "motorbike"]:
		var e := RoadScatter._element({ "kind": kind, "paint": 0, "doors": 1 }, rng)
		assert_false(e.is_empty(), "%s has an element" % kind)
		assert_true(PropPlacer.available(e.name), "%s's element %s is built" % [kind, e.name])
	assert_true(RoadScatter._element({ "kind": "minibus" }, rng).is_empty(), "the minibus waits for its own element (S203)")
