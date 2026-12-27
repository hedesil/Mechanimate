extends RefCounted
## The animation side of the mecha: mixes the clips and knows how far each one travels and turns.
## The game decides the clip times; this file never advances anything by itself.

const DUTY := 0.62                 # share of a Walk cycle that a foot stays on the ground
const BASE := 6.3                  # metres of contact of a machine of size 1
const ROOT := "gear_rig/Skeleton3D:root"
const FEET := ["L", "R"]
const MOST_STRETCHED := 0.975      # of the length of a leg
const PLANTED := 0.02              # times the size: a sole point lower than this is on the ground

## What to show. gear.gd keeps one for each end of a physics step.
class Pose:
	var idle_time := 0.0
	var walk_phase := 0.0          # in cycles, never wrapped
	var walk_weight := 0.0         # 0 Idle, 1 Walk
	var clip := "Stop_L"
	var clip_time := 0.0
	var clip_weight := 0.0         # 1: only this clip is seen
	var old_clip := "Stop_L"       # the one before, under it until clip_weight reaches 1
	var old_time := 0.0
	var old_weight := 0.0
	# Where each foot (left, right) really is: a turn and a shift in the world, from where the clip
	# would put it. While a foot is planted it stays put, and the leg follows the body.
	var foot_yaw := [0.0, 0.0]
	var foot_shift := [Vector3.ZERO, Vector3.ZERO]

	const NUMBERS := ["idle_time", "walk_phase", "walk_weight", "clip_time", "clip_weight", "old_time", "old_weight"]

	func copy() -> Pose:
		var other := Pose.new()
		for name: String in NUMBERS + ["clip", "old_clip"]:
			other.set(name, get(name))
		other.foot_yaw = foot_yaw.duplicate()
		other.foot_shift = foot_shift.duplicate()
		return other

	func lock(foot: int) -> Transform3D:
		return Transform3D(Basis(Vector3.UP, foot_yaw[foot]), foot_shift[foot])

	func set_lock(foot: int, to: Transform3D) -> void:
		foot_yaw[foot] = to.basis.get_euler().y
		foot_shift[foot] = to.origin

	func start_clip(name: String, time: float) -> void:
		old_clip = clip
		old_time = clip_time
		old_weight = clip_weight
		clip = name
		clip_time = time
		clip_weight = 0.0

	## around: a place near the feet. A foot that turns between two steps must do it there, not around the
	## middle of the world, or it trembles more the farther away the mecha is.
	func between(next: Pose, f: float, around: Vector3) -> Pose:
		var from := copy()
		# What was not seen yet may jump freely: take it from the next pose, so the rest stays smooth.
		if clip != next.clip and (clip_weight == 0.0 or next.old_clip == clip):
			from.start_clip(next.clip, next.clip_time)
		if from.clip_weight == 0.0:
			from.clip_time = next.clip_time
		if from.old_weight == 0.0:
			from.old_clip = next.old_clip
			from.old_time = next.old_time
		if clip_weight == 1.0:
			from.idle_time = next.idle_time
			from.walk_weight = next.walk_weight
		if walk_weight == 0.0 or (clip_weight == 1.0 and absf(next.walk_phase - walk_phase) > 0.1):
			from.walk_phase = next.walk_phase
		if from.clip != next.clip or absf(next.walk_phase - from.walk_phase) > 0.1 \
				or next.idle_time < from.idle_time or absf(next.clip_time - from.clip_time) > 0.15:
			return self if f < 0.5 else next    # a cut
		var mix := next.copy()
		if next.old_weight == 0.0:
			mix.old_clip = from.old_clip
			mix.old_time = from.old_time
			from.old_time = mix.old_time
		for name: String in NUMBERS:
			mix.set(name, lerpf(from.get(name), mix.get(name), f))
		for foot in 2:
			mix.foot_yaw[foot] = lerpf(foot_yaw[foot], next.foot_yaw[foot], f)
			var place := (lock(foot) * around).lerp(next.lock(foot) * around, f)
			mix.foot_shift[foot] = place - Basis(Vector3.UP, mix.foot_yaw[foot]) * around
		return mix

