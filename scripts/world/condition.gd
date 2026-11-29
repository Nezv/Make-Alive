class_name Condition
extends RefCounted
## The state a building is in (S326), laid over whatever style it wears: its power (`off`: no lamp
## lit, `on`: nearly all, `failing`: some lit, some flickering, most dead) and its condition
## (`intact`, `abandoned`, `overrun`, `wrecked`: what lies about, blood, ceiling tiles down, lamps
## hanging by their wires, plaster knocked off the walls). The shares are Config.BUILD_POWER and
## BUILD_CONDITIONS. Everything is rolled from the building's seed and a key, never randf, so every
## peer builds the same mess.

const POWERS := ["off", "on", "failing"]
const LEVELS := ["intact", "abandoned", "overrun", "wrecked"]
## What lies about, by weight: [element, weight, where (any | room | ward | morgue | lobby), solid].
const LITTER := [
	["papers", 5.0, "any", false], ["food_litter", 1.5, "any", false], ["clothes_pile", 0.8, "any", false],
	["shoes", 0.8, "any", false], ["shards", 1.0, "any", false], ["picture_frame", 0.4, "wall", false],
	["plastic_chair", 0.7, "room", true], ["suitcase_soft", 0.4, "lobby", false], ["mattress", 0.6, "ward", false],
	["body_bag", 0.5, "morgue", false], ["teddy_bear", 0.08, "ward", false],
]
const BLOOD := [Color("3a0a07"), Color("471009"), Color("2b0705"), Color("50160d")] ## as seen: made linear where used

var power := "on"
var level := "intact"
var key_seed := 0
var p: Dictionary
var c: Dictionary


func _init(power_: String, level_: String, seed_: int) -> void:
	power = power_ if POWERS.has(power_) else "on"
	level = level_ if LEVELS.has(level_) else "intact"
	key_seed = seed_
	p = Config.BUILD_POWER[power]
	c = Config.BUILD_CONDITIONS[level]


## A number in 0..1 for `key` (and two indices), the same on every peer.
func roll(key: String, i := 0, j := 0) -> float:
	return MeshKit.hash01(key_seed ^ hash(key), i, j)


## lit, flicker, dead or hanging (dead, fallen half out of the ceiling).
func lamp_state(key: String) -> String:
	if roll("hang|" + key) < float(c.hanging):
		return "hanging"
	var r := roll("lamp|" + key)
	var lit := float(p.lit)
	if r < lit * (1.0 - float(p.flicker)):
		return "lit"
	if r < lit:
		return "flicker"
	return "dead"


func tile_down(room: String, i: int, j: int) -> bool:
	return roll("tile|" + room, i, j) < float(c.tiles)


func has_hole(key: String) -> bool:
	return roll("hole|" + key) < float(c.holes)


## Things lying about a room: placements for the map's props ({ name, at, yaw, state, solid }).
## `kind` is the room's (corridor, ward, room, lobby...), `id` its id; `clear` says whether a
## point (x, z) is free (out of doorways).
func litter(id: String, kind: String, rc: Rect2, y: float, clear: Callable) -> Array:
	var out: Array = []
	var area := rc.size.x * rc.size.y
	var n := floori(area / 10.0 * float(c.clutter) + roll("litter|" + id))
	if n <= 0:
		return out
	var choices: Array = LITTER.filter(func(e: Array) -> bool:
		match String(e[2]):
			"room", "wall": return kind != "corridor"
			"ward": return kind == "ward" or kind == "room"
			"morgue": return id == "morgue" or (kind == "ward" and level != "abandoned")
			"lobby": return kind == "lobby" or kind == "corridor"
		return true)
	var total := 0.0
	for e: Array in choices:
		total += float(e[1])
	for i in n:
		var r := roll("what|" + id, i) * total
		var pick: Array = choices[0]
		for e: Array in choices:
			r -= float(e[1])
			if r <= 0.0:
				pick = e
				break
		var inner := rc.grow(-0.5)
		var at := Vector2(inner.position.x + inner.size.x * roll("x|" + id, i), inner.position.y + inner.size.y * roll("z|" + id, i))
		if pick[3] or pick[2] == "wall": # solid things and frames stand by a wall
			var d := [at.x - inner.position.x, inner.end.x - at.x, at.y - inner.position.y, inner.end.y - at.y]
			var k := d.find(d.min())
			match k:
				0: at.x = inner.position.x
				1: at.x = inner.end.x
				2: at.y = inner.position.y
				_: at.y = inner.end.y
		if not clear.call(at):
			continue
		out.append({ "name": pick[0], "at": Vector3(at.x, y, at.y), "yaw": roll("yaw|" + id, i) * TAU,
			"state": "damaged" if roll("st|" + id, i) < 0.5 else "abandoned", "solid": pick[3] })
	return out


