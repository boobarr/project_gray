extends Node
## Non-invasive, input-only Sign-Off Playbook Driver & Read-Only Telemetry Observer.
##
## Anti-loophole contract:
## - Deletes itself immediately on frame 0 unless PGRAY_SIGNOFF_CONFIG is set (and never runs in release builds).
## - ONLY injects real Godot InputEvents via Input.parse_input_event() and reads scene-tree / viewport state.
## - NEVER disables NPCs, AI, physics, shaders, or UI, and NEVER mutates game nodes directly.

var _active := false
var _frames_dir := ""
var _telemetry_path := ""
var _target_frames := 0
var _fps := 30.0
var _frame := 0
var _elapsed := 0.0
var _cursor := Vector2(640.0, 360.0)

var _scheduled_events: Array[Dictionary] = []
var _active_drags: Array[Dictionary] = []
var _snapshots: Array[Dictionary] = []
var _dispatched_count := 0
var _startup_audit: Dictionary = {}
var _final_audit: Dictionary = {}
var _snapshot_index := 0


func _ready() -> void:
	if not OS.is_debug_build():
		queue_free()
		return
	var cfg_path := OS.get_environment("PGRAY_SIGNOFF_CONFIG")
	if cfg_path.is_empty() or not FileAccess.file_exists(cfg_path):
		queue_free()
		return

	var raw := FileAccess.get_file_as_string(cfg_path)
	var parsed: Variant = JSON.parse_string(raw)
	if typeof(parsed) != TYPE_DICTIONARY:
		push_error("SignoffDriver: invalid JSON config at " + cfg_path)
		queue_free()
		return

	var cfg: Dictionary = parsed
	_frames_dir = str(cfg.get("frames_dir", ""))
	_telemetry_path = str(cfg.get("telemetry_path", ""))
	_target_frames = int(cfg.get("target_frames", 240))
	_fps = maxf(1.0, float(cfg.get("fps", 30.0)))
	var duration_sec := float(_target_frames) / _fps

	# Schedule automatic evenly-spaced verification snapshots across the full run
	var auto_count := int(cfg.get("auto_snapshots", 6))
	if auto_count >= 2:
		var start_t := 0.25
		var end_t := maxf(start_t + 0.5, duration_sec - 0.25)
		for i in range(auto_count):
			var frac := float(i) / float(auto_count - 1)
			var t := lerpf(start_t, end_t, frac)
			_scheduled_events.append({
				"t": t,
				"type": "snapshot",
				"tag": "auto_%02d" % (i + 1),
				"done": false,
			})

	# Load playbook pure-input actions
	var actions: Array = cfg.get("actions", [])
	for act_v in actions:
		if typeof(act_v) != TYPE_DICTIONARY:
			continue
		var act: Dictionary = act_v.duplicate(true)
		act["done"] = false
		_scheduled_events.append(act)

	_active = true
	set_process(true)


func _process(delta: float) -> void:
	if not _active:
		return

	_frame += 1
	_elapsed += delta

	# Record clean read-only startup audit on frame 2 once _ready() across main_scene has settled
	if _frame == 2 and _startup_audit.is_empty():
		_startup_audit = _collect_scene_audit("startup")
		_flush_telemetry()

	# Process scheduled playbook actions and auto snapshots
	for ev in _scheduled_events:
		if ev.get("done", false):
			continue
		if _elapsed >= float(ev.get("t", 0.0)):
			ev["done"] = true
			_execute_action(ev)

	# Advance any active continuous drags smoothly per frame
	_step_active_drags()

	# Flush final telemetry right before --quit-after exits
	if _target_frames > 4 and _frame == _target_frames - 2:
		_flush_telemetry()


func _exit_tree() -> void:
	if _active:
		_flush_telemetry()


