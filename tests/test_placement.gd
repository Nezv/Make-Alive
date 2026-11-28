extends TestCase
## Placing the element library in a map (S247): the map data's `props` and `scatter`, built by
## PropPlacer into instances (few) and chunked MultiMeshes (many), collision from the element's
## own meshes, nav cells closed under what stands in the way, moving parts opened by the data or by
## a right-click (PropPart), and a full sample set (PlaceRack) held to its budget.


func _flat(_p: Vector3) -> float:
	return 0.0


func _build(dict: Dictionary, closed: Array = []) -> PropPlacer:
	var data := MapData.new(dict)
	assert_eq(data.errors, [], "the data reads cleanly")
	var placer := PropPlacer.new()
	placer.close = func(center: Vector3, size: Vector3, basis: Basis) -> void: closed.append([center, size, basis])
	var node := placer.build(PropPlacer.resolve(data, _flat))
	add_child(node)
	return placer


## Single copies of an element under `n` (PropModel instances carry the element's name as meta).
func _copies(n: Node, elem: String) -> int:
	var k := 1 if n.get_meta(&"element", "") == elem else 0
	for c in n.get_children():
		k += _copies(c, elem)
	return k


func test_data_reads_props_and_scatter_and_catches_mistakes() -> void:
	var good := MapData.new({ "name": "t",
		"props": [{ "name": "hydrant", "at": Vector3(1, 0, 2), "yaw": 0.5, "state": "abandoned" }],
		"scatter": [{ "name": "bollard", "line": [Vector3(0, 0, 0), Vector3(20, 0, 0)], "every": 2.0 },
			{ "name": "traffic_cone", "area": [Vector2(0, 0), Vector2(10, 0), Vector2(10, 10), Vector2(0, 10)], "count": 6 }] })
	assert_eq(good.errors, [])
	assert_eq(good.props.size(), 1)
	assert_eq(good.scatter.size(), 2)
	var bad := MapData.new({ "name": "t",
		"doors": [{ "iid": 7, "at": Vector3.ZERO }],
		"props": [{ "name": "no_such_thing", "at": Vector3.ZERO },
			{ "name": "hydrant", "at": Vector3.ZERO, "state": "melted" },
			{ "name": "hydrant", "at": Vector3.ZERO, "open": { "lid": 1.0 } },
			{ "name": "door_wood", "at": Vector3.ZERO, "use": "leaf" },
			{ "name": "door_wood", "at": Vector3.ZERO, "use": "leaf", "iid": 7 },
			{ "name": "hydrant" }],
		"scatter": [{ "name": "bollard" }] })
	var text := "\n".join(bad.errors)
	for want: String in ["no_such_thing", "melted", "lid", "no iid", "reuses iid 7", "no 'at'", "neither a line nor an area"]:
		assert_true(text.contains(want), "an error says '%s':\n%s" % [want, text])


func test_few_are_instances_many_are_multimeshes() -> void:
	var placer := _build({ "name": "t",
		"props": [{ "name": "hydrant", "at": Vector3(0, 0, 0) }, { "name": "hydrant", "at": Vector3(3, 0, 0) }],
		"scatter": [{ "name": "bollard", "line": [Vector3(0, 0, 5), Vector3(20, 0, 5)], "every": 2.0 }] })
	assert_eq(placer.counts.get("hydrant", 0), 2)
	assert_eq(placer.counts.get("bollard", 0), 10, "one every 2 m along 20 m, the first half a step in")
	assert_eq(_copies(placer.root, "hydrant"), 2, "two hydrants: two instances")
	assert_eq(_copies(placer.root, "bollard"), 0, "bollards are not single copies")
	var many := placer.root.find_children("bollard_many*", "Node3D", true, false)
	assert_eq(many.size(), 1, "ten bollards close together: one chunk")
	var mmis := many[0].find_children("*", "MultiMeshInstance3D", true, false)
	assert_eq(mmis.size(), PropModel.load_model("bollard").lods.size(), "one multimesh per LOD piece")
	assert_eq((mmis[0] as MultiMeshInstance3D).multimesh.instance_count, 10)
	assert_gt((mmis[0] as MultiMeshInstance3D).visibility_range_end, 0.0, "LOD bands from the registry")


func test_many_far_apart_are_split_into_chunks_for_culling() -> void:
	var placer := _build({ "name": "t",
		"scatter": [{ "name": "bollard", "line": [Vector3(0, 0, 0), Vector3(200, 0, 0)], "every": 4.0 }] })
	var many := placer.root.find_children("bollard_many*", "Node3D", true, false)
	assert_gt(many.size(), 200.0 / Config.PROP_CHUNK - 1.0, "a chunk every %d m" % int(Config.PROP_CHUNK))
	var total := 0
	for m: Node in many:
		total += (m.get_child(0) as MultiMeshInstance3D).multimesh.instance_count
	assert_eq(total, 50)


