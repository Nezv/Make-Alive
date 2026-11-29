class_name WallStack
extends RefCounted
## A wall face dressed in layers (S326), never one plain surface: the style's stack from the floor
## up (skirting, tiles or laminate or timber, a band, a cap or dado or crash rail, the paint, frames,
## a picture rail, the cornice), every layer following the face's floor line, so on a stair it
## rakes with the flight and turns at the landing; cut round openings (a door's architrave stops
## the skirting); clipped under whatever hangs above (a flight's soffit, a landing, the ceiling).
##
## A face is a plane: `u` along it, `y` up it (absolute), `d` out of it into the room. Lines are
## PackedVector2Array of (u, y) with u increasing (a near-vertical step is two points 5 mm apart).
## Profiles are PackedVector2Array of (d, w): `d` out of the wall, `w` square to the path in the
## face's plane, to its left (up for a path going +u), drawn round the solid with it on the left,
## so the outward normal of a segment is (dw, -dd).

const LAYERS := ["skirting", "panel", "moulding", "rail", "raised", "frames", "pilaster"]
const GAP_PAD := 0.004     ## sweeps stop this far short of an opening's edge


## A plane in the world: `p(u, y, d)` is the point `u` along, `y` up, `d` out.
class Face:
	var o: Vector3
	var a: Vector3
	var v: Vector3
	var n: Vector3

	func _init(origin: Vector3, along: Vector3, up: Vector3, out: Vector3) -> void:
		o = origin
		a = along
		v = up
		n = out

	func p(u: float, y: float, d: float) -> Vector3:
		return o + a * u + v * y + n * d

	func dir(du: float, dy: float) -> Vector3:
		return a * du + v * dy

	func basis() -> Basis:
		return Basis(a, v, n)


# --- Lines ------------------------------------------------------------------------------------

static func at(line: PackedVector2Array, u: float) -> float:
	var m := line.size()
	if m == 0:
		return 0.0
	if u <= line[0].x:
		return line[0].y
	for i in range(1, m):
		if u <= line[i].x:
			var p := line[i - 1]
			var q := line[i]
			if q.x - p.x < 1e-6:
				return q.y
			return lerpf(p.y, q.y, (u - p.x) / (q.x - p.x))
	return line[m - 1].y


static func flat(u0: float, u1: float, y: float) -> PackedVector2Array:
	return PackedVector2Array([Vector2(u0, y), Vector2(u1, y)])


static func shift(line: PackedVector2Array, dy: float) -> PackedVector2Array:
	var out := PackedVector2Array()
	for p in line:
		out.append(Vector2(p.x, p.y + dy))
	return out


## Every u where either line bends, inside [u0, u1], with both ends.
static func _breaks(a: PackedVector2Array, b: PackedVector2Array, u0: float, u1: float) -> PackedFloat32Array:
	var us := [u0, u1]
	for p in a:
		if p.x > u0 and p.x < u1:
			us.append(p.x)
	for p in b:
		if p.x > u0 and p.x < u1:
			us.append(p.x)
	us.sort()
	var out := PackedFloat32Array()
	for u: float in us:
		if out.is_empty() or u - out[out.size() - 1] > 1e-5:
			out.append(u)
	return out


static func _pick(a: PackedVector2Array, b: PackedVector2Array, lower: bool) -> PackedVector2Array:
	var out := PackedVector2Array()
	if a.is_empty() or b.is_empty():
		return out
	var u0 := maxf(a[0].x, b[0].x)
	var u1 := minf(a[a.size() - 1].x, b[b.size() - 1].x)
	if u1 < u0:
		return out
	var us := _breaks(a, b, u0, u1)
	for i in us.size():
		var u := us[i]
		var ya := at(a, u)
		var yb := at(b, u)
		if i > 0:
			var pu := us[i - 1]
			var fa := at(a, pu) - at(b, pu)
			var fb := ya - yb
			if fa * fb < 0.0:
				var t := fa / (fa - fb)
				var cu := lerpf(pu, u, t)
				out.append(Vector2(cu, at(a, cu)))
		out.append(Vector2(u, minf(ya, yb) if lower else maxf(ya, yb)))
	return out


