class_name Loot
## What a container holds (S106), no nodes: a roll on its kind's table in `Config.LOOT_TABLES`
## (lootbox, locker, ammo crate, medical cabinet, car boot, corpse), seeded by the map and the
## container's iid so every peer and every retry of a mission finds the same. A roll is a list of
## { item, n, rarity }: `item` is an Inventory id ("bandage") or "ammo:<Weapons.Ammo>".

enum Rarity { COMMON, UNCOMMON, RARE, EPIC, COUNT }


## The seed of container `iid` on map `map_name`: the same on every peer and every retry.
static func seed_for(map_name: String, iid: int) -> int:
	return hash("%s/%d" % [map_name, iid])


## Roll table `kind` with `seed`. `ammo_mult` scales the rounds found (the difficulty's "ammo").
static func roll(kind: String, seed: int, ammo_mult := 1.0) -> Array:
	var table: Dictionary = Config.LOOT_TABLES.get(kind, Config.LOOT_TABLES.lootbox)
	var rng := RandomNumberGenerator.new()
	rng.seed = seed
	var rolls: Array = table.rolls
	var n := rng.randi_range(int(rolls[0]), int(rolls[1]))
	var entries: Array = table.items
	var total := 0.0
	for e: Array in entries:
		total += float(e[1])
	var out := []
	for i in n:
		var pick := rng.randf() * total
		var chosen: Array = entries[-1]
		for e: Array in entries:
			pick -= float(e[1])
			if pick < 0.0:
				chosen = e
				break
		var item: String = chosen[0]
		var range_: Array = chosen[2]
		var count := rng.randi_range(int(range_[0]), int(range_[1]))
		if item == "ammo": # a calibre from the table's list, or any; the carton's size times the count
			var calibres: Array = table.get("calibres", [])
			var type: int = rng.randi_range(0, Weapons.Ammo.COUNT - 1) if calibres.is_empty() else int(calibres[rng.randi_range(0, calibres.size() - 1)])
			item = "ammo:%d" % type
			count = maxi(1, roundi(count * int(Weapons.AMMO[type].box) * ammo_mult))
		_merge(out, item, count, int(chosen[3]))
	return out


static func _merge(out: Array, item: String, n: int, rarity: int) -> void:
	for e: Dictionary in out:
		if e.item == item:
			e.n += n
			return
	out.append({ "item": item, "n": n, "rarity": rarity })


## An Inventory id or a calibre.
static func valid(item: String) -> bool:
	var type := ammo_type(item)
	if type >= 0:
		return type < Weapons.Ammo.COUNT
	return Inventory.valid(StringName(item))


## The calibre of an "ammo:<n>" entry, -1 for anything else.
static func ammo_type(item: String) -> int:
	return int(item.substr(5)) if item.begins_with("ammo:") else -1


## The best rarity in a roll (COMMON when empty).
static func best(contents: Array) -> int:
	var r := Rarity.COMMON
	for e: Dictionary in contents:
		r = maxi(r, int(e.rarity))
	return r


## How an entry reads in a prompt: "2 bandages", "30 9mm".
static func describe(e: Dictionary) -> String:
	var type := ammo_type(e.item)
	if type >= 0:
		return "%d %s" % [e.n, Weapons.ammo_name(type)]
	return "%d %s" % [e.n, Inventory.item_name(StringName(e.item))]


## The thing's name: "Bandage", "9mm".
static func item_name(item: String) -> String:
	var type := ammo_type(item)
	return Weapons.ammo_name(type) if type >= 0 else Inventory.item_name(StringName(item))