func test_scatter_is_seeded_the_same_every_time() -> void:
	var dict := { "name": "t", "seed": 42, "scatter": [
		{ "name": "traffic_cone", "area": [Vector2(0, 0), Vector2(30, 0), Vector2(30, 10), Vector2(0, 10)], "count": 12, "gap": 1.0 },
		{ "name": "bollard", "line": [Vector3(0, 0, 0), Vector3(40, 0, 0)], "every": 5.0, "jitter": 0.5, "side": 2.0 }] }
	var a := PropPlacer.resolve(MapData.new(dict), _flat)
	var b := PropPlacer.resolve(MapData.new(dict), _flat)
	assert_eq(a.size(), b.size())
	for i in a.size():
		assert_true((a[i].t as Transform3D).is_equal_approx(b[i].t), "placement %d the same both times" % i)
	var cones := a.filter(func(p: Dictionary) -> bool: return p.name == "traffic_cone")
	assert_eq(cones.size(), 12)
	for i in cones.size():
		var o: Vector3 = (cones[i].t as Transform3D).origin
		assert_true(o.x >= 0.0 and o.x <= 30.0 and o.z >= 0.0 and o.z <= 10.0, "inside the area")
		for j in range(i + 1, cones.size()):
			assert_gt(o.distance_to((cones[j].t as Transform3D).origin), 0.99, "kept a gap apart")
	for p: Dictionary in a.filter(func(p: Dictionary) -> bool: return p.name == "bollard"):
		var o: Vector3 = (p.t as Transform3D).origin
		assert_near(o.z, 2.0, 0.51, "on the line's right side (+z when heading +x), jittered at most 0.5 m")
	dict.seed = 43
	var c := PropPlacer.resolve(MapData.new(dict), _flat)
	assert_false((a[0].t as Transform3D).is_equal_approx(c[0].t), "another seed, another scatter")


func test_scatter_stands_on_the_ground() -> void:
	var data := MapData.new({ "name": "t", "scatter": [{ "name": "bollard", "line": [Vector3(0, 0, 0), Vector3(10, 0, 0)], "every": 5.0 }] })
	var placed := PropPlacer.resolve(data, func(p: Vector3) -> float: return p.x * 0.1)
	for p: Dictionary in placed:
		var o: Vector3 = (p.t as Transform3D).origin
		assert_near(o.y, o.x * 0.1, 0.001, "on the map's ground")


func test_collision_from_the_elements_own_meshes() -> void:
	var placer := _build({ "name": "t", "props": [
		{ "name": "bench_double", "at": Vector3(0, 0, 0) },
		{ "name": "papers", "at": Vector3(5, 0, 0) },
		{ "name": "bollard", "at": Vector3(10, 0, 0), "solid": false }] })
	await frames(2)
	var space := get_viewport().world_3d.direct_space_state
	var down := func(x: float, z := 0.0) -> Dictionary:
		var q := PhysicsRayQueryParameters3D.create(Vector3(x, 3, z), Vector3(x, -1, z), Config.LAYER_WORLD)
		return space.intersect_ray(q)
	var hits := 0 # a bench is slats with gaps: a grid of rays over it, most of them stopped on it
	for i in 9:
		for k in 5:
			var hit: Dictionary = down.call(-0.8 + i * 0.2, -0.4 + k * 0.2)
			if not hit.is_empty() and hit.position.y > 0.3:
				hits += 1
	assert_gt(hits, 20, "a bench is solid (%d of 45 rays stopped on it)" % hits)
	assert_true((down.call(5.0) as Dictionary).is_empty(), "papers on the ground are walked over")
	assert_true((down.call(10.0) as Dictionary).is_empty(), "solid: false lets everything through")
	assert_eq(placer.body.collision_layer, Config.LAYER_WORLD)


func test_cells_are_closed_under_what_stands_in_the_way() -> void:
	var closed := []
	_build({ "name": "t", "props": [
		{ "name": "bench_double", "at": Vector3(0, 0, 0), "yaw": 0.3 },
		{ "name": "papers", "at": Vector3(5, 0, 0) },
		{ "name": "door_wood", "at": Vector3(10, 0, 0) }] }, closed)
	assert_gt(closed.size(), 0, "the bench closes cells")
	for c: Array in closed:
		var center: Vector3 = c[0]
		assert_gt(absf(center.x - 5.0), 1.5, "nothing closed under the papers")
		assert_near((c[2] as Basis).get_euler().y, 0.3 if center.x < 2.5 else 0.0, 0.01, "turned with the element")
	# The door's frame closes its jambs, not its opening: no closed box spans the doorway's middle.
	var door_boxes := closed.filter(func(c: Array) -> bool: return (c[0] as Vector3).x > 9.0)
	assert_gt(door_boxes.size(), 1, "both jambs")
	for c: Array in door_boxes:
		var center: Vector3 = c[0]
		var size: Vector3 = c[1]
		assert_gt(absf(center.x - 10.0) + 0.01, size.x * 0.5, "the doorway's middle stays open")


