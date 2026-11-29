class_name AmmoCrate
extends Interactable
## A long olive military crate with a hinged lid. Right-click gives a couple of boxes of whatever
## the gun in your hands is fed with (GameHooks.on_right_click_ammo_crate), a limited number of
## times; the lid swings up for each take and stays open once the crate is empty.

const SIZE := Vector3(1.24, 0.41, 0.57) ## the model's, lid and handles included

var uses := Config.AMMO_CRATE_USES
var open_left := 0.0 ## seconds the lid still stays up after a take
var unlock := ""     ## the checkpoint zone that opens it ("" = always open)
var locked := false
var opening := 0.0   ## 0 shut .. 1 the lid fully up
var model: Node3D    ## the library's ammo_crate (tools/models/props/containers.py)


func _init() -> void:
	model = PropModel.load_model("ammo_crate").instance(Config.AMMO_CRATE_STATE)
	add_child(model)
	var crate_body := _click_body(Vector3(1.1, SIZE.y, 0.5), Vector3(0, SIZE.y / 2.0, 0))
	Surface.tag(crate_body, Surface.Kind.WOOD)
	add_child(crate_body)


func prompt() -> String:
	if locked:
		return "Locked: reach the checkpoint"
	return "" if uses <= 0 else "Right-click: take ammo (%d left)" % uses


## Host: the checkpoint was reached.
func open_lock() -> void:
	if locked:
		locked = false
		_notify_changed()


## Host: one take. False when the crate is empty.
func use() -> bool:
	if uses <= 0:
		return false
	uses -= 1
	open_left = Config.AMMO_CRATE_OPEN_TIME
	_notify_changed()
	return true


func get_state() -> Dictionary:
	return { "uses": uses, "locked": locked }


func apply_state(state: Dictionary) -> void:
	locked = state.get("locked", locked)
	var left: int = state.get("uses", uses)
	if left < uses:
		open_left = Config.AMMO_CRATE_OPEN_TIME # someone just took from it
	uses = left


## The packets inside still show: an emptied crate is bare.
func contents_visible() -> bool:
	return uses > 0


func _process(delta: float) -> void:
	open_left = maxf(0.0, open_left - delta)
	var open := open_left > 0.0 or uses <= 0
	opening = lerpf(opening, 1.0 if open else 0.0, 1.0 - exp(-9.0 * delta))
	PropModel.set_open(model, "lid", opening)
	var rounds := PropModel.part(model, "rounds")
	if rounds != null:
		rounds.visible = contents_visible()
