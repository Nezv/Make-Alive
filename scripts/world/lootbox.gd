class_name Lootbox
extends Interactable
## A crate with a hinged lid. Right-click opens it and gives what it holds (`contents`, a Loot roll:
## a fixed `loot` from the map's data, else rolled on its `kind`'s table); what does not fit stays in
## it for later. The light inside takes the colour of the best thing in it (`rarity`).

var opened := false
var loot := "medkit"   ## the map's fixed loot (MapData: "loot"), when it is not rolled
var kind := "lootbox"  ## which Config.LOOT_TABLES table it rolls on
var contents: Array = [] ## [{ item, n, rarity }] (Loot.roll); host-only what is left
var rarity := 0          ## Loot.Rarity of the best thing it was filled with: the light's colour
var opening := 0.0 ## 0 shut .. 1 the lid fully up
var model: Node3D  ## the library's lootbox (tools/models/props/containers.py)
var glow: MeshInstance3D


func _init() -> void:
	model = PropModel.load_model("lootbox").instance(Config.LOOTBOX_STATE)
	add_child(model)
	var top: float = PropModel.load_model("lootbox").info.parts.lid.pivot[1]
	var gb := MeshKit.Builder.new() # the light spilling out of the open box
	gb.box(Vector3(0.8, 0.01, 0.5), Vector3(0, top - 0.002, 0), Color("ffffff"))
	glow = gb.instance(null, false)
	glow.visible = false
	add_child(glow)
	var box_body := _click_body(Vector3(0.97, 0.58, 0.64), Vector3(0, 0.29, 0))
	Surface.tag(box_body, Surface.Kind.METAL)
	add_child(box_body)
	fill([{ "item": loot, "n": 1, "rarity": Loot.Rarity.UNCOMMON }])


## Put a roll in it (Loot.roll, or the map's fixed loot).
func fill(roll: Array) -> void:
	contents = roll.duplicate(true)
	rarity = Loot.best(contents)
	glow.material_override = MeshKit.emissive(glow_colour(), 3.0)


func glow_colour() -> Color:
	return Config.LOOT_RARITY[rarity].colour


func prompt() -> String:
	if not opened:
		return "Right-click: open lootbox"
	if contents.is_empty():
		return ""
	var things: Array[String] = []
	for e: Dictionary in contents:
		things.append(Loot.describe(e))
	return "Right-click: take the rest (%s)" % ", ".join(things)


## Host: open it (once) and hand each thing to `take` (a Callable(entry) -> how many it took).
## What is not taken stays. Returns the entries taken, each with the `n` that went.
func take(taker: Callable) -> Array:
	var got := []
	for e: Dictionary in contents.duplicate():
		var n: int = taker.call(e)
		if n <= 0:
			continue
		got.append({ "item": e.item, "n": n, "rarity": e.rarity })
		e.n -= n
		if e.n <= 0:
			contents.erase(e)
	if not opened or not got.is_empty():
		opened = true
		_notify_changed()
	return got


## Opens it the old way: the first thing in it, taken whole. "" if it was already open.
func try_open() -> String:
	if opened:
		return ""
	var got := take(func(e: Dictionary) -> int: return e.n)
	return got[0].item if not got.is_empty() else ""


func get_state() -> Dictionary:
	return { "opened": opened, "left": contents.size() }


func apply_state(state: Dictionary) -> void:
	opened = state.get("opened", false)
	var left: int = state.get("left", contents.size())
	contents.resize(mini(left, contents.size())) # a peer only needs to know whether some is left


## Still holding its loot (the light inside shows only while the lid is up on it).
func contents_visible() -> bool:
	return not contents.is_empty()


func _process(delta: float) -> void:
	opening = lerpf(opening, 1.0 if opened else 0.0, 1.0 - exp(-8.0 * delta))
	PropModel.set_open(model, "lid", opening)
	glow.visible = opened and opening > 0.2
