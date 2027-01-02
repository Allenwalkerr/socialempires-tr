extends Node2D
## Kayıttaki köy. Yer ve sıra istemcinin kurallarıdır: IsoElement/setGraphic (yer), Utils$/assignZIndex (sıra).

const EN_UZAK := 0.35
const EN_YAKIN := 3.0
const PAY := 300.0
const TALIM_AHIRI := 227
const HAYVAN := ["74", "75", "88", "90"] # inek, koyun, at, yaban domuzu
const KAPI := "222" # SUBCATFUNC_BUILDING_DOOR
const KOYLU := "71" # SUBCATFUNC_UNIT_PEASANT
const ULASILAMIYOR := "Sunucuya ulaşılamıyor, yeniden deneniyor…"

var sunucu: Sunucu
var arayuz: Arayuz
var dunya: Node2D
var veri: Dictionary
static var cizimler := {} # ad -> Cizim ya da null (gelmedi)
var _isikli: Figur # çevresi parlayan
var figurler: Array[Figur] = []
var zemin: Array[Figur] = []
var ada: Ada # görev adasındaysak kuralları; köyde null
var gok := AStarGrid2D.new() # uçanlar için boş ızgara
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
var tasinan: Figur
var _yeni := {} # yerleştirilen yeni eşya: {no, depo}; boşsa var olan taşınıyor
var _oturumda_kalkan := {} # no -> bu açılışta depoya kaldırılan adet: geri konunca xp vermez
var _satilacak := -1
var _egitim_sayaci := 0
var _tasima_yeri := Vector2i.ZERO
var _tutulan := false # taşınan yapı parmağın altında
var _tutma := Vector2.ZERO
var _dugme := ""
var kaynak := {}
var _simge := {} # kaynak karesi -> "topla" simgesi
var _saat := 0.0 # sunucunun saati ile bu cihazın sayacı arasındaki fark
var _bakis := 0.0
var savas := Savas.new()
var grup: Array[Birlik] = [] # birlikte yürütülen askerler; secili ilkidir
var _son_dokunus := 0
var _yakalama := 0.0
var _onceki: Figur # üretim penceresi açılmış olan: ikinci dokunuşta yapı seçilir
var _kazan_geliyor := false
var _seviye_bekliyor := false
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
	add_child(savas)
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
	var v: Variant = Ada.sefer if not Ada.sefer.is_empty() else await sunucu.json("/godot/koy")
	if v == null:
		arayuz.bildir("Köy açılamadı. Sunucuya ulaşılamıyor.")
		return
	veri = v
	_saat = float(v.simdi) - Time.get_ticks_msec() / 1000.0
	kaynak = v.kaynak
	acilis.koy = Time.get_ticks_msec() - t0
	merkez = Vector2(84.0, 27.0 * 118.0 - 2733.0)
	var gereken := {"IconCollect": true, "BarraVidaMC": true, "CanKirmizi": true, "FireMC": true, "BloodSpilled2MC": true}
	for a: String in Arayuz.DUGMELER.keys().filter(func(d: String) -> bool: return d not in ["pencere", "BotonDepo"]) + Arayuz.SABIT.keys():
		gereken[a] = true
	for ad: String in cizimler.keys(): # köyle ada arasında ortak olanlar bellekte kalır
		if not (gereken.has(ad) or veri.gerekli.any(func(no: String) -> bool: return veri.tanim[no][0] == ad)):
			cizimler.erase(ad)
	for no: String in veri.gerekli: # düşmanlar ve içeridekiler sonradan gelir
		gereken[veri.tanim[no][0]] = true
	var kalan := [gereken.size()]
	for ad: String in gereken:
		_getir(ad, kalan)
	while kalan[0] > 0:
		arayuz.bildir(("Adaya yelken açılıyor… %d / %d" if v.has("ada") else "Köy hazırlanıyor… %d / %d") % [gereken.size() - kalan[0], gereken.size()])
		await get_tree().process_frame
	acilis.cizim = Time.get_ticks_msec() - t0
	_diz()
	if v.has("ada"):
		merkez = yer(v.ada.bas[0], v.ada.bas[1])
	for y: Yapi in yapilar if not v.has("ada") else []: # açılışta konak ortada
		if y.konak:
			merkez = y.position - Vector2(0, 60)
	arayuz.kaynaklari_kur()
	arayuz.kaynaklar(kaynak, veri.seviye)
	arayuz.dugmeleri_kur(cizimler)
	hazir = true
	await get_tree().process_frame
	if not v.has("ada"):
		arayuz.nufus(v.nufus)
		arayuz.gorev_sayisi(int(v.odul_bekleyen))
	acilis.toplam = Time.get_ticks_msec() - t0
	var eksik := cizimler.keys().filter(func(ad: String) -> bool: return cizimler[ad] == null)
	print("KOY hazir figur=%d cizim=%d eksik=%s sure=%d ms" % [figurler.size(), cizimler.size(), ",".join(eksik), acilis.toplam]) # mobil/sinama.sh okur
	arayuz.bildir("")
	savas.kur(self)
	if v.has("ada"):
		ada = Ada.new()
		add_child(ada)
		ada.kur(self)
		return
	savas.saldirilari_baslat()
	if v.gunluk_odul:
		pencere_ac("gunluk", [1])
	_kazani_kur()


