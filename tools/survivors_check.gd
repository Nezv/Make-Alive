class_name SurvivorsCheck
extends RefCounted
## S030's headless check, group `survivors` of tools/check.gd:
##   data    one seed rolls one group of three, every field in range over many seeds, no group hopeless,
##           traits change the skills and the maxima, to_dict/from_dict round trip, the save file's keys;
##   screen  the new-game screen builds three turning bodies and three stat panels, the die sits at the
##           bottom centre and rolls all three, Back and Esc return to the menu, Start saves and opens the
##           street.
## It changes the scene, so it runs after every group that uses the street. The saves go to a folder of
## their own: the player's are never touched. Headless draws nothing: the look is for tools/shots/S030.gd.

const NEW_GAME := "res://game/new_game.tscn"
const CHECK_SAVES := "user://saves_check_survivors" # its own: other checks, other worktrees
const SEEDS := 600

var t ## the check (a SceneTree: `ok`, `process_frame`, `_click`, `_key`)


func _init(check) -> void:
	t = check


func ok(cond: bool, what: String) -> void:
	t.ok(cond, what)


func run() -> void:
	ok(SurvivorGroup.DEFAULT_SAVE_DIR == "user://saves" and SurvivorGroup.save_dir == SurvivorGroup.DEFAULT_SAVE_DIR,
		"the saves are kept in user://saves")
	SurvivorGroup.save_dir = CHECK_SAVES
	_clear(CHECK_SAVES)
	_roll()
	_pool()
	_fields()
	_effects()
	_round_trip()
	_save()
	await _screen()
	_clear(CHECK_SAVES)
	SurvivorGroup.save_dir = SurvivorGroup.DEFAULT_SAVE_DIR
	if t.root.has_meta("save_file"):
		t.root.remove_meta("save_file")


# --- Data ---------------------------------------------------------------------------------------

## The three as dictionaries without their ids (an id names its seed).
func _people(g: SurvivorGroup) -> Array:
	return g.survivors.map(func(s: Survivor) -> Dictionary:
		var d := s.to_dict()
		d.erase("id")
		return d)


func _text(v: Variant) -> String:
	return JSON.stringify(v, "", true)


func _roll() -> void:
	var a := SurvivorGroup.roll(1234)
	var b := SurvivorGroup.roll(1234)
	ok(a.seed == 1234 and a.survivors.size() == 3, "a roll makes three survivors")
	ok(a.survivors.size() == 3 and _text(a.to_dict().survivors) == _text(b.to_dict().survivors), "the same seed rolls the same three")
	var seen := {}
	for seed in 200:
		seen[_text(_people(SurvivorGroup.roll(seed)))] = true
	ok(seen.size() == 200, "different seeds roll different groups (%d of 200)" % seen.size())


## The pool join (S100): the same rule as tools/unreal/characters/pool_pick.py, the vectors it wrote, no repeats in a group.
func _pool() -> void:
	var people := SurvivorPool.people()
	ok(people.size() >= 40, "the pool's manifest loads (%d people)" % people.size())
	var vectors: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://tools/unreal/characters/pool/pick_vectors.json"))
	var same := vectors is Array and not (vectors as Array).is_empty()
	for v: Dictionary in (vectors if vectors is Array else []):
		var who: Array = (v.survivors as Array).map(func(x: Array) -> Dictionary: return { "sex": x[0], "age": int(x[1]) })
		if SurvivorPool.pick_group(int(v.seed), who) != v.ids:
			same = false
	ok(same, "the pick gives the answers Python's pool_pick.py gave (pick_vectors.json)")
	var bad := 0
	for seed in 300:
		var g := SurvivorGroup.roll(seed)
		var ids: Array = g.survivors.map(func(s: Survivor) -> String: return s.pool_id)
		var sexes_ok := true
		for s: Survivor in g.survivors:
			var row: Array = people.filter(func(p: Dictionary) -> bool: return p.id == s.pool_id)
			if row.is_empty() or row[0].sex != s.sex:
				sexes_ok = false
		var again := SurvivorGroup.roll(seed).survivors.map(func(s: Survivor) -> String: return s.pool_id)
		if ids.has("") or ids.size() != 3 or ids[0] == ids[1] or ids[0] == ids[2] or ids[1] == ids[2] or not sexes_ok or again != ids:
			bad += 1
	ok(bad == 0, "300 groups: three different pool people of the right sex each, the same every time (%d broke)" % bad)
	var g1 := SurvivorGroup.roll(77)
	var back := SurvivorGroup.from_dict(JSON.parse_string(JSON.stringify(g1.to_dict())))
	ok(back.survivors[1].pool_id == g1.survivors[1].pool_id and g1.survivors[1].pool_id != "", "the pool id is saved and loaded")