## The lower of two lines everywhere, with the points where they cross.
static func min_line(a: PackedVector2Array, b: PackedVector2Array) -> PackedVector2Array:
	return _pick(a, b, true)


static func max_line(a: PackedVector2Array, b: PackedVector2Array) -> PackedVector2Array:
	return _pick(a, b, false)


## The stretches [u0, u1] where `line` + `h` stays at or under `top`.
static func spans_below(line: PackedVector2Array, top: PackedVector2Array, h: float) -> Array:
	var out: Array = []
	if line.is_empty() or top.is_empty():
		return out
	var u0 := maxf(line[0].x, top[0].x)
	var u1 := minf(line[line.size() - 1].x, top[top.size() - 1].x)
	var us := _breaks(line, top, u0, u1)
	var start := NAN
	var prev := 0.0
	for i in us.size():
		var u := us[i]
		var f := at(top, u) - at(line, u) - h
		if i == 0:
			if f >= -1e-5:
				start = u
		else:
			var pu := us[i - 1]
			if prev >= -1e-5 and f < -1e-5:
				var c := lerpf(pu, u, prev / (prev - f))
				out.append([start, c])
				start = NAN
			elif prev < -1e-5 and f >= -1e-5:
				start = lerpf(pu, u, prev / (prev - f))
		prev = f
	if not is_nan(start):
		out.append([start, u1])
	return out.filter(func(s: Array) -> bool: return float(s[1]) - float(s[0]) > 1e-3)


## The line between u0 and u1, its ends cut where they fall.
static func sub(line: PackedVector2Array, u0: float, u1: float) -> PackedVector2Array:
	var out := PackedVector2Array([Vector2(u0, at(line, u0))])
	for p in line:
		if p.x > u0 + 1e-5 and p.x < u1 - 1e-5:
			out.append(p)
	out.append(Vector2(u1, at(line, u1)))
	return out


## [a, b] intervals left of `keep` once every interval of `cuts` is taken out.
static func subtract(keep: Array, cuts: Array) -> Array:
	var out := keep.duplicate()
	for c: Array in cuts:
		var next: Array = []
		for k: Array in out:
			var a := float(k[0])
			var b := float(k[1])
			var ca := float(c[0])
			var cb := float(c[1])
			if cb <= a or ca >= b:
				next.append(k)
				continue
			if ca > a:
				next.append([a, ca])
			if cb < b:
				next.append([cb, b])
		out = next
	return out.filter(func(s: Array) -> bool: return float(s[1]) - float(s[0]) > 0.01)


# --- Geometry ---------------------------------------------------------------------------------

