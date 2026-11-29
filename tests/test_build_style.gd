extends TestCase
## Build styles (S326): how a building is finished, as data (scripts/world/styles/<name>.json):
## every layer of its walls, its floor, ceiling, stair, windows, doorways and lamps, each colour a
## range a building's seed picks from. A plan names its style and overrides it by section, room
## kind or room; the same seed gives the same look on every peer.


func test_every_style_reads_and_has_every_part() -> void:
	var names := BuildStyle.names()
	for want: String in ["hospital_1930", "hospital_2010", "civic_1900"]:
		assert_true(names.has(want), "style %s exists" % want)
	for n: String in names:
		var s := BuildStyle.load_style(n)
		assert_true(s != null, "%s loads" % n)
		if s == null:
			continue
		assert_eq(s.errors, [], "%s reads without errors" % n)
		for part: String in s.parts():
			assert_true(s.data.has(part), "%s has its %s" % [n, part])


func test_a_look_is_resolved_to_colours_the_same_for_the_same_seed() -> void:
	var s := BuildStyle.load_style("hospital_1930")
	var a := s.look(1234, "corr_a")
	var b := s.look(1234, "corr_a")
	assert_eq(a.field.colour, b.field.colour, "same seed, same room: same paint")
	assert_true(a.field.colour is Color, "colours are Colors")
	var layer: Dictionary = (a.walls as Array)[0]
	assert_true(layer.colour is Color, "every layer's colour is resolved")
	assert_true(a.floor.colour is Color and a.stair.tread is Color, "floor and stair colours too")


func test_buildings_vary_within_their_style() -> void:
	var s := BuildStyle.load_style("hospital_1930")
	var differ := 0
	for seed in 8:
		var a := s.look(seed, "ward1")
		var b := s.look(seed + 100, "ward1")
		var ca: Color = a.field.colour
		var cb: Color = b.field.colour
		if not ca.is_equal_approx(cb):
			differ += 1
		assert_lt(absf(ca.get_luminance() - cb.get_luminance()), 0.25, "two buildings of one style stay close in value")
	assert_gt(differ, 4, "but most pairs of buildings differ")
	# rooms of one building vary a little, never far
	var r1: Color = s.look(7, "ward1").field.colour
	var r2: Color = s.look(7, "ward2").field.colour
	assert_lt(absf(r1.get_luminance() - r2.get_luminance()), 0.02, "a hospital paints its rooms alike")


func test_the_hospital_plan_assigns_styles_by_room() -> void:
	var plan := MapPlan.load_plan("hospital")
	var fin := BuildStyle.Finish.new(plan)
	assert_eq(fin.style_of(plan.room("corr_a")).name, "hospital_1930", "the old hospital's corridors")
	assert_eq(fin.style_of(plan.room("xray")).name, "hospital_2010", "radiology was refurbished")
	assert_eq(fin.style_of(plan.room("stair_a0")).name, "hospital_1930")
	var forced := BuildStyle.Finish.new(plan, "civic_1900")
	assert_eq(forced.style_of(plan.room("xray")).name, "civic_1900", "an override puts one style everywhere")