func _execute_action(act: Dictionary) -> void:
	var kind := str(act.get("type", ""))
	match kind:
		"mouse_move":
			var target := Vector2(float(act.get("x", _cursor.x)), float(act.get("y", _cursor.y)))
			_dispatch_mouse_motion(target, 0)
		"mouse_click":
			var pos := Vector2(float(act.get("x", _cursor.x)), float(act.get("y", _cursor.y)))
			var btn := _parse_mouse_button(str(act.get("button", "left")))
			var hold := maxf(0.05, float(act.get("hold", 0.1)))
			_dispatch_mouse_motion(pos, 0)
			_dispatch_mouse_button(pos, btn, true)
			_scheduled_events.append({
				"t": _elapsed + hold,
				"type": "_mouse_release",
				"x": pos.x,
				"y": pos.y,
				"button_id": btn,
				"done": false,
			})
		"_mouse_release":
			var rpos := Vector2(float(act.get("x", _cursor.x)), float(act.get("y", _cursor.y)))
			_dispatch_mouse_button(rpos, int(act.get("button_id", MOUSE_BUTTON_LEFT)), false)
		"mouse_drag":
			var from_arr: Array = act.get("from", [_cursor.x, _cursor.y])
			var to_arr: Array = act.get("to", [_cursor.x + 120.0, _cursor.y])
			var from_pos := Vector2(float(from_arr[0]), float(from_arr[1]))
			var to_pos := Vector2(float(to_arr[0]), float(to_arr[1]))
			var btn := _parse_mouse_button(str(act.get("button", "right")))
			var dur := maxf(0.1, float(act.get("duration", 0.8)))
			_dispatch_mouse_motion(from_pos, 0)
			_dispatch_mouse_button(from_pos, btn, true)
			_active_drags.append({
				"start_t": _elapsed,
				"duration": dur,
				"from": from_pos,
				"to": to_pos,
				"button": btn,
				"mask": _button_to_mask(btn),
			})
		"mouse_wheel":
			var wpos := Vector2(float(act.get("x", _cursor.x)), float(act.get("y", _cursor.y)))
			var dir := str(act.get("dir", "up")).to_lower()
			var btn := MOUSE_BUTTON_WHEEL_UP if dir == "up" else MOUSE_BUTTON_WHEEL_DOWN
			var steps := maxi(1, int(act.get("steps", 1)))
			var interval := maxf(0.04, float(act.get("interval", 0.1)))
			_dispatch_mouse_motion(wpos, 0)
			for i in range(steps):
				if i == 0:
					_dispatch_mouse_button(wpos, btn, true)
					_dispatch_mouse_button(wpos, btn, false)
				else:
					_scheduled_events.append({
						"t": _elapsed + interval * float(i),
						"type": "_wheel_pulse",
						"x": wpos.x,
						"y": wpos.y,
						"button_id": btn,
						"done": false,
					})
		"_wheel_pulse":
			var wp := Vector2(float(act.get("x", _cursor.x)), float(act.get("y", _cursor.y)))
			var wb := int(act.get("button_id", MOUSE_BUTTON_WHEEL_UP))
			_dispatch_mouse_button(wp, wb, true)
			_dispatch_mouse_button(wp, wb, false)
		"key_tap", "key_hold":
			var key_name := str(act.get("key", ""))
			var kc := OS.find_keycode_from_string(key_name)
			if kc != KEY_NONE:
				var hold := maxf(0.05, float(act.get("hold", 0.12)))
				_dispatch_key(kc, true)
				_scheduled_events.append({
					"t": _elapsed + hold,
					"type": "_key_release",
					"keycode": kc,
					"done": false,
				})
		"_key_release":
			_dispatch_key(int(act.get("keycode", KEY_NONE)), false)
		"snapshot":
			var tag := str(act.get("tag", "snap"))
			_capture_snapshot_async(tag, _elapsed, _frame)


func _step_active_drags() -> void:
	if _active_drags.is_empty():
		return
	var remaining: Array[Dictionary] = []
	for d in _active_drags:
		var prog := clampf((_elapsed - float(d["start_t"])) / float(d["duration"]), 0.0, 1.0)
		var pos: Vector2 = (d["from"] as Vector2).lerp(d["to"] as Vector2, prog)
		_dispatch_mouse_motion(pos, int(d["mask"]))
		if prog >= 1.0:
			_dispatch_mouse_button(pos, int(d["button"]), false)
		else:
			remaining.append(d)
	_active_drags = remaining


func _dispatch_mouse_motion(pos: Vector2, mask: int) -> void:
	var ev := InputEventMouseMotion.new()
	ev.position = pos
	ev.global_position = pos
	ev.relative = pos - _cursor
	ev.button_mask = mask as MouseButtonMask
	_cursor = pos
	Input.parse_input_event(ev)
	_dispatched_count += 1


func _dispatch_mouse_button(pos: Vector2, btn: int, pressed: bool) -> void:
	var ev := InputEventMouseButton.new()
	ev.position = pos
	ev.global_position = pos
	ev.button_index = btn as MouseButton
	ev.pressed = pressed
	ev.button_mask = (_button_to_mask(btn) if pressed else 0) as MouseButtonMask
	_cursor = pos
	Input.parse_input_event(ev)
	_dispatched_count += 1


func _dispatch_key(keycode: int, pressed: bool) -> void:
	if keycode == KEY_NONE:
		return
	var ev := InputEventKey.new()
	ev.keycode = keycode as Key
	ev.physical_keycode = keycode as Key
	ev.pressed = pressed
	Input.parse_input_event(ev)
	_dispatched_count += 1


