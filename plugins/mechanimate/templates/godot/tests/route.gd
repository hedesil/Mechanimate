extends Node
## Automatic run. Presses real keys (through the input map), measures, and saves pictures.
## `forge.py godot --test` starts it. User arguments: "video" also saves every second frame, "perf" only
## measures the frame rate.

const OUT := "res://tests/output/"
const CONTACT_HEIGHT := 0.02      # a sole point lower than this is on the ground
const MAX_SLIDE := 0.15           # metres per contact: straight walk, stops, turns on the spot
const MAX_JERK := 13.0            # m/s; starting to walk gives 11, a heel landing 8, a visible pop 50

var main: Node3D
var gear: CharacterBody3D
var rig: Node3D
var skeleton: Skeleton3D
var buildings: Array[Node] = []
var held := {}
var lines: PackedStringArray = []
var failures := 0

# Filled every frame by _process().
var section := ""                 # steps are only recorded while this has a name
var slides := {}                  # section -> slide of each finished ground contact, in metres
var worst_overlap := -INF         # how far the body got into a building, in metres
var camera_inside := 0            # frames with the free camera inside a building
var pose_changes := []            # [walk phase, idle time, summed bone movement]
var _points := []
var worst_piston := 0.0           # degrees that a piston points past its other end
var worst_knee := 0.0             # how far a knee went to the wrong side, in metres
# The tests are written for a machine of 16 m with 6.3 m of contact. Another one gets the same orders at the same moments of its steps.
var size := 1.0                   # of its stride
var tempo := 1.0
var bulk := 1.0                   # of its height, for the cameras
var strict := 1.0                 # share of the limits in metres: as much stricter as the machine is smaller than 15 m, never looser
var _frame := 0
var _jobs: Array[int] = []
var _last_pose := PackedVector3Array()
var _last_step := PackedVector3Array()
var worst_jerk := 0.0             # largest change of speed of any bone in one frame, m/s
var worst_jerk_at := ""           # the bone and the moment
@onready var camera_view: Viewport = get_viewport()      # what picture() saves
var filming := true               # off: no frames are saved for now
var test_name := "route"          # names the results file and the folder for the film frames


func _ready() -> void:
	process_priority = 100        # after the mecha and the camera
	var window := get_window()
	window.unfocusable = true
	window.mouse_passthrough = true
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT + "frames-" + test_name))
	FileAccess.open(OUT + ".gdignore", FileAccess.WRITE).close()
	if _asked("video") or _asked("film"):
		RenderingServer.frame_post_draw.connect(_save_frame)

	main = load("res://scenes/main.tscn").instantiate()
	main.get_node("CameraRig").capture_mouse = false
	add_child(main)
	gear = main.get_node("Gear")
	rig = main.get_node("CameraRig")
	buildings = main.get_node("Buildings").get_children()
	size = gear.size
	tempo = gear.tempo
	bulk = gear.machine.height / 16.0
	strict = minf(gear.machine.height / 15.0, 1.0)
	if gear.has_model:
		measure_machine()
		line("Machine: " + gear.machine.name)

	if _asked("perf"):
		await _performance()
	else:
		await _route()
	if skeleton and not _asked("perf"):
		check("A knee on the wrong side, m", worst_knee, 0, 0.01 * strict)
		check("A piston that points past its other end, degrees", worst_piston, 0, 0.1)
	for key: int in held.keys():
		release(key)
	var file := "performance.txt" if _asked("perf") else test_name + ".txt"
	FileAccess.open(OUT + file, FileAccess.WRITE).store_string("\n".join(lines) + "\n")
	for job: int in _jobs:
		WorkerThreadPool.wait_for_task_completion(job)
	get_tree().quit(1 if failures else 0)


# --- the route ----------------------------------------------------------------------------------

