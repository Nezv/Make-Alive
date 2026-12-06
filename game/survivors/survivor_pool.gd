class_name SurvivorPool
extends RefCounted
## The pool join (S100): which built person (a MetaHuman of the pool, tools/unreal/characters/pool/) is which survivor.
## The rule is written in tools/unreal/characters/pool_pick.py; this is the same rule, and
## tools/unreal/characters/pool/pick_vectors.json holds the answers both must give (survivors_check.gd compares).
##   For survivor i of a group of seed S, in order: the pool's people of that sex not yet taken, sorted by id;
##   those within AGE_BAND years of the survivor's age (all of them if fewer than 3); number fnv1a32("S:i") % count.
## It uses none of the roll's random numbers, so a roll and every old save are unchanged.

const MANIFEST := "res://tools/unreal/characters/pool/manifest.json"
const AGE_BAND := 8

static var _people: Array = []
static var _loaded := false


## The manifest's people ({ id, sex, age, ... }), [] when the pool is not there.
static func people() -> Array:
	if not _loaded:
		_loaded = true
		if FileAccess.file_exists(MANIFEST):
			var d: Variant = JSON.parse_string(FileAccess.get_file_as_string(MANIFEST))
			if d is Dictionary:
				_people = (d as Dictionary).get("people", [])
	return _people


static func fnv1a32(text: String) -> int:
	var h := 2166136261
	for b in text.to_utf8_buffer():
		h = ((h ^ b) * 16777619) & 0xFFFFFFFF
	return h


## The pool id for each of `who` ([{ sex, age }] in order) at survivor seed `p_seed`; "" where the pool has no one left.
static func pick_group(p_seed: int, who: Array, from: Array = []) -> Array:
	var all: Array = from if not from.is_empty() else people()
	var taken: Array = []
	var out: Array = []
	for i in who.size():
		var sex: String = who[i].sex
		var age: int = who[i].age
		var left: Array = all.filter(func(p: Dictionary) -> bool: return p.sex == sex and p.id not in taken)
		left.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return String(a.id) < String(b.id))
		var near: Array = left.filter(func(p: Dictionary) -> bool: return absi(int(p.age) - age) <= AGE_BAND)
		var from_who: Array = near if near.size() >= 3 else left
		if from_who.is_empty():
			out.append("")
			continue
		var got: String = from_who[fnv1a32("%d:%d" % [p_seed, i]) % from_who.size()].id
		taken.append(got)
		out.append(got)
	return out


## Gives every survivor of a rolled group its pool id (`pool_id`).
static func assign(g: SurvivorGroup) -> void:
	var ids := pick_group(g.seed, g.survivors.map(func(s: Survivor) -> Dictionary: return { "sex": s.sex, "age": s.age }))
	for i in g.survivors.size():
		g.survivors[i].pool_id = ids[i]
