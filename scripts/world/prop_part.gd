class_name PropPart
extends Interactable
## A placed element with one part a player opens and shuts with a right-click: a door's leaf, a
## cabinet's drawer, a gate (map data `props` with `use` and an `iid`, built by PropPlacer). The
## host flips it (GameHooks.on_right_click_prop); every peer swings the part there over
## `PROP_PART_TIME` from its own copy of the state.

var element: Node3D        ## the PropModel instance
var elem := ""             ## which element
var parts: Array = []      ## the parts that move (a door's leaf, both leaves of a double door)
var is_open := false
var price := 0             ## points to buy it open (S324); 0: anyone opens and shuts it
var label := ""            ## what it is called (a bought door's name, on its prompt)
var bought := false        ## a bought door stays open for good
var _t := 0.0              ## where the part is: 0 at rest, 1 fully open


func setup(element_name: String, state: String, part: Variant) -> void:
	elem = element_name
	parts = part if part is Array else [part]
	element = PropModel.load_model(element_name).instance(state)
	add_child(element)


func prompt() -> String:
	if price > 0:
		return "" if bought else "Buy %s: %d pts" % [label if label != "" else "door", price]
	return "Close" if is_open else "Open"


func toggle() -> void:
	is_open = not is_open
	_notify_changed()


## Bought: open now and for good (the host, S324).
func buy() -> void:
	bought = true
	is_open = true
	_notify_changed()


func get_state() -> Dictionary:
	return { "open": is_open, "bought": bought }


func apply_state(state: Dictionary) -> void:
	is_open = bool(state.get("open", false))
	bought = bool(state.get("bought", false))


func _process(delta: float) -> void:
	var goal := 1.0 if is_open else 0.0
	if _t == goal:
		return
	_t = move_toward(_t, goal, delta / Config.PROP_PART_TIME)
	for p: String in parts:
		PropModel.set_open(element, p, _t)
