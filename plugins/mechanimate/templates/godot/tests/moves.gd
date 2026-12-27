extends "res://tests/route.gd"
## Stops and turns, many times over. User arguments: "stops", "turns" or "changes" choose a
## part, "stops144" and "changes144" are shorter versions for a run at 144 fps; "film" plays a
## short show instead, with a second camera near the feet.

## Changing direction while walking: a quick answer matters more than perfect feet.
const MAX_SLIDE_TURNING := 0.25
const KEYS := {"W": KEY_W, "A": KEY_A, "S": KEY_S, "D": KEY_D}

var _feet_camera: Camera3D


func _init() -> void:
	for part in ["starts", "starts144", "taps", "taps144", "minds", "minds144", "stops", "stops144", "turns", "turns144", "arcs", "arcs144", "stills", "feel", "feel144", "changes", "changes144", "film"]:   # each part can run in its own window
		if _asked(part):
			test_name = part
	filming = false


func _route() -> void:
	if skeleton == null:
		line("These tests need a model.")
		return
	mouse(rig._free_yaw / rig.mouse_sensitivity)          # look along -Z
	await seconds(0.5)
	if _asked("film"):
		await _show()
		return
	if test_name.begins_with("stops"):
		await _stops("normal", false)
		await _stops("fast", true)
	elif test_name.begins_with("starts"):
		await _starts()
	elif test_name.begins_with("taps"):
		if test_name == "taps":
			_same_clips()
		await _taps()
	elif test_name.begins_with("minds"):
		await _starts_with_doubts()
	elif test_name.begins_with("turns"):
		await _turns()
	elif test_name.begins_with("feel"):
		await _feel()
	elif test_name == "stills":
		await _stills()
	elif test_name.begins_with("arcs"):
		await _arcs()
	else:
		await _changes_of_mind()
		if test_name == "changes":
			await _walls()
	print("%d failures" % failures)


## Godot can drop keys of the clips when it imports them, and then a foot jumps for one frame.
func _same_clips() -> void:
	var state := GLTFState.new()
	var document := GLTFDocument.new()
	document.append_from_file(ProjectSettings.globalize_path(gear.machine.path), state)
	var source := document.generate_scene(state, 24, true, false)
	var original: AnimationPlayer = source.find_children("*", "AnimationPlayer", true, false)[0]
	var imported: AnimationPlayer = gear.find_children("*", "AnimationPlayer", true, false)[0]
	var worst_angle := 0.0
	var compared := 0
	for clip: String in original.get_animation_list():
		var a := original.get_animation(clip)
		var b := imported.get_animation(clip)
		for track in a.get_track_count():
			var same := b.find_track(a.track_get_path(track), Animation.TYPE_ROTATION_3D)
			if a.track_get_type(track) != Animation.TYPE_ROTATION_3D or same < 0:
				continue
			for key in a.track_get_key_count(track):
				var now := b.rotation_track_interpolate(same, a.track_get_key_time(track, key))
				worst_angle = maxf(worst_angle, rad_to_deg(now.angle_to(a.track_get_key_value(track, key))))
				compared += 1
	source.free()
	check("Rotations compared with the GLB", compared, 1000, INF)
	check("Largest difference between an imported clip and the GLB, degrees", worst_angle, 0, 0.1)


func start_again() -> void:
	for key: int in held.keys():
		release(key)
	section = ""
	await tap(KEY_R)
	await seconds(0.3)
	worst_jerk = 0.0


func standing() -> bool:
	return gear.action == gear.Action.WALK and gear.speed == 0.0 and gear.pose.walk_weight == 0.0


func walking() -> bool:
	return gear.action in [gear.Action.WALK, gear.Action.START] and gear.speed > 0.5 * size


func worst(key: String) -> float:
	return slides.get(key, [0.0]).max()


# --- stops ----------------------------------------------------------------------------------------