func _route() -> void:
	# Standing still.
	var hud: CanvasLayer = main.get_node("Hud")
	hud.visible = false
	var extra := Camera3D.new()
	add_child(extra)
	extra.make_current()
	_aim(extra, Vector3(0, 8, -41) * bulk, Vector3(0, 9.6, 0) * bulk, 32)
	await seconds(1.0)
	await picture("01-front")
	if skeleton:
		check("Height to the crown, m", _top_of(gear.machine.crown), gear.machine.height - 0.2, gear.machine.height + 0.2)
	_aim(extra, Vector3(5.5 * bulk, 1.5, -16 * bulk), Vector3(3.5, 6.8, 0) * bulk, 70)
	await seconds(1.0)
	await picture("02-human")
	rig.camera.make_current()
	hud.visible = true
	await seconds(3.2)            # one full Idle loop has passed by now
	await picture("03-free")
	_check_loop("Idle", 1)
	pose_changes.clear()

	# Straight on: normal, fast, through the passage, stop.
	mouse(rig._free_yaw / rig.mouse_sensitivity)          # look along -Z
	await seconds(0.5)
	press(KEY_W)
	await seconds(1.0)
	report("Speed after 1 s, m/s", gear.real_speed())
	await seconds(2.5)
	section = "normal"
	await seconds(7.0)
	section = ""
	check("Normal speed, m/s", _ground_speed(), gear.walk_speed * tempo * 0.97, gear.walk_speed * tempo * 1.03)
	_check_loop("Walk", 0)
	await picture("04-walk")
	press(KEY_SHIFT)
	await seconds(2.0)
	section = "fast"
	await seconds(5.0)
	section = ""
	check("Fast speed, m/s", _ground_speed(), gear.fast_speed * tempo * 0.97, gear.fast_speed * tempo * 1.03)
	await picture("05-passage")
	await until(func() -> bool: return gear.position.z < -90.0, 6)
	var from := gear.position
	release(KEY_W)
	release(KEY_SHIFT)
	section = "stop"
	await seconds(0.1)
	var time := 0.1 + await until(func() -> bool: return gear.speed == 0.0, 8)
	report("Braking from fast, m", from.distance_to(gear.position))
	report("Braking from fast, s", time)
	await seconds(1.0)
	section = ""

	# Turn right round, then towards a wall.
	press(KEY_S)
	section = "turn"
	time = await until(func() -> bool: return _heading_error(Vector3.BACK) < 5.0, 12)
	section = ""
	report("Half turn, s", time)
	await seconds(1.0)
	check("Heading error after turning, degrees", _heading_error(Vector3.BACK), 0, 3)
	release(KEY_S)
	press(KEY_R)
	await seconds(0.2)
	release(KEY_R)
	check("Distance to the start after R, m", gear.position.length(), 0, 0.1)
	press(KEY_W)
	press(KEY_SHIFT)
	await until(func() -> bool: return gear.position.z < -20.0, 9)
	release(KEY_W)
	press(KEY_D)
	await seconds(9.0)
	check("Heading error facing the wall, degrees", _heading_error(Vector3.RIGHT), 0, 3)
	check("Speed against the wall, m/s", _ground_speed(), 0, 0.1)
	await picture("06-wall")
	release(KEY_D)
	mouse(-deg_to_rad(90) / rig.mouse_sensitivity)        # the wall is now behind the camera
	await seconds(1.5)
	await picture("07-wall-behind-camera")
	mouse(deg_to_rad(90) / rig.mouse_sensitivity)

	# high camera, behind a building.
	press(KEY_C)
	await seconds(0.1)
	release(KEY_C)
	press(KEY_W)
	await until(func() -> bool: return gear.position.z < -45.0, 9)
	release(KEY_W)
	press(KEY_D)
	await until(func() -> bool: return gear.position.x > 27.0, 8)
	release(KEY_D)
	release(KEY_SHIFT)
	await seconds(1.5)
	check("Building in front turns translucent", float(main.get_node("Buildings/TallRight").faded), 1, 1)
	await picture("08-high-behind-building")
	var yaw: float = rig._yaw
	await tap(KEY_E)
	await seconds(1.4)
	check("Camera step, degrees", rad_to_deg(rig._yaw - yaw), 44, 46)
	await picture("09-high-45")
	await tap(KEY_Q)
	await tap(KEY_Q)
	await seconds(1.6)
	await picture("10-high-minus-45")
	await tap(KEY_V)
	if skeleton and gear.machine.back:
		var parts := gear.find_children("*", "MeshInstance3D", true, false)
		check("Parts of the back hidden after V", parts.filter(func(part: Node3D) -> bool: return not part.visible).size(), 1, 40)
	press(KEY_A)
	await seconds(4.0)
	await picture("11-high-no-wings")
	release(KEY_A)
	await tap(KEY_C)
	await tap(KEY_F1)
	await seconds(2.0)
	await picture("12-free-no-wings")

	check("Body inside a building, m", worst_overlap, -INF, 0.05)
	check("Frames with the free camera inside a building", camera_inside, 0, 0)
	if skeleton:
		for key in ["normal", "fast", "stop", "turn"]:
			check("Foot sliding, %s, worst of %d contacts, m" % [key, slides[key].size()], slides[key].max(), 0, max_slide())
	print("%d failures" % failures)


