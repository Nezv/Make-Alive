class_name FinishKit
extends RefCounted
## A room's floor, ceiling and lamps in its style (S326), in the state its building is in: a
## terrazzo field with a border and brass strips, sheet vinyl or cement tiles; a painted slab with
## beams or coffers, or a suspended grid with tiles fallen out of it and the duct above showing;
## globes, LED panels or lanterns, lit, dead, flickering (each on a mesh of its own, for `Flicker`)
## or hanging out of the ceiling.

var b: MeshKit.Builder
var glow: MeshKit.Builder
var cond: Condition
var ruin: Dictionary
var lamps: Array = []      ## [{ at, state, kind, room }]
var flickers: Array = []   ## [{ mesh: Builder, at, colour, energy, key }]
var lights: Array = []     ## [{ at, color, energy, reach, priority }] one per room with a lamp lit

const DEAD := Color(0.27, 0.26, 0.24) ## a dead lamp's glass (linear)
const CELL := 0.6          ## a suspended ceiling's grid


func _init(builder: MeshKit.Builder, glow_builder: MeshKit.Builder, condition: Condition, ruin_counts: Dictionary) -> void:
	b = builder
	glow = glow_builder
	cond = condition
	ruin = ruin_counts


## What the walls meet: the slab's underside, or a suspended ceiling's grid.
static func ceiling_y(look: Dictionary, y: float, H: float) -> float:
	var ce: Dictionary = look.ceiling
	if ce.get("kind", "plain") == "grid":
		return y + float(ce.get("h", 3.0))
	return y + H - Config.PLAN_SLAB


# --- Floors ------------------------------------------------------------------------------------

func floor_finish(rc: Rect2, y: float, look: Dictionary) -> void:
	var fl: Dictionary = look.floor
	var pat: String = fl.get("pattern", "none")
	var par := float(fl.get("par", 0.0))
	b.pat(pat, par)
	b.flat(rc.size, Vector3(rc.get_center().x, y + 0.012, rc.get_center().y), fl.colour)
	var inner := rc.grow(-0.1)
	if fl.has("border"):
		var w := float(fl.border.w)
		var col: Color = fl.border.colour
		for r: Rect2 in [Rect2(inner.position, Vector2(inner.size.x, w)), Rect2(inner.position.x, inner.end.y - w, inner.size.x, w),
				Rect2(inner.position, Vector2(w, inner.size.y)), Rect2(inner.end.x - w, inner.position.y, w, inner.size.y)]:
			b.flat(r.size, Vector3(r.get_center().x, y + 0.0132, r.get_center().y), col)
		inner = inner.grow(-w)
	b.pat("none")
	if fl.has("strips"):
		var every := float(fl.strips.every)
		var col := MeshKit.surf(fl.strips.colour, MeshKit.METAL)
		var x := inner.position.x + every
		while x < inner.end.x - 0.2:
			b.flat(Vector2(0.006, inner.size.y), Vector3(x, y + 0.0138, inner.get_center().y), col)
			x += every
		var z := inner.position.y + every
		while z < inner.end.y - 0.2:
			b.flat(Vector2(inner.size.x, 0.006), Vector3(inner.get_center().x, y + 0.0138, z), col)
			z += every


# --- Ceilings and lamps ------------------------------------------------------------------------

## The ceiling of a room `id` over `rc` on the floor at `y`, and its lamps. `priority` orders the
## room's light among the map's few.
func ceiling(id: String, kind: String, rc: Rect2, y: float, H: float, look: Dictionary, priority: float) -> void:
	var ce: Dictionary = look.ceiling
	var top := y + H - Config.PLAN_SLAB
	var spots := lamp_spots(rc, kind, String(look.lamp.get("kind", "globe")) == "panel")
	match String(ce.get("kind", "plain")):
		"grid":
			_grid(id, rc, y + float(ce.get("h", 3.0)), top, ce, spots)
		"beams":
			_paint(rc, top, ce.colour)
			_beams(rc, top, ce, false)
		"coffers":
			_paint(rc, top, ce.colour)
			_beams(rc, top, ce, true)
		_:
			_paint(rc, top, ce.colour)
	var hang := ceiling_y(look, y, H)
	var lit := 0
	for k in spots.size():
		if lamp(id, k, Vector3(spots[k].x, hang, spots[k].y), look, y):
			lit += 1
	if lit > 0:
		var lp: Dictionary = look.lamp
		lights.append({ "at": Vector3(rc.get_center().x, hang - 0.7, rc.get_center().y), "color": lp.light,
			"energy": float(lp.get("energy", 1.0)) * (0.5 + 0.5 * float(lit) / spots.size()),
			"reach": minf(maxf(rc.size.x, rc.size.y) * 0.8, Config.LAMP_REACH * 1.6), "priority": priority })


