class_name Arayuz
extends CanvasLayer
## FPS sayacı ve seçilenin adı. Etiketin zemini sayfanın kendi resmidir.

const KAYNAKLAR := {"g": 1, "w": 3, "s": 4, "f": 2, "c": 0} # IconResourcesMC karesi, 0'dan (GameStatic/typeCostToFrame - 1)

const DUGMELER := {"BotonMove_MC": "Taşı", "BotonFlip_MC": "Çevir", "BotonDepo": "Depola", "BotonSell_MC": "Yükselt", "BotonKapi": "Aç", "pencere": "Aç"} # oyunun yapı menüsü (menuTools)

const SOL := {"NewsButtonGraphic": "Görevler", "CollButtonGraphic": "Menü"}
const SABIT := {"NewsButtonGraphic": "Görevler", "CollButtonGraphic": "Menü", "StoreButtonGraphic": "Dükkân", "GiftButtonGraphic": "Depo", "IconAssaultObjectivMC": "Ordu"} # bir şey seçili değilken

var ana: Node2D
var pencere: Pencere
var egitim: Egitim
var _sabit := {}
var _kur: Kur
var _ada: Tuval # adanın üst çubuğu
var _dugmeler := {} # ad -> [Figur, Label]
var _dugme_acik := false
var _bedel := ""
var _kapi := ""
var _pencere := ""
var _nufus: Label
var _sayi := {} # kaynak -> [Label, Figur]
var fps_y: Label
var etiket: Label
var durum: Label # açılış ve hata yazısı
var kat := 1.0
var pay := Vector4.ZERO # güvenli alanın dışında kalan kenarlar
var deneme_pay := Vector4.ZERO # yalnız bilgisayardaki denemede
var deneme_dpi := 0.0


func kur(a: Node2D) -> void:
	ana = a
	layer = 10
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
	durum = Label.new()
	durum.text = "Köy hazırlanıyor…"
	durum.mouse_filter = Control.MOUSE_FILTER_IGNORE
	durum.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	durum.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	durum.add_theme_constant_override("outline_size", 10)
	egitim = Egitim.new()
	_kur = Kur.new()
	pencere = Pencere.new()
	for t: Tuval in [egitim, _kur, pencere]:
		t.koy = a
		add_child(t)
	add_child(durum) # uyarılar pencerenin de üstünde


func tazele() -> void:
	for t: Tuval in [egitim, pencere]:
		t.tazele()
	if _ada:
		_ada.queue_redraw()
	_kur.queue_redraw()
	if _dugmeler.has("pencere"):
		_dugmeler["pencere"][0].queue_redraw()
	if _nufus:
		_nufus.queue_redraw()


func _zemin(ad: String, x: float, y: float, renk := Color.WHITE) -> StyleBoxTexture:
	var z := StyleBoxTexture.new()
	z.texture = load("res://varlik/%s.png" % ad)
	z.set_texture_margin_all(y)
	z.texture_margin_left = x
	z.texture_margin_right = x
	z.modulate_color = renk
	return z


func bildir(yazi: String, sure := 0.0) -> void:
	durum.text = yazi
	if sure > 0.0:
		await get_tree().create_timer(sure).timeout
		if durum.text == yazi:
			durum.text = ""


## Üst çubuk: oyunun kendi kaynak resimleri (IconResourcesMC) ve sayıları.
func kaynaklari_kur(c: Cizim) -> void:
	if c == null or not _sayi.is_empty():
		return
	var m := CanvasItemMaterial.new()
	m.blend_mode = CanvasItemMaterial.BLEND_MODE_PREMULT_ALPHA
	for k: String in KAYNAKLAR:
		var l := Label.new()
		l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		l.mouse_filter = Control.MOUSE_FILTER_IGNORE
		l.add_theme_color_override("font_color", Color(0.29, 0.15, 0.05))
		add_child(l)
		var f := Figur.new()
		f.kur(c, KAYNAKLAR[k])
		f.use_parent_material = false
		f.material = m
		add_child(f)
		_sayi[k] = [l, f]
	_nufus = Label.new()
	_nufus.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_nufus.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_nufus.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_nufus.add_theme_color_override("font_color", Color(0.29, 0.15, 0.05))
	_nufus.draw.connect(func() -> void: egitim.sigdir("nufus", Rect2(10 * kat, 4 * kat, 30 * kat, 32 * kat), Color.WHITE, _nufus))
	add_child(_nufus)
	for r: String in ["pencere", "kapat", "kart", "serit", "dugme", "c", "g", "f", "w", "s", "seviye", "sure"]:
		pencere.resim(r) # ilk açılışta hazır olsun
	move_child(pencere, -1)
	move_child(durum, -1)
	boyut(get_viewport().get_visible_rect().size)


