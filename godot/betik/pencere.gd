class_name Pencere
extends Tuval
## Dükkân ve depo: oyunun parşömen penceresi (StoreMC). Kartların zemini depo kartıdır (GiftButtonMC).

const KART := Vector2(128, 181)

var tur := "" # "dukkan", "depo", "soru", "kartlar"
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
var _ad := "" # sunucudan gelen pencere
var _deger := []
var _bekliyor := false
var _saniye := 0.0
var duzen: Duzen # günlük ödül ve görevlerin kendi düzeni


func _init() -> void:
	super()
	_ic = Control.new()
	_ic.clip_contents = true
	_ic.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_ic)
	_ic.draw.connect(_ic_ciz)
	duzen = Duzen.new(self)


func ac(t: String) -> void:
	veri = {}
	_liste = []
	tur = t
	duzen.sifirla()
	visible = true
	_kay = 0.0
	_hiz = 0.0
	tazele()
	var v: Variant = await koy.sunucu.json("/godot/dukkan")
	if v == null:
		kapat()
		koy.arayuz.bildir("Açılamadı, yeniden dene.", 2.5)
		return
	if tur != t or not visible: # bu arada kapandı ya da başkası açıldı
		return
	veri = v
	_suz()


## İçeriğini sunucunun hazırladığı pencere (oyun/pencereler.py). deger: pencerenin istediği sayılar.
func sunucudan(ad: String, deger := []) -> void:
	var ayni: bool = tur == "kartlar" and visible and _ad == ad
	_ad = ad
	_deger = deger
	if not ayni:
		tur = "kartlar"
		veri = {}
		_liste = []
		duzen.sifirla()
		visible = true
		_kay = 0.0
		_hiz = 0.0
		tazele()
	var v: Variant = await koy.sunucu.json("/godot/pencere/%s?kasaba=%d&d=%s" % [ad, int(koy.veri.kasaba), ",".join(deger.map(func(x: Variant) -> String: return str(int(x))))])
	if _ad != ad or tur != "kartlar" or not visible: # bu arada kapandı ya da başkası açıldı
		return
	if v == null:
		kapat()
		koy.arayuz.bildir("Açılamadı, yeniden dene.", 2.5)
		return
	veri = v
	_liste = v.get("liste", v.kart)
	_kay = clampf(_kay, 0.0, _en_cok())
	tazele()


## Komut yollandıysa sunucunun yanıtını döndürür.
func _kart_dugmesi(d: Dictionary) -> Dictionary:
	var yanit := {}
	if not d.acik or _bekliyor:
		return yanit
	if not d.bedel.is_empty() and not koy.yeter(int(d.bedel[1]), d.bedel[0]):
		koy.arayuz.bildir("Yeterli %s yok." % koy.veri.yazi.get(d.bedel[0], "kaynak"), 2.5)
		return yanit
	if not d.komut.is_empty():
		var komutlar: Array = d.komut.duplicate(true)
		if not d.yakin.is_empty(): # birlik yapının yanındaki boş kareye çıkar
			var haric := {}
			for c: Dictionary in komutlar:
				if not c.args.has("@x"):
					continue
				var k: Vector2i = koy.yakin_bos(Vector2i(int(d.yakin[0]), int(d.yakin[1])), haric)
				if k.x < 0:
					koy.arayuz.bildir("Yapının yanında boş yer yok.", 2.5)
					return yanit
				haric[k] = true
				c.args = c.args.map(func(a: Variant) -> Variant: return k.x if a is String and a == "@x" else k.y if a is String and a == "@y" else a)
		_bekliyor = true
		koy.sunucu.komutlar(komutlar)
		yanit = await koy.sunucu.uygulandi
		_bekliyor = false
	if d.ac == "-":
		kapat()
	elif d.ac != "":
		var p: PackedStringArray = d.ac.split("?")
		sunucudan(p[0], Array(p[1].split(",")) if p.size() > 1 else [])
	elif not d.komut.is_empty() and visible and tur == "kartlar":
		sunucudan(_ad, _deger)
	return yanit


## Genel kart: resim solda, yazılar sağda, altta ilerleme ya da küçük resimler ve düğmeler.
const GENEL := Vector2(430, 168)

