extends Node2D
## Kayıttaki köy. Yer ve sıra istemcinin kurallarıdır: IsoElement/setGraphic (yer), Utils$/assignZIndex (sıra).

const EN_UZAK := 0.35
const EN_YAKIN := 3.0
const PAY := 300.0
const ULASILAMIYOR := "Sunucuya ulaşılamıyor, yeniden deneniyor…"

var sunucu: Sunucu
var arayuz: Arayuz
var dunya: Node2D
var veri: Dictionary
var cizimler := {} # ad -> Cizim ya da null (gelmedi)
var figurler: Array[Figur] = []
var zemin: Array[Figur] = []
var izgara := AStarGrid2D.new() # yapıların kapladığı kareler: birlikler çevresinden dolaşır
var merkez := Vector2(84.0 - 27.0, 400.0)
var olcek := 1.0
var gorunen := Rect2()
var zaman := 0.0
var fps := 0.0
var islem_us := 0 # bu karede betiğin süresi
var hazir := false
var secili: Figur
var acilis := {} # süreler (ms)
var yapilar: Array[Yapi] = []
var dolu := {} # kare -> üstündeki figür (istemcinin tileArray'i)
var tasinan: Yapi
var _tasima_yeri := Vector2i.ZERO
var _tutulan := false # taşınan yapı parmağın altında
var _tutma := Vector2.ZERO
var _dugme := ""
var kaynak := {}
var _simge := {} # kaynak karesi -> "topla" simgesi
var _saat := 0.0 # sunucunun saati ile bu cihazın sayacı arasındaki fark
var _bakis := 0.0
var _kare := 0
var _fps_zamani := 0.0
var _parmaklar := {}
var _hiz := Vector2.ZERO
var _birikim := Vector2.ZERO
var _surukledi := 0.0
var _basma := 0


func _ready() -> void:
	get_tree().root.content_scale_mode = Window.CONTENT_SCALE_MODE_DISABLED
	sunucu = Sunucu.new()
	add_child(sunucu)
	sunucu.uygulandi.connect(_yanit)
	sunucu.ulasilamadi.connect(func() -> void: arayuz.bildir(ULASILAMIYOR))
	dunya = Node2D.new()
	var m := CanvasItemMaterial.new() # paketlerin resimleri alfa ile çarpılmıştır
	m.blend_mode = CanvasItemMaterial.BLEND_MODE_PREMULT_ALPHA
	dunya.material = m
	add_child(dunya)
	arayuz = Arayuz.new()
	add_child(arayuz)
	arayuz.kur(self)
	get_viewport().size_changed.connect(_boyut)
	_boyut()
	if OS.has_feature("editor"):
		var a := OS.get_cmdline_user_args()
		for i in a.size():
			if a[i] == "dene":
				var d: Node = load("res://betik/dene.gd").new()
				d.koy = self
				d.A = a.slice(i + 1)
				add_child(d)
	await yukle()


func yukle() -> void:
	var t0 := Time.get_ticks_msec()
	var v: Variant = await sunucu.json("/godot/koy")
	if v == null:
		arayuz.bildir("Köy açılamadı. Sunucuya ulaşılamıyor.")
		return
	veri = v
	_saat = float(v.simdi) - Time.get_ticks_msec() / 1000.0
	kaynak = v.kaynak
	acilis.koy = Time.get_ticks_msec() - t0
	merkez = Vector2(84.0, 27.0 * 118.0 - 2733.0)
	var gereken := {"IconCollect": true, "IconResourcesMC": true}
	for a: String in Arayuz.DUGMELER:
		gereken[a] = true
	for t: Array in veri.tanim.values():
		gereken[t[0]] = true
	var kalan := [gereken.size()]
	for ad: String in gereken:
		_getir(ad, kalan)
	while kalan[0] > 0:
		arayuz.bildir("Köy hazırlanıyor… %d / %d" % [gereken.size() - kalan[0], gereken.size()])
		await get_tree().process_frame
	acilis.cizim = Time.get_ticks_msec() - t0
	_diz()
	arayuz.kaynaklari_kur(cizimler.get("IconResourcesMC"))
	arayuz.kaynaklar(kaynak, veri.seviye)
	arayuz.dugmeleri_kur(cizimler)
	hazir = true
	await get_tree().process_frame
	acilis.toplam = Time.get_ticks_msec() - t0
	var eksik := cizimler.keys().filter(func(ad: String) -> bool: return cizimler[ad] == null)
	print("KOY hazir figur=%d cizim=%d eksik=%s sure=%d ms" % [figurler.size(), cizimler.size(), ",".join(eksik), acilis.toplam]) # mobil/sinama.sh okur
	arayuz.bildir("")


