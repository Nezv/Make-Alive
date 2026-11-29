extends TestCase
## S152 / S153: the lootbox, the ammo crate, the ammo carton and the dropped backpack wear their
## library models (tools/models/props/containers.py, carried.py), not boxes.


func _model_of(node: Node, elem: String) -> Node3D:
	for c in node.find_children(elem, "Node3D", true, false):
		if c.get_node_or_null("lod0/body") != null:
			return c
	return null


func test_each_container_wears_its_library_model() -> void:
	var things := { "lootbox": Lootbox.new(), "ammo_crate": AmmoCrate.new(), "ammo_carton": AmmoBox.new(), "backpack": Backpack.new() }
	(things.ammo_carton as AmmoBox).setup(Weapons.Ammo.MM9, 30)
	for elem: String in things:
		var node: Node3D = things[elem]
		var model := _model_of(node, elem)
		assert_true(model != null, elem + ": the library's model")
		var boxes := 0
		for mi: MeshInstance3D in node.find_children("*", "MeshInstance3D", true, false):
			if not _under(mi, model):
				boxes += 1
		assert_true(boxes <= (2 if elem == "lootbox" or elem == "ammo_carton" else 0), "%s: no box looks left beside it (%d)" % [elem, boxes])
		node.free()


func _under(n: Node, root: Node) -> bool:
	while n != null:
		if n == root:
			return true
		n = n.get_parent()
	return false


func test_the_lids_open_on_the_models_hinge() -> void:
	var box := Lootbox.new()
	var lid := PropModel.part(_model_of(box, "lootbox"), "lid")
	var shut := lid.transform
	box.try_open()
	for i in 30:
		box._process(0.1)
	assert_gt(box.opening, 0.95, "fully open")
	assert_gt((lid.transform.basis.z - shut.basis.z).length(), 1.0, "the lid's node turned")
	var front := lid.transform * Vector3(0, 0, -0.6)
	assert_gt(front.y, shut.origin.y + 0.3, "its front edge swung up, the hinge at the back")
	box.free()

	var crate := AmmoCrate.new()
	var clid := PropModel.part(_model_of(crate, "ammo_crate"), "lid")
	var cshut := clid.transform
	crate.use()
	crate._process(0.5)
	assert_gt(crate.opening, 0.5)
	assert_true(clid.transform != cshut, "the crate's lid moved")
	crate.free()


func test_the_models_stand_on_the_floor_and_fit_their_click_boxes() -> void:
	var pack := Backpack.new()
	var model := _model_of(pack, "backpack")
	var m := PropModel.load_model("backpack")
	var box: AABB = model.transform * AABB(Vector3(m.info.min[0], m.info.min[1], m.info.min[2]), m.size())
	assert_near(box.position.y, 0.0, 0.01, "the pack lies on the floor")
	assert_lt(box.size.y, 0.45, "on its back, not standing up")
	pack.free()


func test_a_carton_wears_its_calibres_colour_on_the_band() -> void:
	var a := AmmoBox.new()
	a.setup(Weapons.Ammo.GAUGE12, 8)
	var b := AmmoBox.new()
	b.setup(Weapons.Ammo.MM762, 30)
	var ma: GeometryInstance3D = _model_of(a, "ammo_carton").get_node("lod0/body")
	var mb: GeometryInstance3D = _model_of(b, "ammo_carton").get_node("lod0/body")
	assert_eq(ma.get_instance_shader_parameter(&"band"), Weapons.AMMO[Weapons.Ammo.GAUGE12].color)
	assert_eq(mb.get_instance_shader_parameter(&"band"), Weapons.AMMO[Weapons.Ammo.MM762].color)
	assert_true(ma.material_override == mb.material_override, "one material shared by every carton")
	a.free()
	b.free()


func test_a_container_left_empty_shows_it() -> void:
	var crate := AmmoCrate.new()
	var rounds := _model_of(crate, "ammo_crate")
	assert_true(crate.contents_visible(), "the packets inside while it has uses")
	for i in Config.AMMO_CRATE_USES:
		crate.use()
	assert_false(crate.contents_visible(), "an emptied crate is bare inside")
	crate.free()
	var box := Lootbox.new()
	box.try_open()
	assert_false(box.contents_visible(), "an opened lootbox has given its loot")
	box.free()