var size := 1.0                     # stride of the machine, as a share of 6.3 m of contact
var contact := BASE                 # metres that the body walks over a planted foot
var cycle := BASE / DUTY            # metres of one Walk cycle
var walk_speed := 4.4               # where the Start clips end, m/s
var most_dip := 0.0                 # metres that the hips may go down for a foot left behind; 0: no limit
var _heel := 0.0                    # metres from the ankle back to the edge of the heel
var _tree: AnimationTree
var _clip_node := AnimationNodeAnimation.new()
var _old_node := AnimationNodeAnimation.new()
var _skeleton: Skeleton3D
var _player: AnimationPlayer
var _ankles := {}                   # clip -> 24 per second: [left, right] ankle, as if the body stood still
var _swings := {}                   # clip -> [foot, time it lifts, time it lands], in order
var _pistons := []                  # [bone, the bone that it looks at, that direction in its own axes]
var _paths := {}                    # clip -> 24 per second: Vector3(x, z, yaw) of the root


func _init(model: Node3D, heel: float, metres_of_contact: float) -> void:
	contact = metres_of_contact
	size = contact / BASE
	cycle = contact / DUTY
	walk_speed = 4.4 * size
	_heel = heel
	_player = model.find_children("*", "AnimationPlayer", true, false)[0]
	_skeleton = model.find_children("*", "Skeleton3D", true, false)[0]
	for clip: String in _player.get_animation_list():
		if clip != "Idle":
			_study(clip)
	_player.stop()
	for bone in _skeleton.get_bone_count():      # both halves of a piston: name_sleeve and name_rod, with _L or _R
		var other := _skeleton.find_bone(_skeleton.get_bone_name(bone).replace("_sleeve", "_rod"))
		if other >= 0 and other != bone:
			for pair: Array in [[bone, other], [other, bone]]:
				_pistons.append(pair + [(_skeleton.get_bone_global_rest(pair[0]).affine_inverse() * _skeleton.get_bone_global_rest(pair[1]).origin).normalized()])

	# idle ---- walk_mix ---- old_mix ---- clip_mix -> output
	# walk ----'             /            /
	# old ------------------'            /
	# clip -----------------------------'          each one goes through a "_at" node that sets its time
	var blend := AnimationNodeBlendTree.new()
	var idle := AnimationNodeAnimation.new()
	var walk := AnimationNodeAnimation.new()
	idle.animation = "Idle"
	walk.animation = "Walk"
	_clip_node.animation = "Stop_L"
	_old_node.animation = "Stop_L"
	var clips := {"idle": idle, "walk": walk, "old": _old_node, "clip": _clip_node}
	for name: String in clips:
		blend.add_node(name, clips[name])
		blend.add_node(name + "_at", AnimationNodeTimeSeek.new())
		blend.connect_node(name + "_at", 0, name)
	blend.add_node("walk_mix", AnimationNodeBlend2.new())
	blend.add_node("old_mix", AnimationNodeBlend2.new())
	blend.add_node("clip_mix", AnimationNodeBlend2.new())
	blend.connect_node("walk_mix", 0, "idle_at")
	blend.connect_node("walk_mix", 1, "walk_at")
	blend.connect_node("old_mix", 0, "walk_mix")
	blend.connect_node("old_mix", 1, "old_at")
	blend.connect_node("clip_mix", 0, "old_mix")
	blend.connect_node("clip_mix", 1, "clip_at")
	blend.connect_node("output", 0, "clip_mix")
	_tree = AnimationTree.new()
	_tree.tree_root = blend
	_tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	model.add_child(_tree)
	_tree.anim_player = _tree.get_path_to(_player)
	_tree.root_motion_track = ROOT  # the bone stays still; gear.gd moves the body
	_tree.active = true


