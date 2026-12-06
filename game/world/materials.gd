class_name Materials
## The buildings' materials (S015): procedural PBR made in code, no texture files. Two shaders do it all:
## `building.gdshader` (plaster, brick, stone, concrete, wood, metal, roof tiles, sheet metal, tar, plain; the
## pattern is a uniform, so every opaque surface shares one pipeline) and `glass.gdshader`. Both include
## `weather.gdshaderinc`, so every surface reads the six weather globals (world_contract.md).
##
## Each building gets one material per named slot (buildings_contract.md): its sector gives the palettes, its
## style the kind (a brick wall, a stone base, a tiled hip roof), its seed the colours. Materials are shared:
## one per (kind, colour, sector age), so the street holds a few dozen however many buildings it has.

const SLOTS := ["wall", "wall_alt", "trim", "frame", "glass", "roof", "metal", "ground", "interior_wall", "floor"]
const BUILDING_SHADER := "res://game/world/building.gdshader"
const GLASS_SHADER := "res://game/world/glass.gdshader"

## Every kind: the shader's pattern and variant, roughness, metallic, how porous (wet darkens it), relief,
## pattern scale. Bare metal follows the world contract (metallic 0.8-1, roughness 0.2-0.45); painted metal
## is paint (metallic 0) with bare chips.
const KINDS := {
	"plaster": { "pattern": 0, "variant": 0, "rough": 0.9, "metal": 0.0, "porous": 1.0, "relief": 1.0 },
	"plaster_rough": { "pattern": 0, "variant": 1, "rough": 0.95, "metal": 0.0, "porous": 1.0, "relief": 1.2 },
	"plaster_painted": { "pattern": 0, "variant": 2, "rough": 0.72, "metal": 0.0, "porous": 0.7, "relief": 0.8 },
	"brick_running": { "pattern": 1, "variant": 0, "rough": 0.88, "metal": 0.0, "porous": 1.0, "relief": 1.2 },
	"brick_flemish": { "pattern": 1, "variant": 1, "rough": 0.88, "metal": 0.0, "porous": 1.0, "relief": 1.2 },
	"brick_english": { "pattern": 1, "variant": 2, "rough": 0.88, "metal": 0.0, "porous": 1.0, "relief": 1.2 },
	"ashlar": { "pattern": 2, "variant": 0, "rough": 0.8, "metal": 0.0, "porous": 0.8, "relief": 1.0 },
	"rubble": { "pattern": 3, "variant": 0, "rough": 0.9, "metal": 0.0, "porous": 0.9, "relief": 1.6 },
	"concrete": { "pattern": 4, "variant": 0, "rough": 0.85, "metal": 0.0, "porous": 0.8, "relief": 0.8 },
	"concrete_board": { "pattern": 4, "variant": 1, "rough": 0.88, "metal": 0.0, "porous": 0.85, "relief": 0.9 },
	"paving": { "pattern": 4, "variant": 0, "rough": 0.9, "metal": 0.0, "porous": 0.9, "relief": 1.0, "scale": 0.4 },
	"wood": { "pattern": 5, "variant": 0, "rough": 0.8, "metal": 0.0, "porous": 1.0, "relief": 1.0 },
	"wood_painted": { "pattern": 5, "variant": 1, "rough": 0.55, "metal": 0.0, "porous": 0.5, "relief": 0.6 },
	"siding": { "pattern": 5, "variant": 2, "rough": 0.7, "metal": 0.0, "porous": 0.7, "relief": 1.2 },
	"metal_painted": { "pattern": 6, "variant": 0, "rough": 0.45, "metal": 0.0, "porous": 0.2, "relief": 0.6 },
	"metal_bare": { "pattern": 6, "variant": 1, "rough": 0.35, "metal": 0.9, "porous": 0.0, "relief": 0.3 },
	"tiles_clay": { "pattern": 7, "variant": 0, "rough": 0.75, "metal": 0.0, "porous": 0.8, "relief": 2.0 },
	"tiles_slate": { "pattern": 7, "variant": 1, "rough": 0.55, "metal": 0.0, "porous": 0.3, "relief": 1.6 },
	"sheet_corrugated": { "pattern": 8, "variant": 0, "rough": 0.4, "metal": 0.85, "porous": 0.0, "relief": 2.5 },
	"sheet_seam": { "pattern": 8, "variant": 1, "rough": 0.35, "metal": 0.85, "porous": 0.0, "relief": 1.5 },
	"tar": { "pattern": 9, "variant": 0, "rough": 0.92, "metal": 0.0, "porous": 0.9, "relief": 0.8 },
	"plain": { "pattern": 10, "variant": 0, "rough": 0.85, "metal": 0.0, "porous": 0.0, "relief": 0.15, "indoor": 1.0 },
	"plain_floor": { "pattern": 10, "variant": 0, "rough": 0.6, "metal": 0.0, "porous": 0.0, "relief": 0.2, "indoor": 1.0 },
}

