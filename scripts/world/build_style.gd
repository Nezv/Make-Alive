class_name BuildStyle
extends RefCounted
## How a building is finished (S326), as data: `scripts/world/styles/<name>.json`. A style names
## every layer of its walls from the floor up, its floor, ceiling, stair, windows, doorways and
## lamps; its colours are ranges a building's seed picks from, so two buildings of one style
## differ and every peer builds the same one. A plan says which style its rooms wear (`Finish`).
##
##   name, title
##   palette  { name: ["#hex", ...] }  each building picks one colour of every list (by its seed)
##   vary     how far a room's colours stray from its building's, in value (0.03 = 3 %)
##   walls    [layer, ...] from the floor up, each one of WallStack.LAYERS:
##              skirting { profile, h, colour }        a moulding on the floor line
##              panel    { from | from_top, to | to_top, d, pattern, par, colour }   a raised sheet (tiles, laminate,
##                       a band, a frieze); `_top`: under the ceiling
##              moulding { at | at_top, profile, colour }   a rail, cap, picture rail; `at_top` under the ceiling
##              rail     { at, profile, colour, bracket, every }   a crash rail on brackets
##              raised   { from, to, colour, frame, every }   timber wainscot with raised panels
##              frames   { from, to_top, every, profile, colour }   mouldings framing the paint above
##              pilaster { every, w, d, colour, plain, from, to_top }   flat pilasters with a base and a capital;
##                       `plain`: ribs from `from` to `to_top` under the ceiling
##   field    { colour, pattern }    the paint over the rest of the wall
##   floor    { pattern, par, colour, border: { w, colour }, strips: { every, colour } }
##   ceiling  { kind: plain | beams | grid | coffers, colour, every, w, d, h (grid: from the floor), trim }
##   stair    { kind: concrete | steel, tread, riser, nosing, soffit, string, landing, landing_pattern,
##              tread_pattern, balustrade: { kind: rods | bars | glass | posts, colour, rail, glass, rail_r },
##              wall_rail: { colour, r } }
##   window   { kind: steel_grid | alu | sash, cols, rows, colour, sill, reveal }
##   doorway  { architrave: a profile or "none", colour }
##   lamp     { kind: globe | panel | lantern | batten, colour, metal, light, drop, energy }
##   facade   the outside: { field: { colour, pattern, class }, plinth: { h, d, colour, pattern }, band: { profile,
##            colour } at every floor, cornice: { profile, colour } at the top, surround: { profile, colour } round
##            the windows, sill, coping, shutter, glass }
##   roof     { pattern, colour, edge, kit }  a flat roof: its finish, the strip along its parapets, its plant
## `kind` (default building) says which parts a style has (KIND_PARTS): a `street` style has only
## `street` { asphalt, kerb, pavers, gutter, paint, kerb_h, kerb_w, gutter_w }; a `house` style (the
## houses round a map) only `facade`.
## Colours are a palette name or "#hex", under the keys of COLOUR_KEYS only, written as seen (sRGB):
## `look` hands them on linear, as the world shader takes vertex colours (a lamp's `light` stays sRGB).

const DIR := "res://scripts/world/styles/"
const PARTS := ["palette", "walls", "field", "floor", "ceiling", "stair", "window", "doorway", "lamp", "facade", "roof"]
## What each kind of style must have: a building (inside and out), a street, a house round a map (its front).
const KIND_PARTS := { "building": PARTS, "street": ["palette", "street"], "house": ["palette", "facade"] }
const COLOUR_KEYS := ["colour", "colour2", "tread", "riser", "nosing", "soffit", "string", "landing", "rail", "glass",
	"frame", "bracket", "sill", "reveal", "metal", "light", "trim", "coping", "edge", "kit", "shutter", "asphalt", "kerb",
	"pavers", "gutter", "paint"]

var name := ""
var data := {}
var errors: Array = []

static var _cache := {}


static func names() -> Array:
	var out := []
	var d := DirAccess.open(DIR)
	if d == null:
		return out
	for f: String in d.get_files():
		if f.ends_with(".json"):
			out.append(f.get_basename())
	out.sort()
	return out


static func load_style(style_name: String) -> BuildStyle:
	if _cache.has(style_name):
		return _cache[style_name]
	var f := FileAccess.open(DIR + style_name + ".json", FileAccess.READ)
	if f == null:
		return null
	var s := BuildStyle.new()
	s.name = style_name
	var parsed: Variant = JSON.parse_string(f.get_as_text())
	if parsed is Dictionary:
		s.data = parsed
	else:
		s.errors.append("%s: not a JSON object" % style_name)
	s._check()
	_cache[style_name] = s
	return s


## What a style of this one's kind must have.
func parts() -> Array:
	return KIND_PARTS.get(String(data.get("kind", "building")), PARTS)


