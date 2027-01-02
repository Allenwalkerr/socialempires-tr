class_name OdulSahneleri
extends RefCounted
## Dart, birlik paketleri, kampanyalar, hoş geldin teklifi ve pazartesi ödülü (docs/gorev/PENCERE_SAHNELERI.md, 2. grup) ile hepsinin ortak
## "ne çıktı" sahnesi. Çizimler oyunundur (oyun/sahne.py PARCALAR), ölçüler Duzen.ALAN ile aynı birimdedir.

const TURLER := ["dart", "paketler", "kampanya", "ilk_alim", "haftalik"]
const BALON := Vector2(312, 312) # bir balon karesi; balonun ortası karenin BALON_ORTA'sındadır
const BALON_ORTA := Vector2(154, 156)
const DART := Vector2(240, 708)
const DART_UC := Vector2(120, 24) # dartın vurduğu yer
const UCUS := 7.0 / 24.0 # DartTargetMC: 7 kare, sonra balon patlar
const PATLAMA := 4.0 / 24.0
const TAKIM := [Color.WHITE, Color.WHITE, Color8(0xcd, 0x3e, 0x3e), Color8(0x82, 0xda, 0xff)] # PopupOpenPack GROUP_COLOR
const RENK := 74 # openPackAnimationF etiketleri: changeColor, showUnit, skipToNext, fadeOutUnit
const GOSTER := 120
const SONRAKI := 161
const SON := 192
const KARE := 1.0 / 24.0

var d: Duzen
var p: Pencere
var s: Sahneler # düğme ve gölgeli yazı
var _sayfa := 0
var _nisan := false # paralı dart alındı, balon seçilecek
var _balon := -1 # dartın uçtuğu balon
var _balon_an := 0.0
var _yumurta := 0
var _cikan := [] # [[no ya da kaynak türü, ad, renk takımı]...]
var _an := 0.0 # sahnenin başladığı an (d._saat)
var _kap := "" # birliklerin içinden çıktığı resim
var _film := {} # paket açılışı: {i, k0, t0}


func _init(duzen: Duzen) -> void:
	d = duzen
	p = d.p
	s = d.sahne


func sifirla() -> void:
	_sayfa = 0
	_nisan = false
	_balon = -1
	_yumurta = 0
	_cikan = []
	_film = {}


func acik() -> bool: # "ne çıktı" sahnesi önde
	return not _cikan.is_empty()


func zemin(r: Rect2, o: float) -> void:
	match d.tur():
		"paketler":
			s._kapla("v/hazine-bg.jpg", r.grow(-9 * o))
		"ilk_alim":
			s._kapla("parcalar/ates", r.grow(-9 * o), 1.0)
		_:
			p.zemin("parcalar/cerceve", r, Vector4(110, 110, 110, 110), o * 0.62)


func ciz(r: Rect2, o: float) -> void:
	match d.tur():
		"dart":
			_dart(d.govde(r), o)
		"paketler":
			_paket(r, o)
		"kampanya":
			_kampanya(r, o)
		"ilk_alim":
			_ilk_alim(r, o)
		"haftalik":
			_haftalik(r, o)


## Düğmeye basılınca sunucunun yanıtı beklenir, sonra çıkanlar gösterilir.
func _al(q: Dictionary, kap := "", film := false) -> void:
	if acik() or p._bekliyor:
		return
	var y: Dictionary = await p._kart_dugmesi(q)
	var L: Array = q.get("cikan", y.get("cikan", []))
	if y.is_empty() or L.is_empty() or not p.visible:
		return
	_kap = kap
	_an = d._saat
	_film = {"i": 0, "k0": 0, "t0": d._saat} if film and p.koy.cizimler.get("openPackAnimationF") != null else {}
	_cikan = L
	p.tazele()


# --- okla gezilen sayfalar (paketler, kampanyalar)

func _gez(r: Rect2, o: float, y: float) -> Dictionary:
	var L: Array = p.veri.sayfa
	_sayfa = posmod(_sayfa, maxi(1, L.size()))
	if L.size() > 1:
		for yon: int in [-1, 1]:
			var ad := "ok%d" % yon
			var k := Rect2(r.position + Vector2(24 if yon < 0 else 1330 - 112, y) * o, Vector2(88, 104) * o)
			_ok(d._esne(ad, k), yon)
			p.alanlar.append([k.grow(10 * o), _gec.bind(yon), ad])
		for i in L.size():
			var m := Vector2(r.get_center().x + (i - (L.size() - 1) / 2.0) * 26 * o, r.end.y - 30 * o)
			p.draw_circle(m, 8 * o, Color(0, 0, 0, 0.45))
			p.draw_circle(m, (6.5 if i == _sayfa else 4.0) * o, Duzen.ALTIN if i == _sayfa else Color(1, 1, 1, 0.55))
	return L[_sayfa]


