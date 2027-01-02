extends Node2D

enum CellType { EMPTY, SOLID, LIQUID, GAS }

const CELL_SIZE: int = 8
const GRID_WIDTH: int = 80
const GRID_HEIGHT: int = 43
const PLATFORM_X: int = 25
const PLATFORM_Y: int = 24
const PLATFORM_WIDTH: int = 30

var cells := PackedByteArray()
var occupied: Dictionary = {}
var active_cells: Dictionary = {}
var selected_type: int = CellType.LIQUID
var painting := false
var rng := RandomNumberGenerator.new()

func _ready() -> void:
    cells.resize(GRID_WIDTH * GRID_HEIGHT)
    cells.fill(CellType.EMPTY)
    rng.seed = 12345
    _seed_demo()
    queue_redraw()

func _seed_demo() -> void:
    for x in range(20, 60):
        for y in range(30, 35):
            if rng.randf() < 0.9:
                _set_cell(Vector2i(x, y), CellType.LIQUID)
    for x in range(12, 34):
        for y in range(6, 13):
            if rng.randf() < 0.35:
                _set_cell(Vector2i(x, y), CellType.GAS)
    for x in range(PLATFORM_X, PLATFORM_X + PLATFORM_WIDTH):
        _set_cell(Vector2i(x, PLATFORM_Y), CellType.SOLID)
    for cell in occupied.keys():
        if occupied[cell] != CellType.SOLID:
            active_cells[cell] = true

func platform_rect() -> Rect2:
    return Rect2(Vector2(PLATFORM_X * CELL_SIZE, PLATFORM_Y * CELL_SIZE), Vector2(PLATFORM_WIDTH * CELL_SIZE, CELL_SIZE))

func _index(cell: Vector2i) -> int:
    return cell.y * GRID_WIDTH + cell.x

func _inside(cell: Vector2i) -> bool:
    return cell.x >= 0 and cell.x < GRID_WIDTH and cell.y >= 0 and cell.y < GRID_HEIGHT

func _set_cell(cell: Vector2i, value: int) -> void:
    if not _inside(cell):
        return
    cells[_index(cell)] = value
    if value == CellType.EMPTY:
        occupied.erase(cell)
    else:
        occupied[cell] = value

func _activate_around(cell: Vector2i) -> void:
    for y in range(cell.y - 1, cell.y + 2):
        for x in range(cell.x - 1, cell.x + 2):
            var candidate := Vector2i(x, y)
            if not _inside(candidate):
                continue
            var value := cells[_index(candidate)]
            if value == CellType.LIQUID or value == CellType.GAS:
                active_cells[candidate] = true

func displace_rect(rect: Rect2) -> void:
    var first := Vector2i(floori(rect.position.x / CELL_SIZE), floori(rect.position.y / CELL_SIZE))
    var last := Vector2i(floori((rect.end.x - 0.001) / CELL_SIZE), floori((rect.end.y - 0.001) / CELL_SIZE))
    var changed := false
    for y in range(first.y, last.y + 1):
        for x in range(first.x, last.x + 1):
            var cell := Vector2i(x, y)
            if not _inside(cell):
                continue
            var value := cells[_index(cell)]
            if value == CellType.LIQUID or value == CellType.GAS:
                _set_cell(cell, CellType.EMPTY)
                _activate_around(cell)
                changed = true
    if changed:
        queue_redraw()

func _unhandled_input(event: InputEvent) -> void:
    if event is InputEventKey and event.pressed and not event.echo:
        match event.keycode:
            KEY_0:
                selected_type = CellType.EMPTY
            KEY_1:
                selected_type = CellType.SOLID
            KEY_2:
                selected_type = CellType.LIQUID
            KEY_3:
                selected_type = CellType.GAS
    if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
        painting = event.pressed
        if painting:
            _paint_at(get_local_mouse_position())
    elif event is InputEventMouseMotion and painting:
        _paint_at(get_local_mouse_position())