func _genel_kart(r: Rect2, u: Dictionary) -> void:
	var o := r.size.x / GENEL.x
	zemin("kart", r, Vector4(14, 30, 14, 14), o, _ic) # üst şerit ad içindir
	var sol := 14.0
	if u.resim != "":
		sigdir(u.resim, Rect2(r.position + Vector2(12, 31) * o, Vector2(108, 88) * o), Color.WHITE, _ic)
		sol = 126.0
	var en := GENEL.x - sol - 14.0
	yaz(u.ad, Rect2(r.position + Vector2(10, 3) * o, Vector2(GENEL.x - 24, 23) * o), 17 * o, KAHVE, HORIZONTAL_ALIGNMENT_CENTER, 1, _ic)
	var alt := 116.0 if not u.dugme.is_empty() or u.sure > 0.0 or not u.oran.is_empty() else 158.0 # altı boşsa yazı oraya iner
	if not u.ufak.is_empty():
		alt -= 40.0
		var adim := minf(58.0, en / u.ufak.size())
		for i: int in u.ufak.size():
			var x := sol + i * adim
			var altta: bool = u.ufak[i][1] != "" and u.ufak.size() > 1 # sayısı resmin altında
			sigdir(u.ufak[i][0], Rect2(r.position + Vector2(x, alt + 2) * o, Vector2(36, 23 if altta else 36) * o), Color(0.35, 0.35, 0.35, 0.6) if u.ufak[i][2] else Color.WHITE, _ic)
			if u.ufak[i][1] != "":
				var tek: bool = u.ufak.size() == 1
				var k2 := Rect2(x + 38, alt + 4, 120, 32) if tek else Rect2(x + 18 - adim / 2.0, alt + 22, adim, 19)
				yaz(u.ufak[i][1], Rect2(r.position + k2.position * o, k2.size * o), (18 if tek else 14) * o, KAHVE,
					HORIZONTAL_ALIGNMENT_LEFT if tek else HORIZONTAL_ALIGNMENT_CENTER, 1, _ic)
	var n: int = u.dugme.size()
	var genis: bool = n > 2 and (u.sure > 0.0 or not u.oran.is_empty()) # süre ve ilerleme düğmelerin üstüne çıkar: düğme yazısı küçülmesin
	var bilgi := Vector2(14, 122)
	if genis:
		alt -= 34.0
		bilgi = Vector2(sol, alt + 2)
	yaz(u.yazi, Rect2(r.position + Vector2(sol, 29) * o, Vector2(en, alt - 30) * o), 15 * o, KAHVE, HORIZONTAL_ALIGNMENT_LEFT, 5, _ic)
	var x2 := 14.0
	if u.sure > 0.0:
		var kalan: int = maxi(0, ceili(float(u.sure) - koy.simdi()))
		sigdir("sure", Rect2(r.position + (bilgi + Vector2(-2, 0)) * o, Vector2(26, 32) * o), Color.WHITE, _ic)
		yaz("%d:%02d:%02d" % [kalan / 3600, kalan / 60 % 60, kalan % 60], Rect2(r.position + (bilgi + Vector2(28, 2)) * o, Vector2(122, 28) * o), 18 * o, KAHVE, HORIZONTAL_ALIGNMENT_LEFT, 1, _ic)
		x2 = 172.0
	if not u.oran.is_empty() and (genis or u.sure <= 0.0):
		var c := Rect2(r.position + (bilgi + Vector2(130 if genis and u.sure > 0.0 else 0, 4)) * o, Vector2(150, 24) * o)
		_ic.draw_rect(c, Color(0.29, 0.15, 0.05, 0.25))
		_ic.draw_rect(Rect2(c.position, Vector2(c.size.x * clampf(float(u.oran[0]) / maxf(1.0, float(u.oran[1])), 0.0, 1.0), c.size.y)), Color(0.45, 0.62, 0.12))
		yaz("%s / %s" % [Arayuz.binlik(int(u.oran[0])), Arayuz.binlik(int(u.oran[1]))], c, 15 * o, KAHVE, HORIZONTAL_ALIGNMENT_CENTER, 1, _ic)
		x2 = 172.0
	if genis:
		x2 = 8.0
	var de := minf(190.0 if n > 1 or u.dugme.is_empty() or u.dugme[0].yazi.length() < 12 else 290.0, (GENEL.x - x2 - 12.0) / maxi(1, n))
	var yazilar: Array = u.dugme.map(func(d: Dictionary) -> String: return d.yazi + ("" if d.bedel.is_empty() else " " + Arayuz.binlik(int(d.bedel[1]))))
	var enler := [] # yer dar olunca düğme, yazısı kadar pay alır
	for i in n:
		enler.append(42.0 + yazi.get_string_size(yazilar[i], HORIZONTAL_ALIGNMENT_LEFT, -1, 18).x + (0.0 if u.dugme[i].bedel.is_empty() else 33.0))
	var top: float = enler.reduce(func(a: float, b: float) -> float: return a + b, 0.0)
	var sagi := GENEL.x - 10.0 - de * n
	for i in n:
		var d: Dictionary = u.dugme[i]
		var gen: float = enler[i] * de * n / top if n > 1 and de < 190.0 else de
		var k := Rect2(r.position + Vector2(sagi, 118) * o, Vector2(gen - 6.0, 42) * o)
		sagi += gen
		var yazi_: String = yazilar[i]
		dugme_ciz(yazi_, k, _ic, d.acik, "" if d.bedel.is_empty() else d.bedel[0])
		_ic_alan.append([k.grow(3 * o), _kart_dugmesi.bind(d)])


