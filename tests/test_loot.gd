extends TestCase
## S106: loot tables by container kind (`Config.LOOT_TABLES`), rarity tiers with a colour, rolls
## seeded by the map and the container's iid so every peer and every retry agrees.


func test_every_table_rolls_only_things_that_exist() -> void:
	for kind: String in Config.LOOT_TABLES:
		for s in 200:
			var got := Loot.roll(kind, s)
			var rolls: Array = Config.LOOT_TABLES[kind].rolls
			assert_true(got.size() >= 1 and got.size() <= int(rolls[1]), "%s rolled %d things" % [kind, got.size()])
			for e: Dictionary in got:
				assert_true(Loot.valid(e.item), "%s: %s is an item or a calibre" % [kind, e.item])
				assert_gt(e.n, 0)
				assert_true(e.rarity >= 0 and e.rarity < Loot.Rarity.COUNT)


func test_the_same_seed_rolls_the_same() -> void:
	var a := Loot.seed_for("corridor", 2)
	assert_eq(a, Loot.seed_for("corridor", 2), "the same on every peer")
	assert_true(a != Loot.seed_for("corridor", 3), "each container its own")
	assert_true(a != Loot.seed_for("mirante", 2), "each map its own")
	for kind: String in Config.LOOT_TABLES:
		assert_eq(Loot.roll(kind, a), Loot.roll(kind, a), kind + ": the same roll every time")


func test_tables_differ_by_kind_and_rare_things_are_rare() -> void:
	var med := 0
	var ammo := 0
	var rare := 0
	var n := 2000
	for s in n:
		for e: Dictionary in Loot.roll("medical_cabinet", s):
			if e.item in ["medkit", "bandage", "painkillers"]:
				med += 1
		for e: Dictionary in Loot.roll("ammo_crate", s):
			if e.item.begins_with("ammo:"):
				ammo += 1
		for e: Dictionary in Loot.roll("lootbox", s):
			if e.rarity >= Loot.Rarity.RARE:
				rare += 1
	assert_gt(med, n * 0.9, "a medicine cabinet holds medicine")
	assert_gt(ammo, n * 0.9, "an ammo crate holds rounds")
	assert_gt(rare, 0, "rare things turn up")
	assert_lt(rare, n * 0.25, "but rarely")


func test_found_ammo_scales_with_difficulty() -> void:
	var s := 0
	while not Loot.roll("ammo_crate", s)[0].item.begins_with("ammo:"):
		s += 1
	var normal: int = Loot.roll("ammo_crate", s, 1.0)[0].n
	assert_gt(Loot.roll("ammo_crate", s, 1.5)[0].n, normal, "easy finds more")
	assert_lt(Loot.roll("ammo_crate", s, 0.5)[0].n, normal, "hard finds less")


func test_each_rarity_has_a_colour_and_the_best_one_shows() -> void:
	for r in Loot.Rarity.COUNT:
		assert_true(Config.LOOT_RARITY[r].colour is Color, "rarity %d has a colour" % r)
	var mix := [{ "item": "bandage", "n": 1, "rarity": Loot.Rarity.COMMON }, { "item": "frag", "n": 1, "rarity": Loot.Rarity.RARE }]
	assert_eq(Loot.best(mix), Loot.Rarity.RARE)
	var box := Lootbox.new()
	box.fill(mix)
	assert_eq(box.rarity, Loot.Rarity.RARE)
	assert_true(box.glow_colour().is_equal_approx(Config.LOOT_RARITY[Loot.Rarity.RARE].colour), "the light inside is the best thing's colour")
	box.free()


func test_a_rolled_lootbox_gives_everything_that_fits_and_keeps_the_rest() -> void:
	var g := await new_game()
	var calls := spy(g)
	var box := g.lootbox
	box.fill([{ "item": "bandage", "n": 2, "rarity": Loot.Rarity.COMMON }, { "item": "ammo:%d" % Weapons.Ammo.MM9, "n": 30, "rarity": Loot.Rarity.COMMON }])
	g.players[1].inventory.add(Inventory.BANDAGE, Inventory.ITEMS[Inventory.BANDAGE].cap - 1)
	g.players[1].pos = box.global_position + Vector3(-1.0, 0, 0)
	assert_true(g.host_interact(1, box.iid))
	assert_true(box.opened)
	assert_eq(g.players[1].inventory.count(Inventory.BANDAGE), Inventory.ITEMS[Inventory.BANDAGE].cap, "one bandage fitted")
	assert_eq(count(calls, &"on_loot_received"), 2, "the bandage and the rounds")
	assert_eq(box.contents.size(), 1, "the other bandage stays in the box")
	assert_true(box.prompt() != "", "and it can still be taken")
	g.players[1].inventory.remove(Inventory.BANDAGE, 1)
	g.host_interact(1, box.iid)
	assert_true(box.contents.is_empty())
	assert_eq(box.prompt(), "")


func test_a_map_lootbox_without_fixed_loot_rolls_from_its_table() -> void:
	var data := MapAreas.CORRIDOR.duplicate(true)
	data.lootboxes[0].erase("loot")
	data.lootboxes[0]["kind"] = "medical_cabinet"
	var md := MapData.new()
	md.name = "corridor"
	md.raw = data
	var root := Node3D.new()
	var built := md.build_interactables(root)
	var box: Lootbox = built.lootboxes[0]
	assert_eq(box.contents, Loot.roll("medical_cabinet", Loot.seed_for("corridor", box.iid)), "seeded by the map and its iid")
	root.free()