## Seviyesi yetene Ruh Kazanı bedava gelir (IsoEngine/checkSoulMixer): boş yer varsa köyün ortasına yakın kurulur, yoksa yer açılınca.
func _kazani_kur() -> void:
	var h: Array = veri.kazan
	if h.is_empty() or _kazan_geliyor or ada or tasinan:
		return
	_kazan_geliyor = true
	var no := int(h[0])
	var t: Array = veri.tanim[str(no)]
	if cizimler.get(t[0]) == null:
		await _getir(t[0], [1])
	var k := Vector2i(int(h[1]), int(h[2]))
	var f := _figur_yap([no, k.x, k.y, 0, 1, 0, 0, 1, 0, null, [], []], false)
	if f:
		k = _bos_yer(f, k)
		var sigdi := yerlesir(f, k)
		f.free()
		if sigdi:
			sunucu.komut("buy", [no, k.x, k.y, 0, int(veri.kasaba), 1, 1, t[2]])
			arayuz.bildir("%s köyüne geldi!" % t[1], 4.0)
			await sunucu.uygulandi
	_kazan_geliyor = false


## Oyun sürerken gereken çizimler arkadan gelir.
func cizimleri_getir(L: Array) -> void:
	for no: Variant in L:
		var t: Variant = veri.tanim.get(str(int(no)))
		if t != null and cizimler.get(t[0]) == null:
			await _getir(t[0], [1])


func _getir(ad: String, kalan: Array) -> void:
	if cizimler.get(ad) != null: # adadan dönüşte hazırdır
		kalan[0] -= 1
		return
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
		if veri.has("ada"): # Maps$/addTerrain: karenin numarası, 0: ilk kare
			_zemine_koy(c, no % 5, no / 5, maxi(0, int(veri.ada.kare[no]) - 1))
			continue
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
	gok.region = izgara.region
	gok.update()
	if veri.has("ada"): # 5. kare denizdir: yürünmez
		for no in 25:
			if int(veri.ada.kare[no]) == 5:
				izgara.fill_solid_region(Rect2i(no % 5 * 20, no / 5 * 20, 20, 20), true)
	var L := []
	for e: Array in veri.esya:
		var f := _figur_yap(e)
		if f:
			L.append([f.sira, L.size(), f])
	L.sort_custom(func(p: Array, q: Array) -> bool: return p[0] < q[0] or (p[0] == q[0] and p[1] < q[1]))
	for x: Array in L:
		figurler.append(x[2])
		dunya.add_child(x[2])


## koy_: false ise yalnız çizilir, haritada yer tutmaz (yerleştirilmekte olan).
func _figur_yap(e: Array, koy_ := true) -> Figur:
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
		f.no = int(e[0])
		f.savas_bilgisi(t)
		(f as Birlik).basla(self, Vector2(e[1], e[2]), float(t[5]))
		if HAYVAN.has(f.islev) and not acik_arazi(Vector2i(int(e[1]), int(e[2]))):
			f.taraf = 2 # sahipsiz (MapInitializer$/repatriarAnimalsEnElMeuTerritori)
	else:
		f.yapi_kaymasi()
		(f as Yapi).basla(e, t)
	if e.size() > 12: # adada taraf bellidir
		f.taraf = int(e[12])
	f.sira = f.sirasi()
	if koy_:
		_haritaya(f)
	return f


func _haritaya(f: Figur) -> void:
	if hazir:
		savas.kat(f)
	if f is Yapi:
		yapilar.append(f)
		_kapla(f, true)
	else:
		dolu.get_or_add(Vector2i(f.tx, f.ty), f)


func _kaldir(y: Figur) -> void:
	_kapla(y, false)
	figurler.erase(y)
	savas.cikar(y)
	if y is Birlik:
		grup.erase(y)
	if y is Yapi:
		yapilar.erase(y)
	if secili == y:
		_secimi_kaldir()
	y.queue_free()


func _kapla(y: Figur, kaplar: bool) -> void:
	for k in y.kareler():
		if kaplar:
			dolu[k] = y
		elif dolu.get(k) == y:
			dolu.erase(k)
		if y is Yapi and izgara.is_in_boundsv(k):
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
		_egitimlere_bak()
	if hazir:
		savas.ilerle(delta)
		_yakalama += delta
		if _yakalama > 1.0 and ada == null:
			_yakalama = 0.0
			_hayvanlari_yakala()
			_seviyeye_bak()
	for f: Figur in figurler.duplicate(): # yürüyen birlik listede yer değiştirir
		var g := gorunen.has_point(f.position)
		if g != f.visible:
			f.visible = g
		if f is Birlik and f != tasinan:
			(f as Birlik).yuru(delta)
		if g:
			f.adimla(zaman)
	if secili:
		var n: Figur = null if tasinan else secili # seçilen ışıklı çizgiyle çevrilir
		if n != _isikli and is_instance_valid(_isikli):
			Kontur.sok(_isikli)
		if n and (n != _isikli or n.get_node_or_null("Kontur") == null):
			Kontur.tak(n, self, grup.size() > 1)
		_isikli = n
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
	var p := arayuz.pencere
	if p.visible:
		if no == 0 and basili:
			_parmaklar = {0: nokta}
			p.bas(nokta)
		elif no == 0:
			_parmaklar.clear()
			p.birak(nokta)
		return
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
		olay("buyut")


func _surukle(no: int, nokta: Vector2) -> void:
	if not _parmaklar.has(no):
		return
	if arayuz.pencere.visible:
		arayuz.pencere.surukle(nokta, nokta - _parmaklar[no])
		_parmaklar[no] = nokta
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


## Asker seçiliyken parmağın altındaki düşman, üstünde kendi askerin dursa da bulunur.
func _dusman_bul(nokta: Vector2) -> Figur:
	var en: Figur = null
	var u := 30.0 / olcek
	for d: Figur in savas.dusmanlar:
		if d.dolu_mu(nokta):
			return d
		if d.position.distance_to(nokta + Vector2(0, 20)) < u:
			u = d.position.distance_to(nokta + Vector2(0, 20))
			en = d
	return en