## Where a room's lamps hang: a row down a corridor, a grid in a room; on a grid ceiling, in its cells.
static func lamp_spots(rc: Rect2, kind: String, snap: bool) -> Array:
	var long_x := rc.size.x >= rc.size.y
	var long := maxf(rc.size.x, rc.size.y)
	var short := minf(rc.size.x, rc.size.y)
	var cols := maxi(1, roundi(long / Config.LAMP_EVERY))
	var rows := 1 if kind == "corridor" else maxi(1, roundi(short / 4.0))
	var out: Array = []
	for i in cols:
		for j in rows:
			var a := (i + 0.5) / cols
			var c := (j + 0.5) / rows
			var p := Vector2(rc.position.x + rc.size.x * (a if long_x else c), rc.position.y + rc.size.y * (c if long_x else a))
			if snap: # into the middle of a grid cell
				var x0 := rc.position.x + 0.1
				var z0 := rc.position.y + 0.1
				p = Vector2(x0 + (floorf((p.x - x0) / CELL) + 0.5) * CELL, z0 + (floorf((p.y - z0) / CELL) + 0.5) * CELL)
			out.append(p)
	return out


## Paint under a slab, facing down.
func _paint(rc: Rect2, top: float, colour: Color) -> void:
	var h := top - 0.004
	b.pat("plaster")
	b._quad(Vector3(rc.position.x, h, rc.position.y), Vector3(rc.end.x, h, rc.position.y), Vector3(rc.end.x, h, rc.end.y),
		Vector3(rc.position.x, h, rc.end.y), Vector3.DOWN, colour)
	b.pat("none")


## Beams across the short span (and, for coffers, along the long one too, with a bead round each coffer).
func _beams(rc: Rect2, top: float, ce: Dictionary, both: bool) -> void:
	var every := float(ce.get("every", 3.0))
	var w := float(ce.get("w", 0.3))
	var d := float(ce.get("d", 0.35))
	var col: Color = ce.colour
	var long_x := rc.size.x >= rc.size.y
	var inner := rc.grow(-0.1)
	var nl := maxi(1, roundi((inner.size.x if long_x else inner.size.y) / every))
	var ns := maxi(1, roundi((inner.size.y if long_x else inner.size.x) / every)) if both else 1
	for i in range(1, nl):
		var f := float(i) / nl
		if long_x:
			b.rbox(Vector3(w, d, inner.size.y), Vector3(inner.position.x + inner.size.x * f, top - d * 0.5, inner.get_center().y), col, 0.02)
		else:
			b.rbox(Vector3(inner.size.x, d, w), Vector3(inner.get_center().x, top - d * 0.5, inner.position.y + inner.size.y * f), col, 0.02)
	if not both:
		return
	for j in range(1, ns):
		var f := float(j) / ns
		if long_x:
			b.rbox(Vector3(inner.size.x, d * 0.8, w * 0.8), Vector3(inner.get_center().x, top - d * 0.4, inner.position.y + inner.size.y * f), col, 0.02)
		else:
			b.rbox(Vector3(w * 0.8, d * 0.8, inner.size.y), Vector3(inner.position.x + inner.size.x * f, top - d * 0.4, inner.get_center().y), col, 0.02)
	# a bead round every coffer, on the slab's paint
	var face := WallStack.Face.new(Vector3(0, top - 0.004, 0), Vector3.RIGHT, Vector3.BACK, Vector3.DOWN)
	var bead := WallStack.profile("bead")
	var nx := nl if long_x else ns
	var nz := ns if long_x else nl
	for i in nx:
		for j in nz:
			var x0 := inner.position.x + inner.size.x * i / nx + w * 0.5 + 0.06
			var x1 := inner.position.x + inner.size.x * (i + 1) / nx - w * 0.5 - 0.06
			var z0 := inner.position.y + inner.size.y * j / nz + w * 0.5 + 0.06
			var z1 := inner.position.y + inner.size.y * (j + 1) / nz - w * 0.5 - 0.06
			if x1 - x0 > 0.3 and z1 - z0 > 0.3:
				WallStack.sweep(b, face, PackedVector2Array([Vector2(x0, z0), Vector2(x1, z0), Vector2(x1, z1), Vector2(x0, z1)]), bead, col, true)


