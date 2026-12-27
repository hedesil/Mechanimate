extends CharacterBody3D
## Player mecha: heavy movement. Walking is driven by the distance covered; starts, stops and turns
## on the spot are clips with real steps, and there the clip drives the body.

const Machine := preload("res://scripts/machine.gd")
const Clips := preload("res://scripts/gear_clips.gd")

enum Action { WALK, START, TURN, STOP }        # WALK also covers standing still

## Speeds in m/s.
@export var walk_speed := 5.0
@export var fast_speed := 7.8
## Speed gain in m/s per second.
@export var acceleration := 4.0

@export_group("Starting")
## The start clip is played faster to reach this speed at most; the rest is gained while walking.
@export var start_top_speed := 6.2
## Playback speed of its first step.
@export var start_rate := 1.4
## Letting go in the first step takes it back, at this playback speed.
@export var start_undo_rate := 1.8

@export_group("Turning while walking")
## Degrees per second (and per second squared). The quickest about-turn: raise it together with `turn_cadence`.
@export var turn_speed := 108.0
@export var turn_acceleration := 150.0
## Speed in the tightest part of a turn, in m/s. Lower: it turns closer to the spot.
@export var turn_pace := 1.6
## Braking into a tight turn and pushing out of it, in m/s per second.
@export var turn_brake := 6.0
@export var turn_push := 3.5
## To turn quickly it takes short, quick steps: at most this many walk cycles (two steps) per second.
@export var turn_cadence := 0.95
## Most degrees that a planted foot may point away from the body. It limits how fast an arc begins.
## More turns quicker, and brings the lower legs closer together: thick ones cross.
@export var turn_twist := 23.0
## In a tight turn the outer foot lands with its toes towards the other one: this many metres further out.
@export var turn_spread := 3.6
## Pushing out of a tight turn the hips go down for the foot left behind, at most about this many metres;
## the heel lifts for the rest. 0: no limit.
@export var turn_hip_dip := 0.0

@export_group("Turning on the spot")
## Standing still, a direction at least this many degrees away is taken with a turn clip.
@export var turn_clip_from := 50.0
## Up to this angle the 90 degree clip is used, above it the one of 180. The rest is spread over the steps.
@export var turn_clip_180_from := 135.0
## Playback speed of the turn clips.
@export var turn_clip_rate := 1.5
## Most degrees that the body turns over a planted foot, on top of what the clip does.
@export var steer_per_step := 25.0
## Fastest that it does so, in degrees per second. 0: no limit.
@export var steer_speed := 300.0

@export_group("Stopping")
## After letting go, the longest wait in seconds for the right foot. Slower than that: a plain stop.
@export var stop_patience := 1.2
## Braking while waiting for the foot, in m/s per second, and the share of the speed it keeps.
@export var stop_ease := 4.0
@export var stop_ease_keep := 0.85
## Playback speed of the last part of the stop clip.
@export var stop_rate := 1.35
## Plain stop, without a clip: next to a wall, or after a very short push.
@export var brake_soft := 1.3
@export var brake_normal := 3.0
@export var brake_hard := 6.5

## Playback speed of a clip that is in the way of a new order.
@export var hurry := 1.4

## The numbers above are for a machine with 6.3 m of contact. For another stride these are multiplied by its `size`
## (contact / 6.3), so that the machine moves alike; angles, shares and playback speeds stay.
const IN_METRES := ["walk_speed", "fast_speed", "acceleration", "start_top_speed", "turn_pace", "turn_brake", "turn_push", "turn_spread",
		"turn_hip_dip", "stop_ease", "brake_soft", "brake_normal", "brake_hard"]
## Points of the Walk cycle (0..1) where one foot passes the other: the best moments to start and stop.
const PASSING := [0.31, 0.81]
## Stop_R can begin at this point of the cycle, Stop_L half a cycle later...
const STOP_PHASE := 0.125
## ...or up to this much later: the standing foot still matches exactly, the one in the air is blended.
const STOP_LATE := 0.175
## Until this time in a stop clip the first foot is in the air, and walking on is possible.
const STOP_RESUME := 0.5
const STOP_LIKE_WALK := 0.7           # about here its first foot lands, with a shorter step than in Walk
## From these times on both feet stand as in Idle; only the body is still settling.
const SETTLED := {"Stop_L": 1.6, "Stop_R": 1.6, "Turn_L90": 1.95, "Turn_R90": 1.95, "Turn_L180": 3.4, "Turn_R180": 3.4}
## A TurnWalk is the same as its Turn until the first time; its last step is a start that begins at the second.
const SWAP := {"90": 1.125, "180": 2.54}
const START_AT := {"90": 1.167, "180": 2.583}
## Times in a start: letting go before the first one undoes the step, later it goes on to the second one,
## where a stop clip can take over, until the third one.
const START_UNDO := 0.70
const START_STOP := 1.08
const START_STOP_END := 1.4
const START_ROOM := 4.7             # metres of a start and its stop; with less, it walks without the clip. Times the size
const SWERVE := 0.08               # seconds that a foot in the air takes to change its way
const SLOWEST := 0.8                # m/s, with the stick barely pushed. Times the size
const WALK_BLEND := 0.5
const CLIP_BLEND := 0.25            # into a clip
const LATE_BLEND := 0.15
const CLIP_FADE := 0.4              # out of it, into the walk