# --- frame rate -----------------------------------------------------------------------------------

func _performance() -> void:
	# A small window that still draws the 3D view at 1920x1080.
	get_viewport().scaling_3d_scale = 1080.0 / get_window().size.y
	var pixels := Vector2(get_window().size) * get_viewport().scaling_3d_scale
	line("3D resolution %d x %d, %s" % [pixels.x, pixels.y, RenderingServer.get_video_adapter_name()])
	press(KEY_W)
	await _measure_frames("free camera")
	await tap(KEY_C)
	await _measure_frames("high camera")


func _measure_frames(label: String) -> void:
	await seconds(3.0)
	var times := []
	var last := Time.get_ticks_usec()
	var end := last + 8_000_000
	while last < end:
		await get_tree().process_frame
		var now := Time.get_ticks_usec()
		times.append((now - last) / 1000.0)
		last = now
	times.sort()
	var total := 0.0
	for t: float in times:
		total += t
	report("%s: average fps" % label, 1000.0 * times.size() / total)
	check("%s: fps in the slowest 1 %% of frames" % label, 1000.0 / times[int(times.size() * 0.99)], 60, INF)


# --- measuring, every frame -------------------------------------------------------------------------

func _process(_delta: float) -> void:
	if rig == null:
		return
	for building in buildings:
		var half: Vector3 = building.size / 2
		var at: Vector3 = building.to_local(gear.global_position)
		var gap := Vector2(maxf(absf(at.x) - half.x, 0), maxf(absf(at.z) - half.z, 0)).length()
		worst_overlap = maxf(worst_overlap, gear.machine.radius - gap)
		var eye: Vector3 = building.to_local(rig.camera.global_position)
		if rig.mode == 0 and absf(eye.x) < half.x and absf(eye.z) < half.z and eye.y < building.size.y:
			camera_inside += 1
	if skeleton == null:
		return
	_track_contacts()
	var pose := PackedVector3Array()
	var step := PackedVector3Array()
	var moved := 0.0
	for bone in skeleton.get_bone_count():
		pose.append(skeleton.get_bone_global_pose(bone).origin)
		if _last_pose:
			step.append(pose[bone] - _last_pose[bone])
			moved += step[bone].length()
			if _last_step:
				var jerk: float = step[bone].distance_to(_last_step[bone]) / get_process_delta_time()
				if jerk > worst_jerk:
					worst_jerk = jerk
					worst_jerk_at = "%s, %s %.2f" % [skeleton.get_bone_name(bone), gear.pose.clip, gear.pose.clip_time]
	_last_pose = pose
	_last_step = step
	for side: String in ["L", "R"]:
		worst_knee = maxf(worst_knee, _wrong_knee(side))
	worst_piston = maxf(worst_piston, gear._clips.worst_piston())
	pose_changes.append([fposmod(gear.pose.walk_phase, 1.0), fposmod(gear.pose.idle_time, 4.0), moved])