func kaynaklar(v: Dictionary, seviye: Variant, fark := {}) -> void:
	for k: String in _sayi:
		_sayi[k][0].text = binlik(int(v.get(k, 0)))
		if int(fark.get(k, 0)) != 0:
			_ucur(k, int(fark[k]))


## Ödülü alınmamış görev sayısı düğmenin altında yazar.
func gorev_sayisi(n: int) -> void:
	if _sabit.has("NewsButtonGraphic"):
		var l: Label = _sabit["NewsButtonGraphic"][1]
		l.text = "Görevler" + (" (%d)" % n if n > 0 else "")
		l.add_theme_color_override("font_color", Color(1.0, 0.85, 0.3) if n > 0 else Color.WHITE)


func nufus(n: Array) -> void:
	if _nufus:
		_nufus.text = "%d/%d" % [int(n[0]), int(n[1])]


static func binlik(n: int) -> String:
	var s := str(absi(n))
	for i in range(s.length() - 3, 0, -3):
		s = s.insert(i, ".")
	return ("-" if n < 0 else "") + s


## Kazanılan ya da harcanan miktar sayının altında belirip söner.
func _ucur(k: String, n: int) -> void:
	var l: Label = _sayi[k][0]
	var y := Label.new()
	y.text = ("+" if n > 0 else "") + binlik(n)
	y.mouse_filter = Control.MOUSE_FILTER_IGNORE
	y.add_theme_font_override("font", l.get_theme_font("font"))
	y.add_theme_font_size_override("font_size", roundi(22 * kat))
	y.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	y.add_theme_constant_override("outline_size", roundi(6 * kat))
	y.position = l.position + Vector2(l.size.x * 0.4, l.size.y)
	add_child(y)
	var t := create_tween()
	t.tween_property(y, "position:y", y.position.y + 26 * kat, 1.2)
	t.parallel().tween_property(y, "modulate:a", 0.0, 1.2).set_ease(Tween.EASE_IN)
	t.tween_callback(y.queue_free)


## Alınan kaynak, resminden birkaç tane olup üstteki sayacına uçar; sayaç her varışta esner.
func ucan(k: String, yer: Vector2, n: int) -> void:
	if not _sayi.has(k) or pencere.resim(k) == null:
		return
	var l: Label = _sayi[k][0]
	var hedef := l.position + Vector2(26 * kat, l.size.y / 2.0)
	var boy := Vector2(52, 40) * kat
	for i in clampi(3 + n / 60, 4, 10):
		var r := TextureRect.new()
		r.texture = pencere.resim(k)
		r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		r.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		r.mouse_filter = Control.MOUSE_FILTER_IGNORE
		r.size = boy
		r.position = yer - boy / 2.0
		add_child(r)
		var sac := yer + Vector2.from_angle(randf() * TAU) * randf_range(30, 90) * kat
		var t := create_tween()
		t.tween_property(r, "position", sac - boy / 2.0, 0.22).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
		t.tween_property(r, "position", hedef - boy / 2.0, 0.42 + i * 0.05).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_CUBIC)
		t.tween_callback(func() -> void:
			r.queue_free()
			l.pivot_offset = l.size / 2.0
			l.scale = Vector2.ONE * 1.14
			create_tween().tween_property(l, "scale", Vector2.ONE, 0.25).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_BACK))