func _stops(label: String, fast: bool) -> void:
	var times := []
	var distances := []
	var used := {}
	var jerk := 0.0
	for i in range(0, 10, 2 if test_name.ends_with("144") else 1):   # points of the walk cycle
		await start_again()
		if fast:
			press(KEY_SHIFT)
		press(KEY_W)
		await seconds((4.0 if fast else 3.0) + i * (0.145 if fast else 0.23))
		worst_jerk = 0.0
		section = "stop " + label
		var from: Vector3 = gear.position
		release(KEY_W)
		var time := await until(func() -> bool: return gear.speed == 0.0, 9)
		times.append(time)
		distances.append(from.distance_to(gear.position))
		used[gear.pose.clip] = true
		await until(standing, 3)
		await seconds(0.3)
		section = ""
		jerk = maxf(jerk, worst_jerk)
	times.sort()
	distances.sort()
	line("      Stop from %s: %.2f s typical, %.2f to %.2f; %.1f m typical, %.1f to %.1f; clips %s" % [
		label, middle(times), times[0], times[-1], middle(distances), distances[0], distances[-1], used.keys()])
	check("Foot sliding, stop from %s, worst of %d contacts, m" % [label, slides["stop " + label].size()], worst("stop " + label), 0, max_slide())
	check("Largest change of speed of a bone in one frame, m/s", jerk, 0, max_jerk())


func middle(sorted: Array) -> float:
	return (sorted[(sorted.size() - 1) / 2] + sorted[sorted.size() / 2]) / 2.0


# --- starts ---------------------------------------------------------------------------------------

func head() -> Vector3:
	return gear.get_global_transform_interpolated() * gear.global_transform.affine_inverse() * skeleton.global_transform * skeleton.get_bone_global_pose(skeleton.find_bone("head")).origin


func verdict(label: String, most := max_slide()) -> void:
	check("Foot sliding, %s, m" % label, worst(label), 0, most)
	check("Largest change of speed of a bone in one frame (%s), m/s" % worst_jerk_at, worst_jerk, 0, max_jerk())


func _starts() -> void:
	for obstacle in ["Buildings", "Containers", "Lamps"]:  # this is about the start, not about running into things
		main.get_node(obstacle).queue_free()
	buildings.clear()
	# angle, fast, share of the speed (0: keys)
	for start: Array in [[0.0, false, 0.0], [0.0, false, 0.0], [0.0, true, 0.0], [0.0, true, 0.0], [10.0, false, 0.0],
			[-25.0, false, 0.0], [45.0, false, 0.0], [-45.0, true, 0.0], [0.0, false, 0.5], [0.0, false, 0.25], [30.0, false, 0.5]]:
		await start_again()
		mouse(-deg_to_rad(start[0]) / rig.mouse_sensitivity)
		await seconds(0.6)
		var wanted := Vector3.FORWARD.rotated(Vector3.UP, deg_to_rad(start[0]))
		var label := "start %.0f %s" % [start[0], "fast" if start[1] else "%.2f" % start[2] if start[2] else "normal"]
		var full: float = gear.fast_speed if start[1] else gear.walk_speed * (start[2] if start[2] else 1.0)
		worst_jerk = 0.0
		section = label
		var from := head()
		if start[1]:
			press(KEY_SHIFT)
		if start[2]:
			Input.action_press("move_forward", 0.2 + 0.8 * start[2])      # past the dead zone
		else:
			press(KEY_W)
		var first := await until(func() -> bool: return head().distance_to(from) > 0.05 * size, 2)
		var clip: String = gear.pose.clip
		var time := first + await until(func() -> bool: return gear.speed >= full * 0.97, 12)
		await seconds(1.6)
		section = ""
		line("      %s, %s: head moves after %.2f s, full speed after %.2f s" % [label, clip, first, time])
		check("Heading error, degrees", _heading_error(wanted), 0, 3)
		verdict(label)
		Input.action_release("move_forward")
		mouse(deg_to_rad(start[0]) / rig.mouse_sensitivity)