## How far a knee is on the wrong side of the line from hip to ankle, seen along the foot.
func _wrong_knee(side: String) -> float:
	var hip := skeleton.get_bone_global_pose(skeleton.find_bone("thigh_" + side)).origin
	var knee := skeleton.get_bone_global_pose(skeleton.find_bone("shin_" + side)).origin
	var foot := skeleton.find_bone("foot_" + side)
	var ankle := skeleton.get_bone_global_pose(foot)
	var leg := (ankle.origin - hip).normalized()
	var out := (knee - hip) - leg * leg.dot(knee - hip)
	var ahead := (ankle.basis * skeleton.get_bone_global_rest(foot).basis.inverse()) * Vector3.BACK      # the model faces +Z
	return -out.dot(ahead) * (-1.0 if gear.machine.knee == "back" else 1.0)


## Metres per contact.
func max_slide() -> float:
	return MAX_SLIDE * strict


## Speeds go with size * tempo, but a step of the physics also covers `tempo` times more of the movement. With the usual tempo
## both cancel out, as with everything that falls: small and large machines change speed equally quickly. Never past MAX_JERK.
func max_jerk() -> float:
	return MAX_JERK * minf(size * tempo * tempo, 1.0)


## Measures the machine in use, from now on.
func measure_machine() -> void:
	skeleton = gear.find_children("*", "Skeleton3D", true, false)[0]
	_points.clear()
	_last_pose.clear()
	_last_step.clear()
	_find_sole_points()


## Two points under each foot: the back edge of the heel, and the sole below the toe hinge.
func _find_sole_points() -> void:
	for side in ["L", "R"]:
		var foot := skeleton.find_bone("foot_" + side)
		var toe := skeleton.find_bone("toe_" + side)
		var ankle := skeleton.get_bone_global_rest(foot).origin
		var hinge := skeleton.get_bone_global_rest(toe).origin
		var back := Vector3(ankle.x - hinge.x, 0, ankle.z - hinge.z).normalized()
		var heel_sole: Vector3 = Vector3(ankle.x, 0, ankle.z) + back * gear.machine.heel
		var toe_sole := Vector3(hinge.x, 0, hinge.z)
		_points.append({"bone": foot, "local": skeleton.get_bone_global_rest(foot).affine_inverse() * heel_sole, "path": [], "section": ""})
		_points.append({"bone": toe, "local": skeleton.get_bone_global_rest(toe).affine_inverse() * toe_sole, "path": [], "section": ""})


## Follows each point from touching the ground to leaving it, in world space and as drawn on screen.
func _track_contacts() -> void:
	var to_world: Transform3D = gear.get_global_transform_interpolated() * gear.global_transform.affine_inverse() * skeleton.global_transform
	for point: Dictionary in _points:
		var at: Vector3 = to_world * (skeleton.get_bone_global_pose(point.bone) * point.local)
		var down := at.y < CONTACT_HEIGHT * strict
		if point.path and (not down or section != point.section):
			var worst := 0.0
			for p: Vector2 in point.path:
				worst = maxf(worst, p.distance_to(point.path[0]))
			if point.path.size() > 6:
				slides.get_or_add(point.section, []).append(worst)
			point.path = []
		if down and section != "":
			point.section = section
			point.path.append(Vector2(at.x, at.z))


