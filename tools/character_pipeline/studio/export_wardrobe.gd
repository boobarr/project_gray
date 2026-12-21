extends "res://export_layers.gd"
## Classify the fitted rig without forking its geometry or invalidating guide receipts.
## Each successive build adds exactly one fitting. Subtract the previous multiset of
## transforms, keeping every piece of the new fitting, including paired cuffs.

func _base_part(node: MeshInstance3D, pelvis: Node3D, rig: Dictionary) -> String:
	var parent := node.get_parent()
	var skirt: bool = rig.garment_shell == "skirt"
	if parent == pelvis:
		if node.mesh is CylinderMesh:
			if skirt and is_equal_approx(node.mesh.bottom_radius, rig.skirt_bot_r) and is_equal_approx(node.mesh.height, rig.skirt_len):
				return "skirt"
			return "body"
		return "top"
	if parent.get_parent() == pelvis:
		# Shoulder capsules provide the short sleeve surface. Head, nose and eyes are skin.
		return "top" if node.mesh is CapsuleMesh else "body"
	if parent.get_parent().get_parent() == pelvis:
		if node.mesh is SphereMesh:
			return "left_hand" if parent.get_parent().position.x > 0 else "right_hand"
		return "body"
	if node.mesh is SphereMesh:
		return "boots"
	return "body" if skirt else "pants"


func _export() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 2:
		quit(1)
		return
	var plan: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	get_root().size = Vector2i(512, 512)
	get_root().content_scale_size = Vector2i(512, 512)
	get_root().add_child(_studio)
	_setup_studio()
	var output := {}
	var target := Vector3(0, float(plan.camera.y), 0)
	var original: Dictionary = plan.fittings
	var stages := ["base"]
	if original.hair != "plain":
		stages.append("hair")
	stages.append_array(original.items.keys())
	for job: Dictionary in plan.jobs:
		plan.fittings = {"hair": "plain", "items": {}}
		var previous := {}
		var shapes := []
		var height := 0
		for stage in stages:
			if stage == "hair":
				plan.fittings.hair = original.hair
			elif stage != "base":
				plan.fittings.items[stage] = original.items[stage]
			height = _build_pose_scene(plan, job)
			var root := _rig_root.get_child(-1)
			var current := {}
			var added := 0
			for node in root.find_children("*", "MeshInstance3D", true, false):
				var shape := _shape(node, "", target)
				var key := JSON.stringify(shape, "", true, true)
				current[key] = current.get(key, 0) + 1
				if previous.has(key):
					previous[key] -= 1
					if previous[key] == 0:
						previous.erase(key)
					continue
				added += 1
				if stage == "base":
					shape.part = _base_part(node, root.get_child(0), plan.rig)
				elif original.items.get(stage) == "belt_front" and node.mesh is CylinderMesh:
					shape.part = "belt"
				else:
					shape.part = stage
				shapes.append(shape)
			root.free()
			if not previous.is_empty() or added == 0:
				push_error("Non-additive fitted geometry in " + job.id + " / " + stage)
				quit(1)
				return
			previous = current
		output[job.id] = {"shapes": shapes, "height": height, "marks": _landmarks[job.id]}
	var file := FileAccess.open(args[1], FileAccess.WRITE)
	if file == null:
		quit(1)
		return
	file.store_string(JSON.stringify(output, "", true, true))
	file.close()
	print("GEOMETRY_OK ", output.size())
	quit(0)