## How old each sector looks: grime, streaks, worn paint (0 new, 1 old).
const AGE := { "old_town": 0.75, "centre": 0.3, "modern": 0.2, "suburb": 0.4, "industrial": 0.9 }

## The palettes, per sector and family: the colours a building picks from by seed. `plaster` and `frame` have a
## list for homes (`res`) and for shops and offices (`com`): homes are softer and more coloured, shops cleaner.
## The old street's WALLS colours are the start of the plaster lists: warm and earthy in the old town, light and
## cool in the centre.
const PALETTES := {
	"old_town": {
		"plaster": { "res": ["d9c7a0", "c98f6b", "e8c96f", "d6a6a0", "cfb08a", "e0d6c2", "b8875a"],
			"com": ["e0d6c2", "d9c7a0", "cfb08a", "c98f6b", "d6b98a"] },
		"brick": ["8e4a32", "9c5a3c", "7a4030", "a0634a", "86503a"],
		"stone": ["b8a888", "a89878", "c2b494", "9e8f74"],
		"concrete": ["9a948a", "a49d90"],
		"siding": ["cfb08a", "8fa08a", "c98f6b"],
		"sheet": ["8a8478", "6e7468"],
		"trim": ["efeae0", "e6dcc6", "d8ccb0", "cbbd9e"],
		"frame": { "res": ["3d5a45", "6b3a2a", "efeae0", "4a3a2c", "2f4a5a"], "com": ["2b2b2b", "3d5a45", "6b3a2a", "4a3a2c"] },
		"tiles": ["a85a3a", "94503a", "b0664a"],
		"slate": ["4a4e54", "545a5e"],
		"tar": ["3a3836", "403c38"],
		"metal": ["2a2a2a", "33402f", "4a2a22", "2e3438"],
		"ground": ["8e8a83", "857f76", "948c80"],
		"interior": ["d8cdb8", "cbbfa6", "e0d6c2", "c9b99e"],
		"floor": ["7a5a40", "8a6a4a", "9a8a78", "6e5038"],
	},
	"centre": {
		"plaster": { "res": ["e0d6c2", "b5c4d6", "8fb3a8", "c4b5d9", "9fb7c9", "ece6da", "d9c7a0"],
			"com": ["ece9e2", "e0d6c2", "d4d2cc", "c8ccd0", "e6e0d2"] },
		"brick": ["a86a4e", "8a5a48", "b07a5e", "9a6650"],
		"stone": ["d2cab8", "c8c0ae", "dcd6c8", "bfb8a8"],
		"concrete": ["b8b4ac", "c4c0b8"],
		"siding": ["e0d6c2", "b5c4d6"],
		"sheet": ["a0a4a8", "8a9096"],
		"trim": ["f4f1ea", "e8e4dc", "dcd8d0"],
		"frame": { "res": ["efeae0", "30343a", "5a6470", "3d4a42"], "com": ["22262b", "50565e", "30343a"] },
		"tiles": ["b0683f", "a05a3a"],
		"slate": ["50555c", "5a5e64", "464a50"],
		"tar": ["454545", "4a4846"],
		"metal": ["a8acb0", "8a9096", "6a6e72"],
		"ground": ["b4b0a8", "a8a49c", "bcb8b0"],
		"interior": ["e8e4dc", "dcd8d0", "e0d6c2", "d4d8dc"],
		"floor": ["8a7a68", "9a9690", "6e5a48", "b0a898"],
	},
	"modern": {
		"plaster": { "res": ["ece9e2", "d0d0cc", "e0d6c2", "c4ccd2"], "com": ["ece9e2", "d0d0cc", "c0c4c8"] },
		"brick": ["9a5a44", "b07050", "8a6a5a"],
		"stone": ["d0ccc2", "bcb8ae"],
		"concrete": ["b8b4ac", "a8a49c", "c4c0b8", "9c9a94"],
		"siding": ["8a8e92", "c4b8a4"],
		"sheet": ["a0a4a8", "6e747a"],
		"trim": ["dcdad4", "c8c6c0", "eae8e2"],
		"frame": { "res": ["2a2d30", "9aa0a6", "eae8e2"], "com": ["2a2d30", "4a4e52", "9aa0a6"] },
		"tiles": ["8a5a44"],
		"tar": ["4a4a4a", "525250"],
		"metal": ["b0b4b8", "9a9ea2", "7a7e82"],
		"ground": ["b8b4ac", "a8a49c"],
		"interior": ["eceae6", "e0e0dc", "d8dcd8"],
		"floor": ["a8a49c", "8a7a68", "c0bcb4"],
	},
	"suburb": {
		"plaster": { "res": ["a8b88a", "e8c96f", "b5c4d6", "d6a6a0", "e0d6c2", "c4b5d9", "9fb7c9"],
			"com": ["e0d6c2", "ece6da", "d9c7a0"] },
		"brick": ["a0604a", "8e5a44", "b0745a"],
		"stone": ["c2b494", "b0a284"],
		"concrete": ["b0aca4"],
		"siding": ["efeae0", "b5c4d6", "a8b88a", "e8c96f", "d6a6a0"],
		"sheet": ["8a9096"],
		"trim": ["f4f1ea", "efeae0"],
		"frame": { "res": ["f4f1ea", "efeae0", "3d5a45"], "com": ["30343a", "f4f1ea"] },
		"tiles": ["a85a3a", "b0664a", "8a4a34"],
		"slate": ["4a4e54"],
		"tar": ["3e3e3e"],
		"metal": ["9a9ea2", "e8e8e4"],
		"ground": ["a8a49c", "9a9690"],
		"interior": ["ece6da", "e0d6c2", "dce4dc"],
		"floor": ["8a6a4a", "9a7a58"],
	},
	"industrial": {
		"plaster": { "res": ["b0a898", "a8a090"], "com": ["b8b4ac", "a8a49c"] },
		"brick": ["8a4430", "7a3c2c", "94503a", "6e3a2c"],
		"stone": ["9a9080", "8a8274"],
		"concrete": ["9c9a94", "a8a49c", "8e8c86"],
		"siding": ["7a7e72"],
		"sheet": ["a0a4a8", "6e7a70", "8a6e5a", "5a6a78"],
		"trim": ["b8b4ac", "a8a49c"],
		"frame": { "res": ["2f3a40", "3a3a3a"], "com": ["2f3a40", "3a3a3a", "5a4a3a"] },
		"tiles": ["8a5040"],
		"tar": ["363636", "3e3c3a"],
		"metal": ["8a8e92", "6a6e72"],
		"ground": ["8a8680", "7e7a74"],
		"interior": ["c8c4bc", "b8b4ac"],
		"floor": ["8a8680", "7a766e"],
	},
}