func _ok(k: Rect2, yon: int) -> void:
	var t := p.resim("parcalar/ok")
	if t == null:
		return
	var b := Vector2(t.get_size()) * minf(k.size.x / t.get_width(), k.size.y / t.get_height())
	p.draw_set_transform(k.get_center(), 0.0, Vector2(-yon, 1)) # özgün ok sola bakar
	p.draw_texture_rect(t, Rect2(-b / 2.0, b), false)
	p.draw_set_transform(Vector2.ZERO)


func _gec(yon: int) -> void:
	_sayfa += yon
	p.tazele()


# --- dart

func _dart(g: Rect2, o: float) -> void:
	var v: Dictionary = p.veri
	var t := Rect2(g.position + Vector2(-16, 20) * o, Vector2(676, 676) * o)
	p.sigdir("parcalar/tahta", t)
	var ic := t.grow(-34 * o)
	var h := ic.size / 5.0
	var atilir: bool = v.durum == "bedava" or _nisan and v.durum == "parali"
	for i in 25:
		var b: Array = v.balon[i]
		var m := ic.position + Vector2(i % 5 + 0.5, i / 5 + 0.5) * h
		var kare := 3 if b[1] else 0
		if i == _balon:
			var gecen := d._saat - _balon_an - UCUS
			kare = 0 if gecen < 0.0 else mini(3, 1 + int(gecen / PATLAMA * 3.0))
		var q := h.x / 190.0 * (1.0 + (0.03 * sin(d._saat * 3.0 + i * 1.7) if kare == 0 and atilir else 0.0))
		var ad := "bal%d" % i
		if d._basilan == ad:
			q *= 0.9
		var ta := p.resim("parcalar/balon_" + b[0])
		if ta:
			p.draw_texture_rect_region(ta, Rect2(m - BALON_ORTA * q, BALON * q), Rect2(Vector2(kare * BALON.x, 0), BALON))
		if b[2] != null and kare == 0 and atilir and _balon < 0:
			p.alanlar.append([Rect2(m - h / 2.0, h), _at.bind(i), ad])
	if _balon >= 0:
		var m := ic.position + Vector2(_balon % 5 + 0.5, _balon / 5 + 0.5) * h
		var n := clampi(int((d._saat - _balon_an) / KARE), 0, 6)
		var ta := p.resim("parcalar/dart")
		if ta and d._saat - _balon_an < UCUS + PATLAMA * 2.0:
			var q := h.x / 190.0
			p.draw_texture_rect_region(ta, Rect2(m - DART_UC * q, DART * q), Rect2(Vector2(n * DART.x, 0), DART))
	# sağ: altı ödül, ok, ek ödül
	var x := 694.0
	p.yaz(("Balonu seç, dartı at!" if _nisan and v.durum == "parali" else v.metin), Rect2(g.position + Vector2(x, 18) * o, Vector2(526, 76) * o), 31 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_CENTER, 2)
	for i in 6:
		_odul(Rect2(g.position + Vector2(x + i % 3 * 178, 102 + i / 3 * 184) * o, Vector2(168, 176) * o), v.odul[i], o)
	var ek := Rect2(g.position + Vector2(x, 478) * o, Vector2(526, 120) * o)
	_kutu(ek, Color(1.0, 0.86, 0.45, 0.9), Color(0.66, 0.38, 0.08), o)
	p.sigdir("asil/%d" % int(v.ek[0]), Rect2(ek.position + Vector2(14, 6) * o, Vector2(130, 108) * o))
	var bulunan: int = v.odul.filter(func(u: Array) -> bool: return u[2]).size()
	p.yaz("Ek ödül: " + v.ek[1], Rect2(ek.position + Vector2(154, 8) * o, Vector2(300, 50) * o), 27 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
	d._cubuk(p, Rect2(ek.position + Vector2(154, 62) * o, Vector2(354 if not v.ek[2] else 290, 44) * o), bulunan / 6.0, "%d / 6" % bulunan, o)
	if v.ek[2]:
		p.sigdir("parcalar/tik", Rect2(ek.end - Vector2(64, 76) * o, Vector2(54, 60) * o))
	var k := Rect2(g.position + Vector2(x + 88, 610) * o, Vector2(350, 88) * o)
	match v.durum:
		"yeni":
			s._dugme("basla", "Başla", v.basla, k)
		"parali" when not _nisan:
			s._dugme("dart", "Dart", {"bedel": ["c", v.bedel]}, k, "yesil", _dart_al)
		"parali", "bedava":
			var q := 0.5 + 0.5 * sin(d._saat * 4.0)
			p.sigdir("parcalar/nisan", Rect2(k.get_center() + Vector2(-140, -40 - 3 * q) * o, Vector2(80, 80) * o))
			p.sigdir("parcalar/dart_duran", Rect2(k.get_center() + Vector2(-60, -44 + 3 * q) * o, Vector2(60, 90) * o))
			p.yaz("Bedava!" if v.durum == "bedava" else "%d nakit" % int(v.bedel), Rect2(k.get_center() + Vector2(6, -32) * o, Vector2(190, 64) * o), 36 * o, Color(0.1, 0.45, 0.05), HORIZONTAL_ALIGNMENT_LEFT)


func _kutu(k: Rect2, renk: Color, kenar: Color, o: float) -> void:
	var z := StyleBoxFlat.new()
	z.bg_color = renk
	z.border_color = kenar
	z.set_border_width_all(maxi(1, roundi(2 * o)))
	z.set_corner_radius_all(roundi(12 * o))
	p.draw_style_box(z, k)


## u: [no, ad, çıktı mı, ne sıklıkta]. Çıkmamış ödül de görünür: oyuncu neyin peşinde olduğunu bilir.
func _odul(k: Rect2, u: Array, o: float) -> void:
	_kutu(k, Color(0.8, 0.93, 0.62, 0.85) if u[2] else Color(1.0, 0.95, 0.78, 0.8), Color(0.36, 0.55, 0.14) if u[2] else Color(0.66, 0.47, 0.22), o)
	p.sigdir("asil/%d" % int(u[0]), Rect2(k.position + Vector2(12, 8) * o, Vector2(k.size.x - 24 * o, 78 * o)))
	p.yaz(u[1], Rect2(k.position + Vector2(6, 84) * o, Vector2(k.size.x - 12 * o, 64 * o)), 20 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_CENTER, 2)
	p.yaz("Çıktı" if u[2] else u[3], Rect2(k.position + Vector2(6, 138) * o, Vector2(k.size.x - 12 * o, 30 * o)), 20 * o,
		Color(0.1, 0.45, 0.05) if u[2] else Tuval.KIRMIZI if u[3] == "Çok nadir" else Tuval.SOLUK)
	if u[2]:
		p.sigdir("parcalar/tik", Rect2(k.end.x - 46 * o, k.position.y + 6 * o, 40 * o, 44 * o))


func _dart_al() -> void:
	if not p.koy.yeter(int(p.veri.bedel), "c"):
		p.koy.arayuz.bildir("Yeterli nakit yok.", 2.5)
		return
	_nisan = true # nakit dart atılınca düşer (sunucu darts_shoot_balloon)
	p.tazele()


func _at(i: int) -> void:
	if _balon >= 0 or p._bekliyor or acik():
		return
	_balon = i
	_balon_an = d._saat
	await _al(p.veri.balon[i][2])
	_nisan = false
	if acik():
		_an = maxf(d._saat, _balon_an + UCUS + PATLAMA + 0.25)
	while p.visible and d._saat < _balon_an + UCUS + PATLAMA + 0.25:
		await p.get_tree().process_frame
	_balon = -1


# --- birlik paketleri

func _paket(r: Rect2, o: float) -> void:
	if p.veri.sayfa.is_empty():
		return
	var q := _gez(r, o, 300)
	for ad: String in ["openPackAnimationF", "rayDragonPack"]: # açılış beklemesin
		if not p.koy.cizimler.has(ad):
			p.koy._getir(ad, [1])
	DukkanRafi._gecis(p, Rect2(r.position + Vector2(9, 9) * o, Vector2(r.size.x - 18 * o, 120 * o)), Color(0, 0, 0, 0.55), Color(0, 0, 0, 0.0))
	var b := Rect2(r.position + Vector2(335, 66) * o, Vector2(660, 202) * o)
	d._isin(p, r.position + Vector2(665, 400) * o, 520 * o, r.grow(-12 * o), Color(1, 0.9, 0.7, 0.35))
	p.sigdir(q.serit, b)
	s._golgeli(q.ad, Rect2(b.position + Vector2(284, 52) * o, Vector2(336, 96) * o), 38 * o, Color.WHITE, HORIZONTAL_ALIGNMENT_CENTER, 2)
	_gecit(Rect2(r.position + Vector2(130, 274) * o, Vector2(1070, 268) * o), q.birlik, o)
	DukkanRafi._gecis(p, Rect2(r.position + Vector2(9 * o, 540 * o), Vector2(r.size.x - 18 * o, r.size.y - 549 * o)), Color(0.05, 0.01, 0.0, 0.0), Color(0.05, 0.01, 0.0, 0.85))
	s._golgeli(q.yazi, Rect2(r.position + Vector2(110, 566) * o, Vector2(1110, 50) * o), 32 * o)
	var n: int = q.dugme.size()
	for i in n:
		var en := 300.0 if i == 0 else 400.0
		var x := 665.0 - (300.0 + (440.0 if n > 1 else 0.0)) / 2.0 + i * 340.0
		s._dugme("ac%d" % i, q.dugme[i].yazi, q.dugme[i], Rect2(r.position + Vector2(x, 626) * o, Vector2(en, 92) * o), "yesil" if i == 0 else "mavi", _al.bind(q.dugme[i], "", true))
	if q["not"] != "":
		s._golgeli(q["not"], Rect2(r.position + Vector2(940 if n == 1 else 1030, 646) * o, Vector2(260, 50) * o), 25 * o, Duzen.ALTIN)


## Paketten çıkabilen birlikler sahneden yavaşça geçer (PopupShowPack/update).
func _gecit(k: Rect2, L: Array, o: float) -> void:
	var adim := 236.0 * o
	var n := L.size()
	if n == 0:
		return
	var kay := fmod(d._saat * 42.0 * o, adim * n) if n * adim > k.size.x else 0.0
	var bas := k.position.x if n * adim > k.size.x else k.get_center().x - n * adim / 2.0
	var ilk := int(kay / adim)
	for j in mini(n, ceili(k.size.x / adim) + 1) if kay > 0.0 else n:
		var u: Array = L[(ilk + j) % n]
		var x := bas + j * adim - fmod(kay, adim)
		var m := x + adim / 2.0
		var gor := clampf(minf(m - k.position.x, k.end.x - m) / (110.0 * o), 0.0, 1.0) # kenarda kaybolur
		if gor <= 0.0:
			continue
		p.sigdir("parlak/%d" % int(u[0]), Rect2(x + 10 * o, k.position.y, adim - 20 * o, 218 * o), Color(1, 1, 1, gor))
		s._golgeli(u[1], Rect2(x + 6 * o, k.position.y + 222 * o, adim - 12 * o, 40 * o), 25 * o, Color(1, 0.95, 0.85, gor))


# --- kampanyalar

func _kampanya(r: Rect2, o: float) -> void:
	if p.veri.sayfa.is_empty():
		return
	var q := _gez(r, o, 250)
	p.yaz(q.ad, Rect2(r.position + Vector2(140, 62) * o, Vector2(1050, 56) * o), 40 * o)
	p.yaz(q.yazi, Rect2(r.position + Vector2(140, 114) * o, Vector2(1050, 40) * o), 27 * o, Tuval.SOLUK)
	var super_: bool = q.tur == "super"
	var ust := Rect2(r.position + Vector2(126, 160) * o, Vector2(1078, 262 if super_ else 330) * o)
	_kutu(ust, Color(0.32, 0.16, 0.05, 0.82), Color(0.66, 0.38, 0.08), o)
	if super_: # on sekiz birlik: geçit
		_serit(ust, q.birlik, o)
		for i in 3:
			var k := Rect2(r.position + Vector2(140 + i * 356, 432) * o, Vector2(338, 306) * o)
			var ad := "sk%d" % i
			_kasalar(d._esne(ad, Rect2(k.position, Vector2(k.size.x, 168 * o))), [1, 2, 4][i])
			p.yaz(q.aciklama[i], Rect2(k.position + Vector2(0, 168) * o, Vector2(k.size.x, 52 * o)), 22 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_CENTER, 2)
			s._dugme(ad, "", q.dugme[i], Rect2(k.position + Vector2(50, 222) * o, Vector2(238, 78) * o), "yesil" if i == 2 else "mavi", _al.bind(q.dugme[i], "parcalar/kasa_acik"))
		return
	_icindekiler(ust.grow(-10 * o), q.birlik, o)
	var y := 500.0
	if q.tur == "gizem":
		p.sigdir("parcalar/kasa", d._esne("al", Rect2(r.position + Vector2(400, y) * o, Vector2(220, 218) * o)))
	elif not q.kaynak.is_empty():
		var n: int = q.kaynak.size()
		for i in n:
			var x := 665.0 + (i - n / 2.0) * 196.0
			p.sigdir(q.kaynak[i][0], Rect2(r.position + Vector2(x, y + 10) * o, Vector2(76, 60) * o))
			p.yaz("+" + Arayuz.binlik(int(q.kaynak[i][1])), Rect2(r.position + Vector2(x + 82, y + 12) * o, Vector2(112, 56) * o), 31 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
	var b := Rect2(r.position + Vector2(680 if q.tur == "gizem" else 495, 560 if q.tur == "gizem" else 616) * o, Vector2(340, 104) * o)
	s._dugme("al", q.dugme[0].yazi, q.dugme[0], b, "yesil", _al.bind(q.dugme[0], "parcalar/kasa_acik" if q.tur == "gizem" else ""))


## Paketin içindekiler: resim, ad, adet ya da ne sıklıkta çıktığı. Sayı arttıkça resimler küçülür, sığar.
func _icindekiler(k: Rect2, L: Array, o: float) -> void:
	var n := L.size()
	var satir := 1 if n <= 6 else 2
	var sutun := ceili(n / float(satir))
	var b := Vector2(minf(300 * o, k.size.x / sutun), k.size.y / satir)
	for i in n:
		var u: Array = L[i]
		var s_ := i / sutun
		var bu := mini(sutun, n - s_ * sutun)
		var h := Rect2(k.get_center().x + (i % sutun - bu / 2.0) * b.x, k.position.y + s_ * b.y, b.x, b.y)
		var alt := (38.0 + (30.0 if u[3] != "" else 0.0)) * o
		p.sigdir("parlak/%d" % int(u[0]), Rect2(h.position + Vector2(8, 4) * o, h.size - Vector2(16 * o, alt + 6 * o)))
		s._golgeli("%s x%d" % [u[1], int(u[2])] if int(u[2]) > 1 else u[1], Rect2(h.position.x + 4 * o, h.end.y - alt, h.size.x - 8 * o, 36 * o), 25 * o)
		if u[3] != "":
			s._golgeli(u[3], Rect2(h.position.x + 4 * o, h.end.y - 34 * o, h.size.x - 8 * o, 30 * o), 21 * o, Color(1.0, 0.6, 0.5) if u[3] == "Çok nadir" else Duzen.ALTIN)


func _serit(k: Rect2, L: Array, o: float) -> void:
	var adim := 190.0 * o
	var kay := fmod(d._saat * 36.0 * o, adim * L.size())
	for j in ceili(k.size.x / adim) + 1:
		var u: Array = L[(int(kay / adim) + j) % L.size()]
		var x := k.position.x + j * adim - fmod(kay, adim)
		var gor := clampf(minf(x - k.position.x, k.end.x - x - adim) / (60.0 * o), 0.0, 1.0) # kutunun dışına taşmadan solar
		if gor <= 0.0:
			continue
		p.sigdir("parlak/%d" % int(u[0]), Rect2(x + 8 * o, k.position.y + 8 * o, adim - 16 * o, 158 * o), Color(1, 1, 1, gor))
		s._golgeli(u[1], Rect2(x + 4 * o, k.position.y + 168 * o, adim - 8 * o, 52 * o), 21 * o, Color(1, 0.95, 0.85, gor), HORIZONTAL_ALIGNMENT_CENTER, 2)
		s._golgeli(u[3], Rect2(x + 4 * o, k.position.y + 216 * o, adim - 8 * o, 32 * o), 20 * o, Color(Color(1.0, 0.6, 0.5) if u[3] == "Çok nadir" else Duzen.ALTIN, gor))


func _kasalar(k: Rect2, n: int) -> void:
	var yer: Array = {1: [[0.5, 0.5, 1.0]], 2: [[0.3, 0.44, 0.82], [0.66, 0.54, 0.92]], 4: [[0.24, 0.36, 0.66], [0.62, 0.3, 0.66], [0.4, 0.62, 0.74], [0.78, 0.66, 0.66]]}[n]
	for q: Array in yer:
		var b := k.size.y * float(q[2])
		p.sigdir("parcalar/kasa", Rect2(k.position + k.size * Vector2(q[0], q[1]) - Vector2(b, b) / 2.0, Vector2(b, b)))


# --- hoş geldin teklifi: ateşin önünde sandık ve üç yumurta (PopupFirstBuyMC)

func _ilk_alim(r: Rect2, o: float) -> void:
	var v: Dictionary = p.veri
	var u: Dictionary = v.kart[0]
	var x := r.get_center().x
	var q := 1.12 * o # özgün sahnenin birimi
	var m := Vector2(x, r.position.y + 352 * o) # özgün sahnede (0, 0)
	p.sigdir("parcalar/sandik", Rect2(m + Vector2(-339, -236) * q, Vector2(687, 526) * q))
	d._isin(p, m + [Vector2(5, 15), Vector2(-134, 41), Vector2(145, 38)][_yumurta] * q, 160 * o, r.grow(-20 * o), Color(1, 1, 0.8, 0.6))
	for i: int in [1, 2, 0]: # öndeki kırmızı yumurta en son
		var e := Rect2(m + [Vector2(5, 15), Vector2(-134, 41), Vector2(145, 38)][i] * q - Vector2(75, 91) * q, Vector2(150, 182) * q)
		var ad := "yum%d" % i
		e.position.y -= (6.0 + 5.0 * sin(d._saat * 2.2 + i * 2.1)) * o
		p.sigdir("parcalar/yumurta%d" % i, d._esne(ad, e))
		p.alanlar.append([e.grow(-6 * o), _yumurta_sec.bind(i), ad])
	p.sigdir("parcalar/sandik_on", Rect2(m + Vector2(-263, 91) * q, Vector2(522, 177) * q))
	DukkanRafi._gecis(p, Rect2(r.position + Vector2(9 * o, 540 * o), Vector2(r.size.x - 18 * o, r.size.y - 549 * o)), Color(0, 0, 0, 0.0), Color(0, 0, 0, 0.92))
	# solda yumurtanın içindeki ejderha, sağda yanında verilenler
	var sol := Rect2(r.position + Vector2(44, 130) * o, Vector2(270, 330) * o)
	_kutu(sol, Color(0.08, 0.02, 0.0, 0.62), Color(1.0, 0.72, 0.3, 0.7), o)
	s._golgeli("İçinden çıkan", Rect2(sol.position + Vector2(8, 8) * o, Vector2(254, 38) * o), 25 * o, Duzen.ALTIN)
	p.sigdir("parlak/%d" % int(v.yumurta[_yumurta][0]), Rect2(sol.position + Vector2(20, 48) * o, Vector2(230, 196) * o))
	s._golgeli(v.yumurta[_yumurta][1], Rect2(sol.position + Vector2(8, 244) * o, Vector2(254, 82) * o), 26 * o, Color.WHITE, HORIZONTAL_ALIGNMENT_CENTER, 2)
	var sag := Rect2(r.position + Vector2(1016, 130) * o, Vector2(270, 330) * o)
	_kutu(sag, Color(0.08, 0.02, 0.0, 0.62), Color(1.0, 0.72, 0.3, 0.7), o)
	s._golgeli("Yanında", Rect2(sag.position + Vector2(8, 8) * o, Vector2(254, 38) * o), 25 * o, Duzen.ALTIN)
	for i: int in v.kaynak.size():
		var y := sag.position.y + (66 + i * 128) * o
		p.sigdir(v.kaynak[i][0], Rect2(sag.position.x + 18 * o, y, 104 * o, 96 * o))
		s._golgeli("+" + Arayuz.binlik(int(v.kaynak[i][1])), Rect2(sag.position.x + 126 * o, y + 16 * o, 136 * o, 64 * o), 34 * o, Color.WHITE, HORIZONTAL_ALIGNMENT_LEFT)
	s._golgeli("Üç ejderha yavrusu senin olsun" if u.sure > 0.0 else v.metin, Rect2(x - 420 * o, r.position.y + 62 * o, 840 * o, 48 * o), 33 * o)
	var b := Rect2(x - 180 * o, r.end.y - 132 * o, 360 * o, 100 * o)
	s._dugme("al", u.dugme[0].yazi, u.dugme[0], b, "yesil", _al.bind(u.dugme[0]))
	if u.sure > 0.0:
		var c := Rect2(r.position + Vector2(60, 640) * o, Vector2(300, 116) * o)
		p.sigdir("parcalar/sayac", c)
		s._golgeli(Tuval.sure_yaz(maxf(0.0, u.sure - p.koy.simdi())), Rect2(c.position + Vector2(92, 36) * o, Vector2(176, 46) * o), 27 * o)


func _yumurta_sec(i: int) -> void:
	_yumurta = i
	p.tazele()


# --- pazartesi ödülü

func _haftalik(r: Rect2, o: float) -> void:
	var v: Dictionary = p.veri
	var hazir: bool = v.durum == "hazir"
	p.yaz(v.metin, Rect2(r.position + Vector2(140, 66) * o, Vector2(1050, 60) * o), 42 * o)
	var boy := 372.0 if hazir else 250.0
	for i in 3:
		var ad := "kutu%d" % i
		var k := Rect2(r.position + Vector2(120 + i * 372, 138) * o, Vector2(346, boy) * o)
		if i == 2: # mavi kutunun kurdelesi sola taşar; gövdesi düğmenin üstüne gelsin
			k.position.x -= 13.0 * o
		if hazir:
			d._isin(p, k.get_center(), 210 * o, r.grow(-60 * o), Color(1, 1, 1, 0.6))
			k.position.y -= 6.0 * o * sin(d._saat * 2.4 + i * 1.4)
		p.sigdir("parcalar/hediye%d" % i, d._esne(ad, k), Color.WHITE if hazir else Color(0.82, 0.8, 0.78))
		if hazir:
			p.alanlar.append([k, _al.bind(v.kart[i].dugme[0], "parcalar/hediye%d" % i), ad])
			s._dugme("sec%d" % i, "Seç", v.kart[i].dugme[0], Rect2(r.position + Vector2(173 + i * 372, 522) * o, Vector2(240, 88) * o), "yesil", _al.bind(v.kart[i].dugme[0], "parcalar/hediye%d" % i))
		else:
			p.sigdir("parcalar/kilit", Rect2(k.get_center() - Vector2(36, 20) * o, Vector2(72, 88) * o))
	var y := 632.0 if hazir else 430.0
	var b := 104.0 if hazir else 200.0
	p.yaz("Çıkabilecekler", Rect2(r.position + Vector2(140, y if hazir else y - 34) * o, Vector2(220 if hazir else 1050, b if hazir else 40.0) * o), 28 * o, Tuval.SOLUK)
	for i: int in v.odul.size():
		var u: Array = v.odul[i]
		var k := Rect2(r.position + (Vector2(376 + i * 286, y) if hazir else Vector2(120 + i * 372, y + 20)) * o, (Vector2(270, b) if hazir else Vector2(346, b + 30)) * o)
		_kutu(k, Color(1.0, 0.95, 0.78, 0.8), Color(0.66, 0.47, 0.22), o)
		var birlik: bool = u[0] == "u"
		var resim: String = "asil/%d" % int(u[2][int(d._saat / 1.4) % u[2].size()]) if birlik else u[0]
		var yazi := "Birlik" if birlik else "%s %s" % [Arayuz.binlik(int(u[1])), "altın" if u[0] == "g" else "nakit"]
		if hazir:
			p.sigdir(resim, Rect2(k.position + Vector2(8, 6) * o, Vector2(96, b - 12) * o))
			p.yaz(yazi, Rect2(k.position + Vector2(108, 0) * o, Vector2(156, b) * o), 27 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
		else:
			p.sigdir(resim, Rect2(k.position + Vector2(20, 12) * o, k.size - Vector2(40, 70) * o))
			p.yaz(yazi, Rect2(k.position.x, k.end.y - 56 * o, k.size.x, 48 * o), 31 * o)


# --- ne çıktı: pencerenin önünde, bütün ekranda

func ust_ciz() -> void:
	var r := d.genis(p.duzen_alani(), p.kat)
	var o := r.size.x / (Duzen.ALAN.x + 110.0)
	p.alanlar.clear()
	var t := d._saat - _an
	var ekran := Rect2(Vector2.ZERO, p.size)
	if t < 0.0: # balon patlarken
		p.alanlar.append([ekran, func() -> void: pass, "bekle"])
		return
	p.draw_rect(ekran, Color(0.03, 0.015, 0.05, (0.97 if not _film.is_empty() else 0.9 * minf(1.0, t * 5.0))))
	if not _film.is_empty():
		_filmi_ciz(ekran)
		p.alanlar.append([ekran, _filmi_gec, "film"])
		if not _film.is_empty():
			return
		t = 0.0
	var n := _cikan.size()
	var satir := 1 if n <= 5 else 2
	var sutun := ceili(n / float(satir))
	var kapli := _kap != "" and satir == 1
	var orta := r.position.y + (292 if kapli else 372) * o
	var b := Vector2(minf(330.0, 1290.0 / sutun), 330.0 if satir == 1 else 262.0) * o
	d._isin(p, Vector2(r.get_center().x, orta), 560 * o, ekran, Color(1, 0.95, 0.8, 0.4 * minf(1.0, t * 3.0)))
	var birlik := _cikan.any(func(u: Array) -> bool: return not u[0] is String)
	s._golgeli("Depona geldi" if birlik else "Ödülün", Rect2(r.position + Vector2(165, 20) * o, Vector2(1000, 72) * o), 52 * o, Duzen.ALTIN)
	var dip := Vector2(r.get_center().x, r.position.y + 560 * o)
	if kapli:
		var e := 1.0 + 0.12 * exp(-7.0 * t) * cos(30.0 * t)
		var k := Vector2(250, 236) * o * e
		p.sigdir(_kap, Rect2(dip - k / 2.0, k))
	for i in n:
		var u: Array = _cikan[i]
		var z := clampf((t - 0.15 - i * 0.13) / 0.45, 0.0, 1.0)
		if z <= 0.0:
			continue
		var s_ := i / sutun
		var bu := mini(sutun, n - s_ * sutun)
		var m := Vector2(r.get_center().x + (i % sutun - (bu - 1) / 2.0) * b.x, orta + (s_ - (satir - 1) / 2.0) * b.y)
		var esne := 1.0 + 2.2 * pow(z - 1.0, 3.0) + 1.2 * pow(z - 1.0, 2.0) # yerine otururken biraz taşar
		m = (dip if kapli else Vector2(r.get_center().x, orta)).lerp(m, 1.0 - pow(1.0 - z, 3.0))
		var k := Vector2(b.x - 16 * o, b.y - 56 * o) * esne
		p.sigdir(u[0] if u[0] is String else "parlak/%d" % int(u[0]), Rect2(m - Vector2(k.x / 2.0, b.y / 2.0 * esne), k * (Vector2(1, 0.72) if u[0] is String else Vector2.ONE)))
		if z >= 1.0:
			s._golgeli(u[1], Rect2(m.x - b.x / 2.0 + 4 * o, m.y + b.y / 2.0 - 54 * o, b.x - 8 * o, 78 * o), 30 * o, Color.WHITE, HORIZONTAL_ALIGNMENT_CENTER, 2)
	var k2 := Rect2(r.get_center().x - 150 * o, r.end.y - 92 * o, 300 * o, 90 * o)
	d._yesil(p, "tamam", "Tamam", k2)
	p.alanlar.append([k2.grow(10 * o), _tamam, "tamam"])


func _tamam() -> void:
	for u: Array in _cikan:
		if u[0] is String:
			p.koy.arayuz.ucan(u[0], p.size / 2.0, int((u[1] as String).replace(".", "").to_int()))
	_cikan = []
	_kap = ""
	p.tazele()


## Paket açılışı (PopupOpenPack/update): kart tılsımın üstüne düşer, ışık sütunundan birlik çıkar; takım değişince ışığın rengi değişir.
func _filmi_ciz(ekran: Rect2) -> void:
	var c: Cizim = p.koy.cizimler.openPackAnimationF
	var kare := int(_film.k0) + int((d._saat - _film.t0) / KARE)
	var u: Array = _cikan[_film.i]
	if kare >= SONRAKI and int(_film.k0) < SON:
		if int(_film.i) + 1 < _cikan.size():
			var yeni: Array = _cikan[int(_film.i) + 1]
			kare = GOSTER if int(yeni[2]) == int(u[2]) else RENK
			_film = {"i": int(_film.i) + 1, "k0": kare, "t0": d._saat}
			u = yeni
		else:
			kare = SON
			_film = {"i": _film.i, "k0": SON, "t0": d._saat}
	if kare >= c.kok_sayisi() - 1:
		_filmi_gec(true)
		return
	var o := ekran.size.y / 560.0
	var t := Transform2D(0.0, Vector2(o, o), 0.0, ekran.get_center())
	var renk: Color = TAKIM[clampi(int(u[2]), 0, 3)]
	c.boya = {"seal": renk, "foco": renk, "foco1": renk, "foco2": renk, "foco3": renk, "foco4": renk, "brilloCarta": renk} if kare >= RENK else {}
	c.durumlar = {"bg": 0}
	c.sahne_ciz(p, kare, t)
	p.draw_set_transform_matrix(Transform2D.IDENTITY)
	if kare >= GOSTER:
		var y := c.yerlestirme(kare, "unit")
		if not y.is_empty():
			var m: Transform2D = y[0]
			var b := Vector2(470, 470) * m.x.x * o
			var dip := t * (m.origin + Vector2(-13, 14))
			p.sigdir("parlak/%d" % int(u[0]), Rect2(dip - Vector2(b.x / 2.0, b.y), b), Color(1, 1, 1, y[1]))
			if kare > GOSTER + 20 and kare < SON:
				s._golgeli(u[1], Rect2(ekran.get_center().x - 300 * o, ekran.get_center().y + 196 * o, 600 * o, 44 * o), 34 * o, Color.WHITE)
	var f: Cizim = p.koy.cizimler.get("rayDragonPack")
	if f and int(u[2]) >= 2 and kare >= GOSTER: # iyi birlikte yıldırım ve ateş
		var fk := int((d._saat - _film.t0 - (GOSTER - int(_film.k0)) * KARE) * 30.0)
		if fk < f.kok_sayisi():
			f.sahne_ciz(p, fk, Transform2D(0.0, Vector2(o, o), 0.0, ekran.get_center() + Vector2(0, 150 * o)))
			p.draw_set_transform_matrix(Transform2D.IDENTITY)


## Dokununca sıradaki birliğe, sonuncudaysa özete geçilir.
func _filmi_gec(bitir := false) -> void:
	if _film.is_empty():
		return
	if not bitir and int(_film.i) + 1 < _cikan.size():
		_film = {"i": int(_film.i) + 1, "k0": GOSTER, "t0": d._saat}
	else:
		_film = {}
		_an = d._saat
	p.tazele()
