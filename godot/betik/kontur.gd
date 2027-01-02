class_name Kontur
extends Node2D
## Haritada seçilenin çevresindeki altın çizgi ve ışık: çizimin kendi gölgesi birkaç piksel kaydırılıp arkasına basılır.

var f: Figur
var koy: Node2D
var hafif := false # toplu seçimde yalnız çizgi
var _ic: Node2D
var _an := -2
var _olcek := 0.0
var _hal := Vector2i(-1, -1)
static var _madde := {}


static func tak(figur: Figur, k: Node2D, hafif_ := false) -> void:
	sok(figur)
	var n := Kontur.new()
	n.f = figur
	n.koy = k
	n.hafif = hafif_
	n.name = "Kontur"
	figur.add_child(n)


static func sok(figur: Figur) -> void:
	var n := figur.get_node_or_null("Kontur")
	if n:
		figur.remove_child(n)
		n.queue_free()


static func _boya(renk: String) -> ShaderMaterial:
	if not _madde.has(renk):
		var s := Shader.new()
		s.code = "shader_type canvas_item;\nrender_mode blend_premul_alpha, unshaded;\nvoid fragment() {\n\tfloat a = smoothstep(0.6, 0.85, COLOR.a);\n\tCOLOR = vec4(%s * a, a);\n}\n" % renk
		var m := ShaderMaterial.new()
		m.shader = s
		_madde[renk] = m
	return _madde[renk]


func _ready() -> void:
	show_behind_parent = true
	material = _boya("vec3(1.0, 0.97, 0.8)")
	if hafif:
		return
	_ic = Node2D.new() # dış ışık
	_ic.show_behind_parent = true
	_ic.material = _boya("vec3(1.0, 0.85, 0.4)")
	_ic.draw.connect(_bas.bind(_ic, [5.0, 8.0, 11.0], 12))
	add_child(_ic)


func _process(_d: float) -> void:
	var o: float = koy.olcek
	if f._an != _an or f.hal != _hal or absf(o - _olcek) > 0.02:
		_an = f._an
		_hal = f.hal
		_olcek = o
		queue_redraw()
		if _ic:
			_ic.queue_redraw()
	if _ic:
		_ic.self_modulate = Color.WHITE * (0.13 + 0.04 * sin(koy.zaman * 5.0))


func _draw() -> void:
	_bas(self, [2.6], 8 if hafif else 14)


func _bas(c: Node2D, uzaklik: Array, n: int) -> void:
	var birim: float = koy.arayuz.ustu.o() / maxf(0.2, koy.olcek)
	for u: float in uzaklik:
		for i in n:
			f.cizim.ciz(c, f.hal, maxi(0, f._an), Transform2D(0.0, Vector2.from_angle(TAU * i / n) * u * birim) * f.taban())
