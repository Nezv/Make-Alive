extends TestCase
## Stairs at true proportions (S326): risers under 18 cm, goings near 30 cm (2R + G about 63 cm),
## nosed treads over set-back risers, strings, the soffit, a balustrade round the well and one
## handrail running on from flight to flight. The ramp underfoot stays the collision.


func _layout() -> StairKit.Layout:
	# a cage 6 m wide and 8.6 m deep, its front at -z, floors 4 m apart (the hospital's stair A)
	return StairKit.Layout.new(Rect2(24, 11.4, 6, 8.6), 0, 4.0)


func test_proportions_are_a_real_stairs() -> void:
	var l := _layout()
	assert_lt(l.rise, Config.STAIR_RISE_MAX + 0.001, "rise %.3f" % l.rise)
	assert_near(l.rise * l.risers, 2.0, 0.001, "risers make half a storey")
	assert_gt(l.going, 0.27, "going %.3f" % l.going)
	assert_lt(l.going, 0.33)
	assert_near(2.0 * l.rise + l.going, 0.63, 0.04, "2R + G")
	assert_gt(l.landing, Config.STAIR_LANDING_MIN - 0.001, "landing %.2f" % l.landing)
	assert_near(l.band + l.run + l.landing, 8.6, 0.001, "band, flight and landing fill the cage")
	assert_near(l.flight * 2.0 + l.well, 6.0, 0.001, "two flights and the well fill its width")


func test_flights_are_nosed_treads_over_risers() -> void:
	var l := _layout()
	var b := MeshKit.Builder.new()
	var kit := StairKit.new(b, MeshKit.Builder.new(), BuildStyle.load_style("hospital_1930").look(1, "stair_a0"))
	kit.flights(l, 0.0, true, true)
	assert_eq(kit.treads.size(), 2 * (l.risers - 1), "every tread of both flights")
	for t: Dictionary in kit.treads:
		assert_near(float(t.nosing), Config.STAIR_NOSING, 0.001, "each tread overhangs its riser")
	assert_gt(b.count, 400, "treads, risers, strings, soffits and the balustrade (%d)" % b.count)


func test_the_handrail_runs_on_without_a_gap() -> void:
	var l := _layout()
	var kit := StairKit.new(MeshKit.Builder.new(), MeshKit.Builder.new(), BuildStyle.load_style("hospital_1930").look(1, "stair_a0"))
	kit.flights(l, 0.0, true, true)
	var path: PackedVector3Array = kit.handrail
	assert_gt(path.size(), 4)
	for i in path.size() - 1:
		assert_lt(path[i].distance_to(path[i + 1]), 4.0, "one rail from point to point")
	# over the middle of flight 1 (the low half of the cage across) it is ~0.9 m above the nosings
	var want := l.band + l.run * 0.5
	var height := -1.0
	for i in path.size() - 1:
		var p := l.local(path[i])
		var q := l.local(path[i + 1])
		if p.y < l.flight + 0.2 and q.y < l.flight + 0.2 and (p.x - want) * (q.x - want) <= 0.0 and absf(q.x - p.x) > 0.01:
			height = lerpf(path[i].y, path[i + 1].y, (want - p.x) / (q.x - p.x))
	assert_gt(height, 0.0, "the rail passes over flight 1")
	var nosings := l.rise + (l.run * 0.5) * l.rise / l.going
	assert_near(height - nosings, Config.STAIR_RAIL_H, 0.12, "rail height over the pitch line")