func _check() -> void:
	for part: String in parts():
		if not data.has(part):
			errors.append("%s: no %s" % [name, part])
	for layer: Dictionary in data.get("walls", []):
		if not WallStack.LAYERS.has(layer.get("layer", "")):
			errors.append("%s: a wall layer of no known kind (%s)" % [name, layer.get("layer", "")])
	_check_colours(data, "")


func _check_colours(v: Variant, path: String) -> void:
	if v is Dictionary:
		for k: String in v:
			if k == "palette":
				continue
			var x: Variant = v[k]
			if COLOUR_KEYS.has(k) and x is String and not (x as String).begins_with("#") \
					and not (data.get("palette", {}) as Dictionary).has(x):
				errors.append("%s: %s.%s names no palette colour (%s)" % [name, path, k, x])
			_check_colours(x, path + "." + k)
	elif v is Array:
		for x: Variant in v:
			_check_colours(x, path)


## The style for one room of one building: every colour resolved to a Color, the building's pick
## of the palette (by `seed`), strayed a little for the room (`room_key`).
func look(building: int, room_key: String) -> Dictionary:
	var picks := {}
	var palette: Dictionary = data.get("palette", {})
	var vary := float(data.get("vary", 0.03))
	var rk := hash(room_key)
	for pname: String in palette:
		var opts: Array = palette[pname]
		var c := Color(String(opts[absi(hash([building, pname])) % opts.size()]))
		var k := 1.0 + (MeshKit.hash01(building, rk, hash(pname)) - 0.5) * 2.0 * vary
		picks[pname] = Color(clampf(c.r * k, 0, 1), clampf(c.g * k, 0, 1), clampf(c.b * k, 0, 1)) # sRGB, as written
	var out: Dictionary = _resolve(data, picks)
	out.name = name
	return out


func _resolve(v: Variant, picks: Dictionary) -> Variant:
	if v is Dictionary:
		var out := {}
		for k: String in v:
			var x: Variant = v[k]
			if COLOUR_KEYS.has(k) and x is String:
				var c: Color = picks.get(x, Color(x) if (x as String).begins_with("#") else Color.MAGENTA)
				# vertex colours reach the world shader as linear values: a colour written as seen (sRGB)
				# is turned linear here; a light's colour stays as written (lights take sRGB)
				out[k] = c if k == "light" else c.srgb_to_linear()
			else:
				out[k] = _resolve(x, picks)
		return out
	if v is Array:
		return (v as Array).map(func(x: Variant) -> Variant: return _resolve(x, picks))
	return v


## Which style each room of a plan wears: the plan's `finish` { style, sections: { id: style },
## kinds: { kind: style }, rooms: { id: style } } (the most precise wins), or one style forced on all.
class Finish:
	var plan: MapPlan
	var forced := ""
	var key_seed := 0
	var _looks := {}

	func _init(p: MapPlan, force := "") -> void:
		plan = p
		forced = force
		key_seed = absi(hash(p.name))

	func style_of(room: Dictionary) -> BuildStyle:
		var fin: Dictionary = plan.finish
		var pick: String = fin.get("style", "hospital_1930")
		if forced != "":
			pick = forced
		else:
			pick = (fin.get("sections", {}) as Dictionary).get(room.get("section", ""), pick)
			pick = (fin.get("kinds", {}) as Dictionary).get(room.get("kind", ""), pick)
			pick = (fin.get("rooms", {}) as Dictionary).get(room.get("id", ""), pick)
		var s := BuildStyle.load_style(pick)
		return s if s != null else BuildStyle.load_style("hospital_1930")

	## The building's own look, for what is not one room's: its facades, parapets, roof.
	func building_look() -> Dictionary:
		if not _looks.has("@building"):
			var s := BuildStyle.load_style(forced if forced != "" else String(plan.finish.get("style", "hospital_1930")))
			_looks["@building"] = s.look(key_seed, "@building")
		return _looks["@building"]

	## The street's look (the plan's `finish.street` style).
	func street_look() -> Dictionary:
		if not _looks.has("@street"):
			_looks["@street"] = BuildStyle.load_style(String(plan.finish.get("street", "street_town"))).look(key_seed, "@street")
		return _looks["@street"]

	## A house round the map: one of the plan's `finish.houses` styles, its colours its own (by its name).
	func house_look(house_name: String) -> Dictionary:
		var key := "@house|" + house_name
		if not _looks.has(key):
			var styles: Array = plan.finish.get("houses", ["house_render"])
			var h := absi(hash(house_name))
			_looks[key] = BuildStyle.load_style(String(styles[h % styles.size()])).look(h, house_name)
		return _looks[key]

	func look_of(room: Dictionary) -> Dictionary:
		var id: String = room.get("id", "")
		if not _looks.has(id):
			_looks[id] = style_of(room).look(key_seed, id)
		return _looks[id]