func _taps() -> void:
	for time: float in [0.2, 0.5, 0.65, 0.8, 1.1, 1.3, 1.5, 1.8]:
		for fast: bool in [false, true]:
			if fast and time in [0.2, 0.65, 1.3, 1.8]:
				continue
			await start_again()
			var label := "tap %.2f s%s" % [time, " fast" if fast else ""]
			worst_jerk = 0.0
			section = label
			if fast:
				press(KEY_SHIFT)
			press(KEY_W)
			await seconds(time)
			release(KEY_W)
			var after := await until(func() -> bool: return gear.speed == 0.0 and gear.action != gear.Action.START, 9)
			await until(standing, 4)
			await seconds(0.3)
			section = ""
			line("      %s: %.1f m in all, stands %.2f s after letting go" % [label, gear.position.length(), after])
			verdict(label)


## Another order in the middle of a start.
func _starts_with_doubts() -> void:
	for obstacle in ["Containers", "Lamps"]:               # they stand in the way of the arcs
		main.get_node(obstacle).queue_free()
	for time: float in [0.2, 0.5, 0.7, 1.0, 1.4]:
		for change: Array in [["A", Vector3.LEFT], ["S", Vector3.BACK], ["", Vector3.FORWARD]]:
			await start_again()
			var label: String = "start, after %.1f s %s" % [time, change[0] if change[0] else "let go 0.3 s"]
			worst_jerk = 0.0
			section = label
			press(KEY_W)
			await seconds(time)
			release(KEY_W)
			if change[0] == "":
				await seconds(0.3)
			press(KEYS[change[0]] if change[0] else KEY_W)
			var after := await until(func() -> bool: return walking() and _heading_error(change[1]) < 6.0, 9)
			await seconds(1.0)
			section = ""
			line("      %s: walks that way after %.2f s, feet slide %.2f m" % [label, after, worst(label)])
			check("Largest change of speed of a bone in one frame (%s), m/s" % worst_jerk_at, worst_jerk, 0, max_jerk())
			check("Foot sliding, %s, m" % label, worst(label), 0, MAX_SLIDE_TURNING * strict if change[0] else max_slide())
	# Next to a wall, facing it.
	for gap: float in [0.05, 1.0, 3.0, 4.5, 5.5]:
		await start_again()
		gear.global_transform = Transform3D(Basis(Vector3.UP, -PI / 2), Vector3(20.0 - gear.machine.radius - gap * size, 0, -26))
		gear.reset_physics_interpolation()
		await seconds(0.3)
		worst_jerk = 0.0
		var label := "start %.2f m from a wall" % (gap * size)
		section = label
		press(KEY_D)
		await seconds(4.0)
		var legs := pose_changes[-1][2] as float
		release(KEY_D)
		await until(standing, 5)
		section = ""
		line("      %s: ends %.2f m from it, speed %.1f m/s, bones move %.3f m per frame, feet slide %.2f m" % [
			label, 20.0 - gear.machine.radius - gear.position.x, gear.speed, legs, worst(label)])
		check("Largest change of speed of a bone in one frame (%s), m/s" % worst_jerk_at, worst_jerk, 0, max_jerk())
	check("Body inside a building, m", worst_overlap, -INF, 0.05)


# --- turns ----------------------------------------------------------------------------------------

func _turns() -> void:
	for turn: Array in [["D", -90], ["A", 90], ["S", 180], ["WD", -45], ["WA", 45], ["SD", -135], ["SA", 135]]:
		if test_name == "turns" or absf(turn[1]) > 90:
			await _one_turn(turn[0], turn[1], 0.0)
	# Any angle, as with a stick: turn the camera first.
	for angle: float in [60.0, 75.0, 110.0, 160.0, -120.0, -178.0]:
		await _one_turn("W", angle, angle)


