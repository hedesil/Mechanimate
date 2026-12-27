extends Node3D
## One camera with two modes: a free orbit camera, and a high camera with little perspective.

enum Mode { FREE, HIGH }

@export var target: Node3D
@export var sun: DirectionalLight3D
@export var world: WorldEnvironment
## The automatic test turns this off so it never grabs the mouse.
@export var capture_mouse := true
@export var mouse_sensitivity := 0.0025
@export var stick_speed := 2.2

const LAYER_GROUND := 1
const LAYER_BUILDINGS := 2
const FREE_FOV := 60.0
const FREE_HEIGHT := 10.5 / 17.0   # orbit centre, about the chest; share of the height of the machine
const FREE_ROOM := 13.0            # with less space than this the camera climbs instead of closing in
const HIGH_FOV := 16.0
const HIGH_PITCH := deg_to_rad(35)
const HIGH_HEIGHT := 8.0 / 17.0
const STEP := PI / 4

var mode := Mode.FREE

var _free_yaw := deg_to_rad(20)
var _free_pitch := deg_to_rad(-3)
var _free_distance := 32.0
var _high_yaw := 0.0
var _high_distance := 150.0

# What the camera shows now; it eases towards the values above.
var _yaw := _free_yaw
var _pitch := _free_pitch
var _distance := _free_distance
var _target_height := 17.0
var _faded: Array[Node] = []
var _size := 1.0                   # of the machine; the distances are for one of 16 m

@onready var camera: Camera3D = $Camera3D


func _ready() -> void:
	if capture_mouse:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	camera.fov = FREE_FOV
	_target_height = target.machine.height
	_size = target.machine.height / 16.0
	_free_distance *= _size
	_high_distance *= _size
	_distance = _free_distance


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		if mode == Mode.FREE and (Input.mouse_mode == Input.MOUSE_MODE_CAPTURED or not capture_mouse):
			_look(event.screen_relative * mouse_sensitivity)
	elif event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		if capture_mouse:
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	if event.is_action_pressed("release_mouse"):
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	elif event.is_action_pressed("camera_mode"):
		_switch_mode()
	elif event.is_action_pressed("camera_step_left") and mode == Mode.HIGH:
		_high_yaw -= STEP
	elif event.is_action_pressed("camera_step_right") and mode == Mode.HIGH:
		_high_yaw += STEP
	elif event.is_action_pressed("zoom_in"):
		_zoom(0.9)
	elif event.is_action_pressed("zoom_out"):
		_zoom(1.0 / 0.9)


func _look(amount: Vector2) -> void:
	_free_yaw -= amount.x
	_free_pitch = clampf(_free_pitch + amount.y, deg_to_rad(-16), deg_to_rad(70))


func _zoom(factor: float) -> void:
	if mode == Mode.FREE:
		_free_distance = clampf(_free_distance * factor, 18.0 * _size, 70.0 * _size)
	else:
		_high_distance = clampf(_high_distance * factor, 95.0 * _size, 240.0 * _size)


func _switch_mode() -> void:
	if mode == Mode.FREE:
		mode = Mode.HIGH
		_high_yaw = snappedf(_free_yaw, STEP)
	else:
		mode = Mode.FREE
		_free_yaw = _high_yaw
	camera.fov = FREE_FOV if mode == Mode.FREE else HIGH_FOV
	# A straight cut: easing between two very different lenses looks like a fault.
	_yaw = _goal_yaw()
	_pitch = _free_pitch if mode == Mode.FREE else HIGH_PITCH
	_distance = _free_distance if mode == Mode.FREE else _high_distance


func _goal_yaw() -> float:
	return _free_yaw if mode == Mode.FREE else _high_yaw


func _process(delta: float) -> void:
	if mode == Mode.FREE:
		_look(Input.get_vector("look_left", "look_right", "look_up", "look_down") * stick_speed * delta)

	_target_height = lerpf(_target_height, target.machine.height, 1.0 - exp(-8.0 * delta))
	var height := (FREE_HEIGHT if mode == Mode.FREE else HIGH_HEIGHT) * _target_height
	var centre := target.get_global_transform_interpolated().origin + Vector3.UP * height
	var goal_pitch := _free_pitch if mode == Mode.FREE else HIGH_PITCH
	var goal_distance := _free_distance if mode == Mode.FREE else _high_distance
	_yaw = lerpf(_yaw, _goal_yaw(), 1.0 - exp(-(18.0 if mode == Mode.FREE else 7.0) * delta))
	if mode == Mode.FREE:
		# With a wall right behind, look from higher up until the mecha fits in view.
		while goal_pitch < deg_to_rad(80):
			if _room(centre, goal_pitch, goal_distance) >= FREE_ROOM * _size - 0.1:
				break
			goal_pitch += deg_to_rad(6)
			goal_distance = FREE_ROOM * _size   # stay close, or the roof would cover the mecha
	_pitch = lerpf(_pitch, goal_pitch, 1.0 - exp(-10.0 * delta))
	_distance = lerpf(_distance, goal_distance, 1.0 - exp(-8.0 * delta))
	if mode == Mode.FREE:
		_distance = minf(_distance, _room(centre, _pitch, goal_distance))   # never behind a wall

	camera.global_position = centre + _backwards(_pitch) * _distance
	camera.look_at(centre)
	# Shadows only as far as this camera needs them, so they stay sharp. Haze starts beyond the mecha.
	sun.directional_shadow_max_distance = _distance + 90.0
	world.environment.fog_depth_begin = _distance + 90.0
	world.environment.fog_depth_end = _distance + 450.0


func _backwards(pitch: float) -> Vector3:
	return Vector3(0, sin(pitch), cos(pitch)).rotated(Vector3.UP, _yaw)


## Free distance behind the target, measured with a small ball.
func _room(centre: Vector3, pitch: float, wanted: float) -> float:
	var query := PhysicsShapeQueryParameters3D.new()
	var ball := SphereShape3D.new()
	ball.radius = 0.6
	query.shape = ball
	query.transform.origin = centre
	query.motion = _backwards(pitch) * wanted
	query.collision_mask = LAYER_GROUND | LAYER_BUILDINGS
	return get_world_3d().direct_space_state.cast_motion(query)[0] * wanted


# --- buildings in front of the mecha (high camera) ----------------------------------------------

func _physics_process(_delta: float) -> void:
	var blocking: Array[Node] = []
	if mode == Mode.HIGH:
		var right := camera.global_basis.x
		for point: Vector3 in [Vector3(0, 0.5, 0), Vector3(0, 9, 0) * _size, Vector3(0, 18, 0) * _size,
				right * 5 * _size, right * -5 * _size, (right * 8 + Vector3.UP * 14) * _size, (right * -8 + Vector3.UP * 14) * _size]:
			_collect_blockers(target.global_position + point, blocking)
	for building in _faded:
		if building not in blocking:
			building.faded = false
	for building in blocking:
		building.faded = true
	_faded = blocking


func _collect_blockers(point: Vector3, found: Array[Node]) -> void:
	var query := PhysicsRayQueryParameters3D.create(camera.global_position, point, LAYER_BUILDINGS)
	var skip: Array[RID] = []
	for i in 6:
		query.exclude = skip
		var hit := get_world_3d().direct_space_state.intersect_ray(query)
		if hit.is_empty():
			return
		skip.append(hit.rid)
		if "faded" in hit.collider and hit.collider not in found:
			found.append(hit.collider)