## Every field of every survivor over many seeds, and that every possibility does come up.
func _fields() -> void:
	var bad := {} # rule -> the first seed that broke it
	var sexes := {}
	var counts := {}
	var kinds := {}
	var community := {}
	var traits := {}
	var broke := func(rule: String, seed: int) -> void:
		if not bad.has(rule):
			bad[rule] = seed
	for seed in SEEDS:
		var g := SurvivorGroup.roll(seed * 7919 + 1)
		var names := {}
		var total := 0
		var trades := 0
		if g.survivors.size() != 3:
			broke.call("three", seed)
		for s: Survivor in g.survivors:
			names[s.first_name] = true
			sexes[s.sex] = true
			if s.first_name.is_empty() or s.last_name.is_empty():
				broke.call("name", seed)
			if s.age < 18 or s.age > 62:
				broke.call("age", seed)
			if s.sex not in ["female", "male"]:
				broke.call("sex", seed)
			for key in ["skin", "hair", "shirt", "pants", "shoes"]:
				if not Color.html_is_valid(String(s.look.get(key, ""))):
					broke.call("look colour", seed)
			if String(s.look.get("hair_style", "")) not in SurvivorTables.HAIR_STYLES or String(s.look.get("top", "")) not in SurvivorTables.TOPS \
					or float(s.look.get("height", 0.0)) < 0.9 or float(s.look.get("height", 0.0)) > 1.08 \
					or float(s.look.get("build", 0.0)) < 0.88 or float(s.look.get("build", 0.0)) > 1.12:
				broke.call("look", seed)
			var base := 0
			for k: String in Survivor.SKILLS:
				var v: int = s.skills.get(k, -1)
				base += v
				if v < 0 or v > 7 or s.skill(k) < 0 or s.skill(k) > 7:
					broke.call("skill range", seed)
			total += base
			if base < SurvivorGroup.SKILL_TOTAL.x or base > SurvivorGroup.SKILL_TOTAL.y:
				broke.call("skill total", seed)
			var kind: String = s.fifth.get("kind", "")
			kinds[kind] = true
			if kind == "community":
				trades += 1
				community[s.fifth.get("id", "")] = true
				if not SurvivorTables.COMMUNITY.has(s.fifth.get("id", "")):
					broke.call("community skill", seed)
			elif kind == "quirk":
				if not SurvivorTables.QUIRKS.has(s.fifth.get("id", "")):
					broke.call("quirk skill", seed)
			elif not s.fifth.is_empty():
				broke.call("fifth", seed)
			counts[s.traits.size()] = true
			if s.traits.size() < 2 or s.traits.size() > 4:
				broke.call("trait count", seed)
			var groups := {}
			var good := 0
			for id: String in s.traits:
				if not SurvivorTables.TRAITS.has(id):
					broke.call("unknown trait", seed)
					continue
				traits[id] = true
				var row: Dictionary = SurvivorTables.TRAITS[id]
				if groups.has(row.group):
					broke.call("traits against each other", seed)
				groups[row.group] = true
				good += 1 if row.good else 0
			if good < 1 or s.traits.size() - good > 2:
				broke.call("good and bad traits", seed)
			if s.standing != "recruit":
				broke.call("standing", seed)
			if s.max_health() < 60 or s.max_stamina() < 60 or s.health != float(s.max_health()) or s.stamina != float(s.max_stamina()):
				broke.call("health and stamina", seed)
		if names.size() != g.survivors.size():
			broke.call("same name twice", seed)
		if total < SurvivorGroup.GROUP_TOTAL.x or total > SurvivorGroup.GROUP_TOTAL.y:
			broke.call("group skill total", seed)
		if trades < 1:
			broke.call("no community skill in the group", seed)
	ok(bad.is_empty(), "every field in range over %d seeds, no group hopeless (rule: first seed that broke it %s)" % [SEEDS, bad])
	ok(sexes.size() == 2 and counts.size() == 3 and kinds.size() == 3, "women and men, 2 to 4 traits, a community skill, a quirk or nothing all come up")
	ok(community.size() == SurvivorTables.COMMUNITY.size() and traits.size() == SurvivorTables.TRAITS.size(),
		"every community skill and every trait comes up (%d/%d, %d/%d)" % [community.size(), SurvivorTables.COMMUNITY.size(), traits.size(), SurvivorTables.TRAITS.size()])