func _getir(ad: String, kalan: Array) -> void:
	cizimler[ad] = null
	var b: Variant = await sunucu.json("/godot/cizim/%s.json" % ad)
	if b != null:
		var r := []
		for i in int(b.sayfa):
			var y: Array = await sunucu.iste("/godot/cizim/%s.%d.png" % [ad, i])
			var im := Image.new()
			if y[0] == 200 and im.load_png_from_buffer(y[1]) == OK:
				r.append(im)
		if r.size() == int(b.sayfa):
			cizimler[ad] = Cizim.olustur(ad, b, r)
	if cizimler[ad] == null:
		push_warning("çizim gelmedi: " + ad)
	kalan[0] -= 1


static func yer(a: float, b: float) -> Vector2:
	return Vector2(54.0 * (a - b) + 84.0, 27.0 * (a + b) - 2733.0)


## 100x100 harita, 20x20'lik 25 arazi (Maps$/addLandGraphic, addParkGraphic). Açık arazinin numarası kayıtta
## x/20 + 5*(y/20) + 1'dir (Base/onUnownedLand); açık olan 4., kapalı olan 2. kareyi gösterir.
func _arazi() -> void:
	var t: Array = veri.tanim[veri.arazi]
	var c: Cizim = cizimler[t[0]]
	if c == null:
		return
	for no in 25:
		_zemine_koy(c, no % 5, no / 5, 3 if veri.zemin.has(float(no + 1)) else 1)


func _zemine_koy(c: Cizim, a: int, b: int, kok: int) -> void:
	var f := Figur.new()
	f.kur(c, kok)
	f.isim = ""
	f.yapi_kaymasi()
	f.position = yer(19 + 20 * a, 19 + 20 * b)
	zemin.append(f)
	dunya.add_child(f)


func _diz() -> void:
	_arazi()
	izgara.region = Rect2i(0, 0, 100, 100)
	izgara.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
	izgara.update()
	var L := []
	for e: Array in veri.esya:
		var f := _figur_yap(e)
		if f:
			L.append([f.sira, L.size(), f])
	L.sort_custom(func(p: Array, q: Array) -> bool: return p[0] < q[0] or (p[0] == q[0] and p[1] < q[1]))
	for x: Array in L:
		figurler.append(x[2])
		dunya.add_child(x[2])


func _figur_yap(e: Array) -> Figur:
	var t: Array = veri.tanim[str(int(e[0]))]
	var c: Cizim = cizimler.get(t[0])
	if c == null or t[2] == "t" or str(int(e[0])) == veri.arazi:
		return null
	var birlik: bool = t[2] == "u"
	var f: Figur = Birlik.new() if birlik else Yapi.new()
	f.isim = t[1]
	f.kur(c, 0 if birlik else int(e[3]), 0 if birlik else int(e[4]))
	f.position = yer(e[1], e[2])
	if birlik:
		f.position.y -= 27.0
		f.sira = 20000.0 + 100.0 * (float(e[1]) + float(e[2]) - float(t[3]))
		(f as Birlik).basla(self, Vector2(e[1], e[2]), float(t[5]))
		dolu.get_or_add(Vector2i(int(e[1]), int(e[2])), f)
	else:
		f.yapi_kaymasi()
		(f as Yapi).basla(e, t)
		f.sira = (f as Yapi).sirasi()
		yapilar.append(f)
		_kapla(f as Yapi, true)
	return f


