class_name MapPlan
extends RefCounted
## A compact map's plan (S323): sections of rooms joined by openings, some of them doors the
## team buys with points (S324), stairs linking floors, and where zombies come in. Data in
## `scripts/world/plans/<name>.json` (read here, drawn by `tools/map_plan.py`, built by S325).
##
##   rooms     [{ id, floor, section, kind, name, rect: [x0, z0, x1, z1], outdoor }]  metres;
##             kind: corridor, room, ward, lobby, stair, yard, roof
##   openings  [{ a, b, at: [x, z], width, price, name }]  on the wall rooms a and b share;
##             price > 0 is a door bought with points, 0 (or none) an open doorway
##   links     [{ a, b }]  a stair: the same footprint on two floors
##   blocks    [{ floor, rect, name, walkable }]  solid things inside a room (a planter to run round)
##   spawns    [{ section, room, at: [x, z], kind }]  windows, vents, gates on a room's outer wall
##   masses    [{ name, rect, floors, from_floor, style, shop }]  the houses round the map: solid, fronts only
##   finish    { style, sections: { id: style }, kinds: { kind: style }, rooms: { id: style } }  how its rooms
##             are finished (BuildStyle, scripts/world/styles/); the most precise wins
##   state     { power: off | on | failing, condition: intact | abandoned | overrun | wrecked } (Condition)
##             finish also names `street` (a street style) and `houses` (house styles, one picked per house)
##   street    { crossing: x }  where the pedestrian crossing is
##   limits    [{ from: [x, z], to: [x, z] }]  where this map stops: a row of barricades across the way
##             (the map's own: the same street is open on another map)
## `errors` lists what is wrong with the data itself; the rules a good plan keeps (scale, loops,
## spawns out of sight of the doors) are the constants below, held by its test.

const DIR := "res://scripts/world/plans/"
const CORRIDOR_MIN := 2.4    ## metres wide: two zombies abreast, a player squeezing past
const CORRIDOR_MAX := 3.0    ## wider is a room, and a chokepoint no more
const ROOM_MIN := 3.5        ## the short side of a room you fight in
const ROOM_MAX := 12.0
const STAIR_MIN := 2.6       ## two flights of 1.2 m and the well between
const DOOR_MIN := 1.2
const SPAWN_DOOR_MIN := 8.0  ## metres from a door into its section: no zombie wakes in the face of whoever bought it
const EDGE_TOL := 0.05

var name := ""
var title := ""
var floor_height := 4.0
var start := ""
var sections: Array = []
var rooms: Array = []
var openings: Array = []
var links: Array = []
var blocks: Array = []
var spawns: Array = []
var masses: Array = []      ## [{ name, rect, floors, from_floor, style, shop }]: the houses round the map, solid
var finish := {}            ## which style its rooms wear (BuildStyle.Finish)
var state := {}             ## { power, condition } it is built in (Condition)
var street := {}            ## { crossing } the street's details
var limits: Array = []      ## [{ from, to }] the barricaded lines where the map stops
var errors: Array = []
var _by_id := {}


static func load_plan(plan_name: String) -> MapPlan:
	var f := FileAccess.open(DIR + plan_name + ".json", FileAccess.READ)
	if f == null:
		return null
	var p := MapPlan.new()
	p.read(JSON.parse_string(f.get_as_text()))
	return p


func read(d: Dictionary) -> void:
	name = d.get("name", "")
	title = d.get("title", name)
	floor_height = float(d.get("floor_height", 4.0))
	start = d.get("start", "")
	sections = d.get("sections", [])
	rooms = d.get("rooms", [])
	openings = d.get("openings", [])
	links = d.get("links", [])
	blocks = d.get("blocks", [])
	spawns = d.get("spawns", [])
	masses = d.get("masses", [])
	finish = d.get("finish", {})
	state = d.get("state", {})
	street = d.get("street", {})
	limits = d.get("limits", [])
	for r: Dictionary in rooms:
		if _by_id.has(r.id):
			errors.append("two rooms are called %s" % r.id)
		_by_id[r.id] = r
	_check()


func room(id: String) -> Dictionary:
	return _by_id.get(id, {})


func section(id: String) -> Dictionary:
	for s: Dictionary in sections:
		if s.id == id:
			return s
	return {}


func rect_of(r: Dictionary) -> Rect2:
	var a: Array = r.rect
	return Rect2(float(a[0]), float(a[1]), float(a[2]) - float(a[0]), float(a[3]) - float(a[1]))


func size_of(r: Dictionary) -> Vector2:
	return rect_of(r).size


func floors() -> Array:
	var out := []
	for r: Dictionary in rooms:
		if not out.has(int(r.floor)):
			out.append(int(r.floor))
	out.sort()
	return out


## Is `at` ([x, z]) on the room's outline?
func on_edge(r: Dictionary, at: Array) -> bool:
	var b := rect_of(r)
	var p := Vector2(float(at[0]), float(at[1]))
	if not b.grow(EDGE_TOL).has_point(p):
		return false
	return absf(p.x - b.position.x) < EDGE_TOL or absf(p.x - b.end.x) < EDGE_TOL \
		or absf(p.y - b.position.y) < EDGE_TOL or absf(p.y - b.end.y) < EDGE_TOL