## A new direction while walking: from several points of the cycle, and changing sides halfway.
func _arcs() -> void:
	var short := test_name.ends_with("144")
	buildings.clear()                                      # room for all of them
	for obstacle in ["Buildings", "Containers", "Lamps"]:
		main.get_node(obstacle).queue_free()
	for arc: Array in [[45, "WD", false], [90, "D", false], [135, "SD", false], [180, "S", false], [90, "D", true], [180, "S", true]]:
		var label := "arc %d%s" % [arc[0], " fast" if arc[2] else ""]
		var times := []
		var widths := []
		var jerk := 0.0
		for i in range(0, 6, 3 if short else 1):
			await start_again()
			if arc[2]:
				press(KEY_SHIFT)
			press(KEY_W)
			await seconds((4.0 if arc[2] else 3.0) + i * (0.24 if arc[2] else 0.38))
			worst_jerk = 0.0
			section = label
			release(KEY_W)
			for key: String in arc[1]:
				press(KEYS[key])
			var from: Vector3 = gear.position
			var wanted := Vector3.FORWARD.rotated(Vector3.UP, -deg_to_rad(arc[0]))
			times.append(await until(func() -> bool: return _heading_error(wanted) < 6.0, 9))
			widths.append(absf(gear.position.x - from.x))
			await seconds(1.5)
			check("Heading error, degrees", _heading_error(wanted), 0, 3)
			for key: String in arc[1]:                     # and a stop just after it
				release(KEYS[key])
			await until(standing, 9)
			section = ""
			jerk = maxf(jerk, worst_jerk)
		times.sort()
		widths.sort()
		line("      %s: %.2f s typical, %.2f to %.2f; %.1f m to the side" % [label, middle(times), times[0], times[-1], middle(widths)])
		check("Foot sliding, %s, worst of %d contacts, m" % [label, slides[label].size()], worst(label), 0, MAX_SLIDE_TURNING * strict)
		check("Largest change of speed of a bone in one frame (%s), m/s" % worst_jerk_at, jerk, 0, max_jerk())
	await start_again()                                    # slowly, and the camera turning all the time
	worst_jerk = 0.0
	section = "arc slow"
	Input.action_press("move_forward", 0.4)
	await seconds(4.0)
	mouse(-deg_to_rad(90) / rig.mouse_sensitivity)
	var slow := await until(func() -> bool: return _heading_error(Vector3.LEFT) < 6.0, 12)
	line("      90 degrees with the stick at a quarter: %.2f s" % slow)
	for i in 300:
		mouse(3.0)
		await get_tree().physics_frame
	Input.action_release("move_forward")
	await until(standing, 9)
	section = ""
	verdict("arc slow")
	for wait: float in [0.4, 0.9, 1.4]:                    # zigzag, and letting go in the middle
		for next: String in ["A", ""]:
			await start_again()
			press(KEY_W)
			await seconds(3.0)
			worst_jerk = 0.0
			var label := "arc, after %.1f s %s" % [wait, next if next else "let go"]
			section = label
			release(KEY_W)
			press(KEY_D)
			await seconds(wait)
			release(KEY_D)
			if next:
				press(KEYS[next])
				await seconds(4.0)
				release(KEYS[next])
			await until(standing, 9)
			section = ""
			verdict(label, MAX_SLIDE_TURNING * strict)


func _one_turn(keys: String, angle: float, camera: float) -> void:
	await start_again()
	mouse(-deg_to_rad(camera) / rig.mouse_sensitivity)
	await seconds(0.6)
	var label := "turn %d" % angle
	var wanted := Vector3.FORWARD.rotated(Vector3.UP, deg_to_rad(angle))
	worst_jerk = 0.0
	section = label
	for key in keys:
		press(KEYS[key])
	var from := head()
	var first := await until(func() -> bool: return head().distance_to(from) > 0.05 * size, 2)
	var clip: String = gear.pose.clip
	var time := first + await until(func() -> bool: return _heading_error(wanted) < 6.0, 9)
	var walks := time + await until(func() -> bool: return gear.speed > size, 9)
	await until(func() -> bool: return gear.action == gear.Action.WALK, 9)
	await seconds(1.5)
	section = ""
	line("      %4d degrees, %s: head moves after %.2f s, faces it in %.2f s, walks in %.2f s" % [angle, clip, first, time, walks])
	check("Heading error after it, degrees", _heading_error(wanted), 0, 3)
	verdict(label)
	for key in keys:
		release(KEYS[key])
	await until(standing, 9)
	mouse(deg_to_rad(camera) / rig.mouse_sensitivity)