func sec(ekran: Vector2) -> void:
	var emir := secili as Birlik
	var ordu := grup.duplicate()
	var hizli := Time.get_ticks_msec() - _son_dokunus < 350
	_son_dokunus = Time.get_ticks_msec()
	var f := bul(ekran)
	if f is Birlik and f.oldu:
		f = null
	if f == null and emir and emir.islev == KOYLU: # taşın resmi boşlukludur: aradan görünen yere değen parmak da taşa değmiştir
		var a: Variant = dolu.get(kare_bul(_dunyada(ekran)))
		f = a if a is Yapi and veri.dogal.has(a.islev) else null
	if emir and emir.saldiri > 0:
		var d := _dusman_bul(_dunyada(ekran))
		f = d if d else f
	if ada and ada.dokun(f):
		return
	if emir and f != emir and _emir_ver(ordu, f, kare_bul(_dunyada(ekran))):
		return
	_secimi_kaldir()
	if f is Birlik and f.taraf == 0:
		if hizli and f == emir: # aynı askere iki kez dokununca ekrandaki aynı tür askerler birlikte seçilir
			_grubu_sec(func(b: Birlik) -> bool: return b.no == f.no, f)
			olay("cift_dokun")
			return
		grup = [f]
	secili = f
	if secili is Yapi and (secili as Yapi).simge:
		topla(secili)
		secili = null
	elif secili is Yapi and veri.degisken.has(float(secili.no)) and (secili as Yapi).hazir <= 0.0 and not (secili as Yapi).icinde.is_empty() and f != _onceki:
		var d := secili as Yapi
		pencere_ac("uretim", [d.tx, d.ty]) # boşta duran değirmen, ocak: kapatınca yapı seçilebilir
		_onceki = d
		return
	_onceki = null
	if secili == null:
		if f == null and emir == null:
			_arazi_sor(kare_bul(_dunyada(ekran)))
		return
	arayuz.goster(secili.isim)
	_dugmeleri_goster()


## Ekrandaki askerleri birlikte seçer.
func orduyu_sec() -> void:
	olay("toplu_sec")
	_secimi_kaldir()
	_grubu_sec(func(b: Birlik) -> bool: return b.davranis == Savas.SALDIRGAN, null)
	if grup.is_empty():
		arayuz.bildir("Ekranda asker yok.", 2.0)


func _grubu_sec(uyar: Callable, ilk: Figur) -> void:
	var ekran := Rect2(Vector2.ZERO, get_viewport_rect().size)
	for f in figurler:
		if f is Birlik and f.taraf == 0 and not f.oldu and ekran.has_point(get_canvas_transform() * f.position) and uyar.call(f):
			grup.append(f)
	if grup.is_empty():
		return
	secili = ilk if ilk else grup[0]
	for b: Figur in grup:
		Kontur.tak(b, self, true)
	arayuz.goster("%d asker" % grup.size() if grup.size() > 1 else secili.isim)
	_dugmeleri_goster()


func _penceresi(y: Yapi) -> String:
	return veri.pencereli.get(str(y.no), "sosyal" if y.mesgul == 2 else "")


func _dugmeleri_goster() -> void:
	if ada:
		return
	arayuz.egitim.ac(secili)
	if secili is Yapi:
		var g: Variant = (secili as Yapi).yukseltme
		arayuz.dugmeleri_goster(true, "" if g == null else Arayuz.binlik(int(g[1])) + " " + str(veri.yazi.get(g[2], "")),
			"" if secili.islev != KAPI else "Kapat" if (secili as Yapi).acik else "Aç",
			_penceresi(secili))
	else:
		arayuz.dugmeleri_goster(false)


func _secimi_kaldir() -> void:
	for b: Figur in grup + ([secili] if secili else []):
		b.modulate = Color.WHITE
		Kontur.sok(b)
	_isikli = null
	grup = []
	secili = null
	arayuz.goster("")
	arayuz.egitim.ac(null)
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
	if tasinan and not _yeni.is_empty():
		if ad == "BotonMove_MC":
			_vazgec()
		elif ad == "kur":
			_kur()
		return
	if ad == "IconAssaultObjectivMC":
		orduyu_sec()
		return
	if ad == "cekil":
		arayuz.pencere.sor("Geri çekil", "Seferi bırakıp köye dönmek istiyor musun?\nTopladığın altın ve XP sende kalır.",
			[["Savaşa devam", func() -> void: pass, []], ["Geri çekil", ada.bitir.bind(false, true), []]])
		return
	if ad in ["NewsButtonGraphic", "CollButtonGraphic", "gunluk"]:
		pencere_ac({"NewsButtonGraphic": "gorevler", "CollButtonGraphic": "menu"}.get(ad, ad))
		return
	if ad == "StoreButtonGraphic" or ad == "GiftButtonGraphic":
		_parmaklar.clear()
		_hiz = Vector2.ZERO
		_satilacak = -1
		_secimi_kaldir()
		arayuz.pencere.ac("dukkan" if ad == "StoreButtonGraphic" else "depo")
		return
	if ad.begins_with("egitim"):
		arayuz.egitim.alanlar[int(ad.substr(6))][1].call()
		return
	var y := secili as Yapi
	if y == null:
		return
	if tasinan: # aynı düğme vazgeçirir
		_goster_yer(Vector2i(y.tx, y.ty))
		_tasimayi_bitir()
		return
	if y.mesgul == 2 and ad != "pencere": # yapımı sürerken istemci de yanıt vermez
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
			_oturumda_kalkan[y.no] = int(_oturumda_kalkan.get(y.no, 0)) + 1
			arayuz.bildir("%s depoya kaldırıldı." % y.isim, 2.5)
			sunucu.komut("store_item", [y.tx, y.ty, int(veri.kasaba), y.no])
		"BotonSell_MC":
			_yukselt(y)
		"pencere":
			pencere_ac(_penceresi(y), [y.tx, y.ty])
		"BotonKapi": # IsoBuilding/abrirCerrarMuralla: açık kapının karesi iki ileridedir, içinden geçilir; kayda yazılmaz
			y.acik = not y.acik
			y.kareyi_sec(y.hal.x + (2 if y.acik else -2))
			for k in y.kareler():
				izgara.set_point_solid(k, not y.acik)
			_dugmeleri_goster()


