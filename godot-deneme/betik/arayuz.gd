class_name Arayuz
extends CanvasLayer
## Düğmeler, FPS sayacı ve seçilenin adı. Düğme ve etiket zeminleri oyunun kendi resimleridir.

var ana: Node2D
var vakit_d: Button
var efekt_d: Button
var fps_y: Label
var etiket: Label
var kat := 1.0
var pay := Vector4.ZERO # güvenli alanın dışında kalan kenarlar
var deneme_pay := Vector4.ZERO # yalnız bilgisayardaki denemede
var deneme_dpi := 0.0


func kur(a: Node2D) -> void:
	ana = a
	layer = 10
	vakit_d = _dugme(func() -> void:
		ana.vakti_sec(ana.SIRA[(ana.SIRA.find(ana.vakit) + 1) % ana.SIRA.size()])
		_yaz())
	efekt_d = _dugme(func() -> void:
		ana.efektleri_ac(not ana.efekt_acik)
		_yaz())
	fps_y = Label.new()
	fps_y.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	fps_y.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(fps_y)
	etiket = Label.new()
	etiket.visible = false
	etiket.mouse_filter = Control.MOUSE_FILTER_IGNORE
	etiket.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	etiket.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	etiket.add_theme_color_override("font_color", Color(0.29, 0.15, 0.05))
	add_child(etiket)
	_yaz()


func _zemin(ad: String, x: float, y: float, renk := Color.WHITE) -> StyleBoxTexture:
	var z := StyleBoxTexture.new()
	z.texture = load("res://varlik/%s.png" % ad)
	z.set_texture_margin_all(y)
	z.texture_margin_left = x
	z.texture_margin_right = x
	z.modulate_color = renk
	return z


func _dugme(is_: Callable) -> Button:
	var d := Button.new()
	d.focus_mode = Control.FOCUS_NONE
	d.add_theme_stylebox_override("normal", _zemin("kahve-dugme", 14, 10))
	d.add_theme_stylebox_override("hover", _zemin("kahve-dugme", 14, 10))
	d.add_theme_stylebox_override("pressed", _zemin("kahve-dugme", 14, 10, Color(0.75, 0.75, 0.75)))
	for r in ["font_color", "font_hover_color", "font_pressed_color"]:
		d.add_theme_color_override(r, Color(1.0, 0.93, 0.74))
	d.pressed.connect(is_)
	add_child(d)
	return d


func _yaz() -> void:
	vakit_d.text = "Vakit: " + ana.vakit
	efekt_d.text = "Efektler: " + ("Açık" if ana.efekt_acik else "Kapalı")


## Düğmeler ekran boyuna göre büyür; sık noktalı telefonda en az 48 dp (yaklaşık 7,5 mm) yüksekliktedir.
func boyut(b: Vector2) -> void:
	var nokta := float(DisplayServer.screen_get_dpi()) if OS.has_feature("mobile") else deneme_dpi
	kat = clampf(nokta * 0.3 / 52.0, minf(b.x, b.y * 1.6) / 1280.0, b.x * 0.6 / 480.0)
	var yazi: Font = load("res://varlik/yazi.ttf")
	for d: Control in [vakit_d, efekt_d, fps_y, etiket]:
		d.add_theme_font_override("font", yazi)
		d.add_theme_font_size_override("font_size", roundi((20 if d != fps_y else 22) * kat))
	fps_y.add_theme_constant_override("outline_size", roundi(6 * kat))
	etiket.add_theme_stylebox_override("normal", _zemin("beyaz-hap", 12, 12))
	pay = deneme_pay
	if OS.has_feature("mobile"): # çentik ve sistem çubuğu: sol, üst, sağ, alt
		var g := Rect2(DisplayServer.get_display_safe_area())
		pay = Vector4(g.position.x, g.position.y, b.x - g.end.x, b.y - g.end.y).max(Vector4.ZERO)
	var sol := 16.0 * kat + pay.x
	vakit_d.size = Vector2(232, 52) * kat
	vakit_d.position = Vector2(sol, b.y - 66 * kat - pay.w)
	efekt_d.size = Vector2(206, 52) * kat
	efekt_d.position = Vector2(sol + 242 * kat, b.y - 66 * kat - pay.w)
	fps_y.size = Vector2(114, 34) * kat
	fps_y.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	fps_y.position = Vector2(b.x - 130 * kat - pay.z, 10 * kat + pay.y)


func goster(ad: String) -> void:
	etiket.visible = ad != ""
	etiket.text = ad
	etiket.size = Vector2.ZERO
	etiket.size = Vector2(etiket.get_minimum_size().x + 44 * kat, 50 * kat)


func etiketi_koy(yer: Vector2, kutu: Rect2) -> void:
	var b := get_viewport().get_visible_rect().size
	etiket.visible = kutu.intersects(Rect2(Vector2.ZERO, b)) # seçilen ekrandan çıktıysa adı kenarda asılı kalmaz
	var sinir := Rect2(Vector2.ZERO, b).grow_individual(-pay.x, -pay.y, -pay.z, -pay.w).grow(-8)
	etiket.position = (yer - Vector2(etiket.size.x / 2.0, etiket.size.y + 8 * kat)).clamp(sinir.position, sinir.end - etiket.size)
	for d: Control in [vakit_d, efekt_d]: # düğmenin üstüne binmesin
		if etiket.get_rect().intersects(d.get_rect()):
			etiket.position.y = d.position.y - etiket.size.y - 8 * kat
	if etiket.get_rect().intersects(fps_y.get_rect()):
		etiket.position.y = fps_y.get_rect().end.y + 8 * kat


func _process(_d: float) -> void:
	fps_y.text = "%d FPS" % roundi(ana.fps)
