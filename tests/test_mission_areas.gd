extends TestCase
## Each mission is its own map (S051): the area of the town round its POI (CityData.AREAS), built
## alone, closed at its edges by barricades where open ground crosses them, the rest of the town
## silhouettes; the whole town stays behind `--map=town`.

static var _built := {} # area id -> CityMap, each built once for the whole file (and timed then)
static var _ms := {}


static func after_all() -> void:
	for m: CityMap in _built.values():
		if m.root.get_parent() == null:
			m.root.free()
	_built.clear()


func _area(id: String) -> CityMap:
	if not _built.has(id):
		var t := Time.get_ticks_msec()
		_built[id] = CityMap.new(true, PackedVector2Array(), id)
		_ms[id] = Time.get_ticks_msec() - t
	return _built[id]


func test_every_mission_has_an_area_round_its_poi() -> void:
	for id: String in Missions.INFO:
		assert_true(CityData.AREAS.has(id), "%s has an area" % id)
		var poly := CityData.area(id)
		assert_true(Geometry2D.is_point_in_polygon(CityData.to_plan(CityData.POIS[id].at), poly), "%s's POI is inside its area" % id)
		for p: Vector2 in CityData.POIS[id].lot:
			assert_true(Geometry2D.is_point_in_polygon(CityData.to_plan(p), poly), "%s's whole lot is inside" % id)
		for p in poly:
			assert_true(Geometry2D.is_point_in_polygon(p, CityMap.edge_polygon()), "%s's area is inside the town" % id)
	assert_eq(CityData.area_id(""), CityData.AREA_FREE_PLAY, "free play has the terminal's area")


func test_each_area_builds_alone_and_in_time() -> void:
	for id: String in CityData.AREAS:
		var m := _area(id)
		assert_eq(m.area, id)
		assert_lt(float(_ms[id]), Config.AREA_BUILD_MS, "%s builds in %d ms" % [id, _ms[id]])
		assert_lt(m.area_km2(), 1.0, "%s is a part of the town, not all of it" % id)
		assert_true(m.in_area(m.poi_pos(id)), "%s stands in it" % id)
		for other: String in CityData.POIS:
			if other != id and not m.in_area(m.poi_pos(other)):
				assert_true(m.landmarks.has(other), "%s still knows where %s is" % [id, other])
		var detailed := 0
		for il: Dictionary in m.blocks.ilots:
			if not il.silhouette:
				detailed += 1
		assert_lt(float(detailed), m.blocks.ilots.size() * 0.5, "%s: most of the town is only silhouettes" % id)
		var tiles := m.root.get_node("Buildings").get_child_count()
		assert_gt(tiles, 4.0, "%s's buildings are split into tiles to be culled" % id)
		assert_lt(tiles, 120.0, "%s: not so many tiles the draw calls pile up (%d)" % [id, tiles])
		for t: MeshInstance3D in m.root.get_node("Props").get_children():
			assert_gt(t.visibility_range_end, 0.0, "%s: small props fade out at range" % id)


func test_nobody_walks_out_of_an_area() -> void:
	for id: String in CityData.AREAS:
		var m := _area(id)
		var outside := 0
		var open := 0
		for r in m.gh:
			for c in m.gw:
				if m.nav.solid[r * m.gw + c] == 1:
					continue
				open += 1
				if not Geometry2D.is_point_in_polygon(m.lo + Vector2(c + 0.5, r + 0.5) * m.cell, m.boundary):
					outside += 1
		assert_gt(open, 100.0, "%s has ground to walk" % id)
		assert_eq(outside, 0, "%s: no open cell past the edge" % id)


func test_open_ground_crossing_the_edge_is_barricaded() -> void:
	var space: PhysicsDirectSpaceState3D = null
	for id: String in CityData.AREAS:
		var m := _area(id)
		assert_gt(m.edge_gaps.size(), 0.0, "%s's streets run on past its edge" % id)
		var kinds := {}
		for gap: Dictionary in m.edge_gaps:
			kinds[gap.kind] = true
			assert_true(["bus", "pileup", "military", "blocks", "fence"].has(gap.kind), "a gap is closed by something seen")
		if id == "terminal":
			assert_gt(kinds.size(), 1.0, "the terminal's edge is closed in more than one way")
	# Walk into one: the line is solid.
	var m := _area("terminal")
	add_child(m.root)
	await frames(2)
	space = m.root.get_world_3d().direct_space_state
	for gap: Dictionary in m.edge_gaps:
		var a: Vector2 = gap.a
		var b: Vector2 = gap.b
		var mid := (a + b) * 0.5
		var inward := (m._area_centre() - mid).normalized()
		var from := Vector3(mid.x, m.ground_y(Vector3(mid.x, 0, mid.y)) + 1.0, mid.y) + Vector3(inward.x, 0, inward.y) * 6.0
		var to := from - Vector3(inward.x, 0, inward.y) * 12.0
		var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(from, to, Config.LAYER_WORLD))
		assert_false(hit.is_empty(), "the %s across the edge at %s stops a walker" % [gap.kind, mid])
	m.root.get_parent().remove_child(m.root)


func test_a_mission_loads_only_its_area_and_free_play_the_terminals() -> void:
	var g := await new_game("city", "hospital")
	var m: CityMap = g.map
	assert_eq(m.area, "hospital", "the hospital's mission is the hospital's map")
	for s: Dictionary in m.spawns:
		assert_true(m.contains(s.at), "players start inside it")
	for z: Dictionary in m.zones.values():
		var at: Vector3 = z.box[0] if z.has("box") else Vector3.ZERO
		assert_true(m.contains(at), "the mission's zone %s is inside it" % z.id)
	for c: Dictionary in m.data.closets:
		assert_true(m.contains(c.at), "zombies come from inside it (%s)" % c.id)
	assert_true(GameMap.NAMES.has("town"), "the whole town is still there for tools")
	var free := GameMap.create("city", "")
	assert_eq((free as CityMap).area, CityData.AREA_FREE_PLAY)
	free.root.free()

