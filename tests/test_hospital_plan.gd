extends TestCase
## The hospital map's plan (S323, scripts/world/plans/hospital.json read by MapPlan): sections
## joined by doors bought with points, at a player's scale, with loops to run zombies round and
## spawns that never wake under the nose of whoever opened the door. Judged before anything is built.


func _plan() -> MapPlan:
	var p := MapPlan.load_plan("hospital")
	assert_true(p != null, "the plan loads")
	return p


func test_the_plan_reads_without_mistakes() -> void:
	var p := _plan()
	assert_eq(p.errors, [], "no broken references, every opening on the wall two rooms share, no rooms overlapping")
	assert_gt(p.sections.size(), 4)
	assert_true(p.floors().size() >= 3, "ground, wards and roof")


func test_rooms_joined_without_a_bought_door_are_one_section() -> void:
	var p := _plan()
	for o: Dictionary in p.openings:
		if int(o.get("price", 0)) == 0:
			assert_eq(p.room(o.a).section, p.room(o.b).section, "free opening %s - %s stays in one section" % [o.a, o.b])
		else:
			assert_true(p.room(o.a).section != p.room(o.b).section, "bought door %s - %s joins two sections" % [o.a, o.b])
	for l: Dictionary in p.links:
		assert_eq(p.room(l.a).section, p.room(l.b).section, "stair %s - %s stays in one section" % [l.a, l.b])


func test_doors_bought_open_the_map_a_section_at_a_time() -> void:
	var p := _plan()
	var start := p.reachable([])
	for id: String in start:
		assert_eq(p.room(id).section, p.start, "with nothing bought only the start (%s) is reached" % id)
	var all := p.reachable(p.bought_doors())
	assert_eq(all.size(), p.rooms.size(), "with every door bought every room is reached")
	var ways_out := p.bought_doors().filter(func(i: int) -> bool:
		return p.room(p.openings[i].a).section == p.start or p.room(p.openings[i].b).section == p.start)
	assert_gt(ways_out.size(), 1, "two ways on from the start: the players choose")
	for s: Dictionary in p.sections:
		if s.id != p.start:
			assert_gt(p.doors_into(s.id).size(), 0, "section %s has a door to buy" % s.id)


func test_everything_is_at_a_players_scale() -> void:
	var p := _plan()
	for r: Dictionary in p.rooms:
		var size := p.size_of(r)
		var short := minf(size.x, size.y)
		match String(r.kind):
			"corridor":
				assert_true(short >= MapPlan.CORRIDOR_MIN and short <= MapPlan.CORRIDOR_MAX, "%s is %.1f m wide" % [r.id, short])
			"stair":
				assert_true(short >= MapPlan.STAIR_MIN, "%s: two flights and a well (%.1f m)" % [r.id, short])
			"room", "ward", "lobby":
				assert_true(short >= MapPlan.ROOM_MIN and short <= MapPlan.ROOM_MAX, "%s: %.1f m across" % [r.id, short])
	for o: Dictionary in p.openings:
		assert_true(float(o.width) >= MapPlan.DOOR_MIN, "opening %s - %s is wide enough to pass" % [o.a, o.b])


func test_there_are_loops_to_run_zombies_round() -> void:
	var p := _plan()
	assert_true(p.has_loop([p.start]), "the start has a loop")
	var every: Array = p.sections.map(func(s: Dictionary) -> String: return s.id)
	assert_true(p.has_loop(every, true), "a loop through several sections once the doors are bought")
	assert_gt(p.loop_sections(), 2, "the big loop passes through three sections or more")


func test_spawns_wake_out_of_sight_of_the_door_just_bought() -> void:
	var p := _plan()
	for s: Dictionary in p.sections:
		var spawns := p.spawns.filter(func(k: Dictionary) -> bool: return k.section == s.id)
		if s.id != "F":
			assert_gt(spawns.size(), 1, "section %s has two ways in for zombies or more" % s.id)
		for k: Dictionary in spawns:
			assert_eq(p.room(k.room).section, s.id, "a spawn of %s lies in one of its rooms" % s.id)
			assert_true(p.on_edge(p.room(k.room), k.at), "spawn %s at %s is on its room's outer wall (a window, a gate)" % [k.room, k.at])
			for i: int in p.doors_into(s.id):
				var o: Dictionary = p.openings[i]
				if int(p.room(o.a).floor) != int(p.room(k.room).floor):
					continue # a door on another floor
				var d := Vector2(k.at[0], k.at[1]).distance_to(Vector2(o.at[0], o.at[1]))
				assert_gt(d, MapPlan.SPAWN_DOOR_MIN, "spawn %s is %.1f m from the door into %s" % [k.room, d, s.id])
