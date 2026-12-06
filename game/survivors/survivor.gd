class_name Survivor
extends RefCounted
## One survivor as data (S030): who they are, how they look, what they can do. The traits and fifth
## skills are rows of SurvivorTables. `skills` holds the stars they have by themselves; ask `skill()` for
## what counts (with their traits). Maxima are worked out from skills and traits, never stored.

const SKILLS := ["cardio", "wits", "fighting", "shooting"]
const SKILL_NAMES := { "cardio": "Cardio", "wits": "Wits", "fighting": "Fighting", "shooting": "Shooting" }
const STARS := 7
const STANDINGS := ["recruit", "citizen", "hero"]
const BASE_HEALTH := 100
const BASE_STAMINA := 100
const HEALTH_PER_FIGHTING := 4  ## max health a star of Fighting gives
const STAMINA_PER_CARDIO := 8   ## max stamina a star of Cardio gives

var id := ""              ## stays theirs for good (the group's "active" names one)
var first_name := ""
var last_name := ""
var age := 30
var sex := "female"       ## "female" or "male"
var pool_id := ""         ## the built MetaHuman that is them (S100: SurvivorPool), "" when there is no pool
var look := {}            ## skin, hair, shirt, pants, shoes (html colours); hair_style, top, beard, height, build
var skills := { "cardio": 0, "wits": 0, "fighting": 0, "shooting": 0 }
var fifth := {}           ## {} or { "kind": "community" | "quirk", "id": a key of that table }
var traits: Array = []    ## ids of SurvivorTables.TRAITS
var standing := "recruit" ## one of STANDINGS
var health := 100.0
var stamina := 100.0


func full_name() -> String:
	return ("%s %s" % [first_name, last_name]).strip_edges()


## The fifth skill's name, "" when the slot is empty.
func fifth_name() -> String:
	var table: Dictionary = SurvivorTables.QUIRKS if fifth.get("kind", "") == "quirk" else SurvivorTables.COMMUNITY
	return table.get(fifth.get("id", ""), "")


## The sum of a numeric effect over the traits.
func _sum(key: String) -> float:
	var total := 0.0
	for id_of: String in traits:
		total += float(SurvivorTables.TRAITS.get(id_of, {}).get("effects", {}).get(key, 0))
	return total


## A skill's stars with the traits' bonuses, 0..7.
func skill(key: String) -> int:
	return clampi(int(skills.get(key, 0)) + int(_sum(key)), 0, STARS)


func max_health() -> int:
	return BASE_HEALTH + HEALTH_PER_FIGHTING * skill("fighting") + int(_sum("health"))


func max_stamina() -> int:
	return BASE_STAMINA + STAMINA_PER_CARDIO * skill("cardio") + int(_sum("stamina"))


func morale() -> int:
	return int(_sum("morale"))


## Daily food use: 1.0 is an ordinary eater.
func food_use() -> float:
	return 1.0 + _sum("food")


func noise() -> int:
	return int(_sum("noise"))


func immune_to(what: String) -> bool:
	return traits.any(func(id_of: String) -> bool:
		return SurvivorTables.TRAITS.get(id_of, {}).get("effects", {}).get("immunity", "") == what)


## Full health and stamina.
func rest() -> void:
	health = float(max_health())
	stamina = float(max_stamina())


func to_dict() -> Dictionary:
	return { "id": id, "first_name": first_name, "last_name": last_name, "age": age, "sex": sex,
		"pool_id": pool_id, "look": look.duplicate(), "skills": skills.duplicate(), "fifth": fifth.duplicate(), "traits": traits.duplicate(),
		"standing": standing, "health": health, "stamina": stamina }


## A survivor from `to_dict`'s keys (as JSON gives them back: numbers as floats). Missing keys keep
## their defaults, health and stamina their maxima; traits no longer in the table are dropped.
static func from_dict(d: Dictionary) -> Survivor:
	var s := Survivor.new()
	s.id = String(d.get("id", ""))
	s.first_name = String(d.get("first_name", ""))
	s.last_name = String(d.get("last_name", ""))
	s.age = int(d.get("age", s.age))
	s.sex = String(d.get("sex", s.sex))
	s.pool_id = String(d.get("pool_id", ""))
	s.look = (d.get("look", {}) as Dictionary).duplicate()
	for key: String in ["height", "build"]:
		if s.look.has(key):
			s.look[key] = float(s.look[key])
	if s.look.has("beard"):
		s.look.beard = bool(s.look.beard)
	var stars: Dictionary = d.get("skills", {})
	for key: String in SKILLS:
		s.skills[key] = clampi(int(stars.get(key, 0)), 0, STARS)
	s.fifth = (d.get("fifth", {}) as Dictionary).duplicate()
	s.traits = (d.get("traits", []) as Array).filter(func(t: Variant) -> bool: return SurvivorTables.TRAITS.has(t))
	s.standing = String(d.get("standing", s.standing))
	s.health = float(d.get("health", s.max_health()))
	s.stamina = float(d.get("stamina", s.max_stamina()))
	return s