## IsoBuilding/upgrade: seviye, sonra bedel denetlenir; eski bina kalkar, yenisi aynı yere bedeliyle alınır.
func pencere_ac(ad: String, deger := []) -> void:
	_parmaklar.clear()
	_hiz = Vector2.ZERO
	_secimi_kaldir()
	arayuz.pencere.sunucudan(ad, deger)
	if PENCERE_OLAYI.has(ad):
		olay("pencere", [PENCERE_OLAYI[ad]])


## Komutu olmayan görev olayı (oyun/hedefler.py KOY_OLAYLARI); etkin görevlerden biri beklemiyorsa yollanmaz.
const PENCERE_OLAYI := {"koleksiyonlar": "popupCollections", "adalar": "PopupQuestsManager", "savas_gunlugu": "PopupAttackLog"}
const OLAY_GOREVI := {"buyut": "zoom", "cift_dokun": "double_click", "toplu_sec": "use_selection_tool", "yakala": "captured_subcatfunc", "pencere": "popup_opened"}

func olay(ad: String, deger := []) -> void:
	if veri.gorev_turleri.any(func(t: String) -> bool: return t.begins_with(OLAY_GOREVI.get(ad, ad))):
		sunucu.komut("olay", [ad] + deger)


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
func yerlesir(y: Figur, k: Vector2i) -> bool:
	for n in y.kareler(k.x, k.y):
		if not izgara.is_in_boundsv(n) or not acik_arazi(n) or dolu.get(n, y) != y:
			return false
	return true


func _goster_yer(k: Vector2i) -> void:
	_tasima_yeri = k
	tasinan.position = yer(k.x, k.y) - Vector2(0, 27 if tasinan is Birlik else 0)
	siraya_koy(tasinan, tasinan.sirasi(k.x, k.y))
	tasinan.modulate = Color(0.7, 1.0, 0.7) if yerlesir(tasinan, k) else Color(1.0, 0.45, 0.45)


func _birak() -> void:
	if not _yeni.is_empty(): # yeni eşya ancak "Kur" ile yerine konur
		return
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


# --- dükkân ve depodan yerleştirme (istemci Base/setBuilding, mouseUsed, sendPlaceItemCmd)

const KULE := "211" # SUBCATFUNC_BUILDING_TOWER
const SUR := "221" # SUBCATFUNC_BUILDING_WALL
const KULE_SINIRI := 10 # MAX_TOWERS_PER_BIGTILE

func yerlestirmeye_basla(no: int, depo: bool) -> void:
	var t: Array = arayuz.pencere.veri.tanim[str(no)]
	arayuz.pencere.kapat()
	veri.tanim[str(no)] = t
	if cizimler.get(t[0]) == null:
		arayuz.bildir("%s hazırlanıyor…" % t[1])
		await _getir(t[0], [1])
		arayuz.bildir("")
	if tasinan:
		return
	_secimi_kaldir()
	_taslak(no, depo, kare_bul(merkez))


func _taslak(no: int, depo: bool, k: Vector2i) -> void:
	var f := _figur_yap([no, k.x, k.y, 0, 1, 0, 0, 1, 0, null, [], []], false)
	if f == null:
		arayuz.bildir("Resmi yüklenemedi, yeniden dene.", 2.5)
		return
	_yeni = {"no": no, "depo": depo}
	tasinan = f
	_goster_yer(_bos_yer(f, k))
	arayuz.tasima(true, true)


## İstenen kareye en yakın sığan yer; yoksa istenen kare.
func _bos_yer(f: Figur, k: Vector2i) -> Vector2i:
	for r in 40:
		for a in range(-r, r + 1):
			for n: Vector2i in [k + Vector2i(a, r), k + Vector2i(a, -r), k + Vector2i(r, a), k + Vector2i(-r, a)]:
				if yerlesir(f, n):
					return n
	return k


func _vazgec() -> void:
	var f := tasinan
	_yeni = {}
	_tasimayi_bitir()
	figurler.erase(f)
	f.queue_free()


func _kur() -> void:
	var f := tasinan
	var k := _tasima_yeri
	if not yerlesir(f, k):
		arayuz.bildir("Buraya sığmıyor.", 2.0)
		return
	var t: Array = veri.tanim[str(f.no)]
	var depo: bool = _yeni.depo
	if str(t[12]) == KULE and _kule_sayisi(k) >= KULE_SINIRI:
		arayuz.bildir(veri.yazi.kule_dolu, 3.5)
		return
	f.tx = k.x
	f.ty = k.y
	if f is Birlik:
		(f as Birlik).ev = k
		(f as Birlik).kare = k
	_haritaya(f)
	_yeni = {}
	_tasimayi_bitir()
	var kasaba := int(veri.kasaba)
	if not depo:
		sunucu.komut("buy", [f.no, k.x, k.y, 0, kasaba, 0, 1, t[2]])
	elif int(_oturumda_kalkan.get(f.no, 0)) > 0:
		_oturumda_kalkan[f.no] -= 1
		sunucu.komut("place_stored_item", [f.no, k.x, k.y, 0, kasaba])
	else: # açılışta depoda olan eşya istemcide hediyedir (Base/setGifts: giftId 1), xp verir
		sunucu.komut("place_gift", [f.no, k.x, k.y, 0, kasaba])
	if str(t[12]) == SUR and not depo: # surda yerleştirme sürer
		await sunucu.uygulandi
		var u: Array = arayuz.pencere.veri.urun.filter(func(x: Dictionary) -> bool: return int(x.no) == f.no)
		if tasinan == null and not u.is_empty() and yeter(int(u[0].bedel), u[0].tur):
			_taslak(f.no, false, k)