func test_parts_open_as_the_data_says() -> void:
	var placer := _build({ "name": "t", "props": [
		{ "name": "filing_cabinet", "at": Vector3(0, 0, 0), "open": { "drawer": 1.0 } },
		{ "name": "door_wood", "at": Vector3(3, 0, 0), "open": 0.5 }] })
	var cab: Node3D = placer.root.find_children("filing_cabinet*", "Node3D", true, false)[0]
	var drawer := PropModel.part(cab, "drawer")
	var rest: Transform3D = drawer.get_meta(&"rest")
	assert_near(drawer.position.distance_to(rest.origin), 0.45, 0.01, "the drawer pulled all the way out")
	var door: Node3D = placer.root.find_children("door_wood*", "Node3D", true, false)[0]
	var leaf := PropModel.part(door, "leaf")
	assert_near(rad_to_deg(leaf.basis.get_rotation_quaternion().angle_to((leaf.get_meta(&"rest") as Transform3D).basis.get_rotation_quaternion())), 47.5, 0.5, "half of 95 degrees")


func test_a_part_players_open_is_an_interactable() -> void:
	var g := await new_game()
	var calls := spy(g)
	var placer := _build({ "name": "t", "props": [{ "name": "door_wood", "at": Vector3(0, 0, 20), "use": "leaf", "iid": 900 }] })
	assert_eq(placer.interactables.size(), 1)
	var door: PropPart = placer.interactables[0]
	assert_eq(door.iid, 900)
	assert_false(door.is_open)
	assert_true(door.prompt() != "", "it says what a right-click does")
	g.hooks.on_right_click(1, door)
	assert_true(door.is_open, "a right-click opens it")
	assert_eq(count(calls, &"on_right_click_prop"), 1)
	await seconds(Config.PROP_PART_TIME + 0.2)
	var leaf := PropModel.part(door.element, "leaf")
	var rest: Transform3D = leaf.get_meta(&"rest")
	assert_gt(rad_to_deg(leaf.basis.get_rotation_quaternion().angle_to(rest.basis.get_rotation_quaternion())), 90.0, "swung open over time")
	var other := PropPart.new()
	other.setup("door_wood", "", "leaf")
	add_child(other)
	other.apply_state(door.get_state())
	assert_true(other.is_open, "the state travels to a peer")
	g.hooks.on_right_click(1, door)
	assert_false(door.is_open, "and shuts again")


func test_a_map_places_its_data_and_replaces_it() -> void:
	var map := CorridorGameMap.new()
	var before := map.interactables.size()
	map.use_data({ "name": "t", "props": [{ "name": "hydrant", "at": Vector3(0, 0, 10) },
		{ "name": "door_wood", "at": Vector3(1, 0, 10), "use": "leaf", "iid": 901 }] })
	assert_true(map.props != null and map.props.get_parent() == map.root, "the placed set is in the map")
	assert_eq(map.interactables.size(), before + 1, "its door is one of the map's interactables")
	map.use_data({ "name": "t" })
	assert_true(map.props == null, "new data, the old set gone")
	assert_eq(map.interactables.size(), before)
	map.root.free()


func test_nav_grid_closes_cells_after_it_is_finished() -> void:
	var n := NavGrid.new(Vector2(-20, -20), Vector2(20, 20), 0.5)
	n.finish()
	assert_true(n.reachable(Vector3(0, 0, -5), Vector3(0, 0, 5)))
	n.block_rect(Vector2(0, 0), Vector2(30, 0.3))
	assert_true(n.is_blocked(Vector3(0, 0, 0)))
	assert_false(n.reachable(Vector3(0, 0, -5), Vector3(0, 0, 5)), "the path finder knows too")


func test_the_sample_set_has_every_family_and_keeps_its_budget() -> void:
	var dict := PlaceRack.sample()
	var data := MapData.new(dict)
	assert_eq(data.errors, [])
	var placed := PropPlacer.resolve(data, _flat)
	var families := {}
	for p: Dictionary in placed:
		families[Elements.ALL[p.name].family] = true
	for e: String in Elements.ALL:
		var fam: String = Elements.ALL[e].family
		if not PlaceRack.SKIP.has(fam):
			assert_true(families.has(fam), "the sample has a %s" % fam)
	var placer := PropPlacer.new()
	var node := placer.build(placed)
	add_child(node)
	var got := Budget.measure(node)
	var worst := 0
	for v: Transform3D in PlaceRack.views():
		worst = maxi(worst, Budget.surfaces_in_view(node, v))
	got["worst_view"] = worst
	assert_eq(Budget.over("place_rack", got), [], "inside the budget: %s" % str(got))
