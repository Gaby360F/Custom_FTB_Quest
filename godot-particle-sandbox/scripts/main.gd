extends Node2D

const GeneralGridScript = preload("res://scripts/general_grid.gd")
const MovableSolidScript = preload("res://scripts/movable_solid.gd")

var general_grid
var movable_solids: Array = []

func _ready() -> void:
	_create_background()
	general_grid = GeneralGridScript.new()
	general_grid.name = "GeneralGrid"
	add_child(general_grid)
	_create_static_body("Floor", Vector2(320, 352), Vector2(640, 16), Color(0.16, 0.2, 0.3, 1))
	_create_static_body("WallLeft", Vector2(8, 180), Vector2(16, 360), Color(0.16, 0.2, 0.3, 1))
	_create_static_body("WallRight", Vector2(632, 180), Vector2(16, 360), Color(0.16, 0.2, 0.3, 1))
	var platform: Rect2 = general_grid.platform_rect()
	_create_static_body("Platform", platform.get_center(), platform.size, Color(0.35, 0.4, 0.5, 1))
	_spawn_movable_solid(Vector2(320, 80))
	_create_labels()

func _create_background() -> void:
	var background := ColorRect.new()
	background.name = "Background"
	background.size = Vector2(640, 360)
	background.color = Color(0.027, 0.035, 0.07, 1)
	background.mouse_filter = 2
	add_child(background)

func _create_static_body(body_name: String, at: Vector2, body_size: Vector2, color: Color) -> void:
	var body := StaticBody2D.new()
	body.name = body_name
	body.position = at
	var shape := RectangleShape2D.new()
	shape.size = body_size
	var collision := CollisionShape2D.new()
	collision.shape = shape
	body.add_child(collision)
	var visual := ColorRect.new()
	visual.name = "Visual"
	visual.position = -body_size * 0.5
	visual.size = body_size
	visual.color = color
	visual.mouse_filter = 2
	body.add_child(visual)
	add_child(body)

func _spawn_movable_solid(at: Vector2) -> void:
	if movable_solids.size() >= 24:
		return
	var solid = MovableSolidScript.new()
	solid.name = "MovableSolid"
	solid.position = at
	solid.general_grid = general_grid
	add_child(solid)
	movable_solids.append(solid)

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT and event.pressed:
		_spawn_movable_solid(get_global_mouse_position())

func _create_labels() -> void:
	_create_label("Hybrid Pixel Sandbox — étape 1", Vector2(24, 16), 20, Color(0.85, 0.92, 1, 1))
	_create_label("1 solide | 2 liquide | 3 gaz | 0 vide | clic gauche : peindre", Vector2(24, 48), 14, Color(0.55, 0.65, 0.8, 1))
	_create_label("Clic droit : créer un solide mobile avec RigidBody2D + grille locale", Vector2(24, 72), 14, Color(0.55, 0.65, 0.8, 1))

func _create_label(label_text: String, at: Vector2, font_size: int, color: Color) -> void:
	var label := Label.new()
	label.text = label_text
	label.position = at
	label.size = Vector2(620, 28)
	label.mouse_filter = 2
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", color)
	add_child(label)