var action := Action.WALK
## All movement is worked out in the time of the machine, which runs `tempo` times faster than the clock: a small machine
## takes quicker steps. Speeds are metres per second of that time; real_speed() is the one of the world.
var tempo := 1.0
var size := 1.0                    # stride, as a share of 6.3 m of contact
var contact := 6.3                 # metres that the body walks over a planted foot
var cycle_metres := 6.3 / Clips.DUTY
var speed := 0.0
var pose := Clips.Pose.new()
var wings_visible := true
var has_model := false
var machine: Dictionary = Machine.read()

var _pose_before := Clips.Pose.new()
var _clips: Clips                  # null for the stand-in
var _rate := 1.0                   # playback speed of the clip
var _hurry := 1.0
var _turn_rate := 0.0
var _pace := 0.0                   # speed of the legs in m/s: more than the body in a tight turn, with short steps
var _rushing := false              # pushing out of a tight turn
var _stride := [1.0, 1.0]          # for each foot: metres of the body for each metre of the walk clip
var _settles := [1.0, 1.0]         # for each foot: the share of its way through the air where the last step is forgotten
var _spread := [0.0, 0.0]          # for each foot: metres further out than in the clip, for its landing
var _behind := [Transform3D.IDENTITY, Transform3D.IDENTITY]      # see _plant_feet()
var _ahead := [0.0, 0.0]           # for each foot: radians that the body will turn from its landing to the middle of that step
var _ahead_speed := [0.0, 0.0]
var _spread_speed := [0.0, 0.0]
var _released := false             # the player let go and the machine is still moving
var _waiting := false              # ...and is waiting for the foot that starts the stop clip
var _release_speed := 0.0
var _brake := 0.0
var _stop_from := 0.0              # clip time and relative speed at which the stop clip was entered
var _stop_rate := 1.0
var _start_speed := 0.0            # what the start clip is heading for
var _start_side := "L"
var _undoing := false              # the first step is being taken back
var _goal := Vector3.FORWARD       # the last direction asked for
var _start: Transform3D
var _model: Node3D

@onready var _pivot: Node3D = $ModelPivot   # turned 180 degrees: the model faces +Z, the game -Z


func _ready() -> void:
	_start = global_transform
	$Body.shape = $Body.shape.duplicate()      # each machine changes its own size
	pose.walk_phase = PASSING[0]
	for value: String in machine.tuning:
		assert(value in self, "machine.json: gear.gd has no variable " + value)
		set(value, machine.tuning[value])
	tempo = machine.tempo
	contact = machine.contact
	size = contact / Clips.BASE
	cycle_metres = contact / Clips.DUTY
	for value: String in IN_METRES:
		set(value, get(value) * size)
	var body: CollisionShape3D = $Body
	var shape: CylinderShape3D = body.shape
	shape.height = machine.height
	shape.radius = machine.radius
	body.position.y = machine.height / 2
	has_model = ResourceLoader.exists(machine.path)
	if has_model:
		_model = load(machine.path).instantiate()
		_pivot.add_child(_model)
		_clips = Clips.new(_model, machine.heel, contact)
		_clips.most_dip = turn_hip_dip
	else:
		print("No model in machine/: using the stand-in figure.")
		_build_stand_in()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("toggle_wings"):
		wings_visible = not wings_visible
		_show_back_parts()
	elif event.is_action_pressed("reset"):
		reset()


func _show_back_parts() -> void:
	if not has_model:
		return
	for part: Node3D in _model.find_children("*", "MeshInstance3D", true, false):
		if machine.back.any(func(start: String) -> bool: return part.name.begins_with(start)):
			part.visible = wings_visible


func reset() -> void:
	global_transform = _start
	velocity = Vector3.ZERO
	speed = 0.0
	action = Action.WALK
	_turn_rate = 0.0
	_ahead = [0.0, 0.0]
	_ahead_speed = [0.0, 0.0]
	_spread = [0.0, 0.0]
	_spread_speed = [0.0, 0.0]
	_rate = 1.0
	_goal = forward()
	_released = false
	pose = Clips.Pose.new()
	pose.walk_phase = PASSING[0]
	_pose_before = pose.copy()
	reset_physics_interpolation()