static var _cache := {}
static var _shaders := {}


## The building's age, 0..1, from its sector.
static func age(sector: String) -> float:
	return float(AGE.get(sector, 0.5))


## What each slot is made of, from the building's sector, style and roof (a spec as in buildings_contract.md).
static func kinds(spec: Dictionary) -> Dictionary:
	var sector: String = spec.get("sector", "old_town")
	var style: Dictionary = spec.get("style", {})
	var use: String = spec.get("use", "mixed")
	var rng := _rng(spec, "kinds")
	var base: Variant = style.get("base")
	var wall: String = style.get("wall", "render")
	var alt: String = (base as Dictionary).get("wall", style.get("wall_alt", "brick")) if base is Dictionary else style.get("wall_alt", "render")
	var out := {
		"wall": _wall_kind(wall, sector, rng),
		"wall_alt": _wall_kind(alt, sector, rng),
		"glass": "glass",
		"ground": "paving",
		"interior_wall": "plain",
		"floor": "plain_floor",
	}
	if wall == "curtain":
		out.wall = "metal_bare" # the curtain wall's mullions and spandrels
	out.trim = "concrete" if sector in ["modern", "industrial"] else "plaster_painted"
	var painted_frames := sector in ["old_town", "suburb"] or (sector == "centre" and use != "commercial")
	out.frame = "wood_painted" if painted_frames else "metal_painted"
	out.metal = "metal_painted" if sector in ["old_town", "suburb"] else "metal_bare"
	var roof: String = spec.get("roof", {}).get("kind", "parapet")
	if roof == "hip":
		match sector:
			"centre": out.roof = "tiles_slate" if rng.randf() < 0.6 else "tiles_clay"
			"industrial", "modern": out.roof = "sheet_seam"
			_: out.roof = "tiles_clay" if rng.randf() < 0.8 else "tiles_slate"
	else:
		out.roof = "tar"
	return out


