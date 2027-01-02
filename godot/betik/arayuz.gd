class_name Arayuz
extends CanvasLayer
## FPS sayacı ve seçilenin adı. Etiketin zemini sayfanın kendi resmidir.

const DUGMELER := {"BotonMove_MC": "Taşı", "BotonFlip_MC": "Çevir", "BotonDepo": "Depola", "BotonSell_MC": "Yükselt", "BotonKapi": "Aç", "pencere": "Aç"} # oyunun yapı menüsü (menuTools)

const SABIT := {"IconAssaultObjectivMC": "Ordu"} # birlik seçiliyken ve adada

const KALICI := ["pencere", "kapat", "kart", "serit", "dugme", "c", "g", "f", "w", "s", "seviye", "sure", "parcalar/yesil", "parcalar/mavi", "parcalar/tomar", "parcalar/ahsap", "cevreli/hediye", "cevreli/%d" % KoyUstu.SANDIK, "cevreli/%d" % KoyUstu.PAZAR, "asil/%d" % KoyUstu.SANDIK, "asil/%d" % KoyUstu.MIZRAKCI] # köy ekranı da bunları çizer: pencere kapanınca bellekten atılmaz, yoksa yerinde beyaz kare kalır
var ana: Node2D
var pencere: Pencere
var egitim: Egitim
var ustu: KoyUstu # köyün sabit yazıları ve düğmeleri
var _haberde := "" # ekrandaki duyuru
var _haberler: PackedStringArray = [] # pencere açıkken gelen köy duyuruları
var _donuk: TextureRect # pencere açıkken köyün durgun resmi
var _durgun: SubViewport
var _sabit := {}
var _kur: Kur
var _ada: Tuval # adanın üst çubuğu
var _dugmeler := {} # ad -> [Figur, Label]
var _dugme_acik := false
var _bedel := ""
var _kapi := ""
var _pencere := ""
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
	fps_y.visible = false # Menü'den açılır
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
	_donuk = TextureRect.new()
	_donuk.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_donuk.visible = false
	add_child(_donuk)
	ustu = KoyUstu.new()
	egitim = Egitim.new()
	_kur = Kur.new()
	pencere = Pencere.new()
	for t: Tuval in [egitim, ustu, _kur, pencere]:
		t.koy = a
		add_child(t)
	ustu.visible = true
	pencere.visibility_changed.connect(_pencere_acildi)
	add_child(durum) # uyarılar pencerenin de üstünde


## Pencere açıkken köy her karede yeniden çizilmez: o anki görüntüsü bir kez alınır, köy gizlenir (hesabı sürer).
func _pencere_acildi() -> void:
	if not pencere.visible:
		ana.dunya.visible = true
		_donuk.visible = false
		return
	if _donuk.visible or not ana.hazir:
		return
	var b := Vector2i(get_viewport().get_visible_rect().size)
	if _durgun == null:
		_durgun = SubViewport.new()
		_durgun.render_target_clear_mode = SubViewport.CLEAR_MODE_ALWAYS
		_durgun.disable_3d = true
		_durgun.gui_disable_input = true
		add_child(_durgun)
		_durgun.world_2d = get_viewport().world_2d
		_donuk.texture = _durgun.get_texture()
	_durgun.size = b
	_durgun.canvas_transform = get_viewport().canvas_transform
	_durgun.render_target_update_mode = SubViewport.UPDATE_ONCE
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	if pencere.visible:
		_donuk.size = b
		_donuk.visible = true
		ana.dunya.visible = false