# --- new orders during a clip ---------------------------------------------------------------------

func _changes_of_mind() -> void:
	for wait: float in [0.1, 0.4, 0.8, 1.2]:
		await start_again()
		press(KEY_W)
		await seconds(3.0)
		release(KEY_W)
		await until(func() -> bool: return gear.action == gear.Action.STOP, 3)
		await until(func() -> bool: return gear.pose.clip_time >= wait + 0.0, 3)
		var slowest := [gear.speed]
		worst_jerk = 0.0
		section = "again %.1f" % wait
		press(KEY_W)
		var time := await until(func() -> bool:
			slowest[0] = minf(slowest[0], gear.speed)
			return walking(), 5)
		await seconds(1.5)
		section = ""
		line("      Forward again at %.1f s of a stop: walks after %.2f s, slowest %.1f m/s, feet slide %.2f m, bone %.1f m/s" % [
			wait, time, slowest[0], worst("again %.1f" % wait), worst_jerk])
		check("Foot sliding, again %.1f, m" % wait, worst("again %.1f" % wait), 0, max_slide())
		check("Largest change of speed of a bone in one frame (%s), m/s" % worst_jerk_at, worst_jerk, 0, max_jerk())
	buildings.clear()
	for obstacle in ["Buildings", "Containers", "Lamps"]:
		main.get_node(obstacle).queue_free()
	var changes := []                                      # every pair of directions, at many moments of the turn
	for pair: String in ["SA", "SD", "SW", "DA", "DS", "DW"]:
		for i in range(3, 24, 2):
			changes.append([pair[0], pair[1], i / 10.0])
	for change: Array in changes:
		await start_again()
		press(KEYS[change[0]])
		await seconds(change[2])
		worst_jerk = 0.0
		var label := "change %s%s%.1f" % change
		section = label
		release(KEYS[change[0]])
		press(KEYS[change[1]])
		var wanted: Vector3 = {"W": Vector3.FORWARD, "A": Vector3.LEFT, "D": Vector3.RIGHT, "S": Vector3.BACK}[change[1]]
		var time := await until(func() -> bool: return walking() and _heading_error(wanted) < 6.0, 9)
		section = ""
		line("      Turning to %s, then %s after %.1f s: walks that way after %.2f s, feet slide %.2f m, bone %.1f m/s" % (change + [time, worst(label), worst_jerk]))
		check("Foot sliding, %s, m" % label, worst(label), 0, MAX_SLIDE_TURNING * strict)
		check("Largest change of speed of a bone in one frame (%s), m/s" % worst_jerk_at, worst_jerk, 0, max_jerk())
	# Reset in the middle of a clip.
	press(KEY_S)
	await seconds(0.8)
	await start_again()
	check("Distance to the start after R during a clip, m", gear.position.length(), 0, 0.01)


# --- walls ----------------------------------------------------------------------------------------

func _walls() -> void:
	for x_wait: float in [0.0, 0.5, 1.0, 1.5]:           # let go at several distances from TallRight
		await start_again()
		press(KEY_W)
		await until(func() -> bool: return gear.position.z < -22.0, 9)
		press(KEY_D)
		release(KEY_W)
		await until(func() -> bool: return _heading_error(Vector3.RIGHT) < 8.0, 6)
		await seconds(x_wait)
		section = "wall"
		release(KEY_D)
		await until(standing, 8)
		await seconds(0.2)
		section = ""
		line("      Let go %.1f s later: %.2f m from the wall" % [x_wait, 20.0 - gear.machine.radius - gear.position.x])
	press(KEY_D)                                          # up against it, then turns there
	await seconds(4.0)
	release(KEY_D)
	await until(standing, 4)
	section = "turn at wall"
	press(KEY_A)
	await seconds(0.2)
	await until(func() -> bool: return gear.action == gear.Action.WALK, 6)
	section = ""
	check("Foot sliding, turn against a wall, m", worst("turn at wall"), 0, max_slide())
	report("Foot sliding, stops at a wall, m (plain braking, no target)", worst("wall"))
	check("Body inside a building, m", worst_overlap, -INF, 0.05)


