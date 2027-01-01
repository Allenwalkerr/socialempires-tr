class_name Pencere
extends Tuval
## Dükkân ve depo: oyunun parşömen penceresi (StoreMC). Kartların zemini depo kartıdır (GiftButtonMC).

const KART := Vector2(128, 181)

var tur := "" # "dukkan", "depo", "soru"
var veri := {}
var kategori := 0
var alt := 0
var _ic: Control # kaydırılan bölüm
var _ic_alan := [] # [Rect2, Callable]
var _kay := 0.0
var _hiz := 0.0
var _son := 0.0
var _basilan := Vector2.ZERO
var _surukledi := 0.0
var _basili := false
var _liste := []


func _init() -> void:
	super()
	_ic = Control.new()
	_ic.clip_contents = true
	_ic.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_ic)
	_ic.draw.connect(_ic_ciz)


func ac(t: String) -> void:
	if tur == "soru":
		veri = {}
	tur = t
	visible = true
	_kay = 0.0
	_hiz = 0.0
	tazele()
	var v: Variant = await koy.sunucu.json("/godot/dukkan")
	if v == null:
		kapat()
		koy.arayuz.bildir("Açılamadı, yeniden dene.", 2.5)
		return
	veri = v
	_suz()


## Başlık, yazı, resim ve düğmeler. secenek: [[yazı, ne yapar, [kaynak türü, bedel] ya da []]...]
func sor(baslik: String, metin: String, secenek: Array, resim_ := "") -> void:
	tur = "soru"
	visible = true
	_kay = 0.0
	_liste = []
	veri = {"baslik": baslik, "metin": metin, "secenek": secenek, "resim": resim_}
	tazele()


func _soru_ciz(r: Rect2) -> void:
	yaz(veri.baslik, Rect2(r.position + Vector2(40, 14) * kat, Vector2(r.size.x - 120 * kat, 52 * kat)), 30 * kat)
	var n: int = veri.secenek.size()
	var alt_boy := 128.0 * kat if veri.secenek.any(func(s: Array) -> bool: return not s[2].is_empty()) else 90.0 * kat
	var g := Rect2(r.position + Vector2(40, 84) * kat, Vector2(r.size.x - 80 * kat, r.size.y - 110 * kat - alt_boy))
	if veri.resim != "":
		sigdir(veri.resim, Rect2(g.position, Vector2(g.size.x, g.size.y * 0.55)))
		g = g.grow_side(SIDE_TOP, -g.size.y * 0.58)
	yaz(veri.metin, g, 24 * kat, KAHVE, HORIZONTAL_ALIGNMENT_CENTER, 6)
	var en := minf(250 * kat, (r.size.x - 80 * kat) / n - 14 * kat)
	var x := r.get_center().x - (en + 14 * kat) * n / 2.0 + 7 * kat
	for s: Array in veri.secenek:
		if not s[2].is_empty():
			bedel(s[2][0], int(s[2][1]), Rect2(x + en * 0.2, r.end.y - 130 * kat, en * 0.7, 30 * kat))
		dugme(s[0], Rect2(x, r.end.y - 94 * kat, en, 58 * kat), _sec.bind(s))
		x += en + 14 * kat


func _sec(s: Array) -> void:
	if not s[2].is_empty() and not koy.yeter(int(s[2][1]), s[2][0]):
		koy.arayuz.bildir("Yeterli %s yok." % koy.veri.yazi.get(s[2][0], "kaynak"), 2.5)
		return
	kapat()
	(s[1] as Callable).call()


func kapat() -> void:
	visible = false
	_basili = false


func tazele() -> void:
	if visible:
		queue_redraw()
		_ic.queue_redraw()


func _suz() -> void:
	if tur == "soru": # yanıt beklenirken başka pencere açıldı
		return
	_kay = 0.0
	_hiz = 0.0
	if veri.is_empty():
		return
	if tur == "depo":
		_liste = veri.depo
	else:
		var k: Dictionary = veri.kategori[kategori]
		_liste = veri.urun.filter(func(u: Dictionary) -> bool: return int(u.kat) == int(k.id) and (alt == 0 or int(u.alt) == alt))
	tazele()


func cerceve() -> Rect2:
	var b := size
	var p: Vector4 = koy.arayuz.pay
	var ic := Rect2(p.x, p.y, b.x - p.x - p.z, b.y - p.y - p.w)
	if tur == "soru":
		var s := Vector2(minf(ic.size.x - 16 * kat, 680 * kat), minf(ic.size.y - 20 * kat, (480 if veri.resim != "" else 360) * kat))
		return Rect2(ic.get_center() - s / 2.0, s)
	var o := Vector2(minf(ic.size.x - 16 * kat, 1160 * kat), ic.size.y - 62 * kat - 12 * kat)
	return Rect2(Vector2(ic.get_center().x - o.x / 2.0, ic.position.y + 58 * kat), o) # kaynak sayıları üstte görünür kalır


