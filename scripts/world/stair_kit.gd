class_name StairKit
extends RefCounted
## Stairs at true proportions (S326), finished by a style: nosed treads over set-back risers,
## a string on each side (the wall's carries the skirting, the well's the balustrade), the sloping
## soffit under every flight, the landing slab with its own nosing, a balustrade round the well
## (rods, wrought bars, glass, or steel posts) and one handrail running on from flight to flight
## and floor to floor; a rail on the wall side where the style has one. Only what is seen: the
## collision stays the ramps and slabs PlanBuilder makes.
##
## A switchback in a cage (`Layout`): flight 1 rises along the cage's low side (across 0) from the
## band at its front to the half landing at its back, flight 2 rises back along the high side to
## the next floor's band. `along` runs from the cage's inner front face, `across` from its inner
## low side.

var b: MeshKit.Builder
var glass: MeshKit.Builder        ## glass balustrade panes (a see-through material)
var look: Dictionary
var treads: Array = []            ## [{ at: Vector3 (nosing middle), nosing }] every tread built
var handrail := PackedVector3Array() ## the balustrade's rail, level after level
var wall_rails: Array = []        ## PackedVector3Array per wall rail


func _init(builder: MeshKit.Builder, glass_builder: MeshKit.Builder, room_look: Dictionary) -> void:
	b = builder
	glass = glass_builder
	look = room_look


## Where a switchback stands in its cage and its proportions.
class Layout:
	var rect: Rect2       ## the cage inside its walls (plan x, z)
	var front: int        ## 0 -z, 1 +z, 2 -x, 3 +x: the short side its doors are on
	var H: float          ## floor to floor
	var along_z: bool
	var length: float     ## inner, front to back
	var width: float      ## inner, side to side
	var band := Config.PLAN_STAIR_BAND
	var risers := 12      ## per flight
	var rise := 0.0
	var going := 0.0
	var run := 0.0        ## a flight's length in plan, first riser to last
	var landing := 0.0
	var well := Config.STAIR_WELL
	var flight := 0.0     ## a flight's width
	var front_inset := 0.0 ## from the room's edge to the cage's inner front face (half the wall)
	var _o := Vector2.ZERO
	var _al := Vector2.ZERO
	var _ac := Vector2.ZERO

	func _init(inner: Rect2, front_: int, h: float) -> void:
		rect = inner
		front = front_
		H = h
		along_z = front <= 1
		length = rect.size.y if along_z else rect.size.x
		width = rect.size.x if along_z else rect.size.y
		match front:
			0:
				_o = rect.position
				_al = Vector2(0, 1)
				_ac = Vector2(1, 0)
			1:
				_o = Vector2(rect.position.x, rect.end.y)
				_al = Vector2(0, -1)
				_ac = Vector2(1, 0)
			2:
				_o = rect.position
				_al = Vector2(1, 0)
				_ac = Vector2(0, 1)
			_:
				_o = Vector2(rect.end.x, rect.position.y)
				_al = Vector2(-1, 0)
				_ac = Vector2(0, 1)
		risers = ceili(H * 0.5 / Config.STAIR_RISE_MAX - 1e-6)
		rise = H * 0.5 / risers
		var room := length - band - Config.STAIR_LANDING_MIN
		going = clampf(room / (risers - 1), Config.STAIR_GOING_MIN, Config.STAIR_GOING)
		run = going * (risers - 1)
		landing = length - band - run
		flight = (width - well) * 0.5

	## The plan point (x, z) at `along`, `across`.
	func point(along: float, across: float) -> Vector2:
		return _o + _al * along + _ac * across

	func at3(along: float, across: float, y: float) -> Vector3:
		var p := point(along, across)
		return Vector3(p.x, y, p.y)

	## (along, across) of a world point.
	func local(p: Vector3) -> Vector2:
		var q := Vector2(p.x, p.z) - _o
		return Vector2(q.dot(_al), q.dot(_ac))

	func dir_along() -> Vector3:
		return Vector3(_al.x, 0, _al.y)

	func dir_across() -> Vector3:
		return Vector3(_ac.x, 0, _ac.y)

	## A basis whose x runs across, y up, z along.
	func basis() -> Basis:
		return Basis(dir_across(), Vector3.UP, dir_along())

	## Height of the nosings' line of flight 1 (k = 1) or 2 (k = 2) above a level at `y`, at `along`.
	func nosing(k: int, y: float, along: float) -> float:
		if k == 1:
			return y + rise + (along - band) * rise / going
		return y + H * 0.5 + rise + (band + run - along) * rise / going

	## The flights' middles and the landing's, for the way up (world points where the feet are).
	func path(y: float) -> Array:
		return [at3(band * 0.5, width * 0.5, y), at3(band + run * 0.5, flight * 0.5, y + H * 0.25),
			at3(band + run + landing * 0.5, width * 0.5, y + H * 0.5), at3(band + run * 0.5, width - flight * 0.5, y + H * 0.75),
			at3(band * 0.5, width * 0.5, y + H)]