# --- how quickly it answers -------------------------------------------------------------------------

## From the key to facing the new way within 10 degrees with 80 % of the speed asked for.
func _feel() -> void:
	buildings.clear()
	for obstacle in ["Buildings", "Containers", "Lamps"]:
		main.get_node(obstacle).queue_free()
	var left := leg_hulls("L")
	var right := leg_hulls("R")
	for order: Array in [["start", "", "W", 0.0], ["stand to S", "", "S", 180.0], ["W to D", "W", "D", -90.0], ["W to S", "W", "S", 180.0], ["stop", "W", "", 0.0]]:
		for fast: bool in [false, true]:
			var full: float = gear.fast_speed if fast else gear.walk_speed
			var times := []
			var reactions := []
			var sides := []
			var tries := 1 if order[1] == "" else (3 if test_name.ends_with("144") else 8)
			var label: String = "feel, %s%s" % [order[0], ", fast" if fast else ""]
			var jerk := 0.0
			var room := [INF]
			for i in tries:                                # different moments of the step
				await start_again()
				if fast:
					press(KEY_SHIFT)
				if order[1]:
					press(KEYS[order[1]])
					await until(func() -> bool: return gear.speed > full * 0.97, 9)
					await seconds(0.3 + i * gear.cycle_metres / full / tries)
				worst_jerk = 0.0
				section = label
				var from: Transform3D = gear.global_transform
				var before: float = gear.speed
				var head_before := head()
				if order[1]:
					release(KEYS[order[1]])
				if order[2]:
					press(KEYS[order[2]])
				var wanted := Vector3.FORWARD.rotated(Vector3.UP, deg_to_rad(order[3]))
				var seen := [INF]
				var clock := [0.0]
				var side := [0.0]
				var frame := [0]
				await until(func() -> bool:
					var turned := rad_to_deg((-from.basis.z).angle_to(gear.forward()))
					frame[0] += 1
					if order[1] and order[2] and frame[0] % 4 == 0:
						room[0] = minf(room[0], room_between(left, right))
					if seen[0] == INF and (turned > 1.0 or absf(gear.speed - before) > 0.25 * size or (before == 0.0 and head().distance_to(head_before) > 0.05 * size)):
						seen[0] = clock[0]
					clock[0] += get_physics_process_delta_time()
					side[0] = maxf(side[0], absf(gear.position.x - from.origin.x))
					if order[2] == "":
						return gear.speed == 0.0
					return _heading_error(wanted) < 10.0 and gear.speed > full * 0.8, 12)
				times.append(clock[0])
				reactions.append(seen[0])
				sides.append(side[0])
				await seconds(1.2)
				if order[2]:
					check("Heading error, degrees", _heading_error(wanted), 0, 3)
					release(KEYS[order[2]])
				await until(standing, 9)
				section = ""
				jerk = maxf(jerk, worst_jerk)
			times.sort()
			sides.sort()
			line("      %s: %.2f s typical, %.2f worst; first reaction %.2f s at worst; %.1f m to the side" % [label, middle(times), times[-1], reactions.max(), middle(sides)])
			if room[0] < INF:                              # the outlines are a little larger than the parts
				check("Room between the lower legs, %s, m" % label, room[0], -0.05 * strict, INF)
			check("Foot sliding, %s, m" % label, worst(label), 0, MAX_SLIDE_TURNING * strict if order[1] and order[2] else max_slide())
			check("Largest change of speed of a bone in one frame (%s), m/s" % worst_jerk_at, jerk, 0, max_jerk())


