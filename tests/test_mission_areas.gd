extends TestCase
## Mission areas (S051): each mission is a map of its own, its POI and the streets round it
## (`CityData.AREAS`), closed at its edge by barricades across every street that leaves it, a ring
## of îlot silhouettes past the edge, built within a time limit; the whole town only as `town`.

static var _maps := {} # area -> [CityMap, milliseconds to build]: built once for every test


func _area(id: String) -> CityMap:
	if not _maps.has(id):
		var t0 := Time.get_ticks_msec()
		var m := CityMap.new(true, PackedVector2Array(), id)
		_maps[id] = [m, Time.get_ticks_msec() - t0]
	return _maps[id][0]


func test_an_area_map_is_made_for_a_mission_and_the_town_only_on_request() -> void:
	var m := GameMap.create("city", "batalhao") as CityMap
	assert_eq(m.area_id, "batalhao", "a mission on the city map builds its area")
	m.root.free()
	assert_true(GameMap.NAMES.has("town"))
	var free := GameMap.create("city", "") as CityMap
	assert_eq(free.area_id, "terminal", "free play on the city is the terminal's area")
	free.root.free()


func test_each_area_holds_its_places_inside_its_bounds() -> void:
	for id: String in CityData.AREAS:
		var m := _area(id)
		assert_gt(m.area.size(), 2, "%s has a bounds polygon" % id)
		for poi: String in CityData.AREAS[id].pois:
			assert_true(m.in_area(m.poi_pos(poi)), "%s: %s inside" % [id, poi])
		assert_lt(m.area_km2(), 2.5, "%s: far smaller than the town (%.2f km2)" % [id, m.area_km2()])
		m.mission = id
		assert_eq(m.data.bounds, m.area, "%s: the data's bounds are the area" % id)
		assert_eq(m.data.check(m), [], "%s: the mission's data fits its area" % id)


func test_only_the_areas_pois_are_built() -> void:
	var m := _area("hospital")
	assert_true(m.hospital.has("pad"), "the hospital")
	assert_false(m.batalhao.has("pad"), "not the barracks across town")
	assert_false(m.mirante.has("gate"), "not the hill")
	var t := _area("terminal")
	assert_true(t.terminal.has("platform") and t.prefeitura.has("pad"), "the run ends at the Prefeitura: both built")


func test_nothing_walks_out_of_the_area() -> void:
	for id: String in CityData.AREAS:
		var m := _area(id)
		var bounds := Rect2(m.area[0], Vector2.ZERO)
		for p: Vector2 in m.area:
			bounds = bounds.expand(p)
		var outside := Vector3(bounds.position.x - 12.0, 0, bounds.get_center().y)
		assert_true(m.nav.is_blocked(outside), "%s: past the edge is closed to walkers" % id)
		assert_false(m.is_walkable(outside), id)
		assert_false(m.nav.is_blocked(m.player_spawn_point(0)), "%s: the start is open" % id)


func test_every_street_out_is_closed_by_a_barricade() -> void:
	for id: String in CityData.AREAS:
		var m := _area(id)
		assert_gt(m.edge_blocks.size(), 0, "%s: streets leave it" % id)
		var names := {}
		for p: Dictionary in m.edge_props:
			names[p.name] = true
			assert_true(m.in_area(p.at), "%s: the barricade stands inside the edge" % id)
		for n: String in names:
			assert_true(Elements.ALL.has(n), "%s: barricades are library elements (%s)" % [id, n])
		for b: Dictionary in m.edge_blocks:
			var at: Vector3 = b.at
			assert_true(m.nav.is_blocked(at), "%s: the street is shut at %s" % [id, at])
		m.mission = id
		assert_true(m.props != null, "%s: the barricades are placed with the data" % id)


func test_past_the_edge_the_town_is_silhouettes() -> void:
	var m := _area("prefeitura")
	var detailed := 0
	var silhouettes := 0
	for il: Dictionary in m.blocks.ilots:
		if il.silhouette:
			silhouettes += 1
			assert_false(m.in_area(Vector3(il.centre.x, 0, il.centre.y)), "a silhouette lies outside")
		else:
			detailed += 1
	assert_gt(detailed, 0)
	assert_gt(silhouettes, 0, "a ring of blocks past the edge")


func test_the_meshes_are_cut_into_tiles_for_culling() -> void:
	var m := _area("hospital")
	var tiles := m.root.find_children("tile_*", "MeshInstance3D", true, false)
	assert_gt(tiles.size(), 4, "the area's meshes are tiles")
	var spans: Array[float] = []
	for t: MeshInstance3D in tiles:
		var box := t.get_aabb()
		spans.append(maxf(box.size.x, box.size.z))
	spans.sort()
	# A face is kept whole in the tile its centre is in, so a long one (a silhouette's side, a
	# garden wall) stretches its tile; most tiles are their size, none is the whole area.
	assert_lt(spans[spans.size() / 2], Config.AREA_TILE * 1.5, "the median tile is about its size")
	assert_lt(spans[-1], Config.AREA_TILE * 6.0, "no tile is the whole area")


func test_each_area_builds_in_time() -> void:
	for id: String in CityData.AREAS:
		_area(id)
		var ms: int = _maps[id][1]
		print("[area] %s: %d ms, %.2f km2" % [id, ms, (_maps[id][0] as CityMap).area_km2()])
		assert_lt(ms, Config.AREA_BUILD_MS, "%s built in %d ms" % [id, ms])