func _draw() -> void:
	alanlar.clear()
	var r := cerceve()
	draw_rect(Rect2(Vector2.ZERO, size), Color(0, 0, 0, 0.35))
	zemin("pencere", r, Vector4(70, 130, 70, 70), kat * 0.8)
	var x := r.end.x - 66 * kat
	var k := Rect2(x, r.position.y + 12 * kat, 52 * kat, 52 * kat)
	sigdir("kapat", k.grow(-4 * kat))
	alanlar.append([k, kapat])
	if tur == "soru":
		_ic.size = Vector2.ZERO
		_soru_ciz(r)
		return
	var ust := Rect2(r.position + Vector2(22, 12) * kat, Vector2(x - r.position.x - 30 * kat, 52 * kat))
	var g := Rect2(r.position + Vector2(40, 108) * kat, r.size - Vector2(80, 146) * kat)
	if veri.is_empty():
		yaz("Açılıyor…", g, 24 * kat)
	elif tur == "depo":
		yaz("Depo", ust, 30 * kat)
		if _liste.is_empty():
			yaz("Depo boş.", g, 24 * kat)
	else:
		var n: int = veri.kategori.size()
		for i in n:
			var s := Rect2(ust.position + Vector2(i * ust.size.x / n, 0), Vector2(ust.size.x / n - 6 * kat, ust.size.y))
			if i == kategori:
				zemin("serit", s, Vector4(16, 14, 16, 14), kat)
			yaz(veri.kategori[i].ad, s.grow(-6 * kat), 21 * kat, KAHVE if i == kategori else SOLUK)
			alanlar.append([s, _kategori_sec.bind(i)])
		var altlar: Array = [[0, "Hepsi"]] + veri.kategori[kategori].alt
		var xa := g.position.x
		for a: Array in altlar:
			var en := yazi.get_string_size(a[1], HORIZONTAL_ALIGNMENT_LEFT, -1, roundi(18 * kat)).x + 34 * kat
			var s := Rect2(xa, r.position.y + 66 * kat, en, 44 * kat)
			if int(a[0]) == alt:
				zemin("serit", s.grow_individual(0, -4 * kat, 0, -4 * kat), Vector4(16, 14, 16, 14), kat * 0.8)
			yaz(a[1], s.grow(-6 * kat), 18 * kat, KAHVE if int(a[0]) == alt else SOLUK)
			alanlar.append([s, _alt_sec.bind(int(a[0]))])
			xa += en + 4 * kat
	_ic.position = g.position
	_ic.size = g.size


func _kategori_sec(i: int) -> void:
	kategori = i
	alt = 0
	_suz()


func _alt_sec(a: int) -> void:
	alt = a
	_suz()


func _olcu() -> Array: # [sütun, kart boyu, adım]
	var k := KART * 1.28 * kat
	var n := maxi(1, int((_ic.size.x + 10 * kat) / (k.x + 10 * kat)))
	return [n, k, Vector2(_ic.size.x / n, k.y + 12 * kat)]


func _en_cok() -> float:
	var o := _olcu()
	return maxf(0.0, ceilf(_liste.size() / float(o[0])) * o[2].y - _ic.size.y)


func _ic_ciz() -> void:
	_ic_alan.clear()
	if veri.is_empty() or tur == "soru":
		return
	var o := _olcu()
	for i in _liste.size():
		var p := Vector2(i % o[0] * o[2].x + (o[2].x - o[1].x) / 2.0, i / o[0] * o[2].y - _kay)
		if p.y > _ic.size.y or p.y + o[1].y < 0.0:
			continue
		_kart(Rect2(p, o[1]), _liste[i])