# --- close-up pictures ------------------------------------------------------------------------------

## The outermost points of the shins, feet and toes, as seen from their bones: bone -> points.
func leg_hulls(side: String) -> Dictionary:
	var hulls := {}
	for part: MeshInstance3D in gear.find_children("*", "MeshInstance3D", true, false):
		for surface in part.mesh.get_surface_count():
			var arrays := part.mesh.surface_get_arrays(surface)
			var bind: int = arrays[Mesh.ARRAY_BONES][0]
			var bone := skeleton.find_bone(part.skin.get_bind_name(bind))
			if skeleton.get_bone_name(bone) in ["shin_" + side, "foot_" + side, "toe_" + side]:
				var points: PackedVector3Array = hulls.get_or_add(bone, PackedVector3Array())
				for point: Vector3 in arrays[Mesh.ARRAY_VERTEX]:
					points.append(part.skin.get_bind_pose(bind) * point)
				hulls[bone] = points
	for bone: int in hulls:
		var outer := {}
		for i in 200:                                       # directions spread over a ball
			var y := 1.0 - 2.0 * (i + 0.5) / 200
			var way := Vector3(cos(i * 2.4) * sqrt(1 - y * y), y, sin(i * 2.4) * sqrt(1 - y * y))
			var best: Vector3 = hulls[bone][0]
			for point: Vector3 in hulls[bone]:
				if point.dot(way) > best.dot(way):
					best = point
			outer[best] = true
		hulls[bone] = PackedVector3Array(outer.keys())
	return hulls


## Room between both lower legs, in metres. Above 0 they surely do not touch; below, their outlines
## overlap seen from every side that was tried, which is not yet a contact of the real parts.
func room_between(left: Dictionary, right: Dictionary) -> float:
	var room := INF
	for a: int in left:
		var pa := skeleton.get_bone_global_pose(a) * (left[a] as PackedVector3Array)
		for b: int in right:
			var pb := skeleton.get_bone_global_pose(b) * (right[b] as PackedVector3Array)
			var best := -INF
			for i in 37:
				var axis := Vector3.UP if i == 36 else Vector3.RIGHT.rotated(Vector3.UP, i * PI / 36)
				var low := [INF, INF]
				var high := [-INF, -INF]
				for point in pa:
					low[0] = minf(low[0], point.dot(axis))
					high[0] = maxf(high[0], point.dot(axis))
				for point in pb:
					low[1] = minf(low[1], point.dot(axis))
					high[1] = maxf(high[1], point.dot(axis))
				best = maxf(best, maxf(low[0] - high[1], low[1] - high[0]))
			room = minf(room, best)
	return room