## A plain survivor with the traits `ids`.
func _person(ids: Array) -> Survivor:
	return Survivor.from_dict({ "skills": { "cardio": 3, "wits": 2, "fighting": 2, "shooting": 1 }, "traits": ids })


func _effects() -> void:
	var table: Dictionary = SurvivorTables.TRAITS
	var good := table.values().filter(func(r: Dictionary) -> bool: return r.good).size()
	ok(table.size() >= 30 and good >= 12 and table.size() - good >= 12, "a few dozen traits, good and bad (%d, %d good)" % [table.size(), good])
	var plain := _person([])
	ok(plain.max_health() == 108 and plain.max_stamina() == 124, "maxima from the skills: fighting 2 and cardio 3 give 108 health, 124 stamina")
	var kinds := {}
	var wrong: Array[String] = []
	for id: String in table:
		var e: Dictionary = table[id].effects
		for k: String in e:
			kinds["skill" if k in Survivor.SKILLS else k] = true
		var s := _person([id])
		var right := true
		for k: String in Survivor.SKILLS:
			right = right and s.skill(k) == clampi(plain.skill(k) + int(e.get(k, 0)), 0, 7)
		right = right and s.max_health() == plain.max_health() + int(e.get("health", 0)) + Survivor.HEALTH_PER_FIGHTING * (s.skill("fighting") - plain.skill("fighting"))
		right = right and s.max_stamina() == plain.max_stamina() + int(e.get("stamina", 0)) + Survivor.STAMINA_PER_CARDIO * (s.skill("cardio") - plain.skill("cardio"))
		right = right and s.morale() == int(e.get("morale", 0)) and s.noise() == int(e.get("noise", 0))
		right = right and is_equal_approx(s.food_use(), 1.0 + float(e.get("food", 0.0)))
		if e.has("immunity"):
			right = right and s.immune_to(e.immunity)
		right = right and not s.immune_to("nothing")
		if not right:
			wrong.append(id)
	ok(not table.is_empty() and wrong.is_empty(), "every trait's effects reach the skills, the maxima, morale, food, noise and immunity %s" % [wrong])
	var missing := ["health", "stamina", "skill", "morale", "food", "noise", "immunity"].filter(func(k: String) -> bool: return not kinds.has(k))
	ok(missing.is_empty(), "traits of every kind of effect %s" % [missing])


func _round_trip() -> void:
	var same := true
	for seed in 60:
		var g := SurvivorGroup.roll(seed)
		var d := g.to_dict()
		var back := SurvivorGroup.from_dict(JSON.parse_string(JSON.stringify(d)))
		var d2 := back.to_dict()
		d.erase("saved")
		d2.erase("saved")
		same = same and not d.survivors.is_empty() and _text(d) == _text(d2)
	ok(same, "to_dict and from_dict give the same group back, through JSON")


func _save() -> void:
	var g := SurvivorGroup.roll(42)
	var path := g.save()
	ok(path.begins_with(CHECK_SAVES + "/") and path.ends_with(".json") and FileAccess.file_exists(path), "a save is <saves>/<id>.json (%s)" % path)
	var d: Variant = JSON.parse_string(FileAccess.get_file_as_string(path)) if FileAccess.file_exists(path) else null
	var keys: bool = d is Dictionary and d.has_all(["name", "saved", "seed", "survivors"])
	ok(keys, "the save has name, saved, seed and survivors")
	if keys:
		var first: Array = g.survivors.map(func(s: Survivor) -> String: return s.first_name)
		ok(d.name == ", ".join(PackedStringArray(first)), "the group is named by the three first names (%s)" % d.name)
		var iso := RegEx.create_from_string("^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}$")
		ok(iso.search(String(d.saved)) != null, "saved is an ISO date and time (%s)" % d.saved)
		ok(int(d.seed) == 42 and d.survivors is Array and d.survivors.size() == 3, "with its seed and the three survivors")
	var back := SurvivorGroup.load_file(path)
	ok(back != null and _text(back.to_dict().survivors) == _text(g.to_dict().survivors), "the file loads back as the same three")
	var again := g.save()
	ok(again != path and FileAccess.file_exists(path) and FileAccess.file_exists(again), "a second save does not overwrite the first")


func _clear(dir: String) -> void:
	if not DirAccess.dir_exists_absolute(dir):
		return
	for f in DirAccess.get_files_at(dir):
		DirAccess.remove_absolute(dir.path_join(f))
	DirAccess.remove_absolute(dir)


# --- The screen ---------------------------------------------------------------------------------