func _kart(r: Rect2, u: Variant) -> void:
	var depo := u is Array
	var ad: String = u[1] if depo else u.ad
	var kilit: bool = not depo and u.kilit
	var engel: bool = not depo and u.engel != ""
	var o := r.size.x / KART.x
	if resim("kart"):
		_ic.draw_texture_rect(resim("kart"), r, false)
	yaz(ad, Rect2(r.position + Vector2(5, 3) * o, Vector2(112, 22) * o), 15 * o, KAHVE, HORIZONTAL_ALIGNMENT_CENTER, 1, _ic)
	sigdir("kucuk/" + str(u[2] if depo else u.resim), Rect2(r.position + Vector2(16, 28) * o, Vector2(90, 90) * o), Color(0.45, 0.45, 0.45) if kilit or engel else Color.WHITE, _ic)
	if depo:
		yaz("x%d" % int(u[3]), Rect2(r.position + Vector2(66, 98) * o, Vector2(46, 20) * o), 17 * o, KIRMIZI, HORIZONTAL_ALIGNMENT_RIGHT, 1, _ic)
		dugme_ciz("Yerleştir", Rect2(r.position + Vector2(6, 120) * o, Vector2(110, 27) * o), _ic)
		dugme_ciz("Sat", Rect2(r.position + Vector2(6, 148) * o, Vector2(110, 27) * o), _ic)
		_ic_alan.append([Rect2(r.position, Vector2(r.size.x, 147 * o)), koy.yerlestirmeye_basla.bind(int(u[0]), true)])
		_ic_alan.append([Rect2(r.position + Vector2(0, 147) * o, Vector2(r.size.x, 34 * o)), koy.depodan_sat.bind(u)])
		return
	if kilit:
		sigdir("seviye", Rect2(r.position + Vector2(12, 128) * o, Vector2(28, 28) * o), Color.WHITE, _ic)
		yaz("Seviye %d" % int(u.seviye), Rect2(r.position + Vector2(42, 128) * o, Vector2(74, 28) * o), 16 * o, KAHVE, HORIZONTAL_ALIGNMENT_LEFT, 1, _ic)
	else:
		sigdir(u.tur, Rect2(r.position + Vector2(8, 122) * o, Vector2(34, 24) * o), Color.WHITE, _ic)
		yaz(Arayuz.binlik(int(u.bedel)), Rect2(r.position + Vector2(46, 122) * o, Vector2(70, 24) * o), 17 * o,
			KAHVE if koy.yeter(int(u.bedel), u.tur) else KIRMIZI, HORIZONTAL_ALIGNMENT_LEFT, 1, _ic)
		if engel:
			yaz("Sınıra ulaşıldı", Rect2(r.position + Vector2(6, 148) * o, Vector2(110, 24) * o), 13 * o, KIRMIZI, HORIZONTAL_ALIGNMENT_CENTER, 1, _ic)
		elif int(u.nufus) > 0:
			sigdir("nufus", Rect2(r.position + Vector2(8, 148) * o, Vector2(34, 24) * o), Color.WHITE, _ic)
			yaz(("+%d" if u.tip == "b" else "%d") % int(u.nufus), Rect2(r.position + Vector2(46, 148) * o, Vector2(70, 24) * o), 17 * o, KAHVE, HORIZONTAL_ALIGNMENT_LEFT, 1, _ic)
	_ic_alan.append([r, _urune_bas.bind(u)])


func _urune_bas(u: Dictionary) -> void:
	if u.kilit: # istemci de yanıt vermez (BuildingButton/mouseUsed)
		koy.arayuz.bildir("%d. seviyede açılır." % int(u.seviye), 2.5)
	elif u.engel != "":
		koy.arayuz.bildir(u.engel, 4.0)
	elif not koy.yeter(int(u.bedel), u.tur):
		koy.arayuz.bildir("Yeterli %s yok." % koy.veri.yazi.get(u.tur, "kaynak"), 2.5)
	else:
		koy.yerlestirmeye_basla(int(u.no), false)


# --- dokunma: koy._parmak bütün dokunuşları buraya verir

func bas(nokta: Vector2) -> void:
	_basili = true
	_basilan = nokta
	_surukledi = 0.0
	_hiz = 0.0


func surukle(nokta: Vector2, fark: Vector2) -> void:
	if not _basili:
		return
	_surukledi += fark.length()
	if Rect2(_ic.position, _ic.size).has_point(_basilan) and _surukledi > 10.0 * kat:
		_kay = clampf(_kay - fark.y, 0.0, _en_cok())
		_son += fark.y
		_ic.queue_redraw()


func birak(nokta: Vector2) -> void:
	if not _basili:
		return
	_basili = false
	if _surukledi > 14.0 * kat:
		return
	_hiz = 0.0
	var f := dokunulan(nokta)
	if Rect2(_ic.position, _ic.size).has_point(nokta):
		f = Callable()
		for a: Array in _ic_alan:
			if (a[0] as Rect2).has_point(nokta - _ic.position):
				f = a[1]
	elif not f.is_valid() and not cerceve().has_point(nokta):
		f = kapat
	if f.is_valid():
		f.call()


func _process(delta: float) -> void:
	if not visible:
		return
	if _basili:
		_hiz = lerpf(_hiz, _son / delta, 1.0 - exp(-25.0 * delta))
	elif absf(_hiz) > 8.0:
		_kay = clampf(_kay - _hiz * delta, 0.0, _en_cok())
		_hiz *= exp(-4.0 * delta)
		_ic.queue_redraw()
	_son = 0.0