## A suspended grid at `hg`: tiles (some fallen, some hanging), the T-bars, the lamps' cells left
## open for them, a duct above that shows where tiles are missing.
func _grid(id: String, rc: Rect2, hg: float, top: float, ce: Dictionary, spots: Array) -> void:
	var inner := rc.grow(-0.1)
	var nx := ceili(inner.size.x / CELL)
	var nz := ceili(inner.size.y / CELL)
	var lamp_cells := {}
	for p: Vector2 in spots:
		lamp_cells[Vector2i(floori((p.x - inner.position.x) / CELL), floori((p.y - inner.position.y) / CELL))] = true
	var col: Color = ce.colour
	var trim: Color = MeshKit.surf(ce.get("trim", col), MeshKit.METAL)
	var any_down := false
	for i in nx:
		for j in nz:
			if lamp_cells.has(Vector2i(i, j)):
				continue
			var x0 := inner.position.x + i * CELL
			var z0 := inner.position.y + j * CELL
			var x1 := minf(x0 + CELL, inner.end.x)
			var z1 := minf(z0 + CELL, inner.end.y)
			if cond.tile_down(id, i, j):
				ruin.tiles_missing += 1
				any_down = true
				var r := cond.roll("fall|" + id, i, j)
				if r < 0.3: # lying on the floor below
					var ang := cond.roll("fa|" + id, i, j) * PI
					b.rbox(Vector3(x1 - x0, 0.016, z1 - z0), Vector3((x0 + x1) * 0.5 + 0.3 * (r - 0.15), hg - float(ce.get("h", 3.0)) + 0.03,
						(z0 + z1) * 0.5), col.darkened(0.15), 0.004, Basis(Vector3.UP, ang) * Basis(Vector3.RIGHT, 0.08))
				elif r < 0.45: # hanging from one edge
					var hinge := Vector3((x0 + x1) * 0.5, hg, z0)
					var basis := Basis(Vector3.RIGHT, -1.1)
					b.rbox(Vector3(x1 - x0, 0.016, z1 - z0), hinge + basis * Vector3(0, 0, (z1 - z0) * 0.5), col.darkened(0.1), 0.004, basis)
				continue
			b.pat("ceiling_tile")
			var tone := col * (0.97 + 0.06 * cond.roll("tt|" + id, i, j))
			tone.a = 1.0
			b._quad(Vector3(x0, hg, z0), Vector3(x1, hg, z0), Vector3(x1, hg, z1), Vector3(x0, hg, z1), Vector3.DOWN, tone)
			b.pat("none")
	for i in nx + 1: # the T-bars
		var x := minf(inner.position.x + i * CELL, inner.end.x)
		b.box(Vector3(0.024, 0.03, inner.size.y), Vector3(x, hg + 0.011, inner.get_center().y), trim)
	for j in nz + 1:
		var z := minf(inner.position.y + j * CELL, inner.end.y)
		b.box(Vector3(inner.size.x, 0.03, 0.024), Vector3(inner.get_center().x, hg + 0.011, z), trim)
	if any_down: # what was hidden above: a duct and a cable tray
		var long_x := inner.size.x >= inner.size.y
		var duct := MeshKit.surf(Color(0.26, 0.28, 0.29), MeshKit.METAL)
		if long_x:
			b.rbox(Vector3(inner.size.x, 0.3, 0.5), Vector3(inner.get_center().x, (hg + top) * 0.5, inner.position.y + inner.size.y * 0.3), duct, 0.01)
			b.box(Vector3(inner.size.x, 0.05, 0.3), Vector3(inner.get_center().x, top - 0.15, inner.position.y + inner.size.y * 0.7), duct)
		else:
			b.rbox(Vector3(0.5, 0.3, inner.size.y), Vector3(inner.position.x + inner.size.x * 0.3, (hg + top) * 0.5, inner.get_center().y), duct, 0.01)
			b.box(Vector3(0.3, 0.05, inner.size.y), Vector3(inner.position.x + inner.size.x * 0.7, top - 0.15, inner.get_center().y), duct)