## Blood on a room's floor: pools with drops round them and smears dragged across. Returns how many.
func blood(b: MeshKit.Builder, id: String, rc: Rect2, y: float, clear: Callable) -> int:
	var n := floori(rc.size.x * rc.size.y / 15.0 * float(c.stains) + roll("blood|" + id))
	var made := 0
	for i in n:
		var inner := rc.grow(-0.4)
		var at := Vector2(inner.position.x + inner.size.x * roll("bx|" + id, i), inner.position.y + inner.size.y * roll("bz|" + id, i))
		if not clear.call(at):
			continue
		var col := MeshKit.surf((BLOOD[i % BLOOD.size()] as Color).srgb_to_linear(), MeshKit.PAINT)
		var h := y + 0.017 + i * 0.0002
		if roll("drag|" + id, i) < 0.35: # a smear where something was dragged
			var ang := roll("dang|" + id, i) * TAU
			var dir := Vector2(cos(ang), sin(ang))
			var length := 1.0 + 2.0 * roll("dlen|" + id, i)
			var steps := 8
			for s in steps:
				var f0 := float(s) / steps
				var f1 := float(s + 1) / steps
				var w0 := 0.22 * (1.0 - f0 * 0.7) * (0.8 + 0.4 * roll("dw|" + id, i, s))
				var w1 := 0.22 * (1.0 - f1 * 0.7) * (0.8 + 0.4 * roll("dw|" + id, i, s + 1))
				var p0 := at + dir * length * f0
				var p1 := at + dir * length * f1
				var side := Vector2(-dir.y, dir.x)
				b._quad(Vector3(p0.x - side.x * w0, h, p0.y - side.y * w0), Vector3(p1.x - side.x * w1, h, p1.y - side.y * w1),
					Vector3(p1.x + side.x * w1, h, p1.y + side.y * w1), Vector3(p0.x + side.x * w0, h, p0.y + side.y * w0), Vector3.UP, col)
		_splat(b, at, h, 0.25 + 0.45 * roll("br|" + id, i), col, id, i)
		for d in 5: # drops thrown round it
			var a := roll("da|" + id, i, d) * TAU
			var r := 0.5 + 0.7 * roll("dr|" + id, i, d)
			_splat(b, at + Vector2(cos(a), sin(a)) * r, h, 0.03 + 0.05 * roll("ds|" + id, i, d), col, id, i * 7 + d + 100)
		made += 1
	return made


## An uneven round pool of `radius` at (x, z), height `h`.
func _splat(b: MeshKit.Builder, at: Vector2, h: float, radius: float, col: Color, id: String, k: int) -> void:
	var pts := 11
	var c3 := Vector3(at.x, h, at.y)
	var ring: Array[Vector3] = []
	for j in pts:
		var a := TAU * j / pts
		var r := radius * (0.6 + 0.6 * roll("sp|" + id, k, j))
		ring.append(Vector3(at.x + cos(a) * r, h, at.y + sin(a) * r))
	for j in pts:
		b._tri(c3, ring[j], ring[(j + 1) % pts], Vector3.UP, col)


## Blood thrown on a wall face round (u, y): a spray of drops and a smear running down.
## `d`: how far out the surface it lands on stands (the paint, tiles, panels).
func wall_blood(b: MeshKit.Builder, face: WallStack.Face, u: float, y: float, d: float, key: String) -> void:
	var col := MeshKit.surf((BLOOD[absi(hash(key)) % BLOOD.size()] as Color).srgb_to_linear(), MeshKit.PAINT)
	for k in 14:
		var a := roll("wa|" + key, k) * TAU
		var r := 0.6 * roll("wr|" + key, k)
		var s := 0.015 + 0.05 * roll("ws|" + key, k) * (1.0 - r)
		var cu := u + cos(a) * r
		var cy := y + sin(a) * r * 0.7
		b._quad(face.p(cu - s, cy - s, d), face.p(cu + s, cy - s, d), face.p(cu + s, cy + s, d), face.p(cu - s, cy + s, d), face.n, col)
		if roll("run|" + key, k) < 0.3: # a run down from it
			var len := 0.1 + 0.5 * roll("rl|" + key, k)
			b._quad(face.p(cu - s * 0.3, cy - len, d), face.p(cu + s * 0.3, cy - len, d), face.p(cu + s * 0.3, cy, d),
				face.p(cu - s * 0.3, cy, d), face.n, col)


## Plaster knocked off a wall round (u, y): the brick behind and a ragged edge of plaster, its
## pieces on the floor below (at `floor_y`).
func hole(b: MeshKit.Builder, face: WallStack.Face, u: float, y: float, floor_y: float, key: String, plaster: Color) -> void:
	var pts := 12
	var rw := 0.35 + 0.4 * roll("hw|" + key)
	var rh := 0.25 + 0.3 * roll("hh|" + key)
	var brick := MeshKit.surf(Color("6b3a2a").lerp(Color("7c4a35"), roll("hb|" + key)).srgb_to_linear(), MeshKit.BRICK)
	var inner: Array[Vector3] = []
	var outer: Array[Vector3] = []
	for j in pts:
		var a := TAU * j / pts
		var k := 0.65 + 0.5 * roll("hr|" + key, j)
		inner.append(face.p(u + cos(a) * rw * k, y + sin(a) * rh * k, Config.WALL_FIELD_D + 0.0006))
		outer.append(face.p(u + cos(a) * rw * k * 1.12, y + sin(a) * rh * k * 1.12, Config.WALL_FIELD_D + 0.0012))
	var mid := face.p(u, y, Config.WALL_FIELD_D + 0.0006)
	for j in pts:
		b._tri(mid, inner[j], inner[(j + 1) % pts], face.n, brick)
		b._quad(inner[j], inner[(j + 1) % pts], outer[(j + 1) % pts], outer[j], face.n, plaster.lightened(0.12))
	for k in 6: # the pieces fallen at the foot of the wall
		var pu := u + (roll("pu|" + key, k) - 0.5) * rw * 2.0
		var pd := 0.1 + 0.5 * roll("pd|" + key, k)
		var size := Vector3(0.05 + 0.12 * roll("psx|" + key, k), 0.015 + 0.02 * roll("psy|" + key, k), 0.04 + 0.1 * roll("psz|" + key, k))
		b.rbox(size, face.p(pu, floor_y + size.y * 0.5 + 0.012, pd), plaster.darkened(0.05), 0.006,
			face.basis() * Basis(Vector3.UP, roll("pr|" + key, k) * PI))