func _open(path: String) -> Node:
	t.change_scene_to_file(path)
	await _frames(3)
	return t.current_scene


func _frames(n: int) -> void:
	for i in n:
		await t.process_frame


func _scene_name() -> String:
	return String(t.current_scene.name) if t.current_scene else ""


## What a picture would show, by geometry (headless draws nothing): each body whole in its card's view,
## facing the camera, its arms hanging by its sides.
func _posed(cards: Array) -> void:
	var was: Vector2i = t.root.size
	t.root.size = Vector2i(1600, 900) # the smallest views
	await _frames(3)
	var whole := 0
	var facing := 0
	var at_ease := 0
	for card: SurvivorCard in cards:
		var b: SurvivorBody = card.body
		var view := b.get_viewport()
		var camera := view.get_camera_3d()
		var inside := camera != null
		for mesh: MeshInstance3D in b.find_children("*", "MeshInstance3D", true, false):
			var box := mesh.get_aabb()
			for k in 8:
				var p := mesh.global_transform * box.get_endpoint(k)
				inside = inside and Rect2(Vector2.ZERO, view.get_visible_rect().size).has_point(camera.unproject_position(p))
		whole += 1 if inside else 0
		var to_camera := camera.global_position - b.global_position
		to_camera.y = 0.0
		facing += 1 if (-b.rig.global_basis.z).normalized().dot(to_camera.normalized()) > 0.8 else 0
		var hang := true
		for elbow: Node3D in [b.rig.elbow_l, b.rig.elbow_r]:
			var hand := b.rig.to_local(elbow.global_transform * Vector3(0, -0.3, 0))
			var shoulder := b.rig.to_local((elbow.get_parent() as Node3D).global_position)
			hang = hang and hand.y < Humanoid.HIP_HEIGHT and shoulder.y - hand.y > 0.5 and absf(hand.x) > 0.27 and absf(hand.z) < 0.25
		at_ease += 1 if hang else 0
	ok(whole == 3, "each body is whole in its view, head to shoes (%d)" % whole)
	ok(facing == 3, "and faces the camera (%d)" % facing)
	ok(at_ease == 3, "with the arms by its sides (%d)" % at_ease)
	t.root.size = was


## Whether card `i` shows survivor `s`: its body and its stats.
func _card_shows(card: SurvivorCard, s: Survivor) -> bool:
	var shown := card.shown == s and card.name_label.text == s.full_name() and card.about_label.text.contains(str(s.age))
	for k: String in Survivor.SKILLS:
		shown = shown and card.star_rows[k].value == s.skill(k)
	shown = shown and card.fifth_label.text.contains(s.fifth_name() if s.fifth_name() != "" else "none")
	shown = shown and card.trait_labels.size() == s.traits.size()
	for i in mini(card.trait_labels.size(), s.traits.size()):
		var row: Dictionary = SurvivorTables.TRAITS[s.traits[i]]
		var label: Label = card.trait_labels[i]
		shown = shown and label.text.contains(row.name) \
			and label.get_theme_color("font_color") == (SurvivorCard.GOOD if row.good else SurvivorCard.BAD)
	return shown and card.health_label.text.contains(str(s.max_health())) and card.stamina_label.text.contains(str(s.max_stamina()))