## A profile (d, w) swept along `path` (u, y) on `face`, mitred at every bend, its open ends capped.
static func sweep(b: MeshKit.Builder, face: Face, path: PackedVector2Array, prof: PackedVector2Array, colour: Color,
		closed := false) -> void:
	var m := path.size()
	var k := prof.size()
	if m < 2 or k < 2:
		return
	var nseg := m if closed else m - 1
	var tang: Array[Vector2] = []
	for i in nseg:
		var t := path[(i + 1) % m] - path[i]
		tang.append(t.normalized() if t.length() > 1e-6 else Vector2.RIGHT)
	var offs: Array[Vector3] = []   # in-plane offset per unit w, per path point
	var wdir: Array[Vector3] = []   # its direction, for normals
	for i in m:
		var t0: Vector2
		var t1: Vector2
		if closed:
			t0 = tang[(i - 1 + m) % m]
			t1 = tang[i % nseg]
		else:
			t0 = tang[maxi(i - 1, 0)]
			t1 = tang[mini(i, nseg - 1)]
		var l0 := Vector2(-t0.y, t0.x)
		var l1 := Vector2(-t1.y, t1.x)
		var mit := (l0 + l1) / maxf(1.0 + l0.dot(l1), 0.25)
		offs.append(face.dir(mit.x, mit.y))
		wdir.append(face.dir(mit.x, mit.y).normalized())
	# the profile's normals at each end of each segment (smooth across gentle turns)
	var sn: Array[Vector2] = []
	for j in k - 1:
		var dd := prof[j + 1] - prof[j]
		sn.append(Vector2(dd.y, -dd.x).normalized() if dd.length() > 1e-7 else Vector2.RIGHT)
	var nrm := func(j: int, end: bool, i: int) -> Vector3:
		var s: Vector2 = sn[j]
		var other := j + (1 if end else -1)
		if other >= 0 and other < sn.size() and s.dot(sn[other]) > 0.8:
			s = (s + sn[other]).normalized()
		return (face.n * s.x + wdir[i] * s.y).normalized()
	var pts := func(i: int, j: int) -> Vector3:
		return face.p(path[i].x, path[i].y, prof[j].x) + offs[i] * prof[j].y
	for i in nseg:
		var i1 := (i + 1) % m
		for j in k - 1:
			var p00: Vector3 = pts.call(i, j)
			var p01: Vector3 = pts.call(i, j + 1)
			var p10: Vector3 = pts.call(i1, j)
			var p11: Vector3 = pts.call(i1, j + 1)
			if p00.distance_squared_to(p01) < 1e-12:
				continue
			var n00: Vector3 = nrm.call(j, false, i)
			var n01: Vector3 = nrm.call(j, true, i)
			var n10: Vector3 = nrm.call(j, false, i1)
			var n11: Vector3 = nrm.call(j, true, i1)
			b._tri3(p00, p10, p11, n00, n10, n11, colour, colour, colour)
			b._tri3(p00, p11, p01, n00, n11, n01, colour, colour, colour)
	if closed:
		return
	var poly := prof.duplicate()
	if poly[poly.size() - 1].is_equal_approx(poly[0]):
		poly.remove_at(poly.size() - 1)
	else:
		if absf(poly[poly.size() - 1].x) > 1e-5:
			poly.append(Vector2(0.0, poly[poly.size() - 1].y))
		if absf(poly[0].x) > 1e-5:
			poly.append(Vector2(0.0, poly[0].y))
	var tris := Geometry2D.triangulate_polygon(poly)
	if tris.is_empty():
		return
	for e: int in [0, m - 1]:
		var t3 := face.dir(tang[0].x, tang[0].y) if e == 0 else face.dir(tang[nseg - 1].x, tang[nseg - 1].y)
		var out := (-t3 if e == 0 else t3).normalized()
		for q in range(0, tris.size(), 3):
			var c := []
			for r in 3:
				var pp := poly[tris[q + r]]
				c.append(face.p(path[e].x, path[e].y, pp.x) + offs[e] * pp.y)
			b._tri(c[0], c[1], c[2], out, colour)


## A flat sheet at depth `d` between the lines `lo` and `hi` over [u0, u1], in the builder's
## current pattern; with `edges` its top and both ends are closed back to the wall.
static func strip(b: MeshKit.Builder, face: Face, lo: PackedVector2Array, hi: PackedVector2Array, u0: float, u1: float,
		d: float, colour: Color, edges := true) -> void:
	if u1 - u0 < 1e-3:
		return
	var top := max_line(sub(lo, u0, u1), sub(hi, u0, u1))
	var low := sub(lo, u0, u1)
	var us := _breaks(low, top, u0, u1)
	for i in us.size() - 1:
		var ua := us[i]
		var ub := us[i + 1]
		var la := at(low, ua)
		var lb := at(low, ub)
		var ha := at(top, ua)
		var hb := at(top, ub)
		if ha - la < 1e-4 and hb - lb < 1e-4:
			continue
		b._quad(face.p(ua, la, d), face.p(ub, lb, d), face.p(ub, hb, d), face.p(ua, ha, d), face.n, colour)
		if edges and d > 0.002:
			var t := Vector2(ub - ua, hb - ha).normalized()
			b._quad(face.p(ua, ha, 0.0), face.p(ub, hb, 0.0), face.p(ub, hb, d), face.p(ua, ha, d), face.dir(-t.y, t.x).normalized(), colour)
	if edges and d > 0.002:
		for e: float in [u0, u1]:
			var l := at(low, e)
			var h := at(top, e)
			if h - l > 1e-4:
				b._quad(face.p(e, l, 0.0), face.p(e, h, 0.0), face.p(e, h, d), face.p(e, l, d), face.a * (-1.0 if e == u0 else 1.0), colour)