func tazele() -> void:
	ustu.queue_redraw()
	for t: Tuval in [egitim, pencere]:
		t.tazele()
	if _ada:
		_ada.queue_redraw()
	_kur.queue_redraw()
	if _dugmeler.has("pencere"):
		_dugmeler["pencere"][0].queue_redraw()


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
	var b := get_viewport().get_visible_rect().size
	if pencere.visible and yazi != "": # pencerede koyu zemin üstünde, ortada: düğmenin üstüne binip okunmaz olmasın
		var z := StyleBoxFlat.new()
		z.bg_color = Color(0.08, 0.04, 0.02, 0.88)
		z.set_corner_radius_all(roundi(14 * kat))
		durum.add_theme_stylebox_override("normal", z)
		durum.add_theme_font_size_override("font_size", roundi(28 * kat))
		durum.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		durum.size = Vector2(0, 0)
		durum.size = durum.get_combined_minimum_size() + Vector2(52, 16) * kat
		durum.position = Vector2((b.x - durum.size.x) / 2.0, b.y * 0.55 - durum.size.y / 2.0)
	else: # köyde üst çubuğun altında
		durum.remove_theme_stylebox_override("normal")
		durum.add_theme_font_size_override("font_size", roundi(20 * kat))
		durum.size = Vector2(b.x, 0)
		durum.position = Vector2(0, pay.y + 130 * ustu.o())
	if sure > 0.0:
		await get_tree().create_timer(sure).timeout
		if durum.text == yazi:
			bildir("")


## Köyde olan bitenin duyurusu. Açık pencerenin üstüne yazılmaz, pencere kapanınca özeti gösterilir; pencerenin kendi uyarısı `bildir`dir.
func haber(yazi: String) -> void:
	if pencere.visible:
		_haberler.append(yazi)
	else:
		_haberde = yazi
		bildir(yazi, 4.0)


## Birikenler tekse kendisi, çoksa sonuncusu ve sayısı.
func haberleri_soyle() -> void:
	if pencere.visible or _haberler.is_empty():
		return
	_haberde = _haberler[-1] + ("" if _haberler.size() == 1 else "\nSen bakarken %d duyuru oldu." % _haberler.size())
	bildir(_haberde, 4.0)
	_haberler.clear()


func kaynaklari_kur() -> void:
	for r: String in KALICI:
		pencere.resim(r) # ilk açılışta hazır olsun


func kaynaklar(v: Dictionary, _seviye: Variant, fark := {}) -> void:
	for k: String in KoyUstu.SAYAC:
		if k != "nufus":
			ustu.sayi[k] = binlik(int(v.get(k, 0)))
			if int(fark.get(k, 0)) != 0:
				_ucur(k, int(fark[k]))
	ustu.queue_redraw()


func gorev_sayisi(n: int) -> void:
	ustu.odul_bekleyen = n
	ustu.queue_redraw()


func nufus(n: Array) -> void:
	ustu.sayi["nufus"] = "%d/%d" % [int(n[0]), int(n[1])]
	ustu.queue_redraw()


static func binlik(n: int) -> String:
	var s := str(absi(n))
	for i in range(s.length() - 3, 0, -3):
		s = s.insert(i, ".")
	return ("-" if n < 0 else "") + s


## Kazanılan ya da harcanan miktar sayının altında belirip söner.
func _ucur(k: String, n: int) -> void:
	var r := ustu.yeri(k)
	if r.size == Vector2.ZERO:
		return
	var y := Label.new()
	y.text = ("+" if n > 0 else "") + binlik(n)
	y.mouse_filter = Control.MOUSE_FILTER_IGNORE
	y.add_theme_font_override("font", load("res://varlik/yazi.ttf"))
	y.add_theme_font_size_override("font_size", roundi(22 * kat))
	y.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	y.add_theme_constant_override("outline_size", roundi(6 * kat))
	y.position = Vector2(r.position.x + r.size.x * 0.3, r.end.y)
	add_child(y)
	var t := create_tween()
	t.tween_property(y, "position:y", y.position.y + 26 * kat, 1.2)
	t.parallel().tween_property(y, "modulate:a", 0.0, 1.2).set_ease(Tween.EASE_IN)
	t.tween_callback(y.queue_free)


