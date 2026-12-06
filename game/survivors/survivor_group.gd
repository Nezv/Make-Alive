class_name SurvivorGroup
extends RefCounted
## The player: a group of survivors (S030). `roll(seed)` makes a new group of three (same seed, same
## three). A group is saved as user://saves/<id>.json:
##   { "name": the first names, "saved": ISO date and time, "seed", "active": the played survivor's id,
##     "survivors": [Survivor.to_dict(), ...] }
## A survivor who dies leaves `survivors` for good (later items).

const DEFAULT_SAVE_DIR := "user://saves"
const SIZE := 3
## Balance: the stars a rolled survivor has over the four skills, and the three together (before traits).
const SKILL_TOTAL := Vector2i(7, 12)
const GROUP_TOTAL := Vector2i(25, 32)
const SKILL_ROLL_MAX := 5   ## a new recruit leaves room to grow towards 7
const AGES := Vector2i(18, 62)

## Where the saves go. Tests point it elsewhere so they never touch the player's own.
static var save_dir := DEFAULT_SAVE_DIR

var seed := 0
var survivors: Array = []   ## of Survivor
var active := ""            ## the id of the survivor being played


## The first names, "Ana, Caio, Rosa".
func name() -> String:
	return ", ".join(PackedStringArray(survivors.map(func(s: Survivor) -> String: return s.first_name)))


# --- The roll ------------------------------------------------------------------------------------

## Three survivors from one seed: the same seed gives the same three.
static func roll(p_seed: int) -> SurvivorGroup:
	var rng := RandomNumberGenerator.new()
	rng.seed = p_seed
	var g := SurvivorGroup.new()
	g.seed = p_seed
	var totals := _skill_totals(rng)
	var names: Array = []
	var surnames: Array = []
	for i in SIZE:
		var s := Survivor.new()
		s.id = "s%d_%d" % [p_seed, i]
		s.sex = "female" if rng.randf() < 0.5 else "male"
		var pool: Array = SurvivorTables.NAMES_F if s.sex == "female" else SurvivorTables.NAMES_M
		s.first_name = _pick_new(rng, pool, names)
		s.last_name = _pick_new(rng, SurvivorTables.SURNAMES, surnames)
		s.age = rng.randi_range(AGES.x, AGES.y)
		s.look = _look(rng, s.sex, s.age)
		s.skills = _skills(rng, totals[i])
		s.fifth = _fifth(rng)
		s.traits = _traits(rng)
		s.rest()
		g.survivors.append(s)
	# No group without a single community skill.
	if not g.survivors.any(func(s: Survivor) -> bool: return s.fifth.get("kind", "") == "community"):
		var lucky: Survivor = g.survivors[rng.randi() % SIZE]
		lucky.fifth = { "kind": "community", "id": _pick(rng, SurvivorTables.COMMUNITY.keys()) }
	g.active = g.survivors[0].id
	SurvivorPool.assign(g)
	return g


static func _pick(rng: RandomNumberGenerator, from: Array) -> Variant:
	return from[rng.randi() % from.size()]


## One of `from` not in `taken`, and take it.
static func _pick_new(rng: RandomNumberGenerator, from: Array, taken: Array) -> String:
	var left := from.filter(func(x: String) -> bool: return x not in taken)
	var got: String = _pick(rng, left)
	taken.append(got)
	return got


## A skill total for each of the three, with their sum inside GROUP_TOTAL.
static func _skill_totals(rng: RandomNumberGenerator) -> Array:
	while true:
		var totals := []
		var sum := 0
		for i in SIZE:
			totals.append(rng.randi_range(SKILL_TOTAL.x, SKILL_TOTAL.y))
			sum += totals[i]
		if sum >= GROUP_TOTAL.x and sum <= GROUP_TOTAL.y:
			return totals
	return []


## `total` stars dealt out one at a time over the four skills.
static func _skills(rng: RandomNumberGenerator, total: int) -> Dictionary:
	var out := { "cardio": 0, "wits": 0, "fighting": 0, "shooting": 0 }
	var given := 0
	while given < total:
		var key: String = _pick(rng, Survivor.SKILLS)
		if out[key] < SKILL_ROLL_MAX:
			out[key] += 1
			given += 1
	return out


