class_name Lootbox
extends Interactable
## A crate with a hinged lid. Right-click opens it once and gives its loot.

var opened := false
var loot := "medkit"
var opening := 0.0 ## 0 shut .. 1 the lid fully up
var model: Node3D  ## the library's lootbox (tools/models/props/containers.py)
var glow: MeshInstance3D


func _init() -> void:
	model = PropModel.load_model("lootbox").instance(Config.LOOTBOX_STATE)
	add_child(model)
	var top: float = PropModel.load_model("lootbox").info.parts.lid.pivot[1]
	var gb := MeshKit.Builder.new() # the light spilling out of the open box
	gb.box(Vector3(0.8, 0.01, 0.5), Vector3(0, top - 0.002, 0), Color("ffffff"))
	glow = gb.instance(MeshKit.emissive(Color("66ff99"), 3.0), false)
	glow.visible = false
	add_child(glow)
	var box_body := _click_body(Vector3(0.97, 0.58, 0.64), Vector3(0, 0.29, 0))
	Surface.tag(box_body, Surface.Kind.METAL)
	add_child(box_body)


func prompt() -> String:
	return "" if opened else "Right-click: open lootbox"


## Opens it. Returns the loot name the first time, "" if it was already open.
func try_open() -> String:
	if opened:
		return ""
	opened = true
	_notify_changed()
	return loot


func get_state() -> Dictionary:
	return { "opened": opened }


func apply_state(state: Dictionary) -> void:
	opened = state.get("opened", false)


## Still holding its loot (the light inside shows only while the lid is up on it).
func contents_visible() -> bool:
	return not opened


func _process(delta: float) -> void:
	opening = lerpf(opening, 1.0 if opened else 0.0, 1.0 - exp(-8.0 * delta))
	PropModel.set_open(model, "lid", opening)
	glow.visible = opened and opening > 0.2