## Başlık, yazı, resim ve düğmeler. secenek: [[yazı, ne yapar, [kaynak türü, bedel] ya da []]...]
func sor(baslik: String, metin: String, secenek: Array, resim_ := "") -> void:
	tur = "soru"
	visible = true
	_kay = 0.0
	_liste = []
	veri = {"baslik": baslik, "metin": metin, "secenek": secenek, "resim": resim_}
	tazele()


## Seferin sonucu (PopupQuestFinished). Kapanınca köye dönülür.
func ada_sonu(v: Dictionary) -> void:
	tur = "ada_sonu"
	visible = true
	_kay = 0.0
	_liste = []
	veri = v
	duzen.sifirla()
	tazele()


## Yeni seviye (PopupLevelUp). v: {seviye, unvan, odul: [tür, miktar], yapi: [[no, ad]...]}
func seviye_atladi(v: Dictionary) -> void:
	tur = "seviye"
	visible = true
	_kay = 0.0
	_liste = []
	veri = v.merged({"baslik": "Seviye atladın!"})
	duzen.sifirla()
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
	duzen.raf.kapat()
	if tur == "ada_sonu":
		tur = ""
		koy.ada.koye_don()
	for ad: String in resimler.keys(): # kesitler büyüktür: bellekte kalmasın, sunucu saklar
		if ["kesit", "asil", "parlak", "siluet", "ruh"].has(ad.get_slice("/", 0)) and not ad in Arayuz.KALICI:
			resimler.erase(ad)
			_istenen.erase(ad)
	koy.arayuz.haberleri_soyle.call_deferred() # ardından başka pencere açılıyorsa onun kapanışını bekler


func tazele() -> void:
	if visible:
		queue_redraw()
		_ic.queue_redraw()


func _suz() -> void:
	if tur == "soru" or tur == "kartlar": # yanıt beklenirken başka pencere açıldı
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
		duzen.raf.kapat()
		if duzen.rafli():
			_liste = duzen.raf.raflari_kur()
	tazele()


func _duzenli() -> bool:
	return duzen.tur() != ""


func duzen_alani() -> Rect2: # ekranın çentik ve kenar payı dışı
	var p: Vector4 = koy.arayuz.pay
	return Rect2(p.x, p.y, size.x - p.x - p.z, size.y - p.y - p.w)


func cerceve() -> Rect2:
	var ic := duzen_alani()
	if tur == "soru":
		var s := Vector2(minf(ic.size.x - 16 * kat, 680 * kat), minf(ic.size.y - 20 * kat, (480 if veri.resim != "" else 360) * kat))
		return Rect2(ic.get_center() - s / 2.0, s)
	if _duzenli():
		return duzen.cerceve(ic, kat)
	var o := Vector2(minf(ic.size.x - 16 * kat, 1160 * kat), ic.size.y - 62 * kat - 12 * kat)
	return Rect2(Vector2(ic.get_center().x - o.x / 2.0, ic.position.y + 58 * kat), o) # kaynak sayıları üstte görünür kalır


func _draw() -> void:
	alanlar.clear()
	var r := cerceve()
	draw_rect(Rect2(Vector2.ZERO, size), Color(0, 0, 0, 0.5 if _duzenli() else 0.35))
	if _duzenli():
		duzen.ciz(r)
		var l: Rect2 = duzen.liste_alani(r)
		_ic.position = l.position
		_ic.size = l.size
		return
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
	elif tur == "kartlar":
		yaz(veri.baslik, ust, 30 * kat)
		if veri.metin != "":
			yaz(veri.metin, Rect2(g.position - Vector2(0, 40 * kat), Vector2(g.size.x, 34 * kat)) if not _liste.is_empty() else g, 19 * kat)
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
	if _duzenli():
		return duzen.kart_olcusu(cerceve())
	if tur == "kartlar":
		var s := maxi(1, int(_ic.size.x / (GENEL.x * 1.05 * kat)))
		var en := _ic.size.x / s - 12 * kat
		return [s, Vector2(en, en * GENEL.y / GENEL.x), Vector2(_ic.size.x / s, en * GENEL.y / GENEL.x + 12 * kat)]
	var n := maxi(1, int((_ic.size.x + 10 * kat) / (k.x + 10 * kat)))
	return [n, k, Vector2(_ic.size.x / n, k.y + 12 * kat)]


