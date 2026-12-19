class_name Island
extends Node2D
## Placeholder isometric island. Generates a small blob of land on a grid
## and draws each cell as a flat-colored diamond. No art assets needed.

enum Tile { WATER, SAND, GRASS }

const TILE_W := 64.0
const TILE_H := 32.0

const COLORS := {
	Tile.WATER: [Color(0.16, 0.38, 0.58), Color(0.15, 0.36, 0.56)],
	Tile.SAND: [Color(0.87, 0.80, 0.58), Color(0.84, 0.77, 0.55)],
	Tile.GRASS: [Color(0.42, 0.68, 0.33), Color(0.39, 0.64, 0.31)],
}

## Cells per side of the square grid.
@export var size := 24
## 0 picks a new random island each run.
@export var island_seed := 0

var tiles: Dictionary = {}  # Vector2i -> Tile
var _walkable: Array[Vector2i] = []


func _ready() -> void:
	generate()


func generate() -> void:
	var noise := FastNoiseLite.new()
	noise.seed = island_seed if island_seed != 0 else randi()
	noise.frequency = 0.15

	tiles.clear()
	_walkable.clear()
	var center := (size - 1) / 2.0
	for x in size:
		for y in size:
			# 1 at the middle of the grid, 0 at the edge, roughened by noise.
			var falloff := 1.0 - Vector2(x - center, y - center).length() / center
			var height := falloff + noise.get_noise_2d(x, y) * 0.35
			var tile := Tile.WATER
			if height > 0.35:
				tile = Tile.GRASS
			elif height > 0.2:
				tile = Tile.SAND
			var cell := Vector2i(x, y)
			tiles[cell] = tile
			if tile != Tile.WATER:
				_walkable.append(cell)
	queue_redraw()


func grid_to_world(cell: Vector2i) -> Vector2:
	var center := (size - 1) / 2.0
	var gx := cell.x - center
	var gy := cell.y - center
	return Vector2((gx - gy) * TILE_W * 0.5, (gx + gy) * TILE_H * 0.5)


func is_walkable(cell: Vector2i) -> bool:
	return tiles.get(cell, Tile.WATER) != Tile.WATER


func random_walkable_cell() -> Vector2i:
	return _walkable.pick_random()


func _draw() -> void:
	var hw := TILE_W * 0.5
	var hh := TILE_H * 0.5
	# Back-to-front, so later rows overlap earlier ones correctly.
	for sum in range(0, size * 2 - 1):
		for x in range(max(0, sum - size + 1), min(size, sum + 1)):
			var cell := Vector2i(x, sum - x)
			var c := grid_to_world(cell)
			var diamond := PackedVector2Array([
				c + Vector2(0, -hh), c + Vector2(hw, 0),
				c + Vector2(0, hh), c + Vector2(-hw, 0),
			])
			var shades: Array = COLORS[tiles[cell]]
			draw_colored_polygon(diamond, shades[(cell.x + cell.y) % 2])
			if tiles[cell] != Tile.WATER:
				diamond.append(diamond[0])
				draw_polyline(diamond, Color(0, 0, 0, 0.08), 1.0)