# --- Building ----------------------------------------------------------------------------------

func _box(l: Layout, along: float, across: float, y: float, size: Vector3, colour: Color, bevel := 0.006, tilt := 0.0) -> void:
	var basis := l.basis()
	if tilt != 0.0:
		basis = basis * Basis(Vector3.RIGHT, -tilt)
	b.rbox(size, l.at3(along, across, y), colour, bevel, basis)


## One level's two flights and landing from the floor at `y`; `bottom`: nothing under it (the
## spandrel under flight 1 is closed); `top`: no flight above (the band's edge gets a rail).
func flights(l: Layout, y: float, bottom: bool, top: bool) -> void:
	var st: Dictionary = look.stair
	_flight(l, y, 1, bottom)
	_flight(l, y + l.H * 0.5, 2, false)
	_landing(l, y + l.H * 0.5)
	_balustrade(l, y, st.get("balustrade", {}))
	if top:
		_top_rail(l, y + l.H, st.get("balustrade", {}))
	if st.has("wall_rail"):
		_wall_rails(l, y, st.wall_rail)


func _flight(l: Layout, y0: float, k: int, bottom: bool) -> void:
	var st: Dictionary = look.stair
	var dirn := 1.0 if k == 1 else -1.0
	var s0 := l.band if k == 1 else l.band + l.run
	var c0 := 0.0 if k == 1 else l.width - l.flight
	var c1 := l.flight if k == 1 else l.width
	var cm := (c0 + c1) * 0.5
	var w := c1 - c0
	var n := l.risers
	var R := l.rise
	var G := l.going
	var tread: Color = st.tread
	var riser: Color = st.riser
	var nos: Color = st.nosing
	for i in n:
		var s := s0 + dirn * i * G
		# the riser, set back under the nosing
		var r_lo := y0 + i * R
		var r_hi := y0 + (i + 1) * R - Config.STAIR_TREAD
		if i == n - 1:
			r_hi = y0 + n * R - Config.STAIR_LANDING_SLAB * 0.2
		_box(l, s + dirn * 0.012, cm, (r_lo + r_hi) * 0.5, Vector3(w - 0.02, r_hi - r_lo, 0.024), riser, 0.002)
		if i == n - 1:
			break
		# the tread: from its nosing over the riser to the next riser
		var a := s - dirn * Config.STAIR_NOSING
		var e := s + dirn * G
		var top := y0 + (i + 1) * R
		b.pat(st.get("tread_pattern", "none"), 0.5)
		_box(l, (a + e) * 0.5, cm, top - Config.STAIR_TREAD * 0.5, Vector3(w - 0.02, Config.STAIR_TREAD, absf(e - a)), tread, 0.008)
		b.pat("none")
		if not nos.is_equal_approx(tread):
			_box(l, a + dirn * 0.03, cm, top + 0.0015, Vector3(w - 0.06, 0.004, 0.05), nos, 0.001)
		treads.append({ "at": l.at3(a, cm, top), "nosing": Config.STAIR_NOSING })
	# the waist under the steps, its soffit square to the slope
	var run := l.run
	var slope := atan2(R, G)
	var len := sqrt(run * run + (R * (n - 1)) * (R * (n - 1))) + 0.3
	var mid_s := s0 + dirn * run * 0.5
	var mid_y := y0 + R * (n - 1) * 0.5
	var drop := Config.STAIR_WAIST * 0.5 / cos(slope) + 0.02
	_box(l, mid_s, cm, mid_y - drop, Vector3(w, Config.STAIR_WAIST, len), st.soffit, 0.01, slope * dirn)
	# strings: the wall's (thick, flush with the skirting's foot) and the well's
	var sw := 0.05
	var top_off := 0.06
	for side: float in [c0 if k == 1 else c1, c1 if k == 1 else c0]:
		var at_wall := side == (c0 if k == 1 else c1)
		var across := side + (sw * 0.5 if side == c0 else -sw * 0.5)
		var hi := l.nosing(k, y0 if k == 1 else y0 - l.H * 0.5, s0 + dirn * run * 0.5) + top_off
		var lo := mid_y - drop * 2.0 - 0.05
		var h := hi - lo
		var sl := len - 0.25
		_box(l, mid_s, across, (hi + lo) * 0.5, Vector3(sw if at_wall else sw + 0.01, h * cos(slope), sl), st.string, 0.006, slope * dirn)
	if bottom and k == 1: # close the space under the bottom flight on the well's side
		var c := c1 - 0.03
		var p0 := l.at3(s0, c, y0)
		var p1 := l.at3(s0 + dirn * run, c, y0)
		var p2 := l.at3(s0 + dirn * run, c, y0 + R * (n - 1) - drop * 2.0)
		b._tri(p0, p1, p2, l.dir_across(), st.soffit)
		b._tri(p0, p2, p1, -l.dir_across(), st.soffit)


