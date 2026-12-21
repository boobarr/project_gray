extends "res://render.gd"
## Data export only. Reuse the original pose builder without drawing or opening the game.
## A ray through a pixel can be transformed into the local space of each primitive
## using the three columns below. Distances are measured in projected pixels.

func _initialize() -> void:
	_export.call_deferred()


func _vec(v: Vector3) -> Array:
	return [v.x, v.y, v.z]


func _shape(node: MeshInstance3D, part: String, target: Vector3) -> Dictionary:
	var m := node.mesh
	var radius: float
	var half_height := 0.0
	var slope := 0.0
	if m is SphereMesh:
		radius = m.radius
	elif m is CapsuleMesh:
		radius = m.radius
		half_height = m.height * 0.5 / radius - 1.0
	elif m is CylinderMesh:
		radius = (m.top_radius + m.bottom_radius) * 0.5
		half_height = m.height * 0.5 / radius
		slope = (m.top_radius - m.bottom_radius) / m.height
	else:
		push_error("Unsupported geometry")
		return {}
	var scale_px := get_root().get_visible_rect().size.y / _cam.size
	var xy := _cam.unproject_position(node.global_position)
	var depth := (node.global_position - target).dot(_cam.global_basis.z) * scale_px
	var axes := node.global_basis.inverse() * _cam.global_basis
	var units := 1.0 / (scale_px * radius)
	return {"part": part, "kind": m.get_class(), "center": [xy.x, xy.y, depth],
			"u": _vec(axes.x * units), "v": _vec(-axes.y * units), "d": _vec(axes.z * units),
			"half_height": half_height, "slope": slope}


func _export() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 2:
		quit(1)
		return
	var plan: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	# The data-only display driver starts with a 64px window.
	get_root().size = Vector2i(512, 512)
	get_root().content_scale_size = Vector2i(512, 512)
	get_root().add_child(_studio)
	_setup_studio()
	var output := {}
	var target := Vector3(0, float(plan.camera.y), 0)
	for job: Dictionary in plan.jobs:
		var height := _build_pose_scene(plan, job)
		var root := _rig_root.get_child(-1)
		var parts := {}
		var shapes := []
		# A hand is the distal sphere on the elbow. Resolve side in the
		# shoulder's local coordinates so a back view cannot swap hands.
		for node in root.find_children("*", "MeshInstance3D", true, false):
			if not node.mesh is SphereMesh or node.get_parent().get_parent().get_parent() != root.get_child(0):
				continue
			var side := "left" if node.get_parent().get_parent().position.x > 0 else "right"
			var xy := _cam.unproject_position(node.global_position)
			if [roundi(xy.x), roundi(xy.y)] != _landmarks[job.id][side + "_hand"]:
				push_error("Unexpected hand projection")
				quit(1)
				return
			parts[node] = side + "_hand"
			for prop in node.find_children("*", "MeshInstance3D", true, false):
				parts[prop] = side + "_prop"
		for node in root.find_children("*", "MeshInstance3D", true, false):
			shapes.append(_shape(node, parts.get(node, "body"), target))
		output[job.id] = {"shapes": shapes, "height": height, "marks": _landmarks[job.id]}
	var file := FileAccess.open(args[1], FileAccess.WRITE)
	if file == null:
		quit(1)
		return
	file.store_string(JSON.stringify(output, "", true, true))
	file.close()
	print("GEOMETRY_OK ", output.size())
	quit(0)
