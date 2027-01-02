extends RigidBody2D

const CELL_SIZE: int = 8
const GRID_WIDTH: int = 6
const GRID_HEIGHT: int = 6

var general_grid
var local_grid: Dictionary = {}

func _ready() -> void:
    lock_rotation = true
    gravity_scale = 0.35
    var material := PhysicsMaterial.new()
    material.friction = 0.8
    material.bounce = 0.1
    physics_material_override = material
    var shape := RectangleShape2D.new()
    shape.size = Vector2(GRID_WIDTH * CELL_SIZE, GRID_HEIGHT * CELL_SIZE)
    var collision := CollisionShape2D.new()
    collision.shape = shape
    add_child(collision)
    for x in range(GRID_WIDTH):
        for y in range(GRID_HEIGHT):
            var color := Color(0.75, 0.45, 0.2, 1)
            if (x + y) % 2 == 0:
                color = Color(0.65, 0.35, 0.15, 1)
            local_grid[Vector2i(x, y)] = color
    queue_redraw()

func _physics_process(_delta: float) -> void:
    if general_grid == null:
        return
    var body_size := Vector2(GRID_WIDTH * CELL_SIZE, GRID_HEIGHT * CELL_SIZE)
    general_grid.displace_rect(Rect2(global_position - body_size * 0.5, body_size))

func _draw() -> void:
    var body_size := Vector2(GRID_WIDTH * CELL_SIZE, GRID_HEIGHT * CELL_SIZE)
    var origin := -body_size * 0.5
    for cell in local_grid.keys():
        var cell_position := origin + Vector2(cell.x * CELL_SIZE, cell.y * CELL_SIZE)
        var color: Color = local_grid[cell]
        draw_rect(Rect2(cell_position, Vector2(CELL_SIZE, CELL_SIZE)), color)