func _landing(l: Layout, y: float) -> void:
	var st: Dictionary = look.stair
	var a := l.band + l.run - Config.STAIR_NOSING
	var e := l.length
	var t := Config.STAIR_LANDING_SLAB
	_box(l, (a + e) * 0.5, l.width * 0.5, y - t * 0.5 - 0.01, Vector3(l.width - 0.01, t - 0.02, e - a), st.soffit, 0.01)
	b.pat(st.get("landing_pattern", "none"), 0.5)
	_box(l, (a + e) * 0.5, l.width * 0.5, y - 0.01, Vector3(l.width - 0.01, 0.02, e - a), st.landing, 0.004)
	b.pat("none")
	var nos: Color = st.nosing
	if not nos.is_equal_approx(st.tread):
		_box(l, a + 0.03, l.width * 0.5, y + 0.0015, Vector3(l.width - 0.04, 0.004, 0.05), nos, 0.001)


## Round the well: up flight 1, across the well's end on the landing, up flight 2.
func _balustrade(l: Layout, y: float, bal: Dictionary) -> void:
	if bal.is_empty():
		return
	var h := Config.STAIR_RAIL_H
	var c1 := l.flight - 0.03
	var c2 := l.width - l.flight + 0.03
	var s_lo := l.band
	var s_hi := l.band + l.run
	var ym := y + l.H * 0.5
	var pts := [
		l.at3(s_lo - 0.02, c1, y + l.rise + h),
		l.at3(s_hi, c1, ym + h),
		l.at3(s_hi + 0.04, c1, ym + h),
		l.at3(s_hi + 0.04, c2, ym + h),
		l.at3(s_hi - l.going, c2, ym + 2.0 * l.rise + h),
		l.at3(s_lo, c2, y + l.H + l.rise * 0.5 + h),
		l.at3(s_lo - 0.04, c2, y + l.H + h),
	]
	if not handrail.is_empty(): # on from the level below: across the well's front, on the band
		pts.push_front(l.at3(s_lo - 0.04, c1, y + h))
		pts.push_front(handrail[handrail.size() - 1])
	for p: Vector3 in pts:
		if handrail.is_empty() or not handrail[handrail.size() - 1].is_equal_approx(p):
			handrail.append(p)
	var rail: Color = bal.get("rail", bal.colour)
	var r := float(bal.get("rail_r", 0.03))
	b.tube(PackedVector3Array(pts), r, rail, 8)
	# what fills under it, on each flight and across the landing
	_infill(l, bal, y, 1, c1)
	_infill(l, bal, y + l.H * 0.5, 2, c2)
	_infill_flat(l, bal, s_hi + 0.04, c1, c2, ym, true)


