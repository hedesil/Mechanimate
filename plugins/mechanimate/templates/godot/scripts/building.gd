@tool
extends StaticBody3D
## A plain block with floors and windows. Change `size` and `wall` in the inspector.

@export var size := Vector3(20, 20, 20): set = _set_size
@export var wall := Color(0.62, 0.58, 0.52): set = _set_wall
## Set by the high camera while this building hides the mecha.
var faded := false

const FADED_TRANSPARENCY := 0.88

var _meshes: Array[MeshInstance3D] = []


func _set_size(value: Vector3) -> void:
	size = value
	if is_node_ready():
		_build()


func _set_wall(value: Color) -> void:
	wall = value
	if is_node_ready():
		_build()


func _ready() -> void:
	_build()


func _process(delta: float) -> void:
	if Engine.is_editor_hint():
		return
	var goal := FADED_TRANSPARENCY if faded else 0.0
	for mesh in _meshes:
		mesh.transparency = move_toward(mesh.transparency, goal, 3.0 * delta)


func _build() -> void:
	for child in get_children():
		child.free()
	_meshes.clear()
	var facade := ShaderMaterial.new()
	facade.shader = preload("res://shaders/facade.gdshader")
	facade.set_shader_parameter("wall", wall)
	facade.set_shader_parameter("size", size)
	_box(Vector3(0, size.y / 2, 0), size, facade)
	var trim := StandardMaterial3D.new()
	trim.albedo_color = wall.darkened(0.35)
	trim.roughness = 0.9
	_box(Vector3(0, size.y + 0.4, 0), Vector3(size.x + 0.6, 0.8, size.z + 0.6), trim)
	var door := StandardMaterial3D.new()
	door.albedo_color = Color(0.16, 0.2, 0.24)
	for side: float in [-1.0, 1.0]:   # 2.2 m doors, for scale
		_box(Vector3(0, 1.1, side * size.z / 2), Vector3(1.8, 2.2, 0.16), door)
		_box(Vector3(side * size.x / 2, 1.1, 0), Vector3(0.16, 2.2, 1.8), door)

	var collision := CollisionShape3D.new()
	collision.shape = BoxShape3D.new()
	collision.shape.size = size
	collision.position.y = size.y / 2
	add_child(collision)


func _box(at: Vector3, box_size: Vector3, material: Material) -> void:
	var part := MeshInstance3D.new()
	part.mesh = BoxMesh.new()
	part.mesh.size = box_size
	part.material_override = material
	part.position = at
	add_child(part)
	_meshes.append(part)
