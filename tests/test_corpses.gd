extends TestCase
## The dead of a devastated town (S263): CorpseKit freezes the zombies' looks into lying meshes,
## batches them, and the town's wrecks get bodies by the map's devastation.


func test_every_pose_is_one_mesh_lying_on_the_ground() -> void:
	for pose: String in CorpseKit.POSES:
		var m := CorpseKit.mesh(CorpseKit.look_id(0), pose)
		assert_true(m != null and m.get_surface_count() == 1, "%s: one surface" % pose)
		var box := m.get_aabb()
		assert_near(box.position.y, 0.0, 0.01, "%s: on the ground" % pose)
		var tall := 1.5 if pose == "slumped" else 0.75   # slumped sits against something
		assert_lt(box.size.y, tall, "%s: lying, not standing (%.2f m high)" % [pose, box.size.y])
		assert_gt(maxf(box.size.x, box.size.z), 0.9, "%s: a whole body" % pose)


func test_same_look_and_pose_is_cached_and_eyes_do_not_glow() -> void:
	var a := CorpseKit.mesh(CorpseKit.look_id(3), "back")
	assert_eq(a, CorpseKit.mesh(CorpseKit.look_id(3), "back"), "built once")
	var m := CorpseKit.material(a.surface_get_material(0), "burnt") as StandardMaterial3D
	assert_false(m.emission_enabled, "a dead body's eyes are out")
	assert_true(m.albedo_color.v < 0.3, "burnt is dark")


func test_place_batches_by_look_pose_and_state_and_is_capped() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	var list := CorpseKit.row(Transform3D.IDENTITY, 6, rng)
	for c: Dictionary in list:
		c.look = 0
	var root := CorpseKit.place(list)
	add_child(root)
	assert_eq(root.get_child_count(), 1, "six of one look on their backs: one MultiMesh")
	var mmi := root.get_child(0) as MultiMeshInstance3D
	assert_eq(mmi.multimesh.instance_count, 6)
	root.free()
	var many := CorpseKit.heap(Transform3D.IDENTITY, Config.CORPSES_MAX + 20, rng)
	var r2 := CorpseKit.place(many)
	var total := 0
	for c: MultiMeshInstance3D in r2.get_children():
		total += c.multimesh.instance_count
	assert_eq(total, Config.CORPSES_MAX, "capped")
	r2.free()


func test_devastation_puts_bodies_by_the_wrecks() -> void:
	assert_eq(float(Config.DEVASTATION_CORPSES[0]), 0.0, "a calm area has none")
	assert_gt(float(Config.DEVASTATION_CORPSES[3]), float(Config.DEVASTATION_CORPSES[1]), "more the worse it is")