## Metres per second in the world.
func real_speed() -> float:
	return speed * tempo


func forward() -> Vector3:
	return -global_basis.z


func _physics_process(delta: float) -> void:
	_pose_before = pose.copy()
	delta *= tempo
	pose.idle_time += delta
	var wish := _wished_direction()
	if wish != Vector3.ZERO:
		_goal = wish.normalized()
	var angle := forward().signed_angle_to(_goal, Vector3.UP)     # without a push, the last one
	match action:
		Action.WALK: _walk(wish.length(), angle, delta)
		Action.START: _start_walking(wish.length(), angle, delta)
		Action.TURN: _turn(wish.length(), angle, delta)
		Action.STOP: _stop(wish.length(), angle, delta)


func _process(_delta: float) -> void:
	if _clips:   # the same moment as the interpolated body, so the feet match the ground
		var body := get_global_transform_interpolated() * global_transform.affine_inverse()
		_clips.show(_pose_before.between(pose, Engine.get_physics_interpolation_fraction(), global_position), body)


## Stick or keys, relative to where the camera looks. Length 0..1.
func _wished_direction() -> Vector3:
	var stick := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	var camera := get_viewport().get_camera_3d()
	if stick == Vector2.ZERO or camera == null:
		return Vector3.ZERO
	return Vector3(stick.x, 0, stick.y).rotated(Vector3.UP, camera.global_rotation.y)


func _move(offset: Vector3, delta: float) -> void:
	delta /= tempo                         # the world has the time of the clock
	var fall := 0.0 if is_on_floor() else velocity.y - 9.8 * delta
	velocity = offset / delta + Vector3.UP * fall
	move_and_slide()


func _room(direction: Vector3, metres: float) -> bool:
	return not test_move(global_transform, direction * metres)


func _wanted_speed(push: float) -> float:
	return maxf((fast_speed if Input.is_action_pressed("fast") else walk_speed) * push, SLOWEST * size)


# --- playing a clip -------------------------------------------------------------------------------

## Moves the clip on, and the body with it. The part of `error` (radians) that fits in this moment is
## turned over the planted foot. Returns the metres walked.
func _play(goal_rate: float, change: float, error: float, delta: float) -> float:
	_rate = move_toward(_rate, goal_rate, change * delta)
	var before := pose.clip_time
	pose.clip_time = clampf(before + _rate * delta, 0.0, _clips.length(pose.clip))
	var from := _clips.path(pose.clip, before)
	var to := _clips.path(pose.clip, pose.clip_time)
	var metres := _clips.metres(pose.clip, pose.clip_time) - _clips.metres(pose.clip, before)
	var step := _pivot.global_basis * Vector3(to.x - from.x, 0, to.y - from.y).rotated(Vector3.UP, -from.z)
	var steer := 0.0
	var pivot := global_position
	if error != 0.0 and pose.clip_time > before:
		steer = error * _clips.steer_share(pose.clip, before, pose.clip_time)
		for foot in 2:
			if _clips.air(pose.clip, pose.clip_time, foot) < 0.0:
				pivot = pose.lock(foot) * _clips.ankle(pose.clip, before, foot)
				if steer_speed > 0.0:
					steer = clampf(steer, -deg_to_rad(steer_speed) * delta, deg_to_rad(steer_speed) * delta)
				var most := deg_to_rad(steer_per_step)
				steer = clampf(steer, minf(pose.foot_yaw[foot] - most, 0.0), maxf(pose.foot_yaw[foot] + most, 0.0))
	pivot.y = global_position.y
	var over := Transform3D(Basis(Vector3.UP, steer), Vector3.ZERO)      # the steering, in the world
	over.origin = pivot - over.basis * pivot
	var offset := over * (global_position + step) - global_position
	rotate_y(to.z - from.z + steer)
	_move(offset, delta)
	_plant_feet(pose.clip, before, pose.clip_time, over, true)
	# A stop entered late lands its first foot soon: the foot has to be in its place by then.
	var blend := (LATE_BLEND if action == Action.STOP and _stop_from > 0.4 else CLIP_BLEND) / sqrt(maxf(absf(_rate), 1.0))
	pose.clip_weight = move_toward(pose.clip_weight, 1.0, delta / blend)
	_play_old(metres, delta)
	return metres


## The clip underneath keeps its standing foot on the ground too, while the new one covers it.
func _play_old(metres: float, delta: float) -> void:
	if pose.clip_weight == 1.0:
		pose.old_weight = 0.0
	elif pose.old_weight > 0.0 and metres > 0.0:
		pose.old_time = _follow(pose.old_clip, pose.old_time, metres, delta)


