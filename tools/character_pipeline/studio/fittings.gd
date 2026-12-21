extends RefCounted
## Neutral geometry for the conditioning image. Local +X is the villager's left.
var studio
var camera: Camera3D
var points: Dictionary
var clay: Material
var dark: Material
var crown := INF


func mark(key: String, node: Node3D) -> void:
	var xy := camera.unproject_position(node.global_position)
	points[key] = [roundi(xy.x), roundi(xy.y)]


func oval(parent: Node3D, pos: Vector3, size: Vector3, mat: Material = null) -> MeshInstance3D:
	var mesh: MeshInstance3D = studio._add_sphere(parent, 1.0, size, pos, mat if mat else clay)
	crown = minf(crown, camera.unproject_position(mesh.global_position).y - studio._vertical_radius(mesh, 1.0))
	return mesh


func place(scene, cam: Camera3D, b: Dictionary, joints: Dictionary, boots: Array, spec: Dictionary, labels: Dictionary) -> float:
	studio = scene
	camera = cam
	points = labels
	clay = studio._make_mat(Color(0.39, 0.38, 0.36))
	dark = studio._make_mat(Color(0.28, 0.27, 0.26))
	for key in ["head", "left_hand", "right_hand"]:
		mark(key, joints[key])
	mark("right_boot", boots[0])
	mark("left_boot", boots[1])
	var head: Node3D = joints.head
	var torso: Node3D = joints.torso
	var r := float(b.head_r)
	var h := float(b.torso_h)
	var w := float(b.belly_rx)
	var z := float(b.belly_rz)
	var chest := float(b.chest_rz)
	var arm := float(b.arm_r)
	for side in [-1.0, 1.0]:
		oval(head, Vector3(0.38 * side, 0.06, 0.89) * r, Vector3.ONE * r * 0.075, dark)
	if spec.hair != "plain":
		oval(head, Vector3(0, 0.5, -0.19) * r, Vector3(1.04, 0.68, 0.98) * r, dark)
	match spec.hair:
		"bun":
			oval(head, Vector3(0, 1.31, -0.34) * r, Vector3.ONE * r * 0.42, dark)
		"curls":
			for i in range(12):
				var a := TAU * i / 12
				oval(head, Vector3(cos(a) * 0.9, 0.34 + 0.32 * sin(a), sin(a) * 0.82) * r, Vector3.ONE * r * 0.32, dark)
		"crest":
			oval(head, Vector3(0, 1, 0) * r, Vector3(0.22, 0.48, 1.0) * r, dark)

	for item in spec.items:
		var slot: String = spec.items[item]
		var obj: Node3D
		match slot:
			"left_hand", "right_hand":
				# Keep the contents upright while the hand follows the swinging arm.
				var grip := Node3D.new()
				joints[slot].add_child(grip)
				grip.global_basis = torso.get_parent().global_basis
				if item == "woven_gift_basket":
					var size := clampf(float(b.leg_len) * 0.22, 0.115, 0.19)
					obj = studio._add_cylinder(grip, size, size * 0.82, size, Vector3.DOWN * size * 1.28, clay)
					for sign_x in [-1.0, 1.0]:
						var handle := oval(grip, Vector3(sign_x * 0.43, -0.4, 0) * size, Vector3(0.10, 0.67, 0.10) * size, dark)
						handle.rotation.z = sign_x * 0.8
				elif item == "oversized_wooden_spoon":
					var axis := Vector3(-0.18, 0.34, 0.22)
					var stem := oval(grip, axis * 0.3, Vector3(0.024, 0.34, 0.024))
					stem.quaternion = Quaternion(Vector3.UP, axis.normalized())
					obj = oval(grip, axis, Vector3(0.085, 0.123, 0.042))
					obj.quaternion = stem.quaternion
				else:
					obj = studio._add_cylinder(grip, 0.07, 0.055, 0.09, Vector3(-0.12, 0, 0), clay)
			"forehead":
				obj = oval(head, Vector3(0, 0.46, 0.86) * r, Vector3(0.82, 0.32, 0.20) * r)
			"right_temple":
				obj = oval(head, Vector3(-0.86, 0.64, 0.43) * r, Vector3.ONE * 0.24 * r)
			"ears":
				for s in [-1, 1]:
					obj = oval(head, Vector3(s, -0.22, 0) * r, Vector3(0.11, 0.21, 0.11) * r)
			"neck", "nape", "collar":
				obj = oval(torso, Vector3(0, h * 0.95, -0.08 if slot == "nape" else 0.02), Vector3(r * 1.1, 0.092, r * 0.94))
				if slot == "neck":
					obj = oval(torso, Vector3(0.105, h * 0.84, chest), Vector3(0.068, 0.103, 0.06), dark)
			"left_hip", "right_hip":
				obj = oval(torso, Vector3(w * (1 if slot == "left_hip" else -1), 0.096, 0.075), Vector3(0.102, 0.134, 0.112))
			"elbows", "wrists", "right_wrist", "left_wrist":
				for side in ["left", "right"]:
					if slot.ends_with("_wrist") and not slot.begins_with(side):
						continue
					var elbow: Node3D = joints[side + "_elbow"]
					var at := 0.0 if slot == "elbows" else -float(b.arm_len) * 0.36
					obj = studio._add_cylinder(elbow, arm * 1.32, arm * 1.32, arm, Vector3.UP * at, clay)
			"belt_front", "waist", "hem":
				var y := h * 0.26
				var radius := w
				if slot == "hem" and b.has("skirt_len"):
					y = 0.08 - float(b.skirt_len)
					radius = b.skirt_bot_r
				obj = studio._add_cylinder(torso, radius, radius, 0.048, Vector3(0, y, 0.02), dark)
				obj.scale.z = 1 if y < 0 else z / w
				if slot == "belt_front":
					obj = oval(torso, Vector3(0, y, z + 0.035), Vector3(0.07, 0.05, 0.026))
			"apron":
				obj = oval(torso, Vector3(0, h * 0.27, z), Vector3(w, h * 0.51, 0.06))
			"shirt", "chest", "left_chest", "right_chest":
				var x := float(b.chest_rx) * 0.45
				var offset := x if slot == "left_chest" else (-x if slot == "right_chest" else 0.0)
				obj = oval(torso, Vector3(offset, h * 0.68, chest), Vector3.ONE * (0.027 if slot == "shirt" else 0.055), dark)
			_:
				push_error("Unsupported attachment " + slot)
				continue
		mark(item, obj)
	return crown
