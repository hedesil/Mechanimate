extends CanvasLayer
## On-screen help and a small status line.

@export var gear: Node
@export var camera_rig: Node

const HELP := """WASD / arrows / left stick    move
Shift / right trigger         fast
Mouse / right stick, wheel    turn the camera, zoom
C / Y button                  free or high camera
Q, E / LB, RB                 turn the high camera 45°
V / X button                  hide or show: %s
R / Back button               back to the start
F1 / Menu button              hide this help
Esc                           let go of the mouse (click: back)"""

@onready var _help: Label = $Panel/Help
@onready var _panel: Control = $Panel
@onready var _status: Label = $Status


func _ready() -> void:
	_help.text = HELP % gear.machine.back_name


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("toggle_help"):
		_panel.visible = not _panel.visible
		_status.visible = _panel.visible


func _process(_delta: float) -> void:
	_help.text = HELP % gear.machine.back_name
	_status.text = "%s   %.1f m/s   camera %s   %d fps" % [
		gear.machine.name, gear.real_speed(), "free" if camera_rig.mode == 0 else "high", Engine.get_frames_per_second()]
