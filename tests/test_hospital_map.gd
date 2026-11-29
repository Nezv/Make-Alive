extends TestCase
## The hospital map built in 3D from its plan (S325, HospitalMap + PlanBuilder): floors you stand
## on, walls between rooms with their doorways, stairs you climb, the street and the houses round
## it solid, the doors to buy in place, navigation on every floor, the mission's data fitting it.

static var _map: HospitalMap = null


func _m() -> HospitalMap:
	if _map == null:
		_map = GameMap.create("city", "hospital") as HospitalMap
		_map.mission = "hospital"
	if not _map.root.is_inside_tree():
		get_tree().root.add_child(_map.root) # kept for every test of this file (the runner frees the test's own children)
		await frames(2)
	return _map


func _down(m: HospitalMap, x: float, z: float, from_y: float) -> Dictionary:
	var space := m.root.get_world_3d().direct_space_state
	return space.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(x, from_y, z), Vector3(x, from_y - 6.0, z), Config.LAYER_WORLD))


func _across(m: HospitalMap, a: Vector3, b: Vector3) -> Dictionary:
	var space := m.root.get_world_3d().direct_space_state
	return space.intersect_ray(PhysicsRayQueryParameters3D.create(a, b, Config.LAYER_WORLD))


func test_a_hospital_mission_builds_the_hospital_map() -> void:
	var m := await _m()
	assert_true(m is HospitalMap)
	assert_true(GameMap.NAMES.has("hospital"))
	assert_lt(m.build_ms, Config.HOSPITAL_BUILD_MS, "built in %d ms" % m.build_ms)


func test_every_room_has_a_floor_at_its_height() -> void:
	var m := await _m()
	for r: Dictionary in m.plan.rooms:
		if r.kind == "stair":
			continue
		# a grid of probes: most land on the floor, the rest on what stands on it
		var rc := m.plan.rect_of(r)
		var y := float(r.floor) * m.plan.floor_height
		var on_floor := 0
		var probes := 0
		for i in 5:
			for k in 5:
				var hit := _down(m, rc.position.x + rc.size.x * (i + 0.5) / 5.0, rc.position.y + rc.size.y * (k + 0.5) / 5.0, y + 1.5)
				probes += 1
				var top := 2.0 if r.kind == "roof" else 0.2 # the roof: the helipad's deck stands over half of it
				if not hit.is_empty() and hit.position.y > y - 0.2 and hit.position.y < y + top:
					on_floor += 1
		assert_gt(on_floor, probes / 2, "%s: a floor at %.1f m under most of it (%d of %d)" % [r.id, y, on_floor, probes])


func test_walls_stand_between_rooms_and_doorways_go_through() -> void:
	var m := await _m()
	# lobby and radiology's X-ray room share a wall with no opening
	assert_false(_across(m, Vector3(10, 1.2, 4), Vector3(14, 1.2, 4)).is_empty(), "lobby | radio: a wall")
	# the lobby's two doorways onto the corridor
	assert_true(_across(m, Vector3(2.5, 1.2, 7.0), Vector3(2.5, 1.2, 10.0)).is_empty(), "lobby to corridor: a doorway")
	# the houses across the street are solid
	assert_false(_across(m, Vector3(-20, 1.2, -22), Vector3(-20, 1.2, -30)).is_empty(), "the houses across the street")


func test_the_stairs_climb_from_floor_to_floor() -> void:
	var m := await _m()
	for l: Dictionary in m.plan.links:
		var path: Array = m.stair_path(l.a)
		assert_gt(path.size(), 3, "stair %s has a way up" % l.a)
		for p: Vector3 in path:
			var hit := _down(m, p.x, p.z, p.y + 1.0)
			assert_false(hit.is_empty(), "stair %s: something to stand on at %s" % [l.a, p])
			if not hit.is_empty():
				assert_near(hit.position.y, p.y, 0.35, "stair %s at %s" % [l.a, p])


func test_navigation_on_every_floor_and_up_the_stairs() -> void:
	var m := await _m()
	var lobby := Vector3(6, 0.1, 4)
	assert_true(m.navs[0].reachable(lobby, Vector3(6, 0.1, -20)), "lobby to the street")
	assert_true(m.navs[0].reachable(lobby, Vector3(6, 0.1, 16)), "lobby to triage")
	assert_true(m.navs[1].reachable(Vector3(6, 4.1, 10), Vector3(42, 4.1, 4)), "along the wards")
	var up := m.nav_target(Vector3(20, 0.1, 10), Vector3(6, 4.1, 4))
	var a: Rect2 = m.plan.rect_of(m.plan.room("stair_a0"))
	var b: Rect2 = m.plan.rect_of(m.plan.room("stair_b0"))
	var nearest := a if a.get_center().distance_to(Vector2(20, 10)) < b.get_center().distance_to(Vector2(20, 10)) else b
	assert_true(nearest.grow(2.0).has_point(Vector2(up.x, up.z)), "to go upstairs a zombie heads for the stair (%s)" % up)


func test_the_mission_fits_the_map() -> void:
	var m := await _m()
	assert_eq(m.data.errors, [], "the data reads")
	assert_eq(m.data.check(m), [], "spawns and zones stand where people can stand")
	assert_gt(m.spawns.size(), 3)
	assert_true(m.zones.has("roof"), "the way out is on the roof")
	var bought := m.interactables.filter(func(it: Interactable) -> bool: return it is PropPart)
	assert_eq(bought.size(), m.plan.bought_doors().size(), "a door in every opening to buy")


func test_a_game_starts_on_it_and_a_door_opens() -> void:
	var g := await new_game("city", "hospital")
	assert_true(g.map is HospitalMap, "the hospital mission plays on its own map")
	await seconds(1.0)
	var p := g.local_player.global_position
	assert_near(p.y, 0.0, 0.3, "the player stands on the corridor's floor (at %s)" % p)
	var doors := g.interactables.values().filter(func(it: Interactable) -> bool: return it is PropPart)
	assert_gt(doors.size(), 0)
	var near: PropPart = doors[0]
	for d: PropPart in doors:
		if d.global_position.distance_to(p) < near.global_position.distance_to(p):
			near = d
	g.players[1].pos = near.global_position + Vector3(0, 0, -1.0)
	assert_true(g.host_interact(1, near.iid), "a right-click reaches it")
	assert_true(near.is_open, "and opens it")