func _parse_mouse_button(name: String) -> int:
	match name.to_lower():
		"right":
			return MOUSE_BUTTON_RIGHT
		"middle":
			return MOUSE_BUTTON_MIDDLE
		_:
			return MOUSE_BUTTON_LEFT


func _button_to_mask(btn: int) -> int:
	match btn:
		MOUSE_BUTTON_RIGHT:
			return MOUSE_BUTTON_MASK_RIGHT
		MOUSE_BUTTON_MIDDLE:
			return MOUSE_BUTTON_MASK_MIDDLE
		MOUSE_BUTTON_LEFT:
			return MOUSE_BUTTON_MASK_LEFT
		_:
			return 0


func _capture_snapshot_async(tag: String, t_sec: float, frame_idx: int) -> void:
	await RenderingServer.frame_post_draw
	if not is_inside_tree() or _frames_dir.is_empty():
		return
	var vp := get_viewport()
	if vp == null:
		return
	var img := vp.get_texture().get_image()
	if img == null:
		return
	_snapshot_index += 1
	var safe_tag := tag.replace(" ", "_").replace("/", "_").replace("\\", "_")
	var fname := "%02d_%s.png" % [_snapshot_index, safe_tag]
	var fpath := _frames_dir.path_join(fname)
	var err := img.save_png(fpath)
	if err == OK:
		var cam_state := _collect_camera_state()
		_snapshots.append({
			"index": _snapshot_index,
			"tag": tag,
			"file": fname,
			"t_sec": snappedf(t_sec, 0.01),
			"frame": frame_idx,
			"width": img.get_width(),
			"height": img.get_height(),
			"camera": cam_state,
		})
		_flush_telemetry()


func _collect_camera_state() -> Dictionary:
	var vp := get_viewport()
	if vp == null:
		return {}
	var cam := vp.get_camera_2d()
	if cam == null:
		return {}
	return {
		"path": str(cam.get_path()),
		"x": snappedf(cam.position.x, 0.1),
		"y": snappedf(cam.position.y, 0.1),
		"zoom_x": snappedf(cam.zoom.x, 0.001),
		"zoom_y": snappedf(cam.zoom.y, 0.001),
	}


func _collect_scene_audit(phase: String) -> Dictionary:
	var tree := get_tree()
	var current := tree.current_scene if tree != null else null
	var root_children: Array[Dictionary] = []
	var counts := {"total": 0, "node2d_visible": 0, "control_visible": 0, "canvas_layers": 0}

	if current != null:
		for child in current.get_children():
			var vis := true
			if child is CanvasItem:
				vis = (child as CanvasItem).visible
			elif child is CanvasLayer:
				vis = (child as CanvasLayer).visible
			var script_path := ""
			var sc: Variant = child.get_script()
			if sc != null and sc is Resource:
				script_path = (sc as Resource).resource_path
			root_children.append({
				"name": child.name,
				"type": child.get_class(),
				"script": script_path,
				"visible": vis,
				"child_count": child.get_child_count(),
			})
		_count_subtree(current, counts)

	var vp := get_viewport()
	var vp_size := vp.get_visible_rect().size if vp != null else Vector2.ZERO

	return {
		"phase": phase,
		"t_sec": snappedf(_elapsed, 0.01),
		"frame": _frame,
		"main_scene_file": current.scene_file_path if current != null else "",
		"current_scene_name": current.name if current != null else "",
		"viewport_width": int(vp_size.x),
		"viewport_height": int(vp_size.y),
		"counts": counts,
		"root_children": root_children,
		"camera": _collect_camera_state(),
	}


func _count_subtree(node: Node, counts: Dictionary) -> void:
	counts["total"] = int(counts["total"]) + 1
	if node is Node2D and (node as Node2D).is_visible_in_tree():
		counts["node2d_visible"] = int(counts["node2d_visible"]) + 1
	elif node is Control and (node as Control).is_visible_in_tree():
		counts["control_visible"] = int(counts["control_visible"]) + 1
	elif node is CanvasLayer:
		counts["canvas_layers"] = int(counts["canvas_layers"]) + 1
	for child in node.get_children():
		_count_subtree(child, counts)


func _flush_telemetry() -> void:
	if _telemetry_path.is_empty():
		return
	var tree := get_tree()
	if tree != null and tree.current_scene != null:
		_final_audit = _collect_scene_audit("final")
	var payload := {
		"frames_processed": _frame,
		"elapsed_sec": snappedf(_elapsed, 0.01),
		"input_events_dispatched": _dispatched_count,
		"startup_audit": _startup_audit,
		"final_audit": _final_audit,
		"snapshots": _snapshots,
	}
	var f := FileAccess.open(_telemetry_path, FileAccess.WRITE)
	if f != null:
		f.store_string(JSON.stringify(payload, "  "))
		f.close()