## Alınan ödülün resmi küçülerek Depo düğmesine uçar.
func depoya_ucan(ad: String, yer: Rect2) -> void:
	if pencere.resim(ad) == null:
		return
	var r := TextureRect.new()
	r.texture = pencere.resim(ad)
	r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	r.size = yer.size
	r.position = yer.position
	r.pivot_offset = r.size / 2.0
	add_child(r)
	var l: Label = _sabit["GiftButtonGraphic"][1]
	var hedef := l.position + Vector2(l.size.x / 2.0, -30 * kat)
	var t := create_tween()
	t.tween_property(r, "scale", Vector2.ONE * 1.12, 0.14).set_ease(Tween.EASE_OUT)
	t.tween_property(r, "position", hedef - r.size / 2.0, 0.5).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_CUBIC)
	t.parallel().tween_property(r, "scale", Vector2.ONE * 0.15, 0.5).set_ease(Tween.EASE_IN)
	t.tween_callback(r.queue_free)


## Yazılar ekran boyuna göre büyür; sık noktalı telefonda en az 48 dp (yaklaşık 7,5 mm) yüksekliktedir.
func boyut(b: Vector2) -> void:
	var nokta := float(DisplayServer.screen_get_dpi()) if OS.has_feature("mobile") else deneme_dpi
	kat = clampf(nokta * 0.3 / 52.0, minf(b.x, b.y * 1.6) / 1280.0, b.x * 0.6 / 480.0)
	var yazi: Font = load("res://varlik/yazi.ttf")
	for d: Control in [fps_y, etiket, durum]:
		d.add_theme_font_override("font", yazi)
		d.add_theme_font_size_override("font_size", roundi((20 if d != fps_y else 22) * kat))
	fps_y.add_theme_constant_override("outline_size", roundi(6 * kat))
	etiket.add_theme_stylebox_override("normal", _zemin("beyaz-hap", 12, 12))
	pay = deneme_pay
	if OS.has_feature("mobile"): # çentik ve sistem çubuğu: sol, üst, sağ, alt
		var g := Rect2(DisplayServer.get_display_safe_area())
		pay = Vector4(g.position.x, g.position.y, b.x - g.end.x, b.y - g.end.y).max(Vector4.ZERO)
	durum.size = Vector2(b.x, 40 * kat)
	durum.position = Vector2(0, b.y - pay.w - 176 * kat) # düğmelerin üstü
	var x := 12 * kat + pay.x
	for k: String in _sayi:
		var l: Label = _sayi[k][0]
		var f: Figur = _sayi[k][1]
		l.add_theme_font_override("font", yazi)
		l.add_theme_font_size_override("font_size", roundi(19 * kat))
		l.add_theme_stylebox_override("normal", _zemin("beyaz-hap", 12, 12))
		l.size = Vector2(150, 40) * kat
		l.position = Vector2(x, 10 * kat + pay.y)
		var s := f.cizim.sinir(f.hal, 0)
		f.scale = Vector2.ONE * minf(46 * kat / s.size.x, 38 * kat / s.size.y)
		f.position = l.position + Vector2(26 * kat, l.size.y / 2.0) - s.get_center() * f.scale.x
		x += 160 * kat
	if _nufus:
		_nufus.add_theme_font_override("font", yazi)
		_nufus.add_theme_font_size_override("font_size", roundi(19 * kat))
		_nufus.add_theme_stylebox_override("normal", _zemin("beyaz-hap", 12, 12))
		_nufus.size = Vector2(150, 40) * kat
		_nufus.position = Vector2(x, 10 * kat + pay.y)
	for t: Tuval in [egitim, _kur, pencere] + ([_ada] if _ada else []):
		t.kat = kat
		t.yazi = yazi
		t.size = b
		t.queue_redraw()
	pencere.tazele()
	var sag := 0
	var sol := 0
	for a: String in _sabit:
		if _ada: # ordu düğmesi solda, geri çekil sağda
			if a == "IconAssaultObjectivMC":
				_dugmeyi_koy(_sabit[a], Vector2(pay.x + 76 * kat, b.y - pay.w - 92 * kat), yazi)
			continue
		if SOL.has(a):
			_dugmeyi_koy(_sabit[a], Vector2(pay.x + (70 + sol * 124) * kat, b.y - pay.w - 92 * kat), yazi)
			sol += 1
			continue
		_dugmeyi_koy(_sabit[a], Vector2(b.x - pay.z - (70 + sag * 124) * kat, b.y - pay.w - 92 * kat), yazi)
		sag += 1
	var i := 0
	var acik := _dugmeler.keys().filter(_secenek)
	var n := acik.size()
	for a: String in acik: # 64 birim: en az 48 dp
		_dugmeyi_koy(_dugmeler[a], Vector2(b.x / 2.0 + (i - (n - 1) / 2.0) * 112 * kat, b.y - pay.w - 92 * kat), yazi)
		i += 1
	fps_y.size = Vector2(114, 34) * kat
	fps_y.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	fps_y.position = Vector2(b.x - 130 * kat - pay.z, 10 * kat + pay.y)