## `strip` with openings cut out: each Rect2 of `gaps` (u, y) leaves the sheet below and above it.
static func sheet(b: MeshKit.Builder, face: Face, lo: PackedVector2Array, hi: PackedVector2Array, gaps: Array, d: float,
		colour: Color, edges := true) -> void:
	var u0 := maxf(lo[0].x, hi[0].x)
	var u1 := minf(lo[lo.size() - 1].x, hi[hi.size() - 1].x)
	var cuts := [u0, u1]
	for g: Rect2 in gaps:
		for u: float in [g.position.x, g.end.x]:
			if u > u0 and u < u1:
				cuts.append(u)
	cuts.sort()
	for i in cuts.size() - 1:
		var a: float = cuts[i]
		var e: float = cuts[i + 1]
		if e - a < 1e-3:
			continue
		var mid := (a + e) * 0.5
		var bands: Array = [[lo, hi]]
		for g: Rect2 in gaps:
			if mid <= g.position.x or mid >= g.end.x:
				continue
			var next: Array = []
			for band: Array in bands:
				next.append([band[0], min_line(band[1], flat(a - 1.0, e + 1.0, g.position.y))])
				next.append([max_line(band[0], flat(a - 1.0, e + 1.0, g.end.y)), band[1]])
			bands = next
		for band: Array in bands:
			strip(b, face, band[0], band[1], a, e, d, colour, edges)


## A box on the face: `size` along (u, y, d), centred at (u, y, d).
static func box(b: MeshKit.Builder, face: Face, u: float, y: float, d: float, size: Vector3, colour: Color, bevel := 0.004) -> void:
	b.rbox(size, face.p(u, y, d), colour, bevel, face.basis())


## A paint's colour tagged with its surface class ({ colour, class: brick | metal | paint | tile }).
static func surface(paint: Dictionary) -> Color:
	var c: Color = paint.colour
	match String(paint.get("class", "")):
		"brick": return MeshKit.surf(c, MeshKit.BRICK)
		"metal": return MeshKit.surf(c, MeshKit.METAL)
		"paint": return MeshKit.surf(c, MeshKit.PAINT)
		"tile": return MeshKit.surf(c, MeshKit.TILE)
	return c


## A moulding all round an opening `r` (u, y), standing out from its edge: a window's surround.
static func surround(b: MeshKit.Builder, face: Face, r: Rect2, prof: PackedVector2Array, colour: Color) -> void:
	var path := PackedVector2Array([Vector2(r.position.x, r.position.y), Vector2(r.position.x, r.end.y),
		Vector2(r.end.x, r.end.y), Vector2(r.end.x, r.position.y)])
	sweep(b, face, path, prof, colour, true)


# --- Profiles -----------------------------------------------------------------------------------