## The infill under one flight's rail at `across`.
func _infill(l: Layout, bal: Dictionary, y0: float, k: int, across: float) -> void:
	var kind: String = bal.get("kind", "rods")
	var col: Color = bal.colour
	var n := l.risers
	var dirn := 1.0 if k == 1 else -1.0
	var s0 := l.band if k == 1 else l.band + l.run
	var base_y := y0 if k == 1 else y0 - l.H * 0.5
	match kind:
		"rods", "bars":
			for i in n - 1:
				for q: float in [0.28, 0.72]:
					var s := s0 + dirn * (i + q) * l.going
					var foot := y0 + (i + 1) * l.rise
					var top := l.nosing(k, base_y, s) + Config.STAIR_RAIL_H
					if kind == "rods":
						b.cyl(0.008, top - foot, l.at3(s, across, (top + foot) * 0.5), col, 6)
					else:
						_box(l, s, across, (top + foot) * 0.5, Vector3(0.016, top - foot, 0.016), col, 0.002)
			if kind == "bars": # newels at the flight's ends
				for s: float in [s0 - dirn * 0.05, s0 + dirn * (l.run + 0.02)]:
					var y := y0 if s == s0 - dirn * 0.05 else y0 + l.H * 0.5
					_box(l, s, across, y + 0.55, Vector3(0.1, 1.1, 0.1), col, 0.01)
					_box(l, s, across, y + 1.13, Vector3(0.14, 0.06, 0.14), col, 0.01)
		"glass":
			var a := s0 + dirn * 0.05
			var e := s0 + dirn * (l.run - 0.05)
			var lo_a := l.nosing(k, base_y, a) - l.rise + 0.06
			var lo_e := l.nosing(k, base_y, e) - l.rise + 0.06
			var hi_a := l.nosing(k, base_y, a) + Config.STAIR_RAIL_H - 0.06
			var hi_e := l.nosing(k, base_y, e) + Config.STAIR_RAIL_H - 0.06
			var nrm := l.dir_across()
			var p := [l.at3(a, across, lo_a), l.at3(e, across, lo_e), l.at3(e, across, hi_e), l.at3(a, across, hi_a)]
			glass._quad(p[0], p[1], p[2], p[3], nrm, bal.glass)
			glass._quad(p[0], p[3], p[2], p[1], -nrm, bal.glass)
			var m := 4
			for i in m: # the clamps holding it to the string
				var s := lerpf(a, e, (i + 0.5) / m)
				b.cyl(0.03, 0.02, l.at3(s, across, l.nosing(k, base_y, s) - l.rise + 0.1), col, 8, Basis(Vector3.FORWARD if l.along_z else Vector3.RIGHT, PI * 0.5))
		_: # steel posts and two mid rails
			var m := 3
			for i in m + 1:
				var s := s0 + dirn * l.run * i / m
				var foot := l.nosing(k, base_y, s) - l.rise * 0.5
				b.cyl(0.022, Config.STAIR_RAIL_H, l.at3(s, across, foot + Config.STAIR_RAIL_H * 0.5), col, 8)
			for f: float in [0.35, 0.65]:
				var pts := PackedVector3Array([l.at3(s0, across, l.nosing(k, base_y, s0) + Config.STAIR_RAIL_H * f),
					l.at3(s0 + dirn * l.run, across, l.nosing(k, base_y, s0 + dirn * l.run) + Config.STAIR_RAIL_H * f)])
				b.tube(pts, 0.012, col, 6)