func _kaldir(y: Yapi) -> void:
	_kapla(y, false)
	figurler.erase(y)
	yapilar.erase(y)
	if secili == y:
		_secimi_kaldir()
	y.queue_free()


func _kapla(y: Yapi, kaplar: bool) -> void:
	for k in y.kareler():
		if kaplar:
			dolu[k] = y
		elif dolu.get(k) == y:
			dolu.erase(k)
		if izgara.is_in_boundsv(k):
			izgara.set_point_solid(k, kaplar)


func _process(delta: float) -> void:
	var t0 := Time.get_ticks_usec()
	_kareyi_isle(delta)
	islem_us = Time.get_ticks_usec() - t0


func _kareyi_isle(delta: float) -> void:
	zaman += delta
	_kare += 1
	_fps_zamani += delta
	if _fps_zamani >= 0.5:
		fps = _kare / _fps_zamani
		_kare = 0
		_fps_zamani = 0.0
	if _parmaklar.size() == 1:
		_hiz = _hiz.lerp((_birikim / delta).limit_length(6000.0), 1.0 - exp(-25.0 * delta))
	_birikim = Vector2.ZERO
	if _parmaklar.is_empty() and _hiz.length() > 4.0:
		var kalan := exp(-4.2 * delta)
		merkez -= _hiz * (1.0 - kalan) / 4.2 / olcek
		_hiz *= kalan
	_gorunumu_kur()
	_bakis -= delta
	if _bakis <= 0.0: # üretimi bitenlere saniyede iki kez bakmak yeter
		_bakis = 0.5
		for y: Yapi in yapilar:
			y.bak(simdi(), self)
	for f: Figur in figurler.duplicate(): # yürüyen birlik listede yer değiştirir
		var g := gorunen.has_point(f.position)
		if g != f.visible:
			f.visible = g
		if f is Birlik:
			(f as Birlik).yuru(delta)
		if g:
			f.adimla(zaman)
	if secili:
		if tasinan == null: # seçilen hafifçe ışır
			secili.modulate = Color.WHITE * (1.2 + 0.12 * sin(zaman * 5.0))
			secili.modulate.a = 1.0
		var r := get_canvas_transform() * secili.sinir()
		arayuz.etiketi_koy(Vector2(r.get_center().x, r.position.y), r)


## Sırası değişen figürü yerine taşır (istemci de yürürken her karede yeniden dizer: IsoUnit/updateMove).
func siraya_koy(f: Figur, z: float) -> void:
	if f.sira == z and f.is_inside_tree():
		return
	if f.is_inside_tree():
		figurler.remove_at(figurler.find(f))
	else:
		dunya.add_child(f)
	f.sira = z
	var a := 0
	var b := figurler.size()
	while a < b:
		var o := (a + b) / 2
		if figurler[o].sira <= z:
			a = o + 1
		else:
			b = o
	figurler.insert(a, f)
	dunya.move_child(f, zemin.size() + a)


func _gorunumu_kur() -> void:
	merkez = Vector2(clampf(merkez.x, -2700, 2860), clampf(merkez.y, -1700, 2600))
	var boyut := get_viewport_rect().size
	get_viewport().canvas_transform = Transform2D(0.0, Vector2.ONE * olcek, 0.0, boyut / 2.0 - merkez * olcek)
	gorunen = Rect2(merkez - boyut / 2.0 / olcek, boyut / olcek).grow(PAY)


func _boyut() -> void:
	arayuz.boyut(get_viewport_rect().size)


# --- dokunma