## body: how far the drawn body is from the one in the physics step.
func show(pose: Pose, body: Transform3D) -> void:
	_clip_node.animation = pose.clip
	_old_node.animation = pose.old_clip
	_tree.set("parameters/idle_at/seek_request", fposmod(pose.idle_time, length("Idle")))
	_tree.set("parameters/walk_at/seek_request", fposmod(pose.walk_phase, 1.0) * length("Walk"))
	_tree.set("parameters/old_at/seek_request", pose.old_time)
	_tree.set("parameters/clip_at/seek_request", pose.clip_time)
	_tree.set("parameters/walk_mix/blend_amount", smoothstep(0.0, 1.0, pose.walk_weight))
	_tree.set("parameters/old_mix/blend_amount", smoothstep(0.0, 1.0, pose.old_weight))
	_tree.set("parameters/clip_mix/blend_amount", smoothstep(0.0, 1.0, pose.clip_weight))
	_tree.advance(0.0)
	var to_world := body * _skeleton.global_transform
	var moved := {}
	var drops := [0.0, 0.0]
	var toes := {}
	for foot in 2:
		var ankle_pose := _skeleton.get_bone_global_pose(_skeleton.find_bone("foot_" + FEET[foot]))
		if absf(pose.foot_yaw[foot]) > 0.0005 or (pose.lock(foot) * to_world * ankle_pose.origin).distance_to(to_world * ankle_pose.origin) > 0.001:
			moved[foot] = to_world.affine_inverse() * pose.lock(foot) * to_world * ankle_pose
			drops[foot] = _too_far(foot, ankle_pose.origin, moved[foot].origin)
			var over: float = drops[foot] - most_dip * 0.4
			if most_dip > 0.0 and over > 0.0:      # the foot does the rest: it lifts its heel towards the hips
				var rest := over * over / (over + most_dip * 0.6)
				drops[foot] -= rest
				var toe_pose := _skeleton.get_bone_global_pose(_skeleton.find_bone("toe_" + FEET[foot]))
				toes[foot] = moved[foot] * ankle_pose.affine_inverse() * toe_pose
				moved[foot] = _lift_heel(foot, moved[foot], toes[foot].origin, rest)
	# The larger of the two, without a corner where one leg takes over from the other.
	var drop := pow(pow(drops[0], 3.0) + pow(drops[1], 3.0), 1.0 / 3.0)
	if drop > 0.0:                      # the hips go down a little, so that no leg has to stretch too far
		for foot in 2:
			moved.get_or_add(foot, _skeleton.get_bone_global_pose(_skeleton.find_bone("foot_" + FEET[foot])))
		var pelvis := _skeleton.find_bone("pelvis")
		var parent := _skeleton.get_bone_global_pose(_skeleton.get_bone_parent(pelvis)).basis
		_skeleton.set_bone_pose_position(pelvis, _skeleton.get_bone_pose_position(pelvis) + parent.inverse() * Vector3(0, -drop, 0))
	for foot: int in moved:
		_move_foot(foot, moved[foot], pose.foot_yaw[foot])
		if foot in toes:                # they stay flat on the ground
			_skeleton.set_bone_pose_rotation(_skeleton.find_bone("toe_" + FEET[foot]), moved[foot].basis.get_rotation_quaternion().inverse() * toes[foot].basis.get_rotation_quaternion())
	_aim_pistons()


## The clips already do this; mixing two of them or moving a foot turns both ends a little away from each other.
func _aim_pistons() -> void:
	for piston: Array in _pistons:
		var at := _skeleton.get_bone_global_pose(piston[0])
		var to := _skeleton.get_bone_global_pose(piston[1]).origin
		var turn := at.basis.get_rotation_quaternion()
		var parent := _skeleton.get_bone_global_pose(_skeleton.get_bone_parent(piston[0])).basis.get_rotation_quaternion()
		_skeleton.set_bone_pose_rotation(piston[0], parent.inverse() * Quaternion((turn * piston[2]).normalized(), (to - at.origin).normalized()) * turn)


## How far (degrees) the worst piston points past its other end. For the tests.
func worst_piston() -> float:
	var worst := 0.0
	for piston: Array in _pistons:
		var at := _skeleton.get_bone_global_pose(piston[0])
		worst = maxf(worst, rad_to_deg((at.basis.get_rotation_quaternion() * piston[2]).angle_to(_skeleton.get_bone_global_pose(piston[1]).origin - at.origin)))
	return worst


## Moves the ankle along the leg, as much as helps it like hips that go down that far, and keeps the foot
## pointing at the hinge of the toes.
func _lift_heel(foot: int, ankle: Transform3D, hinge: Vector3, metres: float) -> Transform3D:
	var up_the_leg := (_skeleton.get_bone_global_pose(_skeleton.find_bone("thigh_" + FEET[foot])).origin - ankle.origin).normalized()
	var to := ankle.origin + up_the_leg * up_the_leg.y * metres
	var roll := Quaternion((hinge - ankle.origin).normalized(), (hinge - to).normalized())
	return Transform3D(Basis(roll) * ankle.basis, to)


## How far the hips have to go down for a leg to reach its new place with the knee still bent.
func _too_far(foot: int, ankle_was: Vector3, target: Vector3) -> float:
	var hip := _skeleton.get_bone_global_pose(_skeleton.find_bone("thigh_" + FEET[foot])).origin
	var knee := _skeleton.get_bone_global_pose(_skeleton.find_bone("shin_" + FEET[foot])).origin
	var most := maxf((hip.distance_to(knee) + knee.distance_to(ankle_was)) * MOST_STRETCHED, hip.distance_to(ankle_was))
	var away := hip - target
	var level := Vector2(away.x, away.z).length()
	var excess := away.y - sqrt(maxf(most * most - level * level, 0.0))
	var moved := target.distance_to(ankle_was)
	var soft := 0.1 * size * minf(moved / (0.3 * size), 1.0) + 0.17 * minf(moved, 2.0 * size)    # metres; begins and ends gently
	return (excess + sqrt(excess * excess + soft * soft)) / 2.0