func _kule_sayisi(k: Vector2i) -> int:
	return yapilar.filter(func(y: Yapi) -> bool: return y.islev == KULE and y.tx / 20 == k.x / 20 and y.ty / 20 == k.y / 20).size()


func depodan_sat(u: Array) -> void:
	if _satilacak != int(u[0]): # istemci onay penceresi açar
		_satilacak = int(u[0])
		arayuz.pencere.duzen.haber("%s satılsın mı? %s gelir." % [u[1], u[6]] if u[6] != "" else "%s satılsın mı? Karşılığı yok." % u[1], 60.0)
		return
	_satilacak = -1
	sunucu.komut("sell_gift", [int(u[0]), int(veri.kasaba)])
	_oturumda_kalkan[int(u[0])] = mini(int(_oturumda_kalkan.get(int(u[0]), 0)), int(u[3]) - 1)
	u[3] = int(u[3]) - 1
	if int(u[3]) <= 0:
		arayuz.pencere.veri.depo.erase(u)
	arayuz.pencere.duzen.haber("%s satıldı." % u[1])
	arayuz.pencere.tazele()


# --- birlik yürütme, içeri girme ve çıkma (istemci IsoUnit/setMove, updateMove, IsoBuilding/PushUnit, PopUnit)

## Düşmana dokununca saldırır, girebileceği yapıya dokununca girer, boş yere dokununca yürür. Hiçbiri değilse false:
## dokunulan seçilir.
func _emir_ver(ordu: Array, f: Figur, k: Vector2i) -> bool:
	if f and f.taraf == 1:
		for b: Birlik in ordu:
			if b.saldiri > 0:
				savas.saldir(b, f)
		return true
	if f is Yapi and veri.dogal.has(f.islev):
		if ordu[0].islev != KOYLU:
			return false
		var simdi: Figur = f
		for b: Birlik in ordu: # her köylüye bir ağaç
			b.birak()
			if simdi == null or not b.kes(simdi):
				arayuz.bildir("Oraya yol yok.", 2.0)
				break
			simdi = _kesilecek(f.islev, Vector2i(f.tx, f.ty), 6)
		return true
	if f is Yapi:
		if not f.girebilen.has(float(ordu[0].no)):
			return false
		for b: Birlik in ordu:
			_emret(b, f, k)
		return true
	if f:
		return false
	var yer_ := k
	for i in ordu.size():
		_emret(ordu[i], null, yer_)
		if i + 1 < ordu.size():
			yer_ = _bos_yer(ordu[i + 1], k) # sıradaki, hedefin en yakın boş karesine
	return true


## Aynı türden, kimsenin kesmediği en yakın kaynak (IsoEngine/findElementsOf).
func _kesilecek(tur: String, k: Vector2i, uzak: int) -> Yapi:
	var en: Yapi = null
	var u := uzak * uzak + 1
	for y in yapilar:
		if y.islev == tur and not is_instance_valid(y.kesen):
			var m := (Vector2i(y.tx, y.ty) - k).length_squared()
			if m < u:
				u = m
				en = y
	return en


func kesildi(b: Birlik, y: Yapi) -> void:
	var d: Array = veri.dogal[y.islev] # [süre, miktar, kaynak karesi, yerine gelen]
	var k := Vector2i(y.tx, y.ty)
	var tur := y.islev
	var kasaba := int(veri.kasaba)
	var L := [{"cmd": "collect_new", "args": [k.x, k.y, kasaba, y.no, 1, int(d[4]), 0]},
		{"cmd": "sell", "args": [k.x, k.y, y.no, kasaba, 0, "HARVEST"]}]
	if int(d[3]) > 0:
		L.append({"cmd": "buy", "args": [int(d[3]), k.x, k.y, 1, kasaba, 0, 1, "b"]})
	sunucu.komutlar(L)
	_kaldir(y)
	var s := _kesilecek(tur, k, 3)
	if s == null or not b.kes(s):
		_kaydini_tasi(b, b.kare)


func _emret(b: Birlik, y: Yapi, k: Vector2i) -> bool:
	b.hedef = null
	b.birak()
	if y:
		if not y.girebilen.has(float(b.no)):
			return false
		if b.git(Vector2i(y.tx, y.ty), y):
			b.zorla = true
		else:
			arayuz.bildir("Oraya yol yok.", 2.0)
		return true
	if not b.git(k): # Base/startMovements: birlik açılmamış araziye de gider
		arayuz.bildir("Oraya gidilemez.", 2.0)
		return true
	b.zorla = true
	_kaydini_tasi(b, k)
	return true


## Birliğin kayıttaki yeri (CommandManager/onTimerSendUnitMoveCommands).
func _kaydini_tasi(b: Birlik, k: Vector2i) -> void:
	if dolu.get(Vector2i(b.tx, b.ty)) == b:
		dolu.erase(Vector2i(b.tx, b.ty))
	if Vector2i(b.tx, b.ty) != k:
		sunucu.komut("move", [b.tx, b.ty, b.no, k.x, k.y, 0, int(veri.kasaba), "Unitat"])
	b.tx = k.x
	b.ty = k.y
	b.ev = k
	dolu.get_or_add(k, b)


# --- savaşın haritadaki işleri (kurallar savas.gd'de)