## Indexes of the openings that are doors to buy.
func bought_doors() -> Array:
	var out := []
	for i in openings.size():
		if int(openings[i].get("price", 0)) > 0:
			out.append(i)
	return out


## Bought doors that lead into section `id` (from another section).
func doors_into(id: String) -> Array:
	return bought_doors().filter(func(i: int) -> bool:
		var o: Dictionary = openings[i]
		return room(o.a).section == id or room(o.b).section == id)


## Room ids reached from the start section through open doorways, stairs and the bought doors `open` (indexes).
func reachable(open: Array) -> Dictionary:
	var seen := {}
	var todo: Array = []
	for r: Dictionary in rooms:
		if r.section == start:
			seen[r.id] = true
			todo.append(r.id)
	while not todo.is_empty():
		var here: String = todo.pop_back()
		for e: Array in _edges(open):
			var other := ""
			if e[0] == here:
				other = e[1]
			elif e[1] == here:
				other = e[0]
			if other != "" and not seen.has(other):
				seen[other] = true
				todo.append(other)
	return seen


func _edges(open: Array) -> Array:
	var out := []
	for i in openings.size():
		var o: Dictionary = openings[i]
		if int(o.get("price", 0)) == 0 or open.has(i):
			out.append([o.a, o.b])
	for l: Dictionary in links:
		out.append([l.a, l.b])
	return out


## Is there a loop among the rooms of `ids` (sections)? Two ways between the same rooms count,
## and so does a yard or roof with a block to run round. `across`: bought doors count as open.
func has_loop(ids: Array, across := false) -> bool:
	var parent := {}
	var find := func(x: String) -> String:
		while parent[x] != x:
			x = parent[x]
		return x
	for r: Dictionary in rooms:
		if ids.has(r.section):
			parent[r.id] = r.id
			if (r.kind == "yard" or r.kind == "roof") and blocks.any(func(b: Dictionary) -> bool:
					return int(b.floor) == int(r.floor) and rect_of(r).encloses(rect_of(b))):
				return true
	for e: Array in _edges(bought_doors() if across else []):
		if not parent.has(e[0]) or not parent.has(e[1]):
			continue
		var a: String = find.call(e[0])
		var b: String = find.call(e[1])
		if a == b:
			return true
		parent[a] = b
	return false


## The most sections one loop through bought doors passes (the longest simple cycle of sections).
func loop_sections() -> int:
	var adj := {}
	for s: Dictionary in sections:
		adj[s.id] = {}
	for i: int in bought_doors():
		var a: String = room(openings[i].a).section
		var b: String = room(openings[i].b).section
		adj[a][b] = true
		adj[b][a] = true
	var best := [0]
	var walk := func(self_ref: Callable, first: String, here: String, path: Array) -> void:
		for n: String in adj[here]:
			if n == first and path.size() >= 3:
				best[0] = maxi(best[0], path.size())
			elif not path.has(n):
				self_ref.call(self_ref, first, n, path + [n])
	for s: String in adj:
		walk.call(walk, s, s, [s])
	return best[0]


func _check() -> void:
	if section(start).is_empty():
		errors.append("the start section %s is not there" % start)
	for r: Dictionary in rooms:
		if section(r.section).is_empty():
			errors.append("room %s is in section %s, which is not there" % [r.id, r.section])
	for i in rooms.size():
		for j in range(i + 1, rooms.size()):
			var a: Dictionary = rooms[i]
			var b: Dictionary = rooms[j]
			if int(a.floor) == int(b.floor) and rect_of(a).intersection(rect_of(b)).get_area() > 0.01:
				errors.append("rooms %s and %s overlap" % [a.id, b.id])
	for o: Dictionary in openings:
		var a := room(o.a)
		var b := room(o.b)
		if a.is_empty() or b.is_empty():
			errors.append("opening %s - %s: no such room" % [o.a, o.b])
			continue
		if int(a.floor) != int(b.floor):
			errors.append("opening %s - %s joins two floors (a stair is a link)" % [o.a, o.b])
		if not on_edge(a, o.at) or not on_edge(b, o.at):
			errors.append("opening %s - %s at %s is not on the wall they share" % [o.a, o.b, o.at])
	for l: Dictionary in links:
		var a := room(l.a)
		var b := room(l.b)
		if a.is_empty() or b.is_empty():
			errors.append("link %s - %s: no such room" % [l.a, l.b])
		elif absi(int(a.floor) - int(b.floor)) != 1 or not rect_of(a).is_equal_approx(rect_of(b)):
			errors.append("link %s - %s is not one stair over the next floor" % [l.a, l.b])
	for k: Dictionary in spawns:
		if room(k.room).is_empty():
			errors.append("a spawn of %s is in room %s, which is not there" % [k.section, k.room])