## Puts a foot somewhere else and bends the leg to reach it. Half of the turn is taken by the whole
## leg, which swivels around the line from hip to ankle, and the other half by the ankle.
func _move_foot(foot: int, to: Transform3D, yaw: float) -> void:
	var bones := []
	for part: String in ["pelvis", "thigh_", "shin_", "foot_"]:
		bones.append(_skeleton.find_bone(part + FEET[foot] if part.ends_with("_") else part))
	var was := []
	for bone: int in bones:
		was.append(_skeleton.get_bone_global_pose(bone))
	var hip: Vector3 = was[1].origin
	var thigh: Vector3 = was[2].origin - hip
	var leg: Vector3 = was[3].origin - hip
	var shin := leg - thigh
	var target := to.origin - hip
	var reach := clampf(target.length(), 0.1 * size, (thigh.length() + shin.length()) * 0.9998)
	# Bend or stretch in the plane of the leg.
	var along := leg.normalized()
	var across := (thigh - along * thigh.dot(along)).normalized()
	var x := (thigh.length_squared() + reach * reach - shin.length_squared()) / (2.0 * reach)
	var new_thigh := along * x + across * sqrt(maxf(thigh.length_squared() - x * x, 0.0))
	var new_shin := along * reach - new_thigh
	# Aim at the new place and swivel.
	var aim := Quaternion(along, target.normalized())
	aim = Quaternion(-target.normalized(), yaw / 2.0) * aim
	var turned_thigh: Quaternion = aim * Quaternion(thigh.normalized(), new_thigh.normalized()) * was[1].basis.get_rotation_quaternion()
	var turned_shin: Quaternion = aim * Quaternion(shin.normalized(), new_shin.normalized()) * was[2].basis.get_rotation_quaternion()
	var turned_foot: Quaternion = to.basis.get_rotation_quaternion()
	_skeleton.set_bone_pose_rotation(bones[1], was[0].basis.get_rotation_quaternion().inverse() * turned_thigh)
	_skeleton.set_bone_pose_rotation(bones[2], turned_thigh.inverse() * turned_shin)
	_skeleton.set_bone_pose_rotation(bones[3], turned_shin.inverse() * turned_foot)


func length(clip: String) -> float:
	return _player.get_animation(clip).length


## Where the root is: x and z in metres and the yaw in radians, seen from the start of the clip.
func path(clip: String, time: float) -> Vector3:
	return _sample(_paths[clip], time)


## Metres forward since the start of the clip. In a TurnWalk, along the new direction.
func metres(clip: String, time: float) -> float:
	var at := path(clip, time)
	var yaw: float = _paths[clip][-1].z
	return at.x * sin(yaw) + at.y * cos(yaw)


## Radians turned since the start of the clip, always positive, for both sides.
func turned(clip: String, time: float) -> float:
	return path(clip, time).z * side(clip)


## +1 for clips that turn left, -1 for right.
func side(clip: String) -> float:
	return 1.0 if clip.contains("_L") else -1.0


func time_at_metres(clip: String, wanted: float) -> float:
	var low := 0.0
	var high := length(clip)
	for i in 16:
		var middle := (low + high) / 2
		if metres(clip, middle) < wanted:
			low = middle
		else:
			high = middle
	return low


## The phase that Walk would have. Follows it exactly from the landing of the first foot.
func start_phase(clip: String, time: float) -> float:
	var end := 33.0 / 72 if _swings[clip][-1][0] == 1 else 69.0 / 72
	return end - (metres(clip, length(clip)) - metres(clip, time)) / cycle


## 0 to 1 while a foot is in the air, -1 while it is on the ground. For Walk, time is the phase.
func air(clip: String, time: float, foot: int) -> float:
	if clip == "Walk":
		time = fposmod(time, 1.0) * length("Walk")
	for swing: Array in _swings[clip]:
		if swing[0] == foot and time > swing[1] and time < swing[2]:
			return inverse_lerp(swing[1], swing[2], time)
	return -1.0


## Metres that a planted foot still stays on the ground in Walk.
func contact_left(phase: float, foot: int) -> float:
	for swing: Array in _swings["Walk"]:
		if swing[0] == foot:
			return fposmod(swing[1] / length("Walk") - phase, 1.0) * cycle
	return 0.0