func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventScreenTouch:
		if e.canceled: # sistem dokunuşu aldı: parmaklar artık yok, seçme de olmaz
			_parmaklar.clear()
			_hiz = Vector2.ZERO
		else:
			_parmak(e.index, e.position, e.pressed)
	elif e is InputEventScreenDrag:
		_surukle(e.index, e.position)
	elif e is InputEventMouseButton:
		if e.button_index == MOUSE_BUTTON_LEFT:
			_parmak(0, e.position, e.pressed)
		elif e.pressed and e.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
			yakinlastir(e.position, 1.12 if e.button_index == MOUSE_BUTTON_WHEEL_UP else 1 / 1.12)
	elif e is InputEventMouseMotion and _parmaklar.has(0):
		_surukle(0, e.position)


func _parmak(no: int, nokta: Vector2, basili: bool) -> void:
	if basili and _parmaklar.is_empty() and arayuz.dugme(nokta) != "":
		_dugme = arayuz.dugme(nokta)
		return
	if not basili and _dugme != "" and not _parmaklar.has(no):
		var d := _dugme
		_dugme = ""
		if arayuz.dugme(nokta) == d:
			islem(d)
		return
	if basili:
		if _parmaklar.is_empty():
			_surukledi = 0.0
			_basma = Time.get_ticks_msec()
			_hiz = Vector2.ZERO
			_tutulan = tasinan != null and tasinan.dolu_mu(_dunyada(nokta))
			_tutma = _dunyada(nokta) - yer(_tasima_yeri.x, _tasima_yeri.y)
		else:
			_surukledi = 1e6
			_tutulan = false
		_parmaklar[no] = nokta
		return
	_parmaklar.erase(no)
	if _parmaklar.is_empty():
		if _surukledi < 14.0 * DisplayServer.screen_get_scale() and Time.get_ticks_msec() - _basma < 500:
			if tasinan:
				var k := kare_bul(_dunyada(nokta)) + (tasinan.boyut - Vector2i.ONE) / 2
				_goster_yer(k)
				_birak()
			else:
				sec(nokta)
		elif _tutulan:
			_birak()
		_tutulan = false
		if _hiz.length() < 60.0:
			_hiz = Vector2.ZERO
	else:
		_hiz = Vector2.ZERO


func _surukle(no: int, nokta: Vector2) -> void:
	if not _parmaklar.has(no):
		return
	var eski: Vector2 = _parmaklar[no]
	_parmaklar[no] = nokta
	if _parmaklar.size() == 1:
		_surukledi += nokta.distance_to(eski)
		if _tutulan:
			_goster_yer(kare_bul(_dunyada(nokta) - _tutma - Vector2(0, 27)))
			return
		merkez -= (nokta - eski) / olcek
		_birikim += nokta - eski
		return
	for k: int in _parmaklar:
		if k != no:
			var oteki: Vector2 = _parmaklar[k]
			var once := eski.distance_to(oteki)
			if once > 1.0:
				merkez -= (nokta - eski) / 2.0 / olcek
				yakinlastir((nokta + oteki) / 2.0, nokta.distance_to(oteki) / once)
			return


func yakinlastir(nokta: Vector2, kat: float) -> void:
	var yeni := clampf(olcek * kat, EN_UZAK, EN_YAKIN)
	var fark := nokta - get_viewport_rect().size / 2.0
	merkez += fark / olcek - fark / yeni
	olcek = yeni


func bul(ekran: Vector2) -> Figur:
	var nokta := _dunyada(ekran)
	for i in range(figurler.size() - 1, -1, -1): # en üstteki önce
		if figurler[i].visible and figurler[i].dolu_mu(nokta):
			return figurler[i]
	return null


func sec(ekran: Vector2) -> void:
	_secimi_kaldir()
	secili = bul(ekran)
	if secili is Yapi and (secili as Yapi).simge:
		topla(secili)
		secili = null
	if secili == null:
		return
	arayuz.goster(secili.isim)
	if secili is Yapi:
		var g: Variant = (secili as Yapi).yukseltme
		arayuz.dugmeleri_goster(true, "" if g == null else Arayuz.binlik(int(g[1])) + " " + str(veri.yazi.get(g[2], "")))
	else:
		arayuz.dugmeleri_goster(false)