static func profile(kind: String, h := 0.15) -> PackedVector2Array:
	var p: Array = []
	match kind:
		"cove": # coved terrazzo: the floor curving up into a flat face
			p = [[0.05, 0.0], [0.034, 0.004], [0.024, 0.012], [0.019, 0.026], [0.018, 0.04], [0.018, h - 0.01], [0.012, h], [0.0, h]]
		"cove_sheet": # sheet vinyl turned up over a cove former, capped
			p = [[0.03, 0.0], [0.016, 0.006], [0.008, 0.016], [0.006, 0.03], [0.006, h - 0.006], [0.003, h], [0.0, h]]
		"square":
			p = [[0.016, 0.0], [0.016, h - 0.006], [0.012, h], [0.0, h]]
		"ogee":
			p = [[0.024, 0.0], [0.024, h * 0.62], [0.019, h * 0.66], [0.019, h * 0.72], [0.022, h * 0.8], [0.017, h * 0.9],
				[0.009, h * 0.96], [0.004, h], [0.0, h]]
		"bullnose": # a tile cap over the tiles' top edge
			p = [[0.0, -0.022], [0.012, -0.022], [0.02, -0.016], [0.024, -0.006], [0.024, 0.004], [0.019, 0.013], [0.01, 0.019], [0.0, 0.021]]
		"dado":
			p = [[0.0, -0.032], [0.01, -0.032], [0.016, -0.026], [0.016, -0.016], [0.024, -0.008], [0.026, 0.004], [0.02, 0.016],
				[0.01, 0.022], [0.0, 0.022]]
		"crash": # a crash rail standing off the wall on brackets (closed)
			p = [[0.035, -0.07], [0.062, -0.07], [0.075, -0.055], [0.078, -0.02], [0.078, 0.02], [0.075, 0.055], [0.062, 0.07],
				[0.035, 0.07], [0.035, -0.07]]
		"picture_rail":
			p = [[0.0, -0.03], [0.012, -0.03], [0.016, -0.02], [0.02, -0.004], [0.016, 0.008], [0.006, 0.014], [0.0, 0.014]]
		"cornice_cove": # hangs from the ceiling line (w below it)
			p = [[0.0, -0.13], [0.008, -0.13], [0.012, -0.118], [0.02, -0.09], [0.035, -0.06], [0.06, -0.034], [0.09, -0.016],
				[0.12, -0.006], [0.13, 0.0]]
		"cornice_classic":
			p = [[0.0, -0.26], [0.014, -0.26], [0.018, -0.25], [0.018, -0.23], [0.03, -0.215], [0.035, -0.19], [0.06, -0.17],
				[0.065, -0.15], [0.065, -0.13], [0.09, -0.11], [0.13, -0.07], [0.15, -0.05], [0.16, -0.04], [0.16, -0.02],
				[0.19, -0.012], [0.2, 0.0]]
		"angle": # the suspended ceiling's edge trim
			p = [[0.0, -0.026], [0.003, -0.026], [0.003, -0.003], [0.024, -0.003], [0.024, 0.0]]
		"bead":
			p = [[0.0, 0.0], [0.006, 0.003], [0.01, 0.009], [0.011, 0.015], [0.009, 0.021], [0.005, 0.025], [0.0, 0.027]]
		"architrave_flat": # w out from the opening's edge
			p = [[0.0, 0.0], [0.018, 0.0], [0.022, 0.006], [0.022, 0.055], [0.016, 0.07], [0.0, 0.07]]
		"architrave_classic":
			p = [[0.0, 0.0], [0.026, 0.0], [0.03, 0.008], [0.03, 0.02], [0.024, 0.026], [0.024, 0.06], [0.032, 0.07],
				[0.032, 0.085], [0.02, 0.1], [0.0, 0.1]]
		"frame_steel":
			p = [[0.0, 0.0], [0.014, 0.0], [0.014, 0.05], [0.0, 0.05]]
		"string_course": # a stone band at a floor line, outside
			p = [[0.0, -0.1], [0.04, -0.1], [0.05, -0.085], [0.05, -0.02], [0.065, -0.005], [0.065, 0.03], [0.045, 0.045], [0.0, 0.045]]
		"cornice_out": # the crowning cornice, hanging from the roof line
			p = [[0.0, -0.42], [0.03, -0.42], [0.04, -0.38], [0.04, -0.33], [0.07, -0.3], [0.08, -0.26], [0.13, -0.22], [0.15, -0.18],
				[0.15, -0.14], [0.22, -0.1], [0.3, -0.06], [0.34, -0.04], [0.34, 0.0], [0.0, 0.0]]
		"flashing": # a metal capping strip, outside
			p = [[0.0, -0.12], [0.004, -0.12], [0.004, -0.02], [0.04, -0.02], [0.04, 0.0], [0.0, 0.0]]
		"surround": # a stone frame round a window, out from its edge
			p = [[0.0, 0.0], [0.035, 0.0], [0.04, 0.012], [0.04, 0.13], [0.025, 0.15], [0.0, 0.15]]
		"surround_flat":
			p = [[0.0, 0.0], [0.02, 0.0], [0.02, 0.09], [0.0, 0.09]]
		_:
			p = [[0.012, 0.0], [0.012, h], [0.0, h]]
	var out := PackedVector2Array()
	for q: Array in p:
		out.append(Vector2(q[0], q[1]))
	return out


static func _span_w(prof: PackedVector2Array) -> Vector2:
	var lo := INF
	var hi := -INF
	for q in prof:
		lo = minf(lo, q.y)
		hi = maxf(hi, q.y)
	return Vector2(lo, hi)