## Dövüşürken yer değiştiren birlik durduğu yerde kalır.
func yerlesti(b: Birlik) -> void:
	if b.hedef == null:
		_kaydini_tasi(b, b.kare)


func dusman_koy(no: int, k: Vector2i, taraf: int) -> Birlik:
	k = k.clamp(Vector2i.ZERO, Vector2i(99, 99))
	for r in range(0, 30): # encontrarTileProximaLibreRandom
		var bos := []
		for a in range(-r, r + 1):
			for q: Vector2i in [k + Vector2i(a, r), k + Vector2i(a, -r), k + Vector2i(r, a), k + Vector2i(-r, a)]:
				if izgara.is_in_boundsv(q) and not izgara.is_point_solid(q) and not dolu.has(q) and not savas.dusmanlar.any(func(d: Figur) -> bool: return d.merkez_kare() == q):
					bos.append(q)
		if not bos.is_empty():
			k = bos.pick_random()
			break
	var f := _figur_yap([no, k.x, k.y, 0, 1, 0, 0, 1, 0, null, [], []], false) as Birlik
	if f == null:
		return null
	f.taraf = taraf
	f.tx = -1 # kayıtta yok: öldürülünce sunucu ödülü verir
	f.ty = -1
	savas.kat(f)
	siraya_koy(f, 20000.0 + 100.0 * (k.x + k.y - 1))
	return f


## Adaya asker ya da düşman koyar; istenen kare doluysa çevresindeki ilk boş halkadan birine.
func birlik_koy(no: int, k: Vector2i, taraf: int) -> Birlik:
	k = k.clamp(Vector2i.ZERO, Vector2i(99, 99))
	var tutulan := {}
	for L: Array in [savas.dusmanlar, savas.bizim]:
		for f: Figur in L:
			if f is Birlik:
				tutulan[(f as Birlik).kare] = true
	var yer_ := Vector2i(-1, -1)
	for r in 40:
		var bos := []
		for a in range(-r, r + 1):
			for q: Vector2i in [k + Vector2i(a, r), k + Vector2i(a, -r), k + Vector2i(r, a), k + Vector2i(-r, a)]:
				if izgara.is_in_boundsv(q) and not izgara.is_point_solid(q) and not tutulan.has(q):
					bos.append(q)
		if not bos.is_empty():
			yer_ = bos.pick_random()
			break
	if yer_.x < 0:
		return null
	var f := _figur_yap([no, yer_.x, yer_.y, 0, 1, 0, 0, 1, 0, null, [], [], taraf], false) as Birlik
	if f:
		savas.kat(f)
		siraya_koy(f, 20000.0 + 100.0 * (yer_.x + yer_.y - 1))
	return f


func yapi_koy(no: int, k: Vector2i, taraf: int) -> Yapi:
	var f := _figur_yap([no, k.x, k.y, 0, 1, 0, 0, 1, 0, null, [], [], taraf]) as Yapi
	if f:
		siraya_koy(f, f.sira)
	return f


func varislar(biri: Birlik) -> Dictionary:
	var d := {}
	for f in figurler:
		if f is Birlik and f != biri and not f.oldu and f.hedef:
			d[f.kare if f.yol.is_empty() else f.yol[-1]] = true
	return d


func birlik_oldu(b: Birlik) -> void:
	if dolu.get(Vector2i(b.tx, b.ty)) == b:
		dolu.erase(Vector2i(b.tx, b.ty))
	b.modulate = Color.WHITE
	grup.erase(b)
	if secili == b:
		var kalan := grup.duplicate()
		_secimi_kaldir()
		if not kalan.is_empty():
			grup.assign(kalan)
			secili = grup[0]


func saldiri_var(f: Figur) -> void:
	if ada == null and not gorunen.grow(-PAY).has_point(f.position):
		arayuz.bildir("Köyün saldırı altında: %s!" % f.isim, 4.0)


func mermi_cizimi(ad: String) -> Cizim:
	if not cizimler.has(ad):
		_getir(ad, [1])
	return cizimler.get(ad)


func iceri_gir(b: Birlik, y: Yapi) -> void:
	if is_instance_valid(y) and y.no == TALIM_AHIRI and veri.binici.has(str(b.no)):
		_atlandir(b, y)
		return
	if not is_instance_valid(y) or y.icinde.size() >= y.siga:
		arayuz.bildir("İçeride yer kalmadı.", 2.0)
		return
	sunucu.komut("push_unit", [b.tx, b.ty, b.no, y.tx, y.ty, int(veri.kasaba)])
	y.icinde.append(float(b.no))
	y.birim = y.icinde.size()
	_kaldir(b)


## Talim Ahırı: okçu ya da piyade ahırdaki ata biner (IsoUnit/updateMove @1472-1790). Komut sırası istemcininki.
func _atlandir(b: Birlik, y: Yapi) -> void:
	if y.icinde.is_empty():
		return
	var yeni := int(veri.binici[str(b.no)])
	var at := int(y.icinde.pop_front())
	y.birim = y.icinde.size()
	var kasaba := int(veri.kasaba)
	sunucu.komutlar([{"cmd": "pop_unit", "args": [y.tx, y.ty, kasaba, at]},
		{"cmd": "sell", "args": [b.tx, b.ty, b.no, kasaba, 1, "STABL"]},
		{"cmd": "buy", "args": [yeni, b.kare.x, b.kare.y, 1, kasaba, 1, 1, "u"]}])
	_kaldir(b)