func _secimi_kaldir() -> void:
	if secili:
		secili.modulate = Color.WHITE
	secili = null
	arayuz.goster("")
	arayuz.dugmeleri_goster(false)


# --- taşıma, çevirme, depoya kaldırma (istemci AbstractEpIsoElement/moveItem, flipItem, putItemInStorage)

func _dunyada(ekran: Vector2) -> Vector2:
	return get_canvas_transform().affine_inverse() * ekran


## Noktanın üstünde olduğu kare; karenin ortası yer(a, b)'nin 27 piksel üstüdür.
static func kare_bul(p: Vector2) -> Vector2i:
	var f := (p.x - 84.0) / 54.0
	var t := (p.y + 2733.0 + 27.0) / 27.0
	return Vector2i(roundi((t + f) / 2.0), roundi((t - f) / 2.0))


func islem(ad: String) -> void:
	var y := secili as Yapi
	if y == null:
		return
	if tasinan: # aynı düğme vazgeçirir
		_goster_yer(Vector2i(y.tx, y.ty))
		_tasimayi_bitir()
		return
	if y.mesgul == 2: # yapımı sürerken istemci de yanıt vermez
		arayuz.bildir("Yapım bitince.", 2.5)
		return
	match ad:
		"BotonMove_MC":
			if y.mesgul == 1:
				arayuz.bildir(veri.yazi.egitimde_tasinmaz, 2.5)
				return
			tasinan = y
			_tasima_yeri = Vector2i(y.tx, y.ty)
			arayuz.tasima(true)
		"BotonFlip_MC":
			y.cevir()
			sunucu.komut("orient", [y.tx, y.ty, y.hal.x, int(veri.kasaba)])
		"BotonDepo":
			if y.mesgul == 1 or y.konak:
				arayuz.bildir(veri.yazi.konak_kalkmaz if y.konak else veri.yazi.egitimde_kalkmaz, 2.5)
				return
			if y.birim > 0: # istemci içindekileri de siler; kaybettirmiyoruz
				arayuz.bildir("İçinde birlik varken depoya kaldırılamaz.", 2.5)
				return
			_kaldir(y)
			arayuz.bildir("%s depoya kaldırıldı." % y.isim, 2.5)
			sunucu.komut("store_item", [y.tx, y.ty, int(veri.kasaba), y.no])
		"BotonSell_MC":
			_yukselt(y)


## IsoBuilding/upgrade: seviye, sonra bedel denetlenir; eski bina kalkar, yenisi aynı yere bedeliyle alınır.
func _yukselt(y: Yapi) -> void:
	var g: Array = y.yukseltme
	if int(veri.seviye) < int(g[3]):
		arayuz.bildir(str(veri.yazi.seviye_yetmez).replace("#0#", str(int(g[3]))), 3.0)
		return
	if not yeter(int(g[1]), g[2]):
		arayuz.bildir("Yeterli %s yok." % veri.yazi.get(g[2], "kaynak"), 2.5)
		return
	if y.mesgul == 1 or y.birim > 0: # istemci kuyruğu ve içindekileri siler; kaybettirmiyoruz
		arayuz.bildir("İçinde birlik varken yükseltilemez.", 2.5)
		return
	_secimi_kaldir()
	sunucu.komutlar([{"cmd": "sell", "args": [y.tx, y.ty, y.no, int(veri.kasaba), 0, "UPGR"]},
		{"cmd": "buy", "args": [int(g[0]), y.tx, y.ty, 1, int(veri.kasaba), 0, 1, g[4]]}])


## PlayerStatus/canAfford
func yeter(bedel: int, tur: String) -> bool:
	return int(kaynak.get(tur, 0)) >= bedel