func _yatay() -> bool: # kazanın birlik sırası yana kayar
	return duzen.tur() == "kazan"


func _en_cok() -> float:
	var o := _olcu()
	if _yatay():
		return maxf(0.0, _liste.size() * o[2].x - _ic.size.x)
	return maxf(0.0, ceilf(_liste.size() / float(o[0])) * o[2].y - _ic.size.y)


func _ic_ciz() -> void:
	_ic_alan.clear()
	if veri.is_empty() or tur == "soru" or duzen.tur() in Duzen.KAYMAZ or duzen.sahne.yardim:
		return
	var o := _olcu()
	for i in _liste.size():
		var p := Vector2(i % o[0] * o[2].x + (o[2].x - o[1].x) / 2.0, i / o[0] * o[2].y - _kay)
		if _yatay():
			p = Vector2(i * o[2].x - _kay, 2.0 * kat)
			if p.x > _ic.size.x or p.x + o[1].x < 0.0:
				continue
		if p.y > _ic.size.y or p.y + o[1].y < 0.0:
			continue
		if _duzenli():
			duzen.kart(_ic, Rect2(p, o[1]), _liste[i], i, _ic_alan)
		elif tur == "kartlar":
			_genel_kart(Rect2(p, o[1]), _liste[i])
		else:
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
	if duzen.raf.acik() and duzen.raf.kart.r.has_point(nokta): # kartın altındakine geçmez
		if duzen.raf.kart.al.has_point(nokta):
			duzen.bas("al")
			duzen.raf.kart.queue_redraw()
	elif _duzenli():
		for a: Array in alanlar + _ic_alan.map(func(b: Array) -> Array: return [Rect2(b[0].position + _ic.position, b[0].size), b[1], b[2]]):
			if (a[0] as Rect2).has_point(nokta):
				duzen.bas(a[2])


func surukle(nokta: Vector2, fark: Vector2) -> void:
	if not _basili:
		return
	_surukledi += fark.length()
	if Rect2(_ic.position, _ic.size).has_point(_basilan) and _surukledi > 10.0 * kat:
		var f := fark.x if _yatay() else fark.y
		_kay = clampf(_kay - f, 0.0, _en_cok())
		_son += f
		duzen.raf.kapat()
		_ic.queue_redraw()


func birak(nokta: Vector2) -> void:
	if not _basili:
		return
	_basili = false
	duzen.birak()
	if _surukledi > 14.0 * kat:
		return
	_hiz = 0.0
	var acikti := duzen.raf.acik()
	if acikti and duzen.raf.kart.r.has_point(nokta):
		duzen.raf.kart.queue_redraw()
		if duzen.raf.kart.al.has_point(nokta):
			_urune_bas(duzen.raf.kart.u)
		return
	var f := dokunulan(nokta)
	if Rect2(_ic.position, _ic.size).has_point(nokta):
		f = Callable()
		for a: Array in _ic_alan:
			if (a[0] as Rect2).has_point(nokta - _ic.position):
				f = a[1]
	elif not f.is_valid() and not cerceve().grow(40 * kat if _duzenli() else 0.0).has_point(nokta):
		f = kapat
	if f.is_valid() and not (acikti and f == kapat and not cerceve().has_point(nokta)):
		f.call()
	elif acikti: # boş yere dokununca yalnız kart kapanır
		duzen.raf.kapat()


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
	if _duzenli():
		if duzen.canli():
			duzen.ilerle(delta)
			tazele()
	if tur == "kartlar" and not _bekliyor and not veri.is_empty(): # geri sayım; süre dolunca pencere yeniden istenir
		_saniye += delta
		if _saniye >= 1.0 and veri.kart.any(func(u: Dictionary) -> bool: return u.sure > 0.0):
			_saniye = 0.0
			_ic.queue_redraw()
			if veri.kart.any(func(u: Dictionary) -> bool: return u.sure > 0.0 and u.sure <= koy.simdi()):
				for u: Dictionary in veri.kart:
					u.sure = 0.0
				sunucudan(_ad, _deger)
