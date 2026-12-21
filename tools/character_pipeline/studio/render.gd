extends SceneTree
## Off-game asset compiler. The production project and its entry point are never opened.
## Usage: --path <studio> --script render.gd -- <request.json> <output directory>

var _studio := Node3D.new()
var _cam: Camera3D
var _rig_root: Node3D
var _landmarks := {}


func _initialize() -> void:
	_render.call_deferred()


func _render() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 2:
		push_error("Expected a pose request and output directory")
		quit(1)
		return
	var plan: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	get_root().add_child(_studio)
	_setup_studio()
	var seen := {}
	var heights := {}
	for job: Dictionary in plan["jobs"]:
		heights[job["id"]] = _build_pose_scene(plan, job)
		# Wait for the previous rig to leave the tree and the new meshes to draw.
		await RenderingServer.frame_post_draw
		await RenderingServer.frame_post_draw
		var img := get_root().get_texture().get_image()
		var id := str(job["id"])
		var fingerprint := hash(img.get_data())
		if seen.has(fingerprint) or not _check_guide(img):
			push_error("Blank, clipped or duplicate guide: " + id)
			quit(1)
			return
		seen[fingerprint] = id
		if img.save_png(args[1].path_join(id + ".png")) != OK:
			push_error("Could not write guide: " + id)
			quit(1)
			return
		print("GUIDE_OK ", id)
	var metrics := FileAccess.open(args[1].path_join("heights.json"), FileAccess.WRITE)
	if metrics == null:
		quit(1)
		return
	metrics.store_string(JSON.stringify(heights))
	metrics.close()
	if plan.has("fittings"):
		var points := FileAccess.open(args[1].path_join("landmarks.json"), FileAccess.WRITE)
		if points == null:
			quit(1)
			return
		points.store_string(JSON.stringify(_landmarks))
		points.close()
	quit(0)


func _check_guide(img: Image) -> bool:
	if img.get_width() != 512 or img.get_height() != 512:
		return false
	# The untextured puppet must cover a meaningful area and clear the frame edges.
	var corner := img.get_pixel(0, 0).get_luminance()
	var pixels := 0
	for y in range(0, 512, 2):
		for x in range(0, 512, 2):
			if img.get_pixel(x, y).get_luminance() < corner - 0.12:
				if x < 4 or x >= 508 or y < 4 or y >= 508:
					return false
				pixels += 1
	return pixels > 900 and pixels < 50000


func _setup_studio() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.58, 0.57, 0.54)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.86, 0.85, 0.81)
	env.ambient_light_energy = 0.40
	var we := WorldEnvironment.new()
	we.environment = env
	_studio.add_child(we)

	var key := DirectionalLight3D.new()
	key.light_energy = 0.62
	key.light_color = Color(1.0, 0.98, 0.94)
	key.shadow_enabled = true
	key.shadow_opacity = 0.25
	key.rotation_degrees = Vector3(-45.0, 34.0, 0.0)
	_studio.add_child(key)

	var fill := DirectionalLight3D.new()
	fill.light_energy = 0.26
	fill.light_color = Color(0.90, 0.94, 1.0)
	fill.rotation_degrees = Vector3(-25.0, -135.0, 0.0)
	_studio.add_child(fill)

	var floor_mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(120.0, 120.0)
	floor_mi.mesh = pm
	var fmat := StandardMaterial3D.new()
	fmat.albedo_color = Color(0.58, 0.57, 0.54)
	fmat.roughness = 0.96
	floor_mi.material_override = fmat
	_studio.add_child(floor_mi)

	_cam = Camera3D.new()
	_cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	_cam.near = 0.1
	_cam.far = 50.0
	_studio.add_child(_cam)

	_rig_root = Node3D.new()
	_studio.add_child(_rig_root)