## Haritada gezen sahipsiz hayvan, yanına dört kare yaklaşan birliğin olur ve ağıla yürür (IA/checkAnimalBehaviour).
func _hayvanlari_yakala() -> void:
	for h in figurler:
		if h.taraf != 2:
			continue
		for f in figurler:
			if f is Birlik and f.taraf == 0 and not f.oldu and not HAYVAN.has(f.islev) and (f.kare - (h as Birlik).kare).length_squared() <= 16:
				var b := h as Birlik
				b.taraf = 0
				savas.kat(b)
				var en: Yapi = null
				for y in yapilar:
					if y.girebilen.has(float(b.no)) and y.icinde.size() < y.siga and (en == null or y.position.distance_to(b.position) < en.position.distance_to(b.position)):
						en = y
				if en:
					b.zorla = b.git(Vector2i(en.tx, en.ty), en)
				else:
					for y in yapilar:
						if y.konak and _emret(b, null, yakin_bos(Vector2i(y.tx, y.ty))):
							break
				if not arayuz.pencere.visible: # açık pencerenin yazısına binmesin
					arayuz.bildir("%s senin oldu." % b.isim, 2.0)
				olay("yakala", [b.no, int(b.islev)])
				break


func disari_cikar(y: Yapi, i: int) -> void:
	if i >= y.icinde.size():
		return
	var no := int(y.icinde[i])
	var k := yakin_bos(Vector2i(y.tx, y.ty))
	if k.x < 0:
		return
	y.icinde.remove_at(i)
	y.birim = y.icinde.size()
	dolu[k] = y
	sunucu.komut("pop_unit", [y.tx, y.ty, int(veri.kasaba), no, k.x, k.y, 0])
	arayuz.egitim.tazele()


# --- asker eğitimi (istemci IsoBuilding/UnitTrainingStart, OnTrainingTimer)

func egit(y: Yapi) -> void:
	var e: Dictionary = y.egitim
	if int(e.adet) >= int(e.sinir):
		arayuz.bildir("Sıra dolu.", 2.0)
		return
	if int(veri.nufus[0]) + int(e.nufus) > int(veri.nufus[1]):
		arayuz.bildir(veri.yazi.yer_yok, 4.0)
		return
	for b: Array in [[e.bedel, e.tur], [e.yemek, "f"]]:
		if not yeter(int(b[0]), b[1]) or e.tur == "f" and not yeter(int(e.bedel) + int(e.yemek), "f"):
			arayuz.bildir("Yeterli %s yok." % veri.yazi.get(b[1], "kaynak"), 2.5)
			return
	if int(e.adet) == 0: # BuildingQueueManager: numara en büyüğün bir fazlası
		_egitim_sayaci = maxi(_egitim_sayaci, int(veri.get("kuyruk_no", 0))) + 1
		e.kuyruk = str(_egitim_sayaci)
		e.baslangic = simdi()
	e.adet = int(e.adet) + 1
	y.mesgul = 1
	kaynak[e.tur] = int(kaynak[e.tur]) - int(e.bedel)
	kaynak.f = int(kaynak.f) - int(e.yemek)
	veri.nufus[0] += int(e.nufus)
	sunucu.komut("push_queue_unit", [y.tx, y.ty, y.no, int(e.birim), int(e.kuyruk), 1])
	arayuz.egitim.tazele()


func egitimden_cikar(y: Yapi) -> void:
	if int(y.egitim.adet) > 0:
		y.egitim.adet = int(y.egitim.adet) - 1
		sunucu.komut("unqueue_unit", [y.egitim.kuyruk, y.no])
		arayuz.egitim.tazele()


func egitimi_bitir(y: Yapi) -> void:
	var e: Dictionary = y.egitim
	if int(e.adet) <= 0:
		return
	if not yeter(ceili(y.egitim_kalan(simdi()) / 3600.0), "c"):
		arayuz.bildir("Yeterli %s yok." % veri.yazi.c, 2.5)
		return
	sunucu.komut("speed_up_queue", [e.kuyruk])
	e.baslangic = 0.0
	_egitimlere_bak()


## Eğitimi bitenler yapının yanındaki en yakın boş kareye çıkar.
func _egitimlere_bak() -> void:
	for y: Yapi in yapilar:
		if y.egitim == null:
			continue
		var e: Dictionary = y.egitim
		while int(e.adet) > 0 and simdi() >= float(e.baslangic) + float(e.sure):
			var k := yakin_bos(Vector2i(y.tx, y.ty))
			if k.x < 0:
				return
			dolu[k] = y # yanıt gelene kadar aynı kareye ikinci birlik çıkmasın
			e.adet = int(e.adet) - 1
			e.baslangic = float(e.baslangic) + float(e.sure)
			sunucu.komut("pop_queue_unit", [e.kuyruk, k.x, k.y, y.no])


## IsoEngine/encontrarTileProximaLibre: halka halka; ilk boş halkanın en yakın karesi.
func yakin_bos(m: Vector2i, haric := {}) -> Vector2i:
	for r in range(1, 100):
		var en := Vector2i(-1, -1)
		for a in range(-r, r + 1):
			for k: Vector2i in [m + Vector2i(a, r), m + Vector2i(a, -r), m + Vector2i(-r, a), m + Vector2i(r, a)]:
				if izgara.is_in_boundsv(k) and not dolu.has(k) and not haric.has(k) and acik_arazi(k) and (en.x < 0 or k.distance_squared_to(m) < en.distance_squared_to(m)):
					en = k
		if en.x >= 0:
			return en
	return Vector2i(-1, -1)


## Açılmamış araziye dokununca: ortadaki dokuz arazi altınla (yeterli komşu varsa) ya da nakitle açılır (Base/purchaseLand).
const ACILABILIR := [7, 8, 9, 12, 13, 14, 17, 18, 19]