## Alınan kaynak, resminden birkaç tane olup üstteki sayacına uçar; sayaç her varışta esner.
func ucan(k: String, yer: Vector2, n: int) -> void:
	if not ustu.sayi.has(k) or pencere.resim(k) == null:
		return
	var s := ustu.yeri(k)
	var hedef := s.position + Vector2(s.size.y / 2.0, s.size.y / 2.0)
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
			ustu.esnet(k))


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
	var hedef := ustu.yeri("GiftButtonGraphic").get_center()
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
	ustu.size = b
	durum.position = Vector2(0, pay.y + 130 * ustu.o())
	for t: Tuval in [egitim, ustu, _kur, pencere] + ([_ada] if _ada else []):
		t.kat = kat
		t.yazi = yazi
		t.size = b
		t.queue_redraw()
	pencere.tazele()
	var o := ustu.o()
	if _sabit.has("IconAssaultObjectivMC"): # adada solda, köyde birliğin değerlerinin sağında
		_dugmeyi_koy(_sabit["IconAssaultObjectivMC"], Vector2(pay.x + 76 * kat, b.y - pay.w - 92 * kat) if _ada else Vector2(pay.x + 1290 * o, b.y - pay.w - 108 * o), yazi, 0.0 if _ada else o)
	var i := 0
	for a: String in _dugmeler.keys().filter(_secenek):
		_dugmeyi_koy(_dugmeler[a], Vector2(pay.x + (745 + i * 120) * o, b.y - pay.w - 108 * o), yazi, o)
		i += 1
	fps_y.size = Vector2(114, 34) * kat
	fps_y.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	fps_y.position = Vector2(b.x - 130 * kat - pay.z, 10 * kat + pay.y)


## o: köy ekranının ölçeği; 0: adanın eski ölçeği.
func _dugmeyi_koy(d: Array, orta: Vector2, yazi: Font, o := 0.0) -> void:
	var l: Label = d[1]
	var k := kat if o == 0.0 else o * 1.1
	if d[0] is Tuval:
		(d[0] as Tuval).position = orta - Vector2(52, 36) * k
		(d[0] as Tuval).size = Vector2(104, 68) * k
		(d[0] as Tuval).queue_redraw()
	else:
		var f: Figur = d[0]
		var s := f.cizim.sinir(f.hal, 0)
		f.scale = Vector2.ONE * minf(64 * k / s.size.y, 104 * k / s.size.x)
		f.position = orta - s.get_center() * f.scale.x
	l.add_theme_font_override("font", yazi)
	l.add_theme_font_size_override("font_size", roundi(18 * kat if o == 0.0 else 22 * o))
	l.add_theme_constant_override("outline_size", roundi(6 * k))
	l.add_theme_constant_override("line_spacing", roundi(-8 * k))
	l.size = Vector2(112, 26) * k
	l.position = orta + Vector2(-56, 33) * k


func dugmeleri_kur(cizimler: Dictionary) -> void:
	var m := CanvasItemMaterial.new()
	m.blend_mode = CanvasItemMaterial.BLEND_MODE_PREMULT_ALPHA
	for a: String in DUGMELER.keys() + SABIT.keys():
		var f: CanvasItem
		if a == "pencere": # yapının penceresi: resmi yapıya göre değişir (istemcide RecuadroInfo)
			f = PencereDugmesi.new()
			f.koy = ana
		elif a == "BotonDepo": # oyunun düğmesindeki resimde İngilizce "STORE" yazar; yerine Depo düğmesindeki sandık
			f = DepolaDugmesi.new()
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
		l.add_theme_color_override("font_color", Color(1.0, 0.95, 0.85))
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
	_sabitleri_goster()
	boyut(get_viewport().get_visible_rect().size)


func _sabitleri_goster() -> void:
	for a: String in _sabit:
		for d: CanvasItem in _sabit[a]:
			d.visible = _ada != null or not ustu.sade and egitim.visible and egitim.birlik != null


## Taşırken yalnız vazgeçme düğmesi kalır.
func tasima(acik: bool, yeni := false) -> void:
	_kur.visible = acik and yeni
	_kur.queue_redraw()
	egitim.visible = not acik and (egitim.yapi != null or egitim.birlik != null)
	ustu.sade = acik
	ustu.queue_redraw()
	_sabitleri_goster()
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
	var hepsi := _dugmeler.duplicate()
	if _sabit.has("IconAssaultObjectivMC"):
		hepsi["IconAssaultObjectivMC"] = _sabit["IconAssaultObjectivMC"]
	for a: String in hepsi:
		var l: Label = hepsi[a][1]
		if l.visible and Rect2(l.position - Vector2(0, 2.55 * l.size.y), l.size * Vector2(1.0, 3.9)).has_point(nokta):
			return a
	if egitim.visible:
		for i in range(egitim.alanlar.size() - 1, -1, -1):
			if (egitim.alanlar[i][0] as Rect2).has_point(nokta):
				return "egitim%d" % i
	return ustu.dugmesi(nokta)