func _paint_at(local_position: Vector2) -> void:
    var cell := Vector2i(floori(local_position.x / CELL_SIZE), floori(local_position.y / CELL_SIZE))
    if not _inside(cell):
        return
    _set_cell(cell, selected_type)
    _activate_around(cell)
    queue_redraw()

func _physics_process(_delta: float) -> void:
    if active_cells.is_empty():
        return
    var liquids: Array = []
    var gases: Array = []
    for cell in active_cells.keys():
        if not _inside(cell):
            continue
        var value := cells[_index(cell)]
        if value == CellType.LIQUID:
            liquids.append(cell)
        elif value == CellType.GAS:
            gases.append(cell)
    active_cells.clear()
    liquids.sort_custom(_sort_bottom_up)
    gases.sort_custom(_sort_top_down)
    var processed: Dictionary = {}
    for cell in liquids:
        _move_liquid(cell, processed)
    for cell in gases:
        _move_gas(cell, processed)
    queue_redraw()

func _sort_bottom_up(a: Vector2i, b: Vector2i) -> bool:
    if a.y == b.y:
        return a.x < b.x
    return a.y > b.y

func _sort_top_down(a: Vector2i, b: Vector2i) -> bool:
    if a.y == b.y:
        return a.x < b.x
    return a.y < b.y

func _move_liquid(cell: Vector2i, processed: Dictionary) -> void:
    if processed.has(cell):
        return
    if not _inside(cell) or cells[_index(cell)] != CellType.LIQUID:
        return
    processed[cell] = true
    var directions: Array = []
    if rng.randi_range(0, 1) == 0:
        directions = [Vector2i(0, 1), Vector2i(-1, 1), Vector2i(1, 1), Vector2i(-1, 0), Vector2i(1, 0)]
    else:
        directions = [Vector2i(0, 1), Vector2i(1, 1), Vector2i(-1, 1), Vector2i(1, 0), Vector2i(-1, 0)]
    for direction in directions:
        var target: Vector2i = cell + direction
        if not _inside(target):
            continue
        var target_type := cells[_index(target)]
        if target_type == CellType.EMPTY or target_type == CellType.GAS:
            var source_type := CellType.EMPTY
            if target_type == CellType.GAS:
                source_type = CellType.GAS
            _set_cell(cell, source_type)
            _set_cell(target, CellType.LIQUID)
            processed[target] = true
            _activate_around(cell)
            _activate_around(target)
            return

func _move_gas(cell: Vector2i, processed: Dictionary) -> void:
    if processed.has(cell):
        return
    if not _inside(cell) or cells[_index(cell)] != CellType.GAS:
        return
    processed[cell] = true
    var directions: Array = []
    if rng.randi_range(0, 1) == 0:
        directions = [Vector2i(0, -1), Vector2i(-1, -1), Vector2i(1, -1), Vector2i(-1, 0), Vector2i(1, 0)]
    else:
        directions = [Vector2i(0, -1), Vector2i(1, -1), Vector2i(-1, -1), Vector2i(1, 0), Vector2i(-1, 0)]
    for direction in directions:
        var target: Vector2i = cell + direction
        if not _inside(target):
            continue
        var target_type := cells[_index(target)]
        if target_type == CellType.EMPTY or target_type == CellType.LIQUID:
            var source_type := CellType.EMPTY
            if target_type == CellType.LIQUID:
                source_type = CellType.LIQUID
            _set_cell(cell, source_type)
            _set_cell(target, CellType.GAS)
            processed[target] = true
            _activate_around(cell)
            _activate_around(target)
            return

func _draw() -> void:
    for cell in occupied.keys():
        var value := int(occupied[cell])
        var rect := Rect2(Vector2(cell.x * CELL_SIZE, cell.y * CELL_SIZE), Vector2(CELL_SIZE, CELL_SIZE))
        match value:
            CellType.SOLID:
                draw_rect(rect, Color(0.35, 0.4, 0.5, 1))
            CellType.LIQUID:
                draw_rect(rect, Color(0.2, 0.55, 1, 0.85))
            CellType.GAS:
                draw_rect(rect, Color(0.65, 0.8, 1, 0.35))