func _make_mat(col: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.roughness = 0.84
	m.metallic = 0.0
	return m


func _add_capsule(parent: Node3D, radius: float, height: float, pos: Vector3, rot_deg: Vector3, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var cap := CapsuleMesh.new()
	cap.radius = radius
	cap.height = maxf(height, radius * 2.02)
	cap.radial_segments = 24
	cap.rings = 8
	mi.mesh = cap
	mi.position = pos
	mi.rotation_degrees = rot_deg
	mi.material_override = mat
	parent.add_child(mi)
	return mi


func _add_sphere(parent: Node3D, radius: float, scale_v: Vector3, pos: Vector3, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var sp := SphereMesh.new()
	sp.radius = radius
	sp.height = radius * 2.0
	sp.radial_segments = 24
	sp.rings = 14
	mi.mesh = sp
	mi.scale = scale_v
	mi.position = pos
	mi.material_override = mat
	parent.add_child(mi)
	return mi


func _add_cylinder(parent: Node3D, top_r: float, bot_r: float, height: float, pos: Vector3, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = top_r
	cyl.bottom_radius = bot_r
	cyl.height = height
	cyl.radial_segments = 28
	mi.mesh = cyl
	mi.position = pos
	mi.material_override = mat
	parent.add_child(mi)
	return mi


func _build_pose_scene(plan: Dictionary, job: Dictionary) -> int:
	for c in _rig_root.get_children():
		c.queue_free()

	var b: Dictionary = plan["rig"]
	var p: Dictionary = plan["poses"][job["pose"]]

	var target := Vector3(0.0, float(plan["camera"]["y"]), 0.0)
	_cam.size = float(plan["camera"]["size"])
	var elev := deg_to_rad(float(job["elevation"]))
	var dist := 10.0
	_cam.position = target + Vector3(0.0, sin(elev) * dist, cos(elev) * dist)
	_cam.look_at(target, Vector3.UP)

	# Clean neutral matte clay palette (zero color bias, crisp readable planes)
	var mat_torso := _make_mat(Color(0.47, 0.46, 0.44))
	var mat_neck  := _make_mat(Color(0.51, 0.50, 0.48))
	var mat_head  := _make_mat(Color(0.55, 0.54, 0.51))
	var mat_arm   := _make_mat(Color(0.50, 0.49, 0.47))
	var mat_leg   := _make_mat(Color(0.40, 0.39, 0.38))
	var mat_boot  := _make_mat(Color(0.28, 0.27, 0.26))
	var mat_skirt := _make_mat(Color(0.45, 0.44, 0.42))

	var root := Node3D.new()
	root.rotation_degrees.y = float(job["yaw"])
	_rig_root.add_child(root)

	var leg_len := float(b["leg_len"])
	var hip_y := leg_len + 0.06
	var torso_h := float(b["torso_h"])

	# Pelvis & Torso (upper chest + shoulder bar + belly smoothly overlapped)
	var pelvis := Node3D.new()
	pelvis.position = Vector3(0.0, hip_y, 0.0)
	pelvis.rotation_degrees = Vector3(float(p["lean"]), float(p["twist"]), 0.0)
	root.add_child(pelvis)

	# Belly / lower torso
	_add_sphere(pelvis, 1.0, Vector3(float(b["belly_rx"]), torso_h * 0.48, float(b["belly_rz"])), Vector3(0.0, torso_h * 0.38, 0.02), mat_torso)
	# Upper ribcage / chest (smoothly blended into lower torso)
	_add_sphere(pelvis, 1.0, Vector3(float(b["chest_rx"]), torso_h * 0.42, float(b["chest_rz"])), Vector3(0.0, torso_h * 0.64, 0.0), mat_torso)
	_add_capsule(pelvis, float(b["sh_bar_r"]), float(b["sh_bar_w"]), Vector3(0.0, torso_h * 0.86, 0.0), Vector3(0.0, 0.0, 90.0), mat_torso)

	var neck_h := float(b["neck_h"])
	var neck_r := float(b["neck_r"])
	var neck_base_y := torso_h * 0.92
	_add_cylinder(pelvis, neck_r * 0.94, neck_r * 1.10, neck_h + 0.10, Vector3(0.0, neck_base_y + neck_h * 0.48, 0.0), mat_neck)

	var head_r := float(b["head_r"])
	var head := Node3D.new()
	head.position = Vector3(0.0, neck_base_y + neck_h + head_r * 0.86, 0.01)
	head.rotation_degrees = Vector3(-float(p["lean"]) * 0.75, -float(p["twist"]), 0.0)
	pelvis.add_child(head)
	var skull := _add_sphere(head, head_r, Vector3(0.98, 1.06, 0.98), Vector3.ZERO, mat_head)
	# Subtle nose + brow ridge cue so front facing is unmistakable
	_add_sphere(head, head_r * 0.20, Vector3(1.0, 0.9, 1.15), Vector3(0.0, -0.02, head_r * 0.95), mat_head)

	if str(b["garment_shell"]) == "skirt":
		var sk_len := float(b["skirt_len"])
		var sk_top := float(b["skirt_top_r"])
		var sk_bot := float(b["skirt_bot_r"])
		_add_cylinder(pelvis, sk_top, sk_bot, sk_len, Vector3(0.0, 0.06 - sk_len * 0.48, 0.0), mat_skirt)

	var upper_l := leg_len * 0.52
	var lower_l := leg_len * 0.48
	var leg_r := float(b["leg_r"])
	var hip_x := float(b["hip_x"])
	if job["pose"] == "a_pose":
		hip_x *= 1.25
	var lowest := INF
	var boots: Array[MeshInstance3D] = []

	for side: int in [-1, 1]:
		var is_left: bool = (side == 1)
		var hip := Node3D.new()
		hip.position = Vector3(side * hip_x, hip_y, 0.0)
		hip.rotation_degrees.x = -float(p["l_hip"] if is_left else p["r_hip"])
		root.add_child(hip)
		_add_capsule(hip, leg_r, upper_l + leg_r, Vector3(0.0, -upper_l * 0.5, 0.0), Vector3.ZERO, mat_leg)

		var knee := Node3D.new()
		knee.position = Vector3(0.0, -upper_l, 0.0)
		knee.rotation_degrees.x = -float(p["l_knee"] if is_left else p["r_knee"])
		hip.add_child(knee)
		_add_capsule(knee, leg_r * 0.92, lower_l + leg_r * 0.55, Vector3(0.0, -lower_l * 0.5, 0.0), Vector3.ZERO, mat_leg)

		# Vertical support radius of the rotated ellipsoid, including the toe.
		var boot := _add_sphere(knee, leg_r * 1.15, Vector3(1.0, 0.72, 1.45),
			Vector3(0.0, -lower_l, leg_r * 0.42), mat_boot)
		var extent := (boot.global_basis.transposed() * Vector3.UP).length() * leg_r * 1.15
		boots.append(boot)
		lowest = minf(lowest, boot.global_position.y - extent)

	var arm_len := float(b["arm_len"])
	var arm_r := float(b["arm_r"])
	var sh_x := float(b["sh_x"])
	var sh_y := torso_h * 0.86
	var joints := {"torso": pelvis, "head": head}
	var spread := float(p.get("spread", 14.0))
	for side: int in [-1, 1]:
		var is_left: bool = (side == 1)
		var sh := Node3D.new()
		sh.position = Vector3(side * sh_x, sh_y, 0.0)
		sh.rotation_degrees = Vector3(-float(p["l_sh"] if is_left else p["r_sh"]), 0.0, side * spread)
		pelvis.add_child(sh)
		_add_capsule(sh, arm_r, arm_len * 0.54 + arm_r, Vector3(0.0, -arm_len * 0.27, 0.0), Vector3.ZERO, mat_arm)

		var elbow := Node3D.new()
		elbow.position = Vector3(0.0, -arm_len * 0.52, 0.0)
		elbow.rotation_degrees.x = float(p["l_el"] if is_left else p["r_el"])
		sh.add_child(elbow)
		_add_capsule(elbow, arm_r * 0.90, arm_len * 0.46 + arm_r * 0.45, Vector3(0.0, -arm_len * 0.23, 0.0), Vector3.ZERO, mat_arm)
		var hand := _add_sphere(elbow, arm_r * 1.18, Vector3.ONE, Vector3(0.0, -arm_len * 0.47, 0.0), mat_arm)
		var prefix := "left_" if is_left else "right_"
		joints[prefix + "hand"] = hand
		joints[prefix + "elbow"] = elbow

	root.position.y -= lowest
	# Project the actual skull and boot extents. Exclude the floor and its shadow.
	var top := _cam.unproject_position(skull.global_position).y - _vertical_radius(skull, head_r)
	if plan.has("fittings"):
		var fitter = load("res://fittings.gd").new()
		var points := {}
		_landmarks[job["id"]] = points
		top = minf(top, fitter.place(self, _cam, b, joints, boots, plan["fittings"], points))
	var bottom := -INF
	for boot in boots:
		var foot := _cam.unproject_position(boot.global_position).y + _vertical_radius(boot, leg_r * 1.15)
		bottom = maxf(bottom, foot)
	return roundi(bottom - top)


func _vertical_radius(mesh: MeshInstance3D, radius: float) -> float:
	var direction := mesh.global_basis.transposed() * _cam.global_basis.y
	return direction.length() * radius * get_root().get_visible_rect().size.y / _cam.size