## Adada yalnız ordu düğmesi ve adanın üst çubuğu kalır.
func ada_kipi(u: Tuval) -> void:
	_ada = u
	u.visible = true
	move_child(u, pencere.get_index())
	_sabitleri_goster()
	boyut(get_viewport().get_visible_rect().size)


func goster(ad: String) -> void:
	egitim.baslik = ad # köyde alt şeritte, adada seçilenin üstünde yazar
	etiket.visible = ad != "" and _ada != null
	etiket.text = ad
	etiket.size = Vector2.ZERO
	etiket.size = Vector2(etiket.get_minimum_size().x + 44 * kat, 50 * kat)


func etiketi_koy(yer: Vector2, kutu: Rect2) -> void:
	var b := get_viewport().get_visible_rect().size
	etiket.visible = _ada != null and kutu.intersects(Rect2(Vector2.ZERO, b)) # seçilen ekrandan çıktıysa adı kenarda asılı kalmaz
	var sinir := Rect2(Vector2.ZERO, b).grow_individual(-pay.x, -pay.y, -pay.z, -pay.w).grow(-8)
	etiket.position = (yer - Vector2(etiket.size.x / 2.0, etiket.size.y + 8 * kat)).clamp(sinir.position, sinir.end - etiket.size)
	if etiket.get_rect().intersects(fps_y.get_rect()):
		etiket.position.y = fps_y.get_rect().end.y + 8 * kat


func _process(_d: float) -> void:
	fps_y.text = "%d FPS" % roundi(ana.fps)
	if _haberde != "" and pencere.visible: # duyuru okunurken pencere açıldı: başlığın üstünde kalmasın
		if durum.text == _haberde:
			bildir("")
		_haberde = ""


## İstemcinin yapı penceresi düğmesi (EP_Market_MC.btMarket): oyunun RecuadroInfo resimleri.
class PencereDugmesi:
	extends Tuval
	const RESIM := {"pazar": "market", "dost_pazari": "market", "zaman": "timemachine", "buyuler": "magic", "mezarlik": "graveyard", "kahramanlar": "graveyard",
		"diriltme": "graveyard", "birim_deposu": "warehouse", "kazan": "soulmixer", "adalar": "harbour", "askere_alma": "allies",
		"ulu_kilise": "allies", "yuvarlak_masa": "allies", "sosyal": "allies", "hava": "weather"}
	const LEVHA := {"allies": 77, "dragonnest": 60, "graveyard": 62, "harbour": 80, "magic": 58, "market": 69, "soulmixer": 75, "timemachine": 81,
		"warehouse": 68, "weather": 70} # resmin altındaki İngilizce levhanın başladığı satır: oradan aşağısı alınmaz
	var ad := ""

	func _draw() -> void:
		if ad == "":
			return
		var r := DepolaDugmesi.zemini(self)
		var a: String = RESIM.get(ad, "dragonnest")
		var t := resim("v/%s.png" % a)
		if t:
			var b := Vector2(t.get_width(), LEVHA[a])
			var ic := r.grow(-size.y * 0.055)
			var yan := b.x * 0.07 # iki yandan biraz kırpılır: resim kutuya büyük sığsın
			var s := Vector2(ic.size.x, ic.size.x * b.y / (b.x - 2 * yan)) # tabana oturur
			draw_texture_rect_region(t, Rect2(ic.position.x, ic.end.y - s.y, s.x, s.y), Rect2(yan, 0, b.x - 2 * yan, b.y))


## Yeni eşya yerleştirilirken alttaki iki düğme.
class DepolaDugmesi:
	extends Tuval

	static func zemini(c: Tuval) -> Rect2:
		var y := c.size.y
		var r := Rect2(c.size.x / 2.0 - y / 2.0, 0, y, y).grow(-y * 0.02)
		DukkanRafi.kutu(c, r, Color.WHITE, y * 0.06, y * 0.055, Color8(0x5a, 0x2c, 0x22))
		return r

	func _draw() -> void:
		var r := zemini(self)
		sigdir("asil/%d" % KoyUstu.SANDIK, r.grow(-size.y * 0.1))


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