## Metres that the body still walks before a foot in the air lands, in Walk.
func air_left(phase: float, foot: int) -> float:
	for swing: Array in _swings["Walk"]:
		if swing[0] == foot and air("Walk", phase, foot) >= 0.0:
			return (swing[2] / length("Walk") - fposmod(phase, 1.0)) * cycle
	return 0.0


## Only while one foot is in the air can the body be steered over the other one. Gives the share of
## a correction to do between two times of a clip, so that all of it is done when the clip ends.
func steer_share(clip: String, from: float, to: float) -> float:
	for swing: Array in _swings[clip]:
		var end := minf(swing[2], length(clip))
		if to > swing[1] and from < end:
			var done := smoothstep(swing[1], end, from)
			return (smoothstep(swing[1], end, to) - done) / maxf(steps_left(clip, from), 0.001)
	return 0.0


## Steps from here to the end of the clip, for steering. The one in progress counts in part.
func steps_left(clip: String, time: float) -> float:
	var steps := 0.0
	for swing: Array in _swings[clip]:
		steps += 1.0 - smoothstep(swing[1], minf(swing[2], length(clip)), time)
	return steps


## Position of an ankle in the world, without its lock. For Walk, time is the phase.
func ankle(clip: String, time: float, foot: int) -> Vector3:
	if clip == "Walk":
		time = fposmod(time, 1.0) * length("Walk")
	return _skeleton.global_transform * _sample(_ankles[clip][foot], time)


func _sample(list: Array, time: float) -> Vector3:
	var at := clampf(time * 24.0, 0.0, list.size() - 1.0)
	var i := mini(int(at), list.size() - 2)
	return list[i].lerp(list[i + 1], at - i)


## Plays a clip once at loading time and notes the path of the root, the ankles and the steps.
func _study(clip: String) -> void:
	var animation := _player.get_animation(clip)
	var root := _skeleton.find_bone("root")
	var rest := _skeleton.get_bone_rest(root).basis.get_rotation_quaternion().inverse()
	var frames := roundi(animation.length * 24)
	var ankles := [[], []]
	var points := []                # bone, and a point of its sole: back of the heel, below the toe hinge
	for name: String in FEET:
		var foot := _skeleton.get_bone_global_rest(_skeleton.find_bone("foot_" + name))
		var toe := _skeleton.get_bone_global_rest(_skeleton.find_bone("toe_" + name))
		var back := (foot.origin - toe.origin) * Vector3(1, 0, 1)
		var heel := foot.origin * Vector3(1, 0, 1) + back.normalized() * _heel
		points.append(["foot_" + name, foot.affine_inverse() * heel, "toe_" + name, toe.affine_inverse() * (toe.origin * Vector3(1, 0, 1))])
	var path := []
	var yaw := 0.0
	var swings := []
	var lifted := [-1.0, -1.0]
	_player.play(clip)
	for i in frames * 2 + 1:
		var time := i / 48.0
		_player.seek(minf(time, animation.length), true)
		var at := _skeleton.get_bone_global_pose(root)
		yaw += angle_difference(yaw, (at.basis.get_rotation_quaternion() * rest).get_euler().y)
		var body := Transform3D(Basis(Vector3.UP, yaw), Vector3(at.origin.x, 0, at.origin.z))
		if i % 2 == 0:
			path.append(Vector3(at.origin.x, at.origin.z, yaw))
		for foot in 2:
			var p: Array = points[foot]
			var sole := _skeleton.get_bone_global_pose(_skeleton.find_bone(p[0]))
			var toe := _skeleton.get_bone_global_pose(_skeleton.find_bone(p[2]))
			if i % 2 == 0:
				ankles[foot].append(body.affine_inverse() * sole.origin)
			var up := minf((sole * p[1]).y, (toe * p[3]).y) >= PLANTED * minf(size, 1.0)
			if up and lifted[foot] < 0.0:
				lifted[foot] = time
			elif not up and lifted[foot] >= 0.0:
				if time - lifted[foot] > 0.1:
					swings.append([foot, lifted[foot], time])
				lifted[foot] = -1.0
	for foot in 2:
		if lifted[foot] >= 0.0:     # still in the air at the end of a start: it lands in Walk
			swings.append([foot, lifted[foot], animation.length + 0.07])
	swings.sort_custom(func(a: Array, b: Array) -> bool: return a[1] < b[1])
	_ankles[clip] = ankles
	_paths[clip] = path
	_swings[clip] = swings