## Clip time after some more metres. Near its end a stop hardly travels: without the limit it would
## jump to the last frame.
func _follow(clip: String, time: float, metres: float, delta: float) -> float:
	if _clips.metres(clip, _clips.length(clip)) < size:
		return minf(time + delta, _clips.length(clip))
	return clampf(_clips.time_at_metres(clip, _clips.metres(clip, time) + metres), time, time + 4.0 * delta)


## After the body turned by `turn`: a planted foot stays where it was (or is dragged along, if not
## `planted_stay`), and one in the air gets to its place in the clip, or in the
## `arc`, before it lands.
func _plant_feet(clip: String, from: float, to: float, turn: Transform3D, planted_stay: bool, arc := false, extra := Vector3.ZERO) -> void:
	for foot in 2:
		var landing := _landing(foot) if arc else Transform3D.IDENTITY
		var lock := pose.lock(foot)
		var was := _clips.air(clip, from, foot)
		var now := _clips.air(clip, to, foot)
		if now < 0.0 and was < 0.0:
			lock = lock * turn.affine_inverse() * Transform3D(Basis.IDENTITY, extra) if planted_stay else turn * lock * turn.affine_inverse()
		elif now < 0.0:
			lock = Transform3D(landing.basis, landing.origin + (_outwards(foot) if arc else Vector3.ZERO)) if to > from or was < 0.03 else lock
		else:
			lock = turn * lock * turn.affine_inverse()
			if to < from:
				now = 1.0 - now
				was = 1.0 - was if was >= 0.0 else 0.0
			if arc:                            # what is left of the last step, apart from the way to the landing
				lock = turn * (_behind[foot] if was >= 0.0 else pose.lock(foot)) * turn.affine_inverse()
			if not arc:
				_settles[foot] = 1.0
			elif was < 0.0:
				_settles[foot] = 0.65          # beside the standing foot, it is in its usual place
			var until: float = _settles[foot]
			var left := (1.0 - smoothstep(0.0, until, now)) / maxf(1.0 - smoothstep(0.0, until, maxf(was, 0.0)), 0.0001)
			var ankle := _clips.ankle(clip, to, foot)
			var to_landing := landing
			if arc:
				landing = Transform3D.IDENTITY
			var place := landing * ankle
			var shift := lock * ankle - place
			var yaw := landing.basis.get_euler().y
			lock.basis = Basis(Vector3.UP, yaw + (lock.basis.get_euler().y - yaw) * left)
			lock.origin = place + shift * left - lock.basis * ankle
			_behind[foot] = lock
			if arc:
				var share := smoothstep(0.45, 1.0, now)
				shift = lock * ankle - ankle + (to_landing * ankle - ankle) * share + _outwards(foot) * smoothstep(0.0, 0.65, now)
				lock.basis = Basis(Vector3.UP, lock.basis.get_euler().y + to_landing.basis.get_euler().y * share)
				lock.origin = ankle + shift - lock.basis * ankle
		pose.set_lock(foot, lock)


## Keeps only this share of what each foot is away from its place in the walk. For one in the air also of what
## _plant_feet() adds again in every frame: without that it would jump there when the last of the walk is gone.
func _release_feet(share: float) -> void:
	for foot in 2:
		var ankle := _clips.ankle("Walk", pose.walk_phase, foot)
		pose.set_lock(foot, _nearer(pose.lock(foot), pose.foot_yaw[foot], ankle, share))
		_behind[foot] = _nearer(_behind[foot], _behind[foot].basis.get_euler().y, ankle, share)
		_ahead[foot] *= share
		_ahead_speed[foot] = 0.0
		_spread[foot] *= share
		_spread_speed[foot] = 0.0
		_stride[foot] = lerpf(1.0, _stride[foot], share)


func _nearer(lock: Transform3D, yaw: float, ankle: Vector3, share: float) -> Transform3D:
	var turn := Basis(Vector3.UP, yaw * share)
	return Transform3D(turn, ankle + (lock * ankle - ankle) * share - turn * ankle)


func _blocked() -> bool:
	return is_on_wall() and get_real_velocity().dot(forward()) < real_speed() * 0.5


# --- standing and walking -----------------------------------------------------------------------