## One lamp of room `id` hanging from `at` (on the ceiling) in the style's kind and the state its
## power and condition give it; the floor is at `floor_y`. True when it gives light.
func lamp(id: String, k: int, at: Vector3, look: Dictionary, floor_y: float, extra_drop := 0.0) -> bool:
	var lp: Dictionary = look.lamp
	var kind: String = lp.get("kind", "globe")
	var key := "%s|%d" % [id, k]
	var state := cond.lamp_state(key)
	var on := state == "lit" or state == "flicker"
	var emit: MeshKit.Builder = glow if state == "lit" else (MeshKit.Builder.new() if state == "flicker" else b)
	var lit_col: Color = lp.colour
	var col := lit_col if on else MeshKit.surf(DEAD, MeshKit.PAINT)
	var metal := MeshKit.surf(lp.get("metal", Color("2a2a2a")), MeshKit.METAL)
	var drop := float(lp.get("drop", 0.8)) + extra_drop
	var light_at := at
	match kind:
		"panel":
			if state == "hanging": # out of its cell, hanging by a corner on its wires
				var basis := Basis(Vector3.RIGHT, -0.9) * Basis(Vector3.FORWARD, 0.35)
				var c := at + Vector3(0, -0.32, 0.12)
				b.rbox(Vector3(0.58, 0.04, 0.58), c, MeshKit.surf(DEAD, MeshKit.PAINT), 0.006, basis)
				b.tube(MeshKit.sag(at + Vector3(-0.2, 0, -0.25), c + basis * Vector3(-0.2, 0.02, -0.2), 0.05, 4), 0.004, Color("1a1a1a"), 4)
				b.tube(MeshKit.sag(at + Vector3(0.2, 0, -0.25), c + basis * Vector3(0.2, 0.02, -0.2), 0.08, 4), 0.004, Color("1a1a1a"), 4)
			else:
				emit._quad(at + Vector3(-0.29, -0.004, -0.29), at + Vector3(0.29, -0.004, -0.29), at + Vector3(0.29, -0.004, 0.29),
					at + Vector3(-0.29, -0.004, 0.29), Vector3.DOWN, col)
				b.box(Vector3(0.6, 0.06, 0.6), at + Vector3(0, 0.032, 0), metal)
			light_at = at - Vector3(0, 0.3, 0)
		"lantern":
			var bottom := at - Vector3(0, drop + 0.45, 0)
			if state == "hanging":
				bottom = at - Vector3(0.25, drop + 0.25, 0.1)
			b.tube(PackedVector3Array([at, bottom + Vector3(0, 0.45, 0)]), 0.006, metal, 4)
			b.lathe(PackedVector2Array([Vector2(0.0, 0.0), Vector2(0.07, 0.0), Vector2(0.05, 0.03), Vector2(0.0, 0.04)]), at - Vector3(0, 0.04, 0), metal, 8)
			for j in 6:
				var a := TAU * j / 6
				b.box(Vector3(0.012, 0.36, 0.012), bottom + Vector3(cos(a) * 0.13, 0.2, sin(a) * 0.13), metal)
			b.lathe(PackedVector2Array([Vector2(0.0, 0.0), Vector2(0.16, 0.02), Vector2(0.15, 0.04), Vector2(0.0, 0.04)]), bottom + Vector3(0, 0.38, 0), metal, 6)
			b.lathe(PackedVector2Array([Vector2(0.0, 0.0), Vector2(0.06, -0.06), Vector2(0.15, 0.0), Vector2(0.0, 0.0)]), bottom + Vector3(0, 0.02, 0), metal, 6)
			emit.lathe(PackedVector2Array([Vector2(0.0, 0.0), Vector2(0.11, 0.0), Vector2(0.11, 0.33), Vector2(0.0, 0.33)]), bottom + Vector3(0, 0.03, 0), col, 6)
			light_at = bottom + Vector3(0, 0.2, 0)
		"batten":
			b.rbox(Vector3(1.25, 0.06, 0.1), at - Vector3(0, 0.03, 0), metal, 0.01)
			emit.cyl(0.014, 1.2, at - Vector3(0, 0.075, 0), col, 6, Basis(Vector3.FORWARD, PI * 0.5))
			light_at = at - Vector3(0, 0.2, 0)
		_: # globe
			var g := at - Vector3(0, drop, 0)
			if state == "hanging": # the globe smashed, the gallery swinging low on a longer wire
				g = at - Vector3(0.3, drop + 0.5, 0.15)
			b.lathe(PackedVector2Array([Vector2(0.0, 0.0), Vector2(0.065, 0.0), Vector2(0.06, 0.025), Vector2(0.0, 0.03)]), at - Vector3(0, 0.03, 0), metal, 10)
			b.tube(PackedVector3Array([at, g]), 0.005, Color("1b1b1b"), 4)
			b.lathe(PackedVector2Array([Vector2(0.0, -0.01), Vector2(0.05, -0.01), Vector2(0.07, -0.05), Vector2(0.075, -0.08), Vector2(0.0, -0.06)]), g, metal, 10)
			if state != "hanging":
				emit.lathe(PackedVector2Array([Vector2(0.0, -0.39), Vector2(0.08, -0.37), Vector2(0.13, -0.32), Vector2(0.155, -0.235),
					Vector2(0.13, -0.15), Vector2(0.08, -0.095), Vector2(0.05, -0.08)]), g, col, 12)
			light_at = g - Vector3(0, 0.24, 0)
	lamps.append({ "at": light_at, "state": state, "kind": kind, "room": id })
	if state == "flicker":
		flickers.append({ "mesh": emit, "at": light_at, "colour": lp.light, "energy": float(lp.get("energy", 1.0)), "key": absi(hash(key)),
			"glow": lit_col })
	return on