## The infill under a level rail from (s, c_a) to (s, c_b) at height `y` (or along the band when `across_well` is false).
func _infill_flat(l: Layout, bal: Dictionary, s: float, c_a: float, c_b: float, y: float, _across_well: bool) -> void:
	var kind: String = bal.get("kind", "rods")
	var col: Color = bal.colour
	var h := Config.STAIR_RAIL_H
	var span := absf(c_b - c_a)
	match kind:
		"rods", "bars":
			var n := maxi(1, floori(span / 0.12))
			for i in n:
				var c := lerpf(c_a, c_b, (i + 0.5) / n)
				if kind == "rods":
					b.cyl(0.008, h, l.at3(s, c, y + h * 0.5), col, 6)
				else:
					_box(l, s, c, y + h * 0.5, Vector3(0.016, h, 0.016), col, 0.002)
		"glass":
			var nrm := l.dir_along()
			var p := [l.at3(s, c_a, y + 0.06), l.at3(s, c_b, y + 0.06), l.at3(s, c_b, y + h - 0.06), l.at3(s, c_a, y + h - 0.06)]
			glass._quad(p[0], p[1], p[2], p[3], nrm, bal.glass)
			glass._quad(p[0], p[3], p[2], p[1], -nrm, bal.glass)
		_:
			for f: float in [0.35, 0.65]:
				b.tube(PackedVector3Array([l.at3(s, c_a, y + h * f), l.at3(s, c_b, y + h * f)]), 0.012, col, 6)


## At the top of the cage: a rail along the band's edge over the void, from the wall to the well.
func _top_rail(l: Layout, y: float, bal: Dictionary) -> void:
	if bal.is_empty():
		return
	var h := Config.STAIR_RAIL_H
	var s := l.band - 0.04
	var c_b := l.width - l.flight + 0.03
	var pts := PackedVector3Array([l.at3(s, c_b, y + h), l.at3(s, 0.04, y + h)])
	handrail.append_array(pts)
	b.tube(pts, float(bal.get("rail_r", 0.03)), bal.get("rail", bal.colour), 8)
	_infill_flat(l, bal, s, 0.04, c_b, y, false)


## Rails on the walls beside the flights and the landing, on brackets.
func _wall_rails(l: Layout, y: float, wr: Dictionary) -> void:
	var col: Color = wr.colour
	var r := float(wr.get("r", 0.022))
	var h := Config.STAIR_RAIL_H
	var off := 0.07
	var ym := y + l.H * 0.5
	var lines := [
		[l.at3(l.band - 0.25, off, y + h), l.at3(l.band, off, y + l.rise + h), l.at3(l.band + l.run, off, ym + h), l.at3(l.length - 0.25, off, ym + h)],
		[l.at3(l.length - 0.25, l.width - off, ym + h), l.at3(l.band + l.run, l.width - off, ym + l.rise + h),
			l.at3(l.band, l.width - off, y + l.H + h), l.at3(l.band - 0.25, l.width - off, y + l.H + h)],
	]
	for pts: Array in lines:
		var pv := PackedVector3Array(pts)
		b.tube(pv, r, col, 8, -1.0, Transform3D.IDENTITY, true)
		wall_rails.append(pv)
		for i in pv.size() - 1: # brackets every 1.2 m
			var seg := pv[i + 1] - pv[i]
			var m := maxi(1, floori(seg.length() / 1.2))
			for j in m:
				var p := pv[i] + seg * ((j + 0.5) / m)
				var inward := l.dir_across() * (1.0 if pts == lines[0] else -1.0)
				b.tube(PackedVector3Array([p - inward * off, p - Vector3(0, 0.05, 0)]), 0.008, col, 5)