static func _wall_kind(wall: String, sector: String, rng: RandomNumberGenerator) -> String:
	match wall:
		"brick":
			match sector:
				"old_town": return "brick_flemish" if rng.randf() < 0.4 else "brick_running"
				"industrial": return "brick_english" if rng.randf() < 0.5 else "brick_running"
				_: return "brick_running"
		"stone":
			return "rubble" if sector in ["old_town", "industrial"] and rng.randf() < 0.3 else "ashlar"
		"panel":
			return "concrete_board" if rng.randf() < 0.35 else "concrete"
		"siding":
			return "siding"
		"corrugated":
			return "sheet_corrugated"
		"curtain":
			return "metal_bare"
		_: # render
			match sector:
				"old_town", "industrial": return "plaster_painted" if rng.randf() < 0.6 else "plaster_rough"
				"suburb": return "plaster_rough" if rng.randf() < 0.4 else "plaster_painted"
				_: return "plaster" if rng.randf() < 0.6 else "plaster_painted"


## The palette family a kind's colour comes from.
static func family(kind: String) -> String:
	if kind.begins_with("plaster"):
		return "plaster"
	if kind.begins_with("brick"):
		return "brick"
	if kind in ["ashlar", "rubble"]:
		return "stone"
	if kind.begins_with("concrete"):
		return "concrete"
	if kind.begins_with("sheet"):
		return "sheet"
	if kind.begins_with("tiles"):
		return "slate" if kind == "tiles_slate" else "tiles"
	return { "siding": "siding", "tar": "tar", "paving": "ground", "plain": "interior", "plain_floor": "floor",
		"metal_bare": "metal", "metal_painted": "metal", "wood": "frame", "wood_painted": "frame" }.get(kind, "plaster")


## The colour of every slot (glass excepted), the same for the same spec: picked by seed from the sector's palettes.
static func colors(spec: Dictionary) -> Dictionary:
	var sector: String = spec.get("sector", "old_town")
	var pal: Dictionary = PALETTES.get(sector, PALETTES.old_town)
	var use: String = spec.get("use", "mixed")
	var k := kinds(spec)
	var rng := _rng(spec, "colors")
	var out := {}
	for slot: String in SLOTS:
		if slot == "glass":
			continue
		var fam := family(k[slot])
		if slot in ["frame", "trim", "metal"] and fam != "concrete":
			fam = slot
		var list: Variant = pal.get(fam, PALETTES.old_town.get(fam, ["c0c0c0"]))
		if list is Dictionary:
			# homes and shops: mixed buildings are homes above shops, so their walls take the homes' list
			var key := "com" if use == "commercial" else "res"
			if slot == "frame" and use == "mixed":
				key = "com"
			list = list[key]
		var arr: Array = list
		out[slot] = Color(arr[rng.randi() % arr.size()])
	# the base or end walls never take the very same colour as the walls above, when they are the same family
	if k.wall_alt == k.wall and out.wall_alt == out.wall:
		out.wall_alt = (out.wall as Color).darkened(0.12)
	return out


## Every slot's material for one building: shared resources, one per (kind, colour, age).
static func for_building(spec: Dictionary) -> Dictionary:
	var k := kinds(spec)
	var c := colors(spec)
	var a := age(spec.get("sector", "old_town"))
	var out := {}
	for slot: String in SLOTS:
		out[slot] = glass() if slot == "glass" else make(k[slot], c[slot], a)
	return out