# --- The stack ----------------------------------------------------------------------------------

## Dress one face: the field from `floor` to `ceiling` (unless `field` is off: a stair cage paints
## its walls floor by floor), then every layer of `look.walls`; `gaps` are the openings (Rect2 in
## (u, y)). Doorways standing on this floor line get the style's architrave.
static func dress(b: MeshKit.Builder, face: Face, floor: PackedVector2Array, ceiling: PackedVector2Array, gaps: Array,
		look: Dictionary, field := true) -> void:
	if floor.size() < 2 or ceiling.size() < 2:
		return
	if field:
		var paint: Dictionary = look.field
		b.pat(paint.get("pattern", "none"))
		sheet(b, face, floor, ceiling, gaps, Config.WALL_FIELD_D, surface(paint), false)
		b.pat("none")
	var arch: Dictionary = look.get("doorway", {})
	var aprof := profile(arch.get("architrave", "none")) if arch.get("architrave", "none") != "none" else PackedVector2Array()
	var apad := _span_w(aprof).y if not aprof.is_empty() else 0.0
	for g: Rect2 in gaps:
		var base := at(floor, g.get_center().x)
		if not aprof.is_empty() and absf(g.position.y - base) < 0.05 and g.end.y < at(ceiling, g.get_center().x) - 0.15:
			var path := PackedVector2Array([Vector2(g.position.x, base), Vector2(g.position.x, g.end.y),
				Vector2(g.end.x, g.end.y), Vector2(g.end.x, base)])
			sweep(b, face, path, aprof, arch.colour)
	for layer: Dictionary in look.walls:
		_layer(b, face, floor, ceiling, gaps, layer, apad)


static func _layer(b: MeshKit.Builder, face: Face, floor: PackedVector2Array, ceiling: PackedVector2Array, gaps: Array,
		L: Dictionary, apad: float) -> void:
	var colour: Color = L.colour
	match String(L.layer):
		"skirting":
			var prof := profile(L.get("profile", "square"), float(L.get("h", 0.15)))
			_sweep_cut(b, face, floor, prof, colour, ceiling, gaps, apad)
		"panel":
			var lo := shift(ceiling, -float(L.from_top)) if L.has("from_top") else shift(floor, float(L.get("from", 0.0)))
			var hi := shift(ceiling, -float(L.to_top)) if L.has("to_top") else shift(floor, float(L.get("to", 1.0)))
			hi = min_line(hi, ceiling)
			b.pat(L.get("pattern", "none"), float(L.get("par", 0.0)))
			sheet(b, face, lo, hi, _padded(gaps, apad, floor), float(L.get("d", 0.01)), colour)
			b.pat("none")
		"moulding", "rail":
			var prof := profile(L.get("profile", "dado"))
			var top := L.has("at_top")
			var path := shift(ceiling, -float(L.at_top)) if top else shift(floor, float(L.get("at", 0.9)))
			var spans := _sweep_cut(b, face, path, prof, colour, ceiling if not top else PackedVector2Array(), gaps, apad,
				floor if top else PackedVector2Array())
			if L.layer == "rail":
				var every := float(L.get("every", 1.2))
				for s: Array in spans:
					var u := float(s[0]) + 0.15
					while u < float(s[1]) - 0.1:
						box(b, face, u, at(path, u), 0.02, Vector3(0.03, 0.05, 0.04), L.get("bracket", colour))
						u += every
		"raised":
			_raised(b, face, floor, ceiling, gaps, L, apad)
		"frames":
			_frames(b, face, floor, ceiling, gaps, L, apad)
		"pilaster":
			_pilasters(b, face, floor, ceiling, gaps, L, apad)


## Openings grown by the architrave's width (what stops at them stops at the architrave).
static func _padded(gaps: Array, pad: float, floor: PackedVector2Array) -> Array:
	if pad <= 0.0:
		return gaps
	var out := []
	for g: Rect2 in gaps:
		var base := at(floor, g.get_center().x)
		out.append(g.grow_individual(pad, 0.0 if g.position.y <= base + 0.05 else pad, pad, pad))
	return out