## A community skill (45%), a quirk (35%) or nothing.
static func _fifth(rng: RandomNumberGenerator) -> Dictionary:
	var r := rng.randf()
	if r < 0.45:
		return { "kind": "community", "id": _pick(rng, SurvivorTables.COMMUNITY.keys()) }
	if r < 0.8:
		return { "kind": "quirk", "id": _pick(rng, SurvivorTables.QUIRKS.keys()) }
	return {}


## 2 to 4 traits, at least one good and at most two bad, no two of one group; the good ones first.
static func _traits(rng: RandomNumberGenerator) -> Array:
	var r := rng.randf()
	var count := 2 if r < 0.4 else (3 if r < 0.8 else 4)
	var bad := rng.randi_range(0, mini(2, count - 1))
	var groups := {}
	var out := []
	for k in count:
		var good := k < count - bad
		var left := SurvivorTables.TRAITS.keys().filter(func(id_of: String) -> bool:
			var row: Dictionary = SurvivorTables.TRAITS[id_of]
			return row.good == good and not groups.has(row.group))
		var got: String = _pick(rng, left)
		groups[SurvivorTables.TRAITS[got].group] = true
		out.append(got)
	return out


static func _look(rng: RandomNumberGenerator, sex: String, age: int) -> Dictionary:
	var woman := sex == "female"
	var hair: Array = SurvivorTables.GREY_HAIR if age >= 52 or (age >= 42 and rng.randf() < 0.3) else SurvivorTables.HAIR_COLORS
	return {
		"skin": _pick(rng, SurvivorTables.SKINS),
		"hair": _pick(rng, hair),
		"hair_style": _pick(rng, SurvivorTables.HAIR_F if woman else SurvivorTables.HAIR_M),
		"beard": not woman and rng.randf() < 0.35,
		"top": _pick(rng, SurvivorTables.TOPS),
		"shirt": _pick(rng, SurvivorTables.SHIRTS),
		"pants": _pick(rng, SurvivorTables.PANTS),
		"shoes": _pick(rng, SurvivorTables.SHOES),
		"height": snappedf(rng.randf_range(0.93, 1.0) if woman else rng.randf_range(0.97, 1.05), 0.001),
		"build": snappedf(rng.randf_range(0.9, 0.98) if woman else rng.randf_range(0.97, 1.08), 0.001),
	}


# --- Saving --------------------------------------------------------------------------------------

func to_dict() -> Dictionary:
	return { "name": name(), "saved": Time.get_datetime_string_from_system(), "seed": seed, "active": active,
		"survivors": survivors.map(func(s: Survivor) -> Dictionary: return s.to_dict()) }


static func from_dict(d: Dictionary) -> SurvivorGroup:
	var g := SurvivorGroup.new()
	g.seed = int(d.get("seed", 0))
	for sd: Dictionary in d.get("survivors", []):
		g.survivors.append(Survivor.from_dict(sd))
	g.active = String(d.get("active", g.survivors[0].id if not g.survivors.is_empty() else ""))
	return g


## Write the group to a new file in `save_dir` (never over an older one). Returns its path, "" when it
## could not be written.
func save() -> String:
	if DirAccess.make_dir_recursive_absolute(save_dir) != OK:
		return ""
	var d := to_dict()
	var base := "%s_%d" % [String(d.saved).replace("-", "").replace(":", "").replace("T", "_"), seed]
	var path := save_dir.path_join(base + ".json")
	var n := 2
	while FileAccess.file_exists(path):
		path = save_dir.path_join("%s_%d.json" % [base, n])
		n += 1
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f == null:
		return ""
	f.store_string(JSON.stringify(d, "\t", false))
	f.close()
	return path


## The group in a save file, null when there is none to read there.
static func load_file(path: String) -> SurvivorGroup:
	if not FileAccess.file_exists(path):
		return null
	var d: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not (d is Dictionary and d.get("survivors") is Array):
		return null
	return from_dict(d)