## One material of `kind` (KINDS) in `color`, shared.
static func make(kind: String, color: Color, a := 0.4) -> ShaderMaterial:
	var key := "%s/%s/%.2f" % [kind, color.to_html(false), a]
	if _cache.has(key):
		return _cache[key]
	var d: Dictionary = KINDS[kind]
	var m := ShaderMaterial.new()
	m.resource_name = kind
	m.shader = _shader(BUILDING_SHADER)
	m.set_shader_parameter("pattern", int(d.pattern))
	m.set_shader_parameter("variant", int(d.variant))
	m.set_shader_parameter("color", color)
	m.set_shader_parameter("color2", second_color(kind, color, a))
	m.set_shader_parameter("rough", float(d.rough))
	m.set_shader_parameter("metal", float(d.metal))
	m.set_shader_parameter("porous", float(d.porous))
	m.set_shader_parameter("relief", float(d.relief))
	m.set_shader_parameter("scale", float(d.get("scale", 1.0)))
	m.set_shader_parameter("age", a)
	m.set_shader_parameter("indoor", float(d.get("indoor", 0.0)))
	_cache[key] = m
	return m


## A kind's second colour: mortar, joints, what shows under worn paint.
static func second_color(kind: String, color: Color, a: float) -> Color:
	var fam := family(kind)
	match fam:
		"brick": return Color("c8c0b0").lerp(Color("8a8274"), a)
		"stone": return color.darkened(0.35)
		"concrete", "ground": return color.darkened(0.3)
		"tar": return Color("2a2826")
		"metal": return Color("5a4a40") if kind == "metal_painted" else color
		"frame": return Color("6b5440")
		"siding": return Color("8a7a66")
	# plaster: older plaster shows grey render under its paint
	return color.lerp(Color("9a948a"), 0.6)


static var _glass: ShaderMaterial


## The window glass, one for the whole street (lit panes come from per-building instance values).
static func glass() -> ShaderMaterial:
	if _glass == null:
		_glass = ShaderMaterial.new()
		_glass.resource_name = "glass"
		_glass.shader = _shader(GLASS_SHADER)
	return _glass


static func _shader(path: String) -> Shader:
	if not _shaders.has(path):
		_shaders[path] = load(path)
	return _shaders[path]


static func _rng(spec: Dictionary, what: String) -> RandomNumberGenerator:
	var rng := RandomNumberGenerator.new()
	rng.seed = hash("%s:%s:%s" % [what, spec.get("seed", 0), spec.get("id", "")])
	return rng


## The building's seed as a small number for the shaders (hashes lose precision on big ones).
static func shader_seed(spec: Dictionary) -> float:
	return fposmod(float(spec.get("seed", 0)) * 0.618034, 97.0)


## Dress a loaded building (its glb scene) in its materials: every surface whose material is named after a slot
## takes that slot's material; every mesh gets the building's ground level and storey heights; glass casts no
## shadow, so the sun and the lamps reach inside. Returns the names of surfaces left without a slot material.
static func apply(scene: Node3D, spec: Dictionary, base_y: float) -> Array:
	var mats := for_building(spec)
	var missing := []
	var sseed := shader_seed(spec)
	for mi: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		if mi.mesh == null:
			continue
		var all_glass := true
		for s in mi.mesh.get_surface_count():
			var old := mi.mesh.surface_get_material(s)
			var slot := String(old.resource_name) if old else ""
			if not mats.has(slot):
				missing.append("%s:%d(%s)" % [mi.name, s, slot])
				all_glass = false
				continue
			mi.mesh.surface_set_material(s, mats[slot])
			all_glass = all_glass and slot == "glass"
		mi.set_instance_shader_parameter("base_y", base_y)
		mi.set_instance_shader_parameter("ground_h", float(spec.get("ground_h", 3.0)))
		mi.set_instance_shader_parameter("floor_h", float(spec.get("floor_h", 2.9)))
		mi.set_instance_shader_parameter("seed", sseed)
		if all_glass:
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return missing


## How many distinct materials the cache holds (the street should need a few dozen at most).
static func count() -> int:
	return _cache.size() + (1 if _glass else 0)