## Sweep `prof` along `path`, kept under `ceiling` (when given), above `floor` + 0.3 (when given),
## and stopped short of every opening its band crosses. Returns the spans it was built over.
static func _sweep_cut(b: MeshKit.Builder, face: Face, path: PackedVector2Array, prof: PackedVector2Array, colour: Color,
		ceiling: PackedVector2Array, gaps: Array, apad: float, floor := PackedVector2Array()) -> Array:
	var w := _span_w(prof)
	var spans: Array = [[path[0].x, path[path.size() - 1].x]]
	if not ceiling.is_empty():
		spans = spans_below(path, ceiling, w.y)
	if not floor.is_empty():
		var lifted: Array = []
		for s: Array in spans_below(floor, shift(path, w.x), 0.3):
			lifted.append(s)
		var keep: Array = []
		for s: Array in spans:
			for l: Array in lifted:
				var a := maxf(float(s[0]), float(l[0]))
				var e := minf(float(s[1]), float(l[1]))
				if e > a:
					keep.append([a, e])
		spans = keep
	if not floor.is_empty(): # under the ceiling: only along its gentle stretches, never up a step in it
		var steep: Array = []
		for i in path.size() - 1:
			var dd := path[i + 1] - path[i]
			if absf(dd.y) > absf(dd.x) * 1.2:
				steep.append([path[i].x - 0.02, path[i + 1].x + 0.02])
		spans = subtract(spans, steep)
	var cuts: Array = []
	for g: Rect2 in gaps:
		var hit := false
		for u: float in [g.position.x, g.get_center().x, g.end.x]:
			var y := at(path, u)
			if y + w.x < g.end.y and y + w.y > g.position.y:
				hit = true
		if hit:
			cuts.append([g.position.x - apad - GAP_PAD, g.end.x + apad + GAP_PAD])
	spans = subtract(spans, cuts)
	for s: Array in spans:
		sweep(b, face, sub(path, float(s[0]), float(s[1])), prof, colour)
	return spans


## Timber wainscot: boards from `from` to `to`, raised panels every `every` framed by a bead.
static func _raised(b: MeshKit.Builder, face: Face, floor: PackedVector2Array, ceiling: PackedVector2Array, gaps: Array,
		L: Dictionary, apad: float) -> void:
	var lo := shift(floor, float(L.get("from", 0.2)))
	var hi := min_line(shift(floor, float(L.get("to", 1.0))), ceiling)
	var g2 := _padded(gaps, apad, floor)
	sheet(b, face, lo, hi, g2, 0.014, L.colour)
	var bead := profile("bead")
	var frame: Color = L.get("frame", L.colour)
	for piece: Array in _pieces(floor, ceiling, g2, float(L.get("to", 1.0)) + 0.05):
		var a := float(piece[0])
		var e := float(piece[1])
		var n := maxi(1, roundi((e - a) / float(L.get("every", 0.9))))
		var w := (e - a) / n
		for i in n:
			var ua := a + i * w + 0.07
			var ub := a + (i + 1) * w - 0.07
			if ub - ua < 0.2:
				continue
			var m := 0.07
			var loop := PackedVector2Array([Vector2(ua, at(lo, ua) + m), Vector2(ub, at(lo, ub) + m),
				Vector2(ub, at(hi, ub) - m), Vector2(ua, at(hi, ua) - m)])
			if loop[3].y - loop[0].y < 0.2:
				continue
			sweep(b, face, loop, bead, frame, true)
			var ia := ua + 0.03
			var ib := ub - 0.03
			var inner_lo := PackedVector2Array([Vector2(ia, at(lo, ia) + m + 0.03), Vector2(ib, at(lo, ib) + m + 0.03)])
			var inner_hi := PackedVector2Array([Vector2(ia, at(hi, ia) - m - 0.03), Vector2(ib, at(hi, ib) - m - 0.03)])
			strip(b, face, inner_lo, inner_hi, ia, ib, 0.02, (L.colour as Color).lightened(0.04))