func _walk(push: float, angle: float, delta: float) -> void:
	if _clips and push > 0.0 and speed < 0.3 * size:
		if absf(angle) >= deg_to_rad(turn_clip_from):
			_begin_turn(angle)
			_turn(push, angle, delta)
			return
		if pose.walk_weight < 0.3 and _room(_goal, START_ROOM * size):
			_begin_start(push, angle)
			_start_walking(push, angle, delta)
			return
	var target_speed := 0.0
	var target_turn := 0.0
	var rate := acceleration
	if push > 0.0:
		_released = false
		if absf(angle) > deg_to_rad(165) and _turn_rate != 0.0:
			angle = absf(angle) * signf(_turn_rate)   # do not hesitate between left and right
		target_turn = clampf(angle * 3.5, -deg_to_rad(turn_speed), deg_to_rad(turn_speed))
		var tight := smoothstep(deg_to_rad(20), deg_to_rad(110), absf(angle))
		target_speed = lerpf(_wanted_speed(push), turn_pace, tight)
		_rushing = tight > 0.3 or (_rushing and speed < target_speed * 0.97)
		if target_speed < speed:
			rate = turn_brake if _rushing else brake_normal
		elif _rushing:
			rate = turn_push
	elif speed > 0.0:
		if not _released:
			_released = true
			_release_speed = speed
			_waiting = _clips != null and _metres_to_stop_phase() <= speed * stop_patience
			_brake = _plain_braking()
		var too_far := _metres_to_stop_phase() > speed * stop_patience * 2.0
		if _waiting and (too_far or not _room_to_stop()):
			_waiting = false
			_brake = _plain_braking()
		if _waiting and _metres_to_stop_phase() == 0.0 and _pace - speed < 1.5 * size:
			_begin_stop()
			_stop(0.0, 0.0, delta)
			return
		target_speed = maxf(_release_speed * stop_ease_keep, minf(_release_speed, 3.0 * size)) if _waiting else 0.0
		rate = stop_ease if _waiting else _brake

	# In an arc the planted feet stay put. Standing or against a wall it can only turn by dragging them.
	var stays := speed > 0.5 * size and not is_on_wall()
	var pace := maxf(speed, _pace - 60.0 * size * delta)       # against a wall the legs stop at once, but not in one frame
	if stays and _clips:
		pace = clampf(absf(target_turn) * contact / deg_to_rad(turn_twist * 2), speed, maxf(speed, turn_cadence * cycle_metres))
		pace = maxf(pace, _catching_up())
		pace = maxf(move_toward(maxf(_pace, speed), pace, 30.0 * size * delta), speed)
	_pace = pace
	if stays:
		var most := _pace * _tightest(signf(target_turn))
		target_turn = clampf(target_turn, -most, most)
	_turn_rate = move_toward(_turn_rate, target_turn, deg_to_rad(turn_acceleration) * delta)
	var ahead := 0.0
	if stays and push > 0.0 and angle * _turn_rate > 0.0:
		ahead = signf(angle) * minf(absf(_turn_rate) / _pace * contact / 2, absf(angle))
	for foot in 2:                             # a foot about to land does not change its place any more
		var free := 1.0 - smoothstep(0.5, 0.85, _clips.air("Walk", pose.walk_phase, foot)) if _clips else 0.0
		var outer := -1.0 if foot == 0 else 1.0                # turning to that side it is the outer foot
		_spread[foot] = _glide(_spread, _spread_speed, foot, turn_spread * smoothstep(0.0, deg_to_rad(30), ahead * outer), 7.0 * size * free, delta)
		var wanted := ahead
		if ahead * outer > 0.0 and turn_spread > 0.0:         # not yet far enough out to point its toes in
			wanted = clampf(ahead, -_spread[foot] / turn_spread * 0.4, _spread[foot] / turn_spread * 0.4)
		_ahead[foot] = _glide(_ahead, _ahead_speed, foot, wanted, 5.0 * free, delta)
		_stride[foot] = move_toward(_stride[foot], speed / _pace if stays else 1.0, 6.0 * free * delta)
	var turn := _turn_body(delta)
	speed = move_toward(speed, target_speed, rate * delta)
	_move(forward() * speed * delta, delta)
	if is_on_wall():   # pushing against a building: the legs must not keep walking
		speed = clampf(get_real_velocity().dot(forward()) / tempo, 0.0, speed)

	if _clips == null:
		return
	var moving := speed > 0.25 * size
	if pose.walk_weight == 0.0 and not moving:
		pose.walk_phase = PASSING[0]
	_pace = maxf(_pace, speed)
	pose.walk_phase += _pace * delta / cycle_metres
	if pose.walk_weight > 0.0:
		var extra := forward() * (_pace - speed) * delta         # what the legs step more than the body moves
		_plant_feet("Walk", pose.walk_phase - _pace * delta / cycle_metres, pose.walk_phase, turn, stays, true, extra)
	var weight := pose.walk_weight
	pose.walk_weight = move_toward(weight, 1.0 if moving else 0.0, delta / WALK_BLEND)
	if pose.walk_weight < weight:              # a plain stop: the feet get back under the body as in Idle
		_release_feet(pose.walk_weight / weight)
	pose.old_weight = move_toward(pose.old_weight, 0.0, delta / CLIP_FADE)
	if pose.old_weight > 0.0 and speed > 0.0:
		pose.old_time = _follow(pose.old_clip, pose.old_time, _pace * delta, delta)
	if pose.clip_weight > 0.0:
		var fade := delta / CLIP_FADE
		if speed > 0.0 and not pose.clip.begins_with("Turn_"):    # gone before it stops being like Walk
			var end := STOP_LIKE_WALK if pose.clip.begins_with("Stop") else _clips.length(pose.clip)
			var share := _pace * delta / maxf(_clips.metres(pose.clip, end) - _clips.metres(pose.clip, pose.clip_time), 0.01)
			fade = maxf(fade, pose.clip_weight * minf(share * 1.5, 1.0))
		pose.clip_weight = move_toward(pose.clip_weight, 0.0, fade)
		if speed > 0.0:                     # keep its standing foot on the ground too while it fades
			pose.clip_time = _follow(pose.clip, pose.clip_time, _pace * delta, delta)