func _stills() -> void:
	for obstacle in ["Containers", "Lamps", "People"]:
		main.get_node(obstacle).queue_free()
	main.get_node("Hud").visible = false
	var eye := Camera3D.new()
	eye.far = 900
	eye.physics_interpolation_mode = Node.PHYSICS_INTERPOLATION_MODE_OFF
	var view := SubViewport.new()                          # apart: the keys follow the camera of the window
	view.size = Vector2i(960, 720)
	view.msaa_3d = Viewport.MSAA_4X
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(view)
	view.add_child(eye)
	view.world_3d = get_viewport().find_world_3d()
	camera_view = view
	eye.set_orthogonal(23 * bulk, 0.3, 900)
	_aim(eye, Vector3(0, 9.5, -60) * bulk, Vector3(0, 9.5, 0) * bulk, 9)
	await seconds(1.0)
	await picture("flat-front")
	_aim(eye, Vector3(0, 9.5, 25) * bulk, Vector3(0, 9.5, 0) * bulk, 9)
	await seconds(0.3)
	await picture("flat-back")
	eye.projection = Camera3D.PROJECTION_PERSPECTIVE
	var moved := 0.0
	pose_changes.clear()
	await seconds(4.0)
	for change: Array in pose_changes:
		moved += change[2] / pose_changes.size() / skeleton.get_bone_count()
	report("Idle, average movement of a bone per frame, mm", moved * 1000)
	_aim(eye, Vector3(5, 13, 13) * bulk, Vector3(0, 11.5, 0) * bulk, 40)
	await picture("back")
	await tap(KEY_V)
	await picture("back-hidden")
	await tap(KEY_V)
	var left := leg_hulls("L")
	var right := leg_hulls("R")
	# Close to the feet, moving with them. The numbers say how near the feet pass.
	for run: Array in [["walk", "W", ""], ["fast", "WF", ""], ["arc", "W", "A"], ["arc-fast", "WF", "S"], ["turn", "S", ""], ["about", "W", "S"], ["about-fast", "WF", "S"]]:
		await start_again()
		var every := 12 if run[0].begins_with("about") else 21
		for key in run[1]:
			press(KEY_SHIFT if key == "F" else KEYS[key])
		await seconds(0.7 if run[0] == "turn" else 4.0)
		if run[2]:
			release(KEY_W)
			press(KEYS[run[2]])
			if every == 21:                              # an about-turn is seen from the key on
				await seconds(0.6)
		var closest := INF
		for frame in 210:
			await get_tree().process_frame
			var at := gear.get_global_transform_interpolated().origin
			var side: Vector3 = gear.global_basis.x
			_aim(eye, at + (side * 11 + gear.forward() * 7 + Vector3.UP * 3.5) * bulk, at + Vector3.UP * 3.2 * bulk, 50)
			if frame % 4 == 0:
				closest = minf(closest, room_between(left, right))
			if frame % every == 0:
				await picture("%s-%d" % [run[0], frame / every])
		report("%s: least room between the lower legs, m" % run[0], closest)
		report("%s: height of the body over the ground, m" % run[0], gear.position.y)


# --- the film -------------------------------------------------------------------------------------

func _show() -> void:
	for hides_the_feet in ["Containers", "Lamps"]:
		main.get_node(hides_the_feet).queue_free()
	var inset := SubViewportContainer.new()
	inset.stretch = true
	inset.size = Vector2(620, 349)
	inset.position = Vector2(1600 - 636, 900 - 365)
	var view := SubViewport.new()
	view.msaa_3d = Viewport.MSAA_4X
	_feet_camera = Camera3D.new()
	_feet_camera.fov = 55
	view.add_child(_feet_camera)
	inset.add_child(view)
	main.get_node("Hud").add_child(inset)
	view.world_3d = get_viewport().find_world_3d()
	await tap(KEY_F1)
	filming = true
	await seconds(0.4)
	for part: Array in [["W", 0.4], ["", 1.2], ["W", 1.1], ["", 2.2], ["A", 3.8], ["", 2.4], ["SA", 3.0], ["", 2.4],
			["W", 4.4], ["", 2.4], ["WF", 3.0], ["", 2.4],
			["R", 0.4], ["W", 3.0], ["S", 3.4], ["W", 3.2], ["D", 2.4], ["W", 2.4], ["", 2.0],
			["R", 0.4], ["WF", 3.2], ["SF", 3.4], ["WF", 3.4], ["", 2.4]]:
		if part[0] == "R":
			await tap(KEY_R)
			await seconds(part[1])
			continue
		for key in part[0]:
			press(KEY_SHIFT if key == "F" else KEYS[key])
		await seconds(part[1])
		if part[0] != "":
			for key in part[0]:
				release(KEY_SHIFT if key == "F" else KEYS[key])
	filming = false


func _process(delta: float) -> void:
	super(delta)
	if _feet_camera:
		var at: Vector3 = gear.get_global_transform_interpolated().origin
		_feet_camera.look_at_from_position(at + Vector3(9, 3.4, 17) * bulk, at + Vector3(0, 1.2, 0) * bulk)