func _dugmeyi_koy(d: Array, orta: Vector2, yazi: Font) -> void:
	var l: Label = d[1]
	if d[0] is Tuval:
		(d[0] as Tuval).position = orta - Vector2(52, 36) * kat
		(d[0] as Tuval).size = Vector2(104, 68) * kat
		(d[0] as Tuval).queue_redraw()
	else:
		var f: Figur = d[0]
		var s := f.cizim.sinir(f.hal, 0)
		f.scale = Vector2.ONE * minf(64 * kat / s.size.y, 104 * kat / s.size.x)
		f.position = orta - s.get_center() * f.scale.x
	l.add_theme_font_override("font", yazi)
	l.add_theme_font_size_override("font_size", roundi(18 * kat))
	l.add_theme_constant_override("outline_size", roundi(6 * kat))
	l.add_theme_constant_override("line_spacing", roundi(-8 * kat))
	l.size = Vector2(112, 26) * kat
	l.position = orta + Vector2(-56, 33) * kat


func dugmeleri_kur(cizimler: Dictionary) -> void:
	var m := CanvasItemMaterial.new()
	m.blend_mode = CanvasItemMaterial.BLEND_MODE_PREMULT_ALPHA
	for a: String in DUGMELER.keys() + SABIT.keys():
		var f: CanvasItem
		if a == "pencere": # yapının penceresi: resmi yapıya göre değişir (istemcide RecuadroInfo)
			f = PencereDugmesi.new()
			f.koy = ana
		elif cizimler.get(a) == null:
			continue
		else:
			f = Figur.new()
			f.kur(cizimler[a], 0)
			f.use_parent_material = false
			f.material = m
		add_child(f)
		var l := Label.new()
		l.text = DUGMELER.get(a, SABIT.get(a))
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		l.mouse_filter = Control.MOUSE_FILTER_IGNORE
		l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
		add_child(l)
		if SABIT.has(a):
			_sabit[a] = [f, l]
		else:
			_dugmeler[a] = [f, l]
	move_child(pencere, -1)
	move_child(durum, -1)
	dugmeleri_goster(false)
	boyut(get_viewport().get_visible_rect().size)


## Seçili yapıda bu düğme var mı: yükseltilemeyenin yükseltme, kapı olmayanın kapı düğmesi çıkmaz.
func _secenek(a: String) -> bool:
	return not (a == "BotonSell_MC" and _bedel == "") and not (a == "BotonKapi" and _kapi == "") and not (a == "pencere" and _pencere == "")


## bedel: yükseltmenin bedeli ya da ""; kapi: sur kapısında "Aç" ya da "Kapat".
func dugmeleri_goster(acik: bool, bedel := "", kapi := "", pencere_ := "") -> void:
	_dugme_acik = acik
	_pencere = pencere_
	if _dugmeler.has("pencere"):
		(_dugmeler["pencere"][0] as PencereDugmesi).ad = pencere_
	_bedel = bedel
	_kapi = kapi
	if _dugmeler.has("BotonKapi"):
		_dugmeler["BotonKapi"][1].text = kapi
		(_dugmeler["BotonKapi"][0] as Figur).kareyi_sec(1 if kapi == "Kapat" else 0)
	if _dugmeler.has("BotonSell_MC"):
		_dugmeler["BotonSell_MC"][1].text = DUGMELER["BotonSell_MC"] + "\n" + bedel
	for a: String in _dugmeler:
		for d: CanvasItem in _dugmeler[a]:
			d.visible = acik and _secenek(a)
	boyut(get_viewport().get_visible_rect().size)