## Like move_toward, but it takes SWERVE seconds to reach its full speed: a foot in the air does not swerve in one frame
## when the order changes.
func _glide(values: Array, speeds: Array, foot: int, wanted: float, most: float, delta: float) -> float:
	var goal := clampf((wanted - values[foot]) / delta, -most, most)
	speeds[foot] = goal if goal * speeds[foot] >= 0.0 and absf(goal) < absf(speeds[foot]) else move_toward(speeds[foot], goal, most / SWERVE * delta)
	return values[foot] + speeds[foot] * delta


## Pushing out of a tight turn, a foot put down for a short step is soon too far behind. The speed of the
## legs with which it lifts in time.
func _catching_up() -> float:
	var pace := 0.0
	if pose.walk_weight > 0.0:
		for foot in 2:
			if _clips.air("Walk", pose.walk_phase, foot) < 0.0:
				var ankle := _clips.ankle("Walk", pose.walk_phase, foot)
				var behind := (ankle - pose.lock(foot) * ankle).dot(forward())
				var left := _clips.contact_left(pose.walk_phase, foot)
				if behind > 0.1 * size:
					pace = maxf(pace, speed * left / maxf(left - behind, 0.1 * size))
	return minf(pace, maxf(turn_cadence * 1.15 * cycle_metres, speed))


## The tightest arc possible now, in radians per metre: a planted foot has to last until it lifts.
func _tightest(side: float) -> float:
	var most := deg_to_rad(turn_twist * 2) / contact
	if _clips and pose.walk_weight > 0.0:
		for foot in 2:
			if _clips.air("Walk", pose.walk_phase, foot) < 0.0:
				var twist := maxf(deg_to_rad(turn_twist) + pose.foot_yaw[foot] * side, 0.0)
				most = minf(most, twist / maxf(_clips.contact_left(pose.walk_phase, foot), 0.1 * size))
	return most


## In an arc a foot lands turned and to the side, so that the body passes straight over it half a
## contact later. This is the way from there in a straight walk to there in the arc.
func _landing(foot: int) -> Transform3D:
	var metres := contact / 2 + _clips.air_left(pose.walk_phase, foot)
	var yaw: float = _ahead[foot] * metres / (contact / 2)
	var chord: float = metres * _stride[foot] * (sin(yaw / 2) / (yaw / 2) if absf(yaw) > 0.001 else 1.0)
	var turn := Basis(Vector3.UP, yaw)
	var straight := global_position + forward() * metres
	var arc := global_position + forward().rotated(Vector3.UP, yaw / 2) * chord
	return Transform3D(turn, arc - turn * straight)


func _outwards(foot: int) -> Vector3:
	return global_basis.x * (-1.0 if foot == 0 else 1.0) * _spread[foot]


## The turning of an arc, around the middle of the body.
func _turn_body(delta: float) -> Transform3D:
	rotate_y(_turn_rate * delta)
	var turn := Transform3D(Basis(Vector3.UP, _turn_rate * delta), Vector3.ZERO)
	turn.origin = global_position - turn.basis * global_position
	return turn


# --- starting to walk ---------------------------------------------------------------------------

func _begin_start(push: float, angle: float) -> void:
	action = Action.START
	# The first step goes to the side of the turn; straight on, the feet take turns.
	_start_side = ("L" if angle > 0.0 else "R") if absf(angle) > deg_to_rad(3) else ("R" if _start_side == "L" else "L")
	pose.start_clip("Start_" + _start_side, 0.0)
	_undoing = false
	_rate = start_rate
	_turn_rate = 0.0
	_ahead = [0.0, 0.0]
	_ahead_speed = [0.0, 0.0]
	_spread = [0.0, 0.0]
	_spread_speed = [0.0, 0.0]
	_start_speed = clampf(_wanted_speed(push), 0.0, start_top_speed)


