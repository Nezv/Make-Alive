extends TestCase
## The wall stack (S326): a wall face dressed in layers that follow its floor line (skirting,
## wainscot, rails, field, cornice), raking with a stair, cut round openings, clipped under what
## hangs above. Never one plain surface.


func _verts(b: MeshKit.Builder) -> PackedVector3Array:
	var arrays := b.mesh().surface_get_arrays(0)
	return arrays[Mesh.ARRAY_VERTEX]


## A face on z = 0 looking +z: u is x, y is y, d is z.
func _face() -> WallStack.Face:
	return WallStack.Face.new(Vector3.ZERO, Vector3.RIGHT, Vector3.UP, Vector3.BACK)


func _look(style := "hospital_1930") -> Dictionary:
	return BuildStyle.load_style(style).look(1, "test")


func test_lines_take_the_lower_of_two_and_find_where_they_cross() -> void:
	var a := PackedVector2Array([Vector2(0, 0), Vector2(4, 4)])
	var b := PackedVector2Array([Vector2(0, 2), Vector2(4, 2)])
	var m := WallStack.min_line(a, b)
	assert_near(WallStack.at(m, 1.0), 1.0, 0.001, "below the crossing, a")
	assert_near(WallStack.at(m, 3.0), 2.0, 0.001, "above it, b")
	assert_true(Array(m).any(func(p: Vector2) -> bool: return p.is_equal_approx(Vector2(2, 2))), "the crossing is a point of the line")
	var spans := WallStack.spans_below(a, b, 0.5) # where a + 0.5 stays under b
	assert_eq(spans.size(), 1)
	assert_near(float(spans[0][0]), 0.0, 0.001)
	assert_near(float(spans[0][1]), 1.5, 0.001)


func test_a_flat_wall_is_dressed_in_layers() -> void:
	var b := MeshKit.Builder.new()
	b.use_patterns()
	var floor := PackedVector2Array([Vector2(0, 0), Vector2(6, 0)])
	var ceiling := PackedVector2Array([Vector2(0, 3.7), Vector2(6, 3.7)])
	WallStack.dress(b, _face(), floor, ceiling, [], _look())
	var low := 0.0
	var mid := 0.0
	var top := 0.0
	for p in _verts(b):
		if p.y < 0.1:
			low = maxf(low, p.z)
		elif p.y > 2.0 and p.y < 3.0:
			mid = maxf(mid, p.z)
		elif p.y > 3.6:
			top = maxf(top, p.z)
	assert_gt(low, 0.015, "a skirting stands out at the foot (%.3f)" % low)
	assert_lt(mid, 0.01, "the field is flat paint (%.3f)" % mid)
	assert_gt(top, 0.05, "a cornice under the ceiling (%.3f)" % top)
	assert_gt(b.count, 60, "many faces, not one quad (%d)" % b.count)


func test_openings_cut_the_layers_below_their_head() -> void:
	var b := MeshKit.Builder.new()
	b.use_patterns()
	var floor := PackedVector2Array([Vector2(0, 0), Vector2(6, 0)])
	var ceiling := PackedVector2Array([Vector2(0, 3.7), Vector2(6, 3.7)])
	var door := Rect2(2.0, 0.0, 1.2, 2.2)
	WallStack.dress(b, _face(), floor, ceiling, [door], _look())
	for p in _verts(b):
		if p.x > 2.15 and p.x < 3.05 and p.y < 2.1:
			assert_true(false, "nothing in the doorway (a vertex at %s)" % p)
			return
	assert_true(true)


func test_the_stack_rakes_with_a_stair_and_stays_under_a_soffit() -> void:
	var b := MeshKit.Builder.new()
	b.use_patterns()
	# up a flight from u = 2 to u = 5.3, two metres
	var floor := PackedVector2Array([Vector2(0, 0), Vector2(2, 0), Vector2(5.3, 2.0), Vector2(8, 2.0)])
	var ceiling := PackedVector2Array([Vector2(0, 2.4), Vector2(3, 2.4), Vector2(3.01, 7.7), Vector2(8, 7.7)])
	WallStack.dress(b, _face(), floor, ceiling, [], _look())
	var feet := 0
	for p in _verts(b):
		if p.x < 2.95:
			assert_lt(p.y, 2.41, "nothing above the soffit at u %.2f (y %.2f)" % [p.x, p.y])
			if p.y > 2.41:
				return
		if p.z > 0.03 and p.y < WallStack.at(floor, p.x) + 0.3: # low down, only the cove skirting's foot reaches this far out
			feet += 1
			assert_near(p.y, WallStack.at(floor, p.x), 0.03, "the skirting's foot lies on the floor line at u %.2f" % p.x)
	assert_gt(feet, 3, "the skirting runs along the band, up the flight and along the landing")


func test_styles_dress_differently() -> void:
	var counts := {}
	for st: String in ["hospital_1930", "hospital_2010", "civic_1900"]:
		var b := MeshKit.Builder.new()
		b.use_patterns()
		WallStack.dress(b, _face(), PackedVector2Array([Vector2(0, 0), Vector2(6, 0)]),
			PackedVector2Array([Vector2(0, 3.7), Vector2(6, 3.7)]), [], _look(st))
		counts[st] = b.count
	assert_true(counts.hospital_1930 != counts.hospital_2010 and counts.hospital_2010 != counts.civic_1900,
		"three styles, three stacks (%s)" % counts)