## Stretches of the face between openings where the floor line is straight (no bend), at least
## `need` metres under the ceiling: where panels and frames can go.
static func _pieces(floor: PackedVector2Array, ceiling: PackedVector2Array, gaps: Array, need: float) -> Array:
	var spans := spans_below(floor, ceiling, need)
	var cuts: Array = []
	for g: Rect2 in gaps:
		cuts.append([g.position.x, g.end.x])
	spans = subtract(spans, cuts)
	var out: Array = []
	for s: Array in spans:
		var bends := [float(s[0])]
		for p in floor:
			if p.x > float(s[0]) + 0.05 and p.x < float(s[1]) - 0.05:
				bends.append(p.x)
		bends.append(float(s[1]))
		for i in bends.size() - 1:
			if float(bends[i + 1]) - float(bends[i]) > 0.4:
				out.append([float(bends[i]) + 0.02, float(bends[i + 1]) - 0.02])
	return out


## Mouldings framing the paint, one frame every `every` metres, from `from` up to `to_top` under the ceiling.
static func _frames(b: MeshKit.Builder, face: Face, floor: PackedVector2Array, ceiling: PackedVector2Array, gaps: Array,
		L: Dictionary, apad: float) -> void:
	var from := float(L.get("from", 1.3))
	var under := float(L.get("to_top", 0.6))
	var prof := profile(L.get("profile", "bead"))
	for piece: Array in _pieces(floor, ceiling, _padded(gaps, apad, floor), from + under + 0.6):
		var a := float(piece[0]) + 0.12
		var e := float(piece[1]) - 0.12
		var n := maxi(1, roundi((e - a) / float(L.get("every", 1.6))))
		var w := (e - a) / n
		for i in n:
			var ua := a + i * w + 0.08
			var ub := a + (i + 1) * w - 0.08
			if ub - ua < 0.35:
				continue
			var loop := PackedVector2Array([Vector2(ua, at(floor, ua) + from), Vector2(ub, at(floor, ub) + from),
				Vector2(ub, at(ceiling, ub) - under), Vector2(ua, at(ceiling, ua) - under)])
			if loop[3].y - loop[0].y > 0.5 and loop[2].y - loop[1].y > 0.5:
				sweep(b, face, loop, prof, L.colour, true)


## Flat pilasters on a level wall: a shaft from the skirting to under the cornice, a base, a
## capital; `plain` ones are ribs from `from` up to `to_top` under the ceiling, nothing else.
static func _pilasters(b: MeshKit.Builder, face: Face, floor: PackedVector2Array, ceiling: PackedVector2Array, gaps: Array,
		L: Dictionary, apad: float) -> void:
	for p in floor:
		if absf(p.y - floor[0].y) > 0.01:
			return # only where the floor is level
	var u0 := floor[0].x
	var u1 := floor[floor.size() - 1].x
	var w := float(L.get("w", 0.34))
	var d := float(L.get("d", 0.05))
	var every := float(L.get("every", 3.6))
	var n := floori((u1 - u0) / every)
	if n < 1:
		return
	var y0 := floor[0].y
	var g2 := _padded(gaps, apad + 0.05, floor)
	var plain := bool(L.get("plain", false))
	var from := float(L.get("from", 0.0))
	for i in n + 1:
		var u := u0 + (u1 - u0) * i / n
		u = clampf(u, u0 + w * 0.5 + 0.02, u1 - w * 0.5 - 0.02)
		var top := at(ceiling, u) - float(L.get("to_top", 0.32))
		if top - y0 < 2.0 or g2.any(func(g: Rect2) -> bool: return u + w * 0.5 > g.position.x and u - w * 0.5 < g.end.x):
			continue
		if plain:
			box(b, face, u, (y0 + from + top) * 0.5, d * 0.5, Vector3(w, top - y0 - from, d), L.colour, 0.008)
			continue
		box(b, face, u, y0 + 0.13, d * 0.5 + 0.012, Vector3(w + 0.05, 0.26, d + 0.024), L.colour)
		box(b, face, u, (y0 + 0.26 + top) * 0.5, d * 0.5, Vector3(w, top - y0 - 0.26, d), L.colour, 0.006)
		box(b, face, u, top + 0.04, d * 0.5 + 0.015, Vector3(w + 0.06, 0.08, d + 0.03), L.colour)