## Taşırken yalnız vazgeçme düğmesi kalır.
func tasima(acik: bool, yeni := false) -> void:
	_kur.visible = acik and yeni
	_kur.queue_redraw()
	egitim.visible = not acik and (egitim.yapi != null or egitim.birlik != null)
	for a: String in _sabit:
		for d: CanvasItem in _sabit[a]:
			d.visible = not acik
	if yeni:
		bildir("Yerine sürükle, sonra Kur'a dokun.")
		return
	_kur.visible = false
	for a: String in _dugmeler:
		for d: CanvasItem in _dugmeler[a]:
			d.visible = _dugme_acik and (a == "BotonMove_MC" or not acik and _secenek(a))
	if _dugmeler.has("BotonMove_MC"):
		_dugmeler["BotonMove_MC"][1].text = "Vazgeç" if acik else DUGMELER["BotonMove_MC"]
	bildir("Sürükle ya da yeni yerine dokun." if acik else "")


## Noktadaki düğmenin adı, yoksa "".
func dugme(nokta: Vector2) -> String:
	if _kur.visible:
		return "kur" if _kur.kur.has_point(nokta) else ("BotonMove_MC" if _kur.vazgec.has_point(nokta) else "")
	if _ada and (_ada as AdaUstu).cekil.has_point(nokta):
		return "cekil"
	if egitim.visible:
		for i in range(egitim.alanlar.size() - 1, -1, -1):
			if (egitim.alanlar[i][0] as Rect2).has_point(nokta):
				return "egitim%d" % i
	var hepsi := _dugmeler.merged(_sabit)
	for a: String in hepsi:
		var l: Label = hepsi[a][1]
		if l.visible and Rect2(l.position - Vector2(0, 66 * kat), Vector2(112, 96) * kat).has_point(nokta):
			return a
	return ""


## Adada yalnız ordu düğmesi ve adanın üst çubuğu kalır.
func ada_kipi(u: Tuval) -> void:
	_ada = u
	u.visible = true
	move_child(u, pencere.get_index())
	for d: Array in _sayi.values():
		d[0].visible = false
		d[1].visible = false
	_nufus.visible = false
	for a: String in _sabit:
		for d: CanvasItem in _sabit[a]:
			d.visible = a == "IconAssaultObjectivMC"
	boyut(get_viewport().get_visible_rect().size)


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
	if etiket.get_rect().intersects(fps_y.get_rect()):
		etiket.position.y = fps_y.get_rect().end.y + 8 * kat


func _process(_d: float) -> void:
	fps_y.text = "%d FPS" % roundi(ana.fps)


## İstemcinin yapı penceresi düğmesi (EP_Market_MC.btMarket): oyunun RecuadroInfo resimleri.
class PencereDugmesi:
	extends Tuval
	const RESIM := {"pazar": "market", "dost_pazari": "market", "zaman": "timemachine", "buyuler": "magic", "mezarlik": "graveyard", "kahramanlar": "graveyard",
		"diriltme": "graveyard", "birim_deposu": "warehouse", "kazan": "soulmixer", "adalar": "harbour", "askere_alma": "allies",
		"ulu_kilise": "allies", "yuvarlak_masa": "allies", "sosyal": "allies", "hava": "weather"}
	var ad := ""

	func _draw() -> void:
		if ad != "":
			sigdir("v/%s.png" % RESIM.get(ad, "dragonnest"), Rect2(Vector2.ZERO, size))


## Yeni eşya yerleştirilirken alttaki iki düğme.
class Kur:
	extends Tuval
	var kur: Rect2
	var vazgec: Rect2

	func _draw() -> void:
		alanlar.clear()
		var y: float = size.y - koy.arayuz.pay.w - 96 * kat
		kur = Rect2(size.x / 2.0 + 8 * kat, y, 200 * kat, 62 * kat)
		vazgec = Rect2(size.x / 2.0 - 208 * kat, y, 200 * kat, 62 * kat)
		dugme("Kur", kur, Callable())
		dugme("Vazgeç", vazgec, Callable())