## Bütün kareleri açık arazide (Base/onUnownedLand) ve boş (Base/checkOccupiedGrid) olmalı.
func yerlesir(y: Yapi, k: Vector2i) -> bool:
	for n in y.kareler(k.x, k.y):
		if not izgara.is_in_boundsv(n) or not veri.zemin.has(float(n.x / 20 + 5 * (n.y / 20) + 1)) or dolu.get(n, y) != y:
			return false
	return true


func _goster_yer(k: Vector2i) -> void:
	_tasima_yeri = k
	tasinan.position = yer(k.x, k.y)
	siraya_koy(tasinan, tasinan.sirasi(k.x, k.y))
	tasinan.modulate = Color(0.7, 1.0, 0.7) if yerlesir(tasinan, k) else Color(1.0, 0.45, 0.45)


func _birak() -> void:
	if not yerlesir(tasinan, _tasima_yeri):
		_goster_yer(Vector2i(tasinan.tx, tasinan.ty))
		arayuz.bildir("Buraya sığmıyor.", 2.0)
		return
	var eski := Vector2i(tasinan.tx, tasinan.ty)
	if eski != _tasima_yeri:
		_kapla(tasinan, false)
		tasinan.tx = _tasima_yeri.x
		tasinan.ty = _tasima_yeri.y
		_kapla(tasinan, true)
		sunucu.komut("move", [eski.x, eski.y, tasinan.no, tasinan.tx, tasinan.ty, tasinan.hal.x, int(veri.kasaba), "mouseUsed"])
	_tasimayi_bitir()


func _tasimayi_bitir() -> void:
	tasinan.modulate = Color.WHITE
	tasinan = null
	arayuz.tasima(false)


# --- toplama (istemci IsoElement/collect)

func simdi() -> float:
	return _saat + Time.get_ticks_msec() / 1000.0


## "Topla" simgesi: oyunun IconCollect'i. El gizli, kaynak resmi türüne göredir (IsoElement/addIconoCollect).
func simge(kare: int) -> Cizim:
	if not _simge.has(kare):
		var c: Cizim = cizimler.get("IconCollect")
		_simge[kare] = c.adli({"mano": 0, "iconResources": kare}) if c else null
	return _simge[kare]


func topla(y: Yapi) -> void:
	if y.odun > int(kaynak.w): # oyunda tarla bu durumda yıkılır; yıkmadan haber veriyoruz (G2'nin kararı)
		arayuz.bildir("Hasat için %d odun gerekiyor." % y.odun, 3.0)
		return
	kaynak.w = int(kaynak.w) - y.odun
	y.toplandi(simdi())
	sunucu.komut("collect_new", [y.tx, y.ty, int(veri.kasaba), y.no, y.birim, 1, 0])


func _yanit(v: Dictionary) -> void:
	_saat = float(v.simdi) - Time.get_ticks_msec() / 1000.0
	if arayuz.durum.text == ULASILAMIYOR:
		arayuz.bildir("")
	var fark := {}
	for k: String in v.kaynak:
		fark[k] = int(v.kaynak[k]) - int(kaynak.get(k, 0))
	kaynak = v.kaynak
	arayuz.kaynaklar(kaynak, v.seviye, fark)
	var yeni := {}
	for e: Array in v.esya:
		yeni[Vector3i(int(e[0]), int(e[1]), int(e[2]))] = e
	veri.seviye = v.seviye
	veri.tanim.merge(v.tanim, true)
	for y: Yapi in yapilar.duplicate():
		var k := Vector3i(y.no, y.tx, y.ty)
		if yeni.has(k):
			y.guncelle(yeni[k])
			yeni.erase(k)
		elif y != tasinan:
			_kaldir(y)
	for e: Array in yeni.values(): # yükseltilen, alınan, depodan konan
		var t: Array = veri.tanim[str(int(e[0]))]
		if t[2] != "b":
			continue
		if cizimler.get(t[0]) == null:
			await _getir(t[0], [1])
		var f := _figur_yap(e)
		if f:
			siraya_koy(f, f.sira)