## Also the last part of a TurnWalk clip.
func _start_walking(push: float, angle: float, delta: float) -> void:
	var begins: float = START_AT.get(_kind(), 0.0)
	var time := pose.clip_time - begins
	var pushed := push > 0.0
	var undo := time < START_UNDO or _undoing
	if pushed:
		_start_speed = move_toward(_start_speed, minf(_wanted_speed(push), start_top_speed), 4.0 * size * delta)
		# After a turn, a little more: there the turn would only play forward again, for ever.
		undo = undo and absf(angle) > deg_to_rad(turn_clip_from + 5 + (steer_per_step if begins > 0.0 else 0.0))
	if pushed and time >= START_STOP and absf(angle) > deg_to_rad(turn_clip_from + 5):
		action = Action.WALK                   # from here on the pose is the one of Walk: turn at once
		_released = false
		pose.walk_phase = _clips.start_phase(pose.clip, pose.clip_time)
		pose.walk_weight = 1.0
		_walk(push, angle, delta)
		return
	if not pushed and time >= START_STOP and time <= START_STOP_END:
		pose.walk_phase = _clips.start_phase(pose.clip, pose.clip_time)
		pose.walk_weight = 1.0
		_begin_stop()
		_stop(0.0, 0.0, delta)
		return
	var rate := lerpf(start_rate, _start_speed / _clips.walk_speed, smoothstep(0.3, 1.5, time))
	_undoing = undo
	if undo:
		rate = -start_undo_rate
	var metres := _play(rate, 7.0, angle if pushed else 0.0, delta)
	speed = maxf(metres / delta, 0.0)
	pose.walk_phase = _clips.start_phase(pose.clip, pose.clip_time)
	if _blocked():
		_end_clip()
	elif pose.clip_time <= begins and _rate < 0.0:
		if begins > 0.0:
			action = Action.TURN
		else:
			_end_clip()
	elif pose.clip_time >= _clips.length(pose.clip) - 0.0001:      # Walk goes on from the same pose
		action = Action.WALK
		_released = false
		speed = _start_speed
		pose.walk_weight = 1.0
		pose.clip_weight = 0.0
		pose.old_weight = 0.0


# --- stopping -----------------------------------------------------------------------------------

## 0 when a stop clip can begin right now.
func _metres_to_stop_phase() -> float:
	var after := fposmod(pose.walk_phase - STOP_PHASE, 0.5)
	return 0.0 if after <= STOP_LATE else (0.5 - after) * cycle_metres


func _room_to_stop() -> bool:
	var needed := _metres_to_stop_phase() + _clips.metres("Stop_L", _clips.length("Stop_L"))
	return not test_move(global_transform, forward() * needed)


func _stop_clip() -> String:
	return "Stop_R" if fposmod(pose.walk_phase - STOP_PHASE, 1.0) < 0.5 else "Stop_L"


func _begin_stop() -> void:
	action = Action.STOP
	var skipped := fposmod(pose.walk_phase - STOP_PHASE, 0.5) * cycle_metres
	var time := _clips.time_at_metres(_stop_clip(), skipped)
	if pose.clip == _stop_clip() and pose.clip_weight > 0.0:     # still fading out after a change of mind
		pose.clip_time = time
	else:
		pose.start_clip(_stop_clip(), time)
	_stop_from = pose.clip_time
	_stop_rate = speed / _clip_speed()
	_hurry = 1.0


func _stop(push: float, angle: float, delta: float) -> void:
	var wants_to_move := push > 0.0
	if wants_to_move and pose.clip_time < STOP_RESUME and absf(angle) < deg_to_rad(turn_clip_from):
		action = Action.WALK                 # the walk phase kept counting: same foot, same place
		_released = false
		pose.walk_weight = 1.0
		_walk(push, angle, delta)
		return
	# Enter at the current speed and ease towards the speed of the clip.
	var rate := lerpf(_stop_rate, stop_rate, smoothstep(0.0, 1.1, pose.clip_time - _stop_from))
	_hurry = move_toward(_hurry, hurry if wants_to_move and pose.clip_weight == 1.0 else 1.0, 4.0 * delta)
	_turn_rate = move_toward(_turn_rate, 0.0, deg_to_rad(turn_acceleration) * delta)
	var from := pose.clip_time
	var turn := _turn_body(delta)
	_plant_feet(pose.clip, from, from, turn, true)
	_rate = minf(rate * _hurry, maxf(rate, hurry))
	var metres := _play(_rate, 0.0, 0.0, delta)
	speed = metres / delta if metres > 0.0005 else 0.0
	pose.walk_phase += metres / cycle_metres
	if _blocked():
		speed = 0.0
		_end_clip()
	elif _clip_finished(wants_to_move):
		speed = 0.0
		_end_clip()


func _clip_speed() -> float:
	return (_clips.metres(pose.clip, pose.clip_time + 0.02) - _clips.metres(pose.clip, pose.clip_time)) / 0.02


# --- turning on the spot --------------------------------------------------------------------------

