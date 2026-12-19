extends Node2D
## Placeholder villager. Wanders the island at random: waits a moment,
## picks a direction, walks a few cells while the ground is dry, repeats.

const DIRECTIONS: Array[Vector2i] = [
	Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1),
	Vector2i(1, 1), Vector2i(-1, -1), Vector2i(1, -1), Vector2i(-1, 1),
]

@export var island: Island
@export var move_speed := 70.0  # pixels per second
@export var min_idle := 0.4
@export var max_idle := 2.0
@export var body_color := Color(0.85, 0.45, 0.35)

var cell: Vector2i
var _path: Array[Vector2i] = []
var _idle_left := 0.0
var _walk_time := 0.0
var _facing := 1.0


func _ready() -> void:
	cell = island.random_walkable_cell()
	position = island.grid_to_world(cell)
	_idle_left = randf_range(min_idle, max_idle)


func _process(delta: float) -> void:
	if _path.is_empty():
		_idle_left -= delta
		if _idle_left <= 0.0:
			_plan_wander()
		return

	var target := island.grid_to_world(_path[0])
	position = position.move_toward(target, move_speed * delta)
	_walk_time += delta
	if position.is_equal_approx(target):
		cell = _path.pop_front()
		if _path.is_empty():
			_walk_time = 0.0
			_idle_left = randf_range(min_idle, max_idle)
	queue_redraw()


func _plan_wander() -> void:
	var dir: Vector2i = DIRECTIONS.pick_random()
	var steps := randi_range(1, 4)
	var next := cell
	for i in steps:
		next += dir
		if not island.is_walkable(next):
			break
		_path.append(next)
	if _path.is_empty():
		# Facing water; try again shortly.
		_idle_left = 0.1
		return
	var screen_dx := island.grid_to_world(_path[0]).x - position.x
	if absf(screen_dx) > 0.01:
		_facing = signf(screen_dx)


func _draw() -> void:
	# Shadow.
	draw_set_transform(Vector2.ZERO, 0.0, Vector2(1.0, 0.5))
	draw_circle(Vector2.ZERO, 11.0, Color(0, 0, 0, 0.25))
	draw_set_transform(Vector2.ZERO)

	var bob := -absf(sin(_walk_time * 12.0)) * 3.0
	# Body.
	draw_rect(Rect2(-7, -26 + bob, 14, 20), body_color)
	# Head.
	draw_circle(Vector2(0, -32 + bob), 8.0, Color(0.96, 0.84, 0.70))
	# Eyes, shifted toward the facing side.
	var eye_y := -33 + bob
	draw_circle(Vector2(1.5 * _facing - 2.5, eye_y), 1.4, Color.BLACK)
	draw_circle(Vector2(1.5 * _facing + 2.5, eye_y), 1.4, Color.BLACK)