func _screen() -> void:
	var screen: Node = await _open(NEW_GAME)
	var built := screen != null and String(screen.name) == "NewGame"
	ok(built, "the new-game screen opens")
	if not built:
		return
	var cards: Array = screen.cards
	var bodies := 0
	var panels := 0
	for i in cards.size():
		var card: SurvivorCard = cards[i]
		var b: SurvivorBody = card.body
		if b and b.is_inside_tree() and b.rig and not b.rig.is_zombie and b.rig.anim == Humanoid.Anim.STAND \
				and b.find_children("*", "MeshInstance3D", true, false).size() >= 10:
			bodies += 1
		if card.is_visible_in_tree() and _card_shows(card, screen.group.survivors[i]):
			panels += 1
	ok(cards.size() == 3 and bodies == 3, "three living bodies, standing (%d)" % bodies)
	ok(panels == 3, "three stat panels: name, age, stars, fifth skill, good and bad traits apart, health and stamina (%d)" % panels)
	if cards.size() != 3:
		return
	await _posed(cards)
	# Headless gives a tiny window: lay the screen out at the shot's size, then at the project's.
	var was: Vector2i = t.root.size
	var die := Rect2()
	for size: Vector2i in [Vector2i(1920, 1080), Vector2i(1600, 900)]:
		t.root.size = size
		await _frames(3)
		var view: Vector2 = t.root.get_visible_rect().size
		die = screen.dice.get_global_rect()
		ok(view == Vector2(size) and absf(die.get_center().x - view.x * 0.5) < 2.0 and die.get_center().y > view.y * 0.8 and die.end.y <= view.y,
			"one die, at the bottom centre (%s of %s)" % [die.get_center(), view])
		var inside := true
		var left := 0.0
		for card: SurvivorCard in cards:
			var r := card.get_global_rect()
			inside = inside and r.position.x >= left and r.end.x <= view.x and r.position.y >= 0.0 and r.end.y <= die.position.y \
				and card.panel.get_global_rect().end.y <= r.end.y + 1.0
			left = r.end.x
		var tall: float = (cards[0] as SurvivorCard).get_child(0).size.y
		ok(inside and tall >= 220.0, "the three fit side by side above the die (%d x %d, bodies %d px tall)" % [size.x, size.y, tall])
		# Whatever is rolled, every trait's line fits its card (a longer one would push the three apart).
		var font: Font = cards[0].fifth_label.get_theme_font("font")
		var room: float = cards[0].panel.size.x - 28.0
		var longest := 0.0
		for row: Dictionary in SurvivorTables.TRAITS.values():
			longest = maxf(longest, font.get_string_size(SurvivorCard.trait_line(row), HORIZONTAL_ALIGNMENT_LEFT, -1, 16).x)
		ok(longest > 0.0 and longest <= room, "every trait's line fits (longest %d of %d px)" % [longest, room])
	var turn: float = cards[0].turntable.rotation.y
	await _frames(60)
	var turned := absf(angle_difference(turn, cards[0].turntable.rotation.y))
	ok(turned > 0.1 and turned < 1.5, "the bodies turn slowly (%.2f rad a second)" % turned)

	# The die, clicked.
	var before := _people(screen.group)
	var seed_before: int = screen.group.seed
	var old_bodies: Array = cards.map(func(c: SurvivorCard) -> SurvivorBody: return c.body)
	await t._click(die.get_center())
	ok(screen.rolling and screen.start_button.disabled, "a click on the die rolls, and nothing can be started meanwhile")
	var n := 0
	while screen.rolling and n < 300:
		await t.process_frame
		n += 1
	ok(not screen.rolling and n > 15 and n < 120, "after a short roll it settles (%d frames)" % n)
	await _frames(2)
	var after := _people(screen.group)
	var changed := 0
	var shown := 0
	for i in 3:
		changed += 1 if _text(before[i]) != _text(after[i]) else 0
		shown += 1 if _card_shows(cards[i], screen.group.survivors[i]) and cards[i].body != old_bodies[i] else 0
	ok(screen.group.seed != seed_before and changed == 3, "the die rolls all three at once (%d changed)" % changed)
	ok(shown == 3, "and the bodies and stats change with them (%d)" % shown)
	var meshes: int = cards[0].turntable.find_children("*", "SurvivorBody", false, false).size()
	ok(cards[0].turntable.get_child_count() == 1, "the old bodies are gone (%d under the turntable, %d)" % [cards[0].turntable.get_child_count(), meshes])

	# Back to the menu, by Esc and by the button.
	t.root.size = was
	await t._key(KEY_ESCAPE)
	await _frames(3)
	ok(_scene_name() == "Menu", "Esc returns to the menu (%s)" % _scene_name())
	screen = await _open(NEW_GAME)
	screen.back_button.pressed.emit()
	await _frames(3)
	ok(_scene_name() == "Menu", "Back returns to the menu (%s)" % _scene_name())
	ok(not DirAccess.dir_exists_absolute(CHECK_SAVES) or DirAccess.get_files_at(CHECK_SAVES).size() == 2, "going back saves nothing")

	# Start.
	_clear(CHECK_SAVES)
	screen = await _open(NEW_GAME)
	var group: SurvivorGroup = screen.group
	if t.root.has_meta("save_file"):
		t.root.remove_meta("save_file")
	screen.start_button.pressed.emit()
	await _frames(3)
	ok(_scene_name() == "Street", "Start opens the street (%s)" % _scene_name())
	var path: String = t.root.get_meta("save_file", "")
	ok(path.begins_with(CHECK_SAVES + "/") and FileAccess.file_exists(path), "and tells it the save file (%s)" % path)
	var saved := SurvivorGroup.load_file(path) if path != "" else null
	ok(saved != null and _text(saved.to_dict().survivors) == _text(group.to_dict().survivors), "which holds the three on the screen")