func _arazi_sor(k: Vector2i) -> void:
	if k.x < 0 or k.y < 0 or k.x > 99 or k.y > 99 or acik_arazi(k) or veri.arazi_bedeli.is_empty():
		return
	var no := k.x / 20 + 5 * (k.y / 20) + 1
	if not ACILABILIR.has(no):
		return
	var b: Array = veri.arazi_bedeli
	var s := [["Nakitle al", _arazi_al.bind(no, "cash"), ["c", b[1]]]]
	var metin := "Burayı açarsan üstüne yapı kurabilirsin."
	if int(b[3]) >= int(b[2]):
		s.push_front(["Altınla al", _arazi_al.bind(no, "gold"), ["g", b[0]]])
	else:
		metin += "\nAltınla almak için %d komşu daha gerekiyor." % (int(b[2]) - int(b[3]))
	arayuz.pencere.sor("Yeni arazi", metin, s)


func _arazi_al(no: int, neyle: String) -> void:
	sunucu.komut("expand", [no, neyle, int(veri.kasaba)])


func _araziyi_tazele(yeni: Array, arazi: String) -> void:
	if yeni == veri.zemin and arazi == veri.arazi:
		return
	veri.zemin = yeni
	veri.arazi = arazi
	var ad: String = veri.tanim[arazi][0]
	if cizimler.get(ad) == null: # hava durumu makinesi: toprağın çizimi değişir
		await _getir(ad, [1])
	for f in zemin:
		f.queue_free()
	zemin.clear()
	_arazi()
	for i in zemin.size():
		dunya.move_child(zemin[i], i)


## PlayerStatus/checkForLevelUp: eşik geçilince seviye artar, ödülü sunucu verir (rt_level_up).
func _seviyeye_bak() -> void:
	var a: Array = veri.asama
	if a[2] == "" or int(kaynak.xp) < int(a[1]) or _seviye_bekliyor or arayuz.pencere.visible or tasinan:
		return
	_seviye_bekliyor = true
	var sv := int(veri.seviye) + 1
	sunucu.komut("rt_level_up", [sv])
	arayuz.pencere.seviye_atladi({"seviye": sv, "unvan": a[4], "odul": [a[2], a[3]], "yapi": a[5], "mana": a[6]})


func acik_arazi(k: Vector2i) -> bool:
	if ada:
		return true
	return veri.zemin.has(float(k.x / 20 + 5 * (k.y / 20) + 1))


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
	if veri.degisken.has(float(y.no)): # üretim süresi her seferinde yeniden seçilir (PopupCollect$/resetShit)
		sunucu.komut("activate", [y.tx, y.ty, int(veri.kasaba), y.no, 0])


func _yanit(v: Dictionary) -> void:
	if ada:
		return
	_saat = float(v.simdi) - Time.get_ticks_msec() / 1000.0
	if arayuz.durum.text == ULASILAMIYOR:
		arayuz.bildir("")
	var fark := {}
	for k: String in v.kaynak:
		fark[k] = int(v.kaynak[k]) - int(kaynak.get(k, 0))
	kaynak = v.kaynak
	veri.depo = v.depo
	arayuz.kaynaklar(kaynak, v.seviye, fark)
	arayuz.gorev_sayisi(int(v.odul_bekleyen))
	veri.gorev_turleri = v.gorev_turleri
	if not v.biten_gorev.is_empty():
		arayuz.bildir("Görev tamam: %s\nÖdülünü Görevler'den al." % v.biten_gorev[0], 4.0)
	elif not v.parca.is_empty():
		arayuz.bildir("Koleksiyon parçası buldun!", 3.0)
	elif v.bildirim != "" and not (not v.cikan.is_empty() and arayuz.pencere.visible and arayuz.pencere.duzen.odullu()): # çıkanlar sahnede gösterilir
		arayuz.bildir(v.bildirim, 3.0)
	if v.seviye != veri.seviye:
		_seviye_bekliyor = false
	veri.seviye = v.seviye
	veri.arazi_bedeli = v.arazi_bedeli
	veri.asama = v.asama
	veri.nufus = v.nufus
	veri.kuyruk_no = v.kuyruk_no
	veri.dogal = v.dogal
	arayuz.nufus(v.nufus)
	veri.tanim.merge(v.tanim, true)
	_araziyi_tazele(v.zemin, v.arazi)
	veri.pencereli = v.pencereli
	veri.kazan = v.kazan
	veri.karisan = v.karisan
	var yeni := {} # (no, x, y) -> [eşya...]: aynı karede aynı birlikten iki tane olabilir
	for e: Array in v.esya:
		yeni.get_or_add(Vector3i(int(e[0]), int(e[1]), int(e[2])), []).append(e)
	for k: Vector2i in dolu.keys(): # eğitimden çıkan birlik için tutulan kareler
		if dolu[k] is Yapi and not (dolu[k] as Yapi).kareler().has(k):
			dolu.erase(k)
	for f: Figur in figurler.duplicate():
		if f.taraf == 1 or f.oldu and f is Birlik:
			continue
		if f == tasinan:
			yeni.get(Vector3i(f.no, f.tx, f.ty), []).pop_back()
			continue
		var L: Array = yeni.get(Vector3i(f.no, f.tx, f.ty), [])
		if L.is_empty():
			_kaldir(f)
		elif f is Yapi:
			(f as Yapi).guncelle(L.pop_back())
		else:
			L.pop_back()
	for L: Array in yeni.values(): # yükseltilen, alınan, depodan konan, eğitilen
		for e: Array in L:
			var t: Array = veri.tanim[str(int(e[0]))]
			if t[2] == "t":
				continue
			if cizimler.get(t[0]) == null:
				await _getir(t[0], [1])
			var f := _figur_yap(e)
			if f:
				siraya_koy(f, f.sira)
	if secili and is_instance_valid(secili):
		arayuz.egitim.ac(secili)
	_kazani_kur()
