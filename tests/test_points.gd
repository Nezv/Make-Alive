extends TestCase
## Points and bought doors (S324): hits, kills, headshots, limbs and revives earn points on the
## host; a door with a price opens for everyone when a player who has the points right-clicks
## it, and wakes the section behind it; shut, it stops players and zombies alike.


func _zombie(g: Game) -> Zombie:
	var z := g.spawn_zombie(Zombie.Type.WALKER, g.local_player.global_position + Vector3(0, 0, -4))
	z.set_physics_process(false)
	return z


func test_players_start_with_points_and_earn_more_by_fighting() -> void:
	var g := await new_game()
	assert_eq(g.points.of(1), Config.POINTS_START, "everyone starts with a little")
	var z := _zombie(g)
	g.hit_zombie(1, z, Humanoid.Part.TORSO, z.global_position, Vector3.FORWARD, 1)
	assert_eq(g.points.of(1), Config.POINTS_START + int(Config.POINTS.hit), "a hit pays")
	g.hit_zombie(1, z, Humanoid.Part.HEAD, z.global_position, Vector3.FORWARD, 9999)
	var want := Config.POINTS_START + int(Config.POINTS.hit) * 2 + int(Config.POINTS.kill) + int(Config.POINTS.headshot)
	assert_eq(g.points.of(1), want, "a headshot kill pays more")
	await frames(2)
	assert_eq(int(g.points_view.get(1, -1)), want, "the player's own game knows")
	assert_true(g.hud.points_label.text.contains(str(want)), "and the HUD shows it (%s)" % g.hud.points_label.text)


func test_points_are_spent_only_when_there_are_enough() -> void:
	var p := Points.new()
	p.join(1)
	assert_false(p.spend(1, Config.POINTS_START + 1), "not enough")
	assert_eq(p.of(1), Config.POINTS_START, "nothing taken")
	assert_true(p.spend(1, Config.POINTS_START), "exactly enough")
	assert_eq(p.of(1), 0)


func _door(g: Game, name: String) -> PropPart:
	for it: Interactable in g.interactables.values():
		if it is PropPart and (it as PropPart).label == name:
			return it
	return null


func test_a_door_is_bought_with_points_and_wakes_its_section() -> void:
	var g := await new_game("city", "hospital")
	var calls := spy(g)
	var door := _door(g, "doors to radiology")
	assert_true(door != null, "the door to radiology is in place")
	assert_eq(door.price, 750)
	var m := g.map as HospitalMap
	var through := door.global_position + Vector3(0.0, 0.1, 0.0)
	assert_true(m.navs[0].is_blocked(through), "shut, it closes the way for zombies")
	assert_false(m.awake("B"), "radiology sleeps")
	g.set_physics_process(false)
	g.players[1].pos = door.global_position + Vector3(-1.0, 0, 0)
	g.points.spend(1, g.points.of(1)) # broke
	assert_true(g.host_interact(1, door.iid))
	assert_false(door.is_open, "no points, no door")
	assert_true(door.prompt().contains("750"), "its price is on the prompt (%s)" % door.prompt())
	g.points.add(1, 1000)
	assert_true(g.host_interact(1, door.iid))
	assert_true(door.is_open, "bought, it opens")
	assert_eq(g.points.of(1), 250, "and costs its price")
	assert_false(m.navs[0].is_blocked(through), "the way is open")
	assert_true(m.awake("B"), "radiology wakes")
	assert_eq(count(calls, &"on_door_bought"), 1)
	g.host_interact(1, door.iid)
	assert_true(door.is_open, "a bought door stays open")
	assert_eq(g.points.of(1), 250, "and is never paid twice")


func test_only_awake_sections_send_zombies() -> void:
	var g := await new_game("city", "hospital")
	var m := g.map as HospitalMap
	var asleep: Array = m.data.closets.filter(func(c: Dictionary) -> bool: return not m.closet_awake(c))
	assert_gt(asleep.size(), 0, "closets wait behind shut doors")
	for i in 30:
		var c := g.director.pick_closet(1)
		assert_true(m.closet_awake(c), "a horde comes from an open section (%s)" % c.get("id", ""))