func _begin_turn(angle: float) -> void:
	action = Action.TURN
	_turn_rate = 0.0
	speed = 0.0
	_rate = turn_clip_rate
	pose.start_clip("Turn_%s%d" % ["L" if angle > 0.0 else "R", 90 if absf(angle) <= deg_to_rad(turn_clip_180_from) else 180], 0.0)


## "90" or "180" for the turn clips, else something without meaning.
func _kind() -> String:
	return pose.clip.substr(pose.clip.find("_") + 2)


func _turn(push: float, angle: float, delta: float) -> void:
	var pushed := push > 0.0
	var swap: float = SWAP[_kind()]
	var side := _clips.side(pose.clip)
	var left_in_clip := (_clips.turned(pose.clip, _clips.length(pose.clip)) - _clips.turned(pose.clip, pose.clip_time)) * side
	var error := wrapf(angle - left_in_clip, -PI, PI)        # what the steps have to add to the clip
	var fits := absf(error) <= deg_to_rad(steer_per_step) * _clips.steps_left(pose.clip, pose.clip_time) + deg_to_rad(5)
	if pose.clip_time <= swap:                # both clips are the same until here: walk on, or stay
		var walks := pushed and fits and _room(_goal, START_ROOM * size)
		var clip := ("TurnWalk_" if walks else "Turn_") + pose.clip.get_slice("_", 1)
		if _pose_before.clip == pose.clip and _pose_before.clip_time <= swap:      # not the end of the turn before
			_pose_before.clip = clip
		pose.clip = clip
	var walking := pose.clip.begins_with("TurnWalk")
	var goal := turn_clip_rate
	if walking and pose.clip_time > swap and not (pushed and fits):
		goal = -hurry                         # back to where the clips part
	elif pushed and not fits:                 # finish or undo the clip, whichever is shorter
		goal = -hurry if pose.clip_time < SETTLED["Turn_" + pose.clip.get_slice("_", 1)] / 2 else hurry
	elif pushed and not walking and pose.clip_time > swap:
		goal = -hurry if pose.clip_time < swap + 0.3 and _room(_goal, START_ROOM * size) else hurry
	if walking:
		_start_speed = clampf(_wanted_speed(push), 0.0, start_top_speed) if pushed else _clips.walk_speed
	_play(goal, 8.0, error if fits or not pushed else 0.0, delta)
	speed = 0.0
	if walking and pose.clip_time > START_AT[_kind()]:
		_undoing = false
		action = Action.START
	elif not walking and _clip_finished(pushed) or (_rate < 0.0 and pose.clip_time == 0.0):
		_end_clip()


func _clip_finished(wants_to_move: bool) -> bool:
	return pose.clip_time >= (SETTLED[pose.clip] if wants_to_move else _clips.length(pose.clip) - 0.001)


## The feet stand as in Idle at 0 s. The clip stays in the mix and fades out in _walk().
func _end_clip() -> void:
	action = Action.WALK
	_released = false
	_turn_rate = 0.0
	_rate = 1.0
	speed = 0.0
	pose.idle_time = 0.0
	pose.walk_weight = 0.0
	pose.walk_phase = PASSING[0]


# --- plain stop, without a clip -------------------------------------------------------------------

## Brakes so that the machine stops when its feet are together, not in the middle of a stride.
func _plain_braking() -> float:
	if speed < 0.5 * size:
		return brake_normal
	var shortest := speed * speed / (2.0 * brake_hard)
	var best := INF
	for passing: float in PASSING:
		var metres := fposmod(passing - pose.walk_phase, 1.0) * cycle_metres
		if metres >= shortest:
			best = minf(best, metres)
	var needed := speed * speed / (2.0 * best)
	return needed if needed >= brake_soft else brake_normal


# --- stand-in, for a project without a model -----------------------------------------

func _build_stand_in() -> void:
	_capsule(Vector3(0, 11.5, 0), 2.4, 7.0)
	_capsule(Vector3(0, 15.9, 0), 1.1, 2.2)
	for side: float in [-1.0, 1.0]:
		_capsule(Vector3(1.9 * side, 4.5, 0), 1.1, 9.0)
		_capsule(Vector3(3.8 * side, 11.0, 0), 0.8, 7.0)
		_capsule(Vector3(1.9 * side, 0.7, 1.0), 0.7, 4.0, 90)


func _capsule(at: Vector3, radius: float, height: float, pitch := 0.0) -> void:
	var part := MeshInstance3D.new()
	var mesh := CapsuleMesh.new()
	mesh.radius = radius
	mesh.height = height
	var material := StandardMaterial3D.new()
	material.albedo_color = Color(0.35, 0.42, 0.6)
	mesh.material = material
	part.mesh = mesh
	part.position = at
	part.rotation_degrees.x = pitch
	_pivot.add_child(part)