## Compares the movement in the frame where the clip starts again with the frames around it.
## Near 0 is a stall, well over 1 is a jump.
func _check_loop(clip: String, column: int) -> void:
	if skeleton == null:
		return
	var worst := 1.0
	var loops := 0
	for i in range(3, pose_changes.size() - 3):
		if pose_changes[i][column] < pose_changes[i - 1][column] - 0.4:
			loops += 1
			var around: float = (pose_changes[i - 2][2] + pose_changes[i - 1][2] + pose_changes[i + 1][2] + pose_changes[i + 2][2]) / 4
			var ratio: float = pose_changes[i][2] / around
			if absf(ratio - 1) > absf(worst - 1):
				worst = ratio
	check("%s loops seen" % clip, loops, 1, 99)
	check("%s movement at the loop point (1 = even)" % clip, worst, 0.8, 1.2)


func _top_of(part_name: String) -> float:
	var part: MeshInstance3D = gear.find_children(part_name, "MeshInstance3D", true, false)[0]
	var top := -INF
	for surface in part.mesh.get_surface_count():
		var arrays := part.mesh.surface_get_arrays(surface)
		for i in arrays[Mesh.ARRAY_VERTEX].size():
			var bind: int = arrays[Mesh.ARRAY_BONES][i * 4]
			var bone := skeleton.find_bone(part.skin.get_bind_name(bind))
			var pose := skeleton.get_bone_global_pose(bone) * part.skin.get_bind_pose(bind)
			top = maxf(top, (skeleton.global_transform * pose * arrays[Mesh.ARRAY_VERTEX][i]).y)
	return top


func _ground_speed() -> float:
	var v := gear.get_real_velocity()
	return Vector2(v.x, v.z).length()


func _heading_error(wanted: Vector3) -> float:
	return rad_to_deg(gear.forward().angle_to(wanted))


# --- keys, waiting, output ------------------------------------------------------------------------

func press(key: int) -> void:
	held[key] = true
	_send_key(key, true)


func release(key: int) -> void:
	held.erase(key)
	_send_key(key, false)


func tap(key: int) -> void:
	press(key)
	await seconds(0.1)
	release(key)
	await seconds(0.1)


func _send_key(key: int, down: bool) -> void:
	var event := InputEventKey.new()
	event.physical_keycode = key as Key
	event.pressed = down
	Input.parse_input_event(event)


func _physics_process(_delta: float) -> void:
	for key: int in held:         # Godot lets go of every key when the window loses focus
		if not Input.is_physical_key_pressed(key as Key):
			_send_key(key, true)


func mouse(pixels: float) -> void:
	var event := InputEventMouseMotion.new()
	event.relative = Vector2(pixels, 0)
	event.screen_relative = event.relative
	Input.parse_input_event(event)


func seconds(time: float) -> void:
	await get_tree().create_timer(time / tempo).timeout


func until(done: Callable, limit: float) -> float:
	var time := 0.0
	while not done.call():
		await get_tree().physics_frame
		time += get_physics_process_delta_time()
		if time > limit / minf(size * tempo, 1.0):
			line("FAIL  waited more than %.0f s" % limit)
			failures += 1
			break
	return time


func _asked(what: String) -> bool:
	return what in OS.get_cmdline_user_args()


func picture(file: String) -> void:
	await RenderingServer.frame_post_draw
	camera_view.get_texture().get_image().save_png(OUT + file + ".png")


func _save_frame() -> void:
	if not filming:
		return
	_frame += 1
	if _frame % 2 == 0:
		var image := get_viewport().get_texture().get_image()
		var path := OUT + "frames-" + test_name + "/%05d.jpg" % (_frame / 2)
		_jobs.append(WorkerThreadPool.add_task(func() -> void: image.save_jpg(path, 0.92)))


func _aim(camera: Camera3D, from: Vector3, to: Vector3, fov: float) -> void:
	camera.fov = fov
	camera.look_at_from_position(from, to)


func line(text: String) -> void:
	lines.append(text)
	print(text)


func report(what: String, value: float) -> void:
	line("      %s: %.3f" % [what, value])


func check(what: String, value: float, low: float, high: float) -> void:
	var good := value >= low and value <= high
	failures += int(not good)
	line("%s  %s: %.3f  (%.2f to %.2f)" % ["ok  " if good else "FAIL", what, value, low, high])
