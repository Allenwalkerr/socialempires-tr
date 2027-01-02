class_name Duzen
extends RefCounted
## Günlük ödül, görev, koleksiyon, üretim, dükkân, depo ve ada pencerelerinin kendi düzenleri. Pencere (pencere.gd) çizerken çağırır; parçalar oyunundur (oyun/sahne.py PARCALAR):
## burada yalnız yerleri ve boyları belirlenir. Ölçüler 1220 x 700 birimlik alana göredir, alan küçülünce hepsi birlikte küçülür.

const ALAN := Vector2(1220, 700)
const SUNUCUDAN := {"gunluk": "gunluk", "gorevler": "gorev", "koleksiyonlar": "koleksiyon", "uretim": "uretim", "adalar": "adalar"} # pencere adı -> düzen
const KREM := Color(1.0, 0.97, 0.88)
const ALTIN := Color(1.0, 0.87, 0.45)

var p: Pencere
var _basilan := "" # parmağın altındaki düğme
var _an := {} # düğme -> bırakıldığından beri geçen süre
var _saat := 0.0
var _secili := 0 # üstte büyük duran koleksiyon; 0: listenin ilki
var _haber := "" # alınan ödülün adı; birkaç saniye sayaç satırında durur
var _haber_sure := 0.0
var _urun_no := 0 # dükkânda seçilen eşya; listede yoksa ilki
var _ada_no := "" # üstte duran ada
var _zorluk := 0
var _takim_adasi := {} # takımı seçilen ada
var _takim := {} # birlik no -> seçilen adet
static var _son_sure := 1 # en son seçilen üretim süresinin sırası


func _init(pencere: Pencere) -> void:
	p = pencere


## Çizilen düzen; "" ise pencere eski kartlarla çizilir.
func tur() -> String:
	if not _takim_adasi.is_empty() and p.tur == "kartlar":
		return "takim"
	return p.tur if p.tur in ["dukkan", "depo", "ada_sonu"] else SUNUCUDAN.get(p._ad, "") if p.tur == "kartlar" else ""


func sifirla() -> void:
	_secili = 0
	_urun_no = 0
	_ada_no = ""
	_zorluk = 0
	_takim_adasi = {}
	_takim = {}
	_haber_sure = 0.0


func haber(metin: String, sure := 3.5) -> void:
	_haber = metin
	_haber_sure = sure
	p.tazele()


func canli() -> bool: # her karede yeniden çizilsin mi
	return _basilan != "" or not _an.is_empty() or _haber_sure > 0.0 or tur() in ["gunluk", "koleksiyon", "uretim", "adalar", "ada_sonu"]


func ilerle(delta: float) -> void:
	_saat += delta
	_haber_sure -= delta
	for k: String in _an.keys():
		_an[k] += delta
		if _an[k] > 0.5:
			_an.erase(k)


func bas(ad: String) -> void:
	_basilan = ad


func birak() -> void:
	if _basilan != "":
		_an[_basilan] = 0.0
	_basilan = ""


## Basılıyken küçülür, bırakınca esneyip yerine oturur.
func _esne(ad: String, r: Rect2) -> Rect2:
	var o := 1.0
	if _basilan == ad:
		o = 0.92
	elif _an.has(ad):
		var t: float = _an[ad]
		o = 1.0 - 0.09 * exp(-9.0 * t) * cos(28.0 * t)
	return Rect2(r.get_center() - r.size * o / 2.0, r.size * o)


func cerceve(ic: Rect2, kat: float) -> Rect2: # sayılar üstte görünür kalır, tomarın yarısı pencerenin üstüne taşar
	var bos := Rect2(ic.position + Vector2(8, 116) * kat, ic.size - Vector2(16, 122) * kat)
	var o := minf(bos.size.x / (ALAN.x + 110.0), bos.size.y / (ALAN.y + 84.0))
	var b := (ALAN + Vector2(110, 84)) * o
	return Rect2(Vector2(bos.get_center().x - b.x / 2.0, bos.position.y), b)


func olcek(r: Rect2) -> float:
	return r.size.x / (ALAN.x + 110.0)


func govde(r: Rect2) -> Rect2:
	var o := olcek(r)
	return Rect2(r.position + Vector2(55, 46) * o, ALAN * o)


## para: düğmenin sağında nakit resmi durur; mavi düğme ikinci derece iştir (yeşil tek belirgin iş).
func _yesil(c: CanvasItem, ad: String, yazi: String, r: Rect2, para := false, mavi := para) -> void:
	var e := _esne(ad, r)
	p.zemin("parcalar/mavi" if mavi else "parcalar/yesil", e, Vector4(62, 58, 62, 60), e.size.y / 120.0, c)
	var t := Rect2(e.position + Vector2(e.size.y * 0.3, 0), e.size - Vector2(e.size.y * 0.66, e.size.y * 0.12))
	if para:
		t.size.x -= e.size.y * 0.72
		p.sigdir("c", Rect2(t.end.x + e.size.y * 0.02, e.position.y + e.size.y * 0.16, e.size.y * 0.8, e.size.y * 0.58), Color.WHITE, c)
	p.yaz(yazi, Rect2(t.position + Vector2(0, e.size.y * 0.035), t.size), e.size.y * 0.42, Color(0.05, 0.1, 0.3, 0.8) if mavi else Color(0.24, 0.3, 0.0, 0.8), HORIZONTAL_ALIGNMENT_CENTER, 1, c)
	p.yaz(yazi, t, e.size.y * 0.42, Color.WHITE, HORIZONTAL_ALIGNMENT_CENTER, 1, c)


func ciz(r: Rect2) -> void:
	var o := olcek(r)
	p.zemin("parcalar/cerceve", r, Vector4(110, 110, 110, 110), o * 0.62)
	var t := Rect2(r.get_center().x - 330 * o, r.position.y - 62 * o, 660 * o, 118 * o)
	p.zemin("parcalar/tomar", t, Vector4(110, 60, 110, 60), t.size.y / 161.0)
	p.yaz(p.veri.get("baslik", {"dukkan": "Dükkân", "depo": "Depo"}.get(tur(), "")), Rect2(t.position + Vector2(110, 22) * o, Vector2(440, 66) * o), 46 * o)
	var k := Rect2(r.end.x - 52 * o, r.position.y - 28 * o, 76 * o, 76 * o)
	p.sigdir("kapat", _esne("kapat", k))
	p.alanlar.append([k.grow(8 * o), p.kapat, "kapat"])
	if p.veri.is_empty():
		p.yaz("Açılıyor…", govde(r), 34 * o)
		return
	match tur():
		"dukkan":
			_dukkan(govde(r), o)
		"depo":
			_depo(govde(r), o)
		"gunluk":
			_gunluk(govde(r), o)
		"koleksiyon":
			_koleksiyon(govde(r), o)
		"uretim":
			_uretim(govde(r), o)
		"adalar":
			_adalar(govde(r), o)
		"takim":
			_takim_ust(govde(r), o)
		"ada_sonu":
			_ada_sonu(govde(r), o)
		_:
			_gorev_ust(govde(r), o)


# --- günlük ödül: büyük ödül üstte, beş gün altta yol gibi

func _gunluk(g: Rect2, o: float) -> void:
	var b: Variant = p.veri.buyuk
	var s := Rect2(g.position, Vector2(g.size.x, 282 * o))
	if b != null:
		_sahne(s, b, o)
	var n: int = p.veri.kart.size()
	var yol := Rect2(g.position.x + 60 * o, g.position.y + 500 * o, g.size.x - 120 * o, 26 * o)
	var en := 222.0
	var bugun := -1
	var gecen := 0
	for i in n:
		if p.veri.kart[i].durum == "bugun":
			bugun = i
		if p.veri.kart[i].durum != "kapali":
			gecen = i
	var ara := (ALAN.x - (250.0 if bugun >= 0 else en) - en * (n - 1)) / maxf(1.0, n - 1.0)
	_cubuk(p, yol, float(gecen) / maxf(1.0, n - 1.0), "", o)
	var x := g.position.x
	for i in n:
		var buyuk: bool = i == bugun
		var w := (250.0 if buyuk else en) * o
		var k := Rect2(x, g.position.y + (294 if buyuk else 326) * o, w, (400 if buyuk else 352) * o)
		_gun(k, p.veri.kart[i], o)
		x += w + ara * o


func _sahne(s: Rect2, b: Dictionary, o: float) -> void:
	var ic := _sahne_zemini(s, o)
	var cam := Rect2(s.end - Vector2(292, 264) * o, Vector2(246, 246) * o) # resmin kesik kenarları çerçevenin altında kalır
	var orta := cam.get_center()
	_isin(p, orta, 300 * o, ic)
	var kutu := Rect2(s.position + Vector2(620, 62) * o, Vector2(226, 200) * o)
	p.sigdir("v/cofre.png", kutu)
	p.zemin("parcalar/altin_cerceve", s, Vector4(40, 40, 40, 40), o * 0.62)
	var gok := p.resim("v/pvp-units_frame.png")
	if gok:
		p.draw_texture_rect_region(gok, cam.grow(-8 * o), Rect2(Vector2(gok.get_size()) * 0.08, Vector2(gok.get_size()) * 0.84))
	p.sigdir(b.resim, cam.grow(-8 * o))
	p.zemin("parcalar/altin_cerceve", cam, Vector4(40, 40, 40, 40), o * 0.62)
	var yer := s.position + Vector2(44, 0) * o
	p.yaz(b.ust, Rect2(yer + Vector2(0, 40) * o, Vector2(520, 36) * o), 27 * o, ALTIN, HORIZONTAL_ALIGNMENT_LEFT)
	p.yaz(b.ad, Rect2(yer + Vector2(0, 80) * o, Vector2(520, 84) * o), 58 * o, Color.WHITE, HORIZONTAL_ALIGNMENT_LEFT)
	p.yaz(b.alt, Rect2(yer + Vector2(0, 186) * o, Vector2(540, 46) * o), 33 * o, KREM, HORIZONTAL_ALIGNMENT_LEFT)


func _sahne_zemini(s: Rect2, o: float) -> Rect2:
	var ic := s.grow(-8 * o)
	var t := p.resim("v/hazine-bg.jpg")
	if t:
		var k := Vector2(t.get_size())
		p.draw_texture_rect_region(t, ic, Rect2(0, k.y * 0.36, k.x, k.x * ic.size.y / ic.size.x))
	return ic


func _cerceveli(c: CanvasItem, ad: String, k: Rect2, o: float, renk := Color.WHITE) -> void:
	p.sigdir(ad, k.grow(-10 * o), renk, c)
	p.zemin("parcalar/altin_cerceve", k, Vector4(40, 40, 40, 40), o * 0.55, c)


## Oyunun ışın çizimi ağır ağır döner; kutunun dışına taşmaz.
func _isin(c: CanvasItem, orta: Vector2, boy: float, kutu: Rect2, renk := Color(1, 1, 1, 0.55)) -> void:
	var t := p.resim("parcalar/isin")
	if t == null:
		return
	var a := _saat * 0.12
	var kose := PackedVector2Array()
	for q: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]:
		kose.append(orta + q.rotated(a) * boy)
	var sinir := PackedVector2Array([kutu.position, Vector2(kutu.end.x, kutu.position.y), kutu.end, Vector2(kutu.position.x, kutu.end.y)])
	for parca: PackedVector2Array in Geometry2D.intersect_polygons(kose, sinir):
		var uv := PackedVector2Array()
		for v in parca:
			uv.append(((v - orta).rotated(-a) / boy + Vector2.ONE) / 2.0)
		c.draw_colored_polygon(parca, renk, uv, t)


func _gun(k: Rect2, u: Dictionary, o: float) -> void:
	var bugun: bool = u.durum == "bugun"
	var alindi: bool = u.durum == "alindi"
	var pay := 15.0 * o # çerçevenin kalınlığı: resmin kesik kenarları altında kalır
	if u.ozel:
		p.zemin("parcalar/satir", k.grow_individual(-6 * o, -12 * o, -6 * o, -6 * o), Vector4(30, 100, 30, 30), o * 0.3)
		_isin(p, k.get_center(), 210 * o, k.grow_individual(-14 * o, -40 * o, -14 * o, -16 * o), Color(1, 1, 1, 0.8))
	elif bugun:
		p.zemin("v/pvp-units_frame.png", k, Vector4(30, 30, 30, 30), o * 0.8)
	else:
		p.zemin("parcalar/gun_kapali" if alindi else "parcalar/satir", k, Vector4(40, 40, 40, 40) if alindi else Vector4(36, 84, 36, 36), o * (0.55 if alindi else 0.5))
	var ust := k.position.y + (52 if bugun else 44) * o
	var r := Rect2(k.position.x + pay, ust, k.size.x - 2 * pay, k.size.x - 2 * pay)
	if bugun:
		_isin(p, r.get_center(), 130 * o, k.grow(-pay))
	p.sigdir(u.resim, r, Color(0.66, 0.64, 0.6, 0.7) if alindi else Color.WHITE)
	p.zemin("parcalar/cubuk", Rect2(r.position.x - 4 * o, r.end.y - 9 * o, r.size.x + 8 * o, 14 * o), Vector4(30, 29, 30, 29), o * 0.23) # raf: resmin kesik altını örter
	if u.ozel:
		p.zemin("parcalar/ozel", k, Vector4(70, 120, 70, 60), o * 0.46)
	p.yaz(u.ad, Rect2(k.position + Vector2(14, 3 if u.ozel else 12 if alindi or bugun else 3) * o, Vector2(k.size.x - 28 * o, (38 if u.ozel else 40 if bugun else 32 if alindi else 38) * o)),
		(33 if bugun and not u.ozel else 25) * o, Color.WHITE if u.ozel else Tuval.SOLUK if alindi else Tuval.KAHVE)
	p.yaz(u.yazi, Rect2(k.position.x + pay, r.end.y + 6 * o, r.size.x, 40 * o), (27 if bugun else 25) * o, Tuval.SOLUK if alindi else Tuval.KAHVE)
	if bugun:
		var d := Rect2(k.position.x + 16 * o, k.end.y - 84 * o, k.size.x - 32 * o, 68 * o)
		_yesil(p, "al", "Ödülü al", d)
		p.alanlar.append([d.grow(6 * o), _gunu_al.bind(u, r.get_center()), "al"])
	elif alindi:
		p.yaz("Alındı", Rect2(k.position.x + pay, r.end.y + 42 * o, r.size.x, 34 * o), 22 * o, Color(0.1, 0.45, 0.05))
		p.sigdir("parcalar/tik", Rect2(k.position + Vector2(k.size.x - 52 * o, -20 * o), Vector2(64, 72) * o))
	else:
		p.sigdir("parcalar/kilit", Rect2(k.position + Vector2(k.size.x / 2.0 - 24 * o, k.size.y - 70 * o), Vector2(48, 58) * o))


## Ödül zaten kayıtta (oyun/gunluk_odul.py); düğme istemcideki gibi gösterir ve kapatır.
func _gunu_al(u: Dictionary, yer: Vector2) -> void:
	for d: Array in u.kaynak:
		p.koy.arayuz.ucan(d[0], yer, int(d[1]))
	if u.kaynak.is_empty():
		p.koy.arayuz.bildir("%s deponda bekliyor." % u.yazi, 3.0)
	elif u.kaynak[0][0] == "p": # iksirin üst çubukta sayacı yok
		p.koy.arayuz.bildir("%s senin." % u.yazi, 3.0)
	await p.get_tree().create_timer(0.18).timeout
	p.kapat()


# --- görevler

func _gorev_ust(g: Rect2, o: float) -> void:
	p.sigdir("parcalar/tac", Rect2(g.position + Vector2(4, 6) * o, Vector2(76, 62) * o))
	p.yaz(p.veri.metin, Rect2(g.position + Vector2(96, 10) * o, Vector2(740, 54) * o), 30 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
	if not p.veri.hepsi.is_empty():
		var d := Rect2(g.end.x - 284 * o, g.position.y + 2 * o, 280 * o, 72 * o)
		_yesil(p, "hepsi", p.veri.hepsi[0].yazi, d)
		p.alanlar.append([d.grow(6 * o), _hepsini_al.bind(d.get_center()), "hepsi"])


func liste_alani(r: Rect2) -> Rect2:
	var o := olcek(r)
	var g := govde(r)
	var ust := 88.0
	if yeni_dukkan():
		return Rect2(g.position + Vector2(ORTA.x, LISTE_UST) * o, Vector2(ORTA.y, ALAN.y - LISTE_UST - LISTE_ALT) * o)
	match tur():
		"dukkan":
			ust = 142.0
		"depo":
			ust = 76.0
		"koleksiyon", "adalar":
			ust = 404.0
		"gunluk", "uretim", "ada_sonu": # kaydırılan bölüm yok
			ust = ALAN.y
	return Rect2(g.position + Vector2(0, ust * o), g.size - Vector2(0, ust * o))


func kart_olcusu(r: Rect2) -> Array: # [sütun, kart boyu, adım]
	var o := olcek(r)
	if yeni_dukkan():
		return [3, Vector2(200, 194) * o, Vector2(ORTA.y / 3.0, 200.5) * o]
	if tur() in ["dukkan", "depo", "takim"]:
		return [5, Vector2(236, 262) * o, Vector2(ALAN.x / 5.0, 268) * o]
	if tur() in ["koleksiyon", "adalar"]:
		return [6, Vector2(195, 204) * o, Vector2(ALAN.x / 6.0, 212) * o]
	return [2, Vector2(600, 192) * o, Vector2(610, 204) * o]


func kart(c: CanvasItem, r: Rect2, u: Variant, sira: int, alan: Array) -> void:
	if yeni_dukkan():
		_yeni_urun(c, r, u, alan)
	elif tur() == "dukkan":
		_urun(c, r, u, alan)
	elif tur() == "depo":
		_esya(c, r, u, alan)
	elif tur() == "koleksiyon":
		_album(c, r, u, alan)
	elif tur() == "adalar":
		_ada(c, r, u, alan)
	elif tur() == "takim":
		_asker(c, r, u, alan)
	else:
		_gorev(c, r, u, sira, alan)


func _gorev(c: CanvasItem, r: Rect2, u: Dictionary, sira: int, alan: Array) -> void:
	var o := r.size.x / 600.0
	var hazir: bool = not u.dugme.is_empty()
	var sureli: bool = u.son != ""
	if hazir:
		p.zemin("v/pvp-units_frame.png", r, Vector4(30, 30, 30, 30), o * 0.8, c)
	else:
		p.zemin("parcalar/satir", r, Vector4(36, 84, 36, 36), o * 0.6, c)
	var k := Rect2(r.position + Vector2(16, 16) * o, Vector2(160, 160) * o)
	if u.resim != "":
		p.sigdir(u.resim, k.grow(-10 * o), Color.WHITE, c)
	else:
		p.sigdir("parcalar/tac", k.grow(-26 * o), Color.WHITE, c)
	p.zemin("parcalar/altin_cerceve", k, Vector4(40, 40, 40, 40), o * 0.55, c)
	var en := 600.0 - 196.0 - 20.0
	if sureli and not hazir:
		p.zemin("parcalar/kurdele", Rect2(r.end.x - 226 * o, r.position.y + 4 * o, 222 * o, 40 * o), Vector4(70, 10, 70, 10), o * 0.6, c)
		p.yaz("Son gün: " + u.son, Rect2(r.end.x - 188 * o, r.position.y + 6 * o, 146 * o, 32 * o), 19 * o, Color.WHITE, HORIZONTAL_ALIGNMENT_CENTER, 1, c)
		en -= 220.0
	p.yaz(u.ad, Rect2(r.position + Vector2(192, 14 if hazir else 6) * o, Vector2(en, 42) * o), 31 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT, 1, c)
	p.yaz(u.yazi, Rect2(r.position + Vector2(192, 56) * o, Vector2(388, 46) * o), 23 * o, Color(0.1, 0.42, 0.05) if hazir else Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT, 1, c)
	var altin := Rect2(r.position + Vector2(190, 118) * o, Vector2(62, 46) * o)
	p.sigdir("g", altin, Color.WHITE, c)
	p.yaz(Arayuz.binlik(u.odul), Rect2(r.position + Vector2(258, 120) * o, Vector2(84, 42) * o), 29 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT, 1, c)
	if hazir:
		var d := Rect2(r.end - Vector2(246, 80) * o, Vector2(232, 66) * o)
		var ad := "gorev%d" % sira
		_yesil(c, ad, "Ödülü al", d)
		alan.append([d.grow(8 * o), _gorevi_al.bind(u, altin.get_center() + p._ic.position), ad])
	else:
		_cubuk(c, Rect2(r.position + Vector2(346, 121) * o, Vector2(234, 42) * o), float(u.oran[0]) / maxf(1.0, float(u.oran[1])),
			"%s / %s" % [Arayuz.binlik(int(u.oran[0])), Arayuz.binlik(int(u.oran[1]))], o)


## Oyunun kendi çubuğu (kompuGacha.ProgressBarMC): beyaz yol, altın dolgu, tunç çerçeve.
func _cubuk(c: CanvasItem, r: Rect2, oran: float, yazi: String, o: float) -> void:
	var ic := r.grow_individual(-5 * o, -4 * o, -5 * o, -4 * o)
	c.draw_rect(ic, Color(1.0, 0.99, 0.94))
	if oran > 0.0:
		var t := p.resim("parcalar/cubuk_dolu")
		if t:
			c.draw_texture_rect(t, Rect2(ic.position, Vector2(ic.size.x * clampf(oran, 0.0, 1.0), ic.size.y)), false)
	p.zemin("parcalar/cubuk", r, Vector4(30, 29, 30, 29), r.size.y / 60.0, c)
	if yazi != "":
		p.yaz(yazi, r, r.size.y * 0.66, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_CENTER, 1, c)


func _gorevi_al(u: Dictionary, yer: Vector2) -> void:
	if p._bekliyor:
		return
	p.koy.arayuz.ucan("g", yer, int(u.odul))
	p._kart_dugmesi(u.dugme[0])


func _hepsini_al(yer: Vector2) -> void:
	if p._bekliyor:
		return
	var n := 0
	for u: Dictionary in p._liste:
		if not u.dugme.is_empty():
			n += int(u.odul)
	p.koy.arayuz.ucan("g", yer, n)
	p._kart_dugmesi(p.veri.hepsi[0])


# --- koleksiyonlar: seçilen üstte sahnede, hepsi altta albüm gibi

func _secilen() -> Dictionary:
	for u: Dictionary in p._liste:
		if int(u.no) == _secili:
			return u
	return p._liste[0]


func _koleksiyon(g: Rect2, o: float) -> void:
	if p._liste.is_empty():
		return
	var u := _secilen()
	var s := Rect2(g.position, Vector2(g.size.x, 326 * o))
	var ic := _sahne_zemini(s, o)
	var cam := Rect2(s.position + Vector2(26, 26) * o, Vector2(274, 274) * o)
	_isin(p, cam.get_center(), 380 * o, ic)
	p.zemin("parcalar/altin_cerceve", s, Vector4(40, 40, 40, 40), o * 0.62)
	_cerceveli(p, u.resim, cam, o * 1.2)
	if u.alindi:
		p.sigdir("parcalar/tik", Rect2(cam.end - Vector2(84, 92) * o, Vector2(80, 88) * o))
	var yer := s.position + Vector2(334, 0) * o
	var hazir: bool = u.durum == "hazir"
	p.yaz(u.ad, Rect2(yer + Vector2(0, 26) * o, Vector2(840, 62) * o), 46 * o, Color.WHITE, HORIZONTAL_ALIGNMENT_LEFT)
	p.yaz("Ödülü: " + u.odul, Rect2(yer + Vector2(0, 86) * o, Vector2(840, 38) * o), 27 * o, ALTIN, HORIZONTAL_ALIGNMENT_LEFT)
	for i in 5: # beş parça; eksik olan soluk ve kilitsiz durur
		var b: Array = u.ufak[i]
		var k := Rect2(yer + Vector2(i * 118, 134) * o, Vector2(104, 104) * o)
		p.zemin("parcalar/gun_kapali" if b[2] else "v/pvp-units_frame.png", k, Vector4(40, 40, 40, 40) if b[2] else Vector4(30, 30, 30, 30), o * (0.36 if b[2] else 0.5))
		p.sigdir(b[0], k.grow(-15 * o), Color(0.25, 0.22, 0.2, 0.38) if b[2] else Color.WHITE)
		if b[1] != "":
			p.yaz(b[1], Rect2(k.end - Vector2(50, 34) * o, Vector2(42, 28) * o), 22 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_RIGHT)
	p.yaz(u.yazi, Rect2(yer + Vector2(0, 250) * o, Vector2(560 if not u.dugme.is_empty() else 840, 44) * o), 26 * o, KREM, HORIZONTAL_ALIGNMENT_LEFT)
	if not u.dugme.is_empty():
		var q: Dictionary = u.dugme[0]
		var d := Rect2(s.end - Vector2(308, 94) * o, Vector2(276, 70) * o)
		_yesil(p, "al", q.yazi if hazir else "%s %s" % [q.yazi, Arayuz.binlik(int(q.bedel[1]))], d, not hazir)
		p.alanlar.append([d.grow(6 * o), _koleksiyonu_al.bind(u, cam), "al"])
	var ust := Rect2(g.position + Vector2(0, 336) * o, Vector2(g.size.x, 62 * o))
	p.yaz(_haber if _haber_sure > 0.0 else p.veri.metin, Rect2(ust.position + Vector2(8, 4) * o, Vector2(800, 54) * o), 29 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
	if not p.veri.hepsi.is_empty():
		var d := Rect2(ust.end - Vector2(264, 60) * o, Vector2(260, 58) * o)
		_yesil(p, "hepsi", p.veri.hepsi[0].yazi, d)
		p.alanlar.append([d.grow(4 * o), _koleksiyonlari_al.bind(d), "hepsi"])


func _album(c: CanvasItem, r: Rect2, u: Dictionary, alan: Array) -> void:
	var o := r.size.x / 195.0
	var bu: bool = u == _secilen()
	var ad := "k%d" % int(u.no)
	r = _esne(ad, r)
	if u.durum == "hazir":
		p.zemin("v/pvp-units_frame.png", r, Vector4(30, 30, 30, 30), o * 0.7, c)
	else:
		p.zemin("parcalar/satir", r, Vector4(36, 84, 36, 36), o * 0.36, c)
	if bu:
		p.zemin("parcalar/altin_cerceve", r.grow(3 * o), Vector4(40, 40, 40, 40), o * 0.42, c)
	var bos: bool = u.oran[0] == 0 and not u.alindi
	_cerceveli(c, u.resim, Rect2(r.position + Vector2(36, 10) * o, Vector2(123, 123) * o), o * 0.8, Color(0.62, 0.6, 0.58) if bos else Color.WHITE)
	if u.alindi:
		p.sigdir("parcalar/tik", Rect2(r.position + Vector2(132, 78) * o, Vector2(50, 56) * o), Color.WHITE, c)
	p.yaz(u.ad, Rect2(r.position + Vector2(10, 134) * o, Vector2(175, 30) * o), 21 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_CENTER, 1, c)
	_cubuk(c, Rect2(r.position + Vector2(28, 165) * o, Vector2(139, 28) * o), float(u.oran[0]) / 5.0, "%d / 5" % int(u.oran[0]), o)
	alan.append([r, _koleksiyon_sec.bind(int(u.no)), ad])


func _koleksiyon_sec(no: int) -> void:
	_secili = no
	p.tazele()


func _koleksiyonu_al(u: Dictionary, yer: Rect2) -> void:
	var q: Dictionary = u.dugme[0]
	if p._bekliyor or not q.acik:
		return
	if q.bedel.is_empty() or p.koy.yeter(int(q.bedel[1]), q.bedel[0]):
		_secili = 0 if q.bedel.is_empty() else int(u.no) # sıradaki hazır ödül öne gelir
		p.koy.arayuz.depoya_ucan(u.resim, yer)
		_haber = "%s deponda!" % u.odul
		_haber_sure = 3.5
	p._kart_dugmesi(q)


func _koleksiyonlari_al(yer: Rect2) -> void:
	if p._bekliyor:
		return
	for u: Dictionary in p._liste:
		if u.durum == "hazir":
			p.koy.arayuz.depoya_ucan(u.resim, Rect2(yer.get_center() - Vector2(60, 60) * p.kat, Vector2(120, 120) * p.kat))
	_secili = 0
	_haber = "Ödüllerin deponda!"
	_haber_sure = 3.5
	p._kart_dugmesi(p.veri.hepsi[0])


# --- üretim: yapı üstte, dört süre yan yana, tek düğme

func _uretim(g: Rect2, o: float) -> void:
	if p._liste.is_empty():
		p.yaz(p.veri.metin, g, 30 * o)
		return
	var n: int = p._liste.size()
	_son_sure = clampi(_son_sure, 0, n - 1)
	var s := Rect2(g.position, Vector2(g.size.x, 226 * o))
	var ic := _sahne_zemini(s, o)
	var cam := Rect2(s.position + Vector2(s.size.x / o - 216, 18) * o, Vector2(190, 190) * o)
	_isin(p, cam.get_center(), 300 * o, ic)
	p.zemin("parcalar/altin_cerceve", s, Vector4(40, 40, 40, 40), o * 0.62)
	_cerceveli(p, p.veri.resim, cam, o)
	p.yaz("Ne kadar çalışsın?", Rect2(s.position + Vector2(44, 44) * o, Vector2(900, 70) * o), 52 * o, Color.WHITE, HORIZONTAL_ALIGNMENT_LEFT)
	p.yaz(p.veri.metin, Rect2(s.position + Vector2(44, 130) * o, Vector2(900, 46) * o), 27 * o, KREM, HORIZONTAL_ALIGNMENT_LEFT)
	var en := 290.0
	for i in n:
		var u: Dictionary = p._liste[i]
		var bu := i == _son_sure
		var ad := "s%d" % i
		var r := _esne(ad, Rect2(g.position + Vector2(i * (ALAN.x - en) / maxf(1.0, n - 1.0), 240 if bu else 252) * o, Vector2(en, 370 if bu else 346) * o))
		p.zemin("v/pvp-units_frame.png" if bu else "parcalar/satir", r, Vector4(30, 30, 30, 30) if bu else Vector4(36, 84, 36, 36), o * (0.8 if bu else 0.56))
		var b := Rect2(r.position + Vector2(50, 58) * o, Vector2(190, 190) * o)
		if bu:
			_isin(p, b.get_center(), 150 * o, r.grow(-14 * o))
		p.yaz(u.ad, Rect2(r.position + Vector2(20, 12 if bu else 4) * o, Vector2(en - 40, 40) * o), 32 * o)
		p.sigdir(u.resim, b)
		p.sigdir(p.veri.kaynak, Rect2(r.position + Vector2(56, 252) * o, Vector2(70, 52) * o))
		p.yaz(Arayuz.binlik(int(u.miktar)), Rect2(r.position + Vector2(134, 252) * o, Vector2(140, 52) * o), 38 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
		p.yaz(u.yazi, Rect2(r.position + Vector2(20, 304) * o, Vector2(en - 40, 32) * o), 22 * o)
		p.alanlar.append([r, _sure_sec.bind(i), ad])
	var d := Rect2(g.position + Vector2(ALAN.x / 2.0 - 190, 622) * o, Vector2(380, 78) * o)
	_yesil(p, "basla", "Başlat", d)
	p.alanlar.append([d.grow(6 * o), func() -> void: p._kart_dugmesi(p._liste[_son_sure].dugme[0]), "basla"])


func _sure_sec(i: int) -> void:
	_son_sure = i
	p.tazele()


# --- dükkân: kategoriler üstte, ürünün köydeki hâli kartta, fiyatı düğmede

## Sahibinin örnek resmine göre düzen (docs/gorev/DUKKAN_ISTEGI.md). Önce yalnız Ordu; onaylanınca öteki bölümler de buna geçer.
const YENI_DUKKAN := [3]
const ORTA := Vector2(198, 628) # üç sütunun soldan yeri ve eni
const LISTE_UST := 64.0
const LISTE_ALT := 34.0
const CAM := Vector2(1.0, 0.8) # kartın resme ayrılan payı

func yeni_dukkan() -> bool:
	return tur() == "dukkan" and not p.veri.is_empty() and YENI_DUKKAN.has(int(p.veri.kategori[p.kategori].id))


func _secili_urun() -> Dictionary:
	for u: Dictionary in p._liste:
		if int(u.no) == _urun_no:
			return u
	return p._liste[0] if not p._liste.is_empty() else {}


func _urun_sec(u: Dictionary) -> void:
	_urun_no = int(u.no)
	p.tazele()


## Çimin üstünde eşyanın asıl çizimi: alana oranı bozulmadan, kesilmeden sığar.
func _cimde(c: CanvasItem, no: int, r: Rect2, pay: float, renk := Color.WHITE) -> void:
	var cim := p.resim("parcalar/cim")
	if cim:
		var b := Vector2(cim.get_size())
		var boy := Vector2(b.x, b.x * r.size.y / r.size.x) if r.size.x >= r.size.y else Vector2(b.y * r.size.x / r.size.y, b.y)
		c.draw_texture_rect_region(cim, r, Rect2((b - boy) / 2.0, boy), renk)
	p.sigdir("asil/%d" % no, r.grow(-pay), renk, c)


func _yeni_dukkan(g: Rect2, o: float) -> void:
	for i in p.veri.kategori.size():
		var k: Dictionary = p.veri.kategori[i]
		var bu: bool = i == p.kategori
		var ad := "kat%d" % i
		var r := _esne(ad, Rect2(g.position + Vector2(0, i * 117.5) * o, Vector2(188 if bu else 170, 108) * o))
		if bu:
			p.zemin("parcalar/turuncu", r, Vector4(40, 40, 40, 40), o * 0.45)
		else:
			p.zemin("parcalar/serit", r, Vector4(30, 30, 30, 30), o * 0.5)
		p.sigdir("asil/%d" % int(k.simge), Rect2(r.position + Vector2(12 * o, 7 * o), Vector2(r.size.x - 24 * o, 66 * o)))
		p.yaz(k.ad, Rect2(r.position + Vector2(8 * o, 71 * o), Vector2(r.size.x - 16 * o, 32 * o)), 25 * o)
		p.alanlar.append([r, p._kategori_sec.bind(i), ad])
	var x := g.position.x + ORTA.x * o
	var altlar: Array = [[0, "Hepsi"]] + p.veri.kategori[p.kategori].alt
	var enler := altlar.map(func(a: Array) -> float: return p.yazi.get_string_size(a[1], HORIZONTAL_ALIGNMENT_LEFT, -1, roundi(22 * o)).x + 24 * o)
	var dar := minf(1.0, (ORTA.y - 6.0 * (altlar.size() - 1)) * o / enler.reduce(func(m: float, n: float) -> float: return m + n, 0.0)) # hepsi üç sütunun enine sığar
	for i in altlar.size():
		var a: Array = altlar[i]
		var bu := int(a[0]) == p.alt
		var ad := "alt%d" % int(a[0])
		var w: float = enler[i] * dar
		var r := _esne(ad, Rect2(x, g.position.y, w, 50 * o))
		p.zemin("parcalar/koyu_etiket" if bu else "parcalar/serit", r, Vector4(40, 40, 40, 40) if bu else Vector4(30, 30, 30, 30), o * (0.55 if bu else 0.4))
		p.yaz(a[1], r.grow_individual(-8 * o, -4 * o, -8 * o, -6 * o), 22 * o, Color.WHITE if bu else Tuval.KAHVE)
		p.alanlar.append([r, p._alt_sec.bind(int(a[0])), ad])
		x += w + 6 * o
	if p._kay < p._en_cok() - 4.0:
		p.yaz("Aşağıda daha var", Rect2(g.position + Vector2(ORTA.x, ALAN.y - 30) * o, Vector2(ORTA.y, 32) * o), 22 * o)
	var u := _secili_urun()
	if not u.is_empty():
		_sag(Rect2(g.position + Vector2(848, 0) * o, Vector2(372, 700) * o), u, o)


## Sağ bölme: seçilenin büyük hâli, sayıları ve tek düğme. Alınamıyorsa düğmenin yerinde nedeni yazar.
func _sag(r: Rect2, u: Dictionary, o: float) -> void:
	p.zemin("parcalar/levha", r, Vector4(28, 28, 34, 36), o * 0.62)
	var kapali: bool = u.kilit or u.engel != ""
	var cam := Rect2(r.position + Vector2(13, 13) * o, Vector2(344, 346) * o)
	_cimde(p, int(u.no), cam, 14 * o)
	p.yaz(u.ad, Rect2(r.position + Vector2(20, 363) * o, Vector2(330, 52) * o), 36 * o, KREM)
	var alt := Rect2(r.position + Vector2(13, 420) * o, Vector2(344, 262) * o)
	p.zemin("parcalar/krem", alt, Vector4(18, 18, 18, 18), o * 0.6)
	p.yaz(u.bilgi, Rect2(alt.position + Vector2(12, 12) * o, Vector2(320, 36) * o), 26 * o)
	var n: int = u.sayi.size()
	for i in n:
		var s := Rect2(alt.position + Vector2(10 + i * 324.0 / n, 54) * o, Vector2(324.0 / n, 36) * o)
		p.yaz(u.sayi[i][0], s, 28 * o)
		p.yaz(u.sayi[i][1], Rect2(s.position + Vector2(0, 32 * o), Vector2(s.size.x, 28 * o)), 21 * o)
	var d := Rect2(alt.position + Vector2(14, 158) * o, Vector2(316, 88) * o)
	if u.kilit:
		p.sigdir("parcalar/kilit", Rect2(d.position + Vector2(6, 4) * o, Vector2(58, 78) * o))
		p.yaz("%d. seviyede açılır" % int(u.seviye), Rect2(d.position + Vector2(72, 8) * o, Vector2(240, 70) * o), 27 * o, Tuval.KIRMIZI)
		return
	if kapali:
		p.yaz(u.engel, Rect2(alt.position + Vector2(14, 122) * o, Vector2(316, 132) * o), 24 * o, Tuval.KIRMIZI, HORIZONTAL_ALIGNMENT_CENTER, 5)
		return
	var yeter: bool = p.koy.yeter(int(u.bedel), u.tur)
	if not yeter:
		p.yaz("Yeterli %s yok" % p.koy.veri.yazi.get(u.tur, "kaynak"), Rect2(d.position - Vector2(0, 34 * o), Vector2(d.size.x, 32 * o)), 23 * o, Tuval.KIRMIZI)
	var e := _esne("al", d)
	p.zemin("parcalar/yesil" if yeter else "parcalar/gun_kapali", e, Vector4(62, 58, 62, 60) if yeter else Vector4(40, 40, 40, 40), e.size.y / (120.0 if yeter else 160.0))
	var fiyat := Arayuz.binlik(int(u.bedel))
	var b := roundi(38 * o)
	var wa := p.yazi.get_string_size("Al", HORIZONTAL_ALIGNMENT_LEFT, -1, b).x
	var wf := p.yazi.get_string_size(fiyat, HORIZONTAL_ALIGNMENT_LEFT, -1, b).x
	var bas_ := e.get_center().x - (wa + wf + 88 * o) / 2.0
	for g: Array in [[3 * o, Color(0.24, 0.3, 0.0, 0.8)], [0.0, Color.WHITE]] if yeter else [[0.0, Tuval.KAHVE]]:
		var y := e.position.y + 6 * o + float(g[0])
		p.yaz("Al", Rect2(bas_, y, wa + 2, 66 * o), b, g[1])
		p.yaz(fiyat, Rect2(bas_ + wa + 88 * o, y, wf + 2, 66 * o), b, g[1] if yeter else Tuval.KIRMIZI)
	p.sigdir(u.tur, Rect2(bas_ + wa + 14 * o, e.position.y + 16 * o, 62 * o, 48 * o))
	p.alanlar.append([d.grow(4 * o), p._urune_bas.bind(u), "al"])


func _yeni_urun(c: CanvasItem, r: Rect2, u: Dictionary, alan: Array) -> void:
	var o := r.size.x / 200.0
	var ad := "u%d" % int(u.no)
	var bu: bool = u == _secili_urun()
	var kapali: bool = u.kilit or u.engel != ""
	alan.append([r, _urun_sec.bind(u), ad])
	r = _esne(ad, r)
	o = r.size.x / 200.0
	p.zemin("parcalar/altin_levha" if bu else "parcalar/levha", r, Vector4(44, 44, 44, 44) if bu else Vector4(28, 28, 34, 36), o * (0.4 if bu else 0.5), c)
	var cam := Rect2(r.position + Vector2(8, 8) * o, Vector2(184, r.size.y / o * CAM.y - 8) * o)
	_cimde(c, int(u.no), cam, 5 * o, Color(0.5, 0.5, 0.5) if kapali else Color.WHITE)
	p.yaz(u.ad, Rect2(r.position + Vector2(12 * o, r.size.y * CAM.y - o), Vector2(176 * o, r.size.y * (1.0 - CAM.y) - 9 * o)), 21 * o, Tuval.KAHVE if bu else KREM, HORIZONTAL_ALIGNMENT_CENTER, 1, c)
	var metin := "Sınırda" if u.engel != "" else str(int(u.seviye)) if u.kilit else Arayuz.binlik(int(u.bedel))
	var simge: String = "" if u.engel != "" else "seviye" if u.kilit else u.tur
	var w := p.yazi.get_string_size(metin, HORIZONTAL_ALIGNMENT_LEFT, -1, roundi(20 * o)).x + (24 if simge == "" else 54) * o
	var t := Rect2(r.position + Vector2(6, 6) * o, Vector2(w, 36 * o))
	p.zemin("parcalar/etiket", t, Vector4(56, 46, 56, 50), t.size.y / 104.0, c)
	if simge != "":
		p.sigdir(simge, Rect2(t.position + Vector2(9, 5) * o, Vector2(30, 24) * o), Color.WHITE, c)
	var yeter: bool = kapali or p.koy.yeter(int(u.bedel), u.tur)
	p.yaz(metin, Rect2(t.position + Vector2(12 if simge == "" else 41, 2) * o, Vector2(w - (24 if simge == "" else 53) * o, 30 * o)), 20 * o,
		Tuval.KAHVE if yeter and u.engel == "" else Tuval.KIRMIZI, HORIZONTAL_ALIGNMENT_CENTER, 1, c)
	if u.kilit:
		p.sigdir("parcalar/kilit", Rect2(cam.get_center() - Vector2(28, 30) * o, Vector2(56, 68) * o), Color.WHITE, c)


func _dukkan(g: Rect2, o: float) -> void:
	if yeni_dukkan():
		_yeni_dukkan(g, o)
		return
	var n: int = p.veri.kategori.size()
	var en := ALAN.x / n
	for i in n:
		var k: Dictionary = p.veri.kategori[i]
		var ad := "kat%d" % i
		var bu: bool = i == p.kategori
		var r := _esne(ad, Rect2(g.position + Vector2(i * en + 3, 0) * o, Vector2(en - 6, 68) * o))
		p.zemin("v/pvp-units_frame.png" if bu else "parcalar/gun_kapali", r, Vector4(30, 30, 30, 30) if bu else Vector4(40, 40, 40, 40), o * (0.6 if bu else 0.4))
		p.yaz(k.ad, r.grow_individual(-14 * o, -8 * o, -14 * o, -8 * o), 30 * o, Tuval.KAHVE if bu else Color(0.29, 0.15, 0.05, 0.75))
		p.alanlar.append([r, p._kategori_sec.bind(i), ad])
	var x := g.position.x
	for a: Array in [[0, "Hepsi"]] + p.veri.kategori[p.kategori].alt:
		var bu := int(a[0]) == p.alt
		var w := p.yazi.get_string_size(a[1], HORIZONTAL_ALIGNMENT_LEFT, -1, roundi(25 * o)).x + 48 * o
		var r := Rect2(x, g.position.y + 78 * o, w, 54 * o)
		if bu:
			p.zemin("parcalar/serit", r.grow_individual(0, -3 * o, 0, -3 * o), Vector4(30, 30, 30, 30), o * 0.55)
		p.yaz(a[1], r.grow(-8 * o), 25 * o, Tuval.KAHVE if bu else Color(0.29, 0.15, 0.05, 0.7))
		p.alanlar.append([r, p._alt_sec.bind(int(a[0])), "alt%d" % int(a[0])])
		x += w + 4 * o


## Kartın ortak bölümü: ad, köy kesiti (gelene kadar küçük resim), bilgi satırı.
func _urun_govde(c: CanvasItem, r: Rect2, no: int, ad: String, kucuk: String, bilgi: String, renk: Color, o: float, kapali := false) -> Rect2:
	p.yaz(ad, Rect2(r.position + Vector2(14, 9 if kapali else 4) * o, Vector2(208, 32 if kapali else 36) * o), 24 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_CENTER, 1, c)
	var k := Rect2(r.position + Vector2(43, 42) * o, Vector2(150, 138) * o)
	var kesit := p.resim("kesit/%d" % no)
	var ic := k.grow(-9 * o)
	if kesit: # kare kesit çerçeveyi doldurur
		var b := Vector2(kesit.get_size())
		var boy := b.x * ic.size.y / ic.size.x
		c.draw_texture_rect_region(kesit, ic, Rect2(0, (b.y - boy) / 2.0, b.x, boy), renk)
	else:
		c.draw_rect(ic, Color.WHITE)
		p.sigdir("kucuk/" + kucuk, ic, renk, c)
	p.zemin("parcalar/altin_cerceve", k, Vector4(40, 40, 40, 40), o * 0.5, c)
	p.yaz(bilgi, Rect2(r.position + Vector2(12, 181) * o, Vector2(212, 28) * o), 20 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_CENTER, 1, c)
	return k


func _urun(c: CanvasItem, r: Rect2, u: Dictionary, alan: Array) -> void:
	var o := r.size.x / 236.0
	var ad := "u%d" % int(u.no)
	var engel: bool = u.engel != ""
	var yeter: bool = p.koy.yeter(int(u.bedel), u.tur)
	var kapali: bool = u.kilit or engel
	p.zemin("parcalar/gun_kapali" if kapali else "parcalar/satir", r, Vector4(40, 40, 40, 40) if kapali else Vector4(36, 84, 36, 36), o * 0.5, c)
	var k := _urun_govde(c, r, int(u.no), u.ad, u.resim, "" if kapali else u.bilgi, Color(0.5, 0.5, 0.5) if kapali else Color.WHITE, o, kapali)
	var d := Rect2(r.position + Vector2(20, 207) * o, Vector2(196, 50) * o)
	if u.kilit:
		p.sigdir("parcalar/kilit", Rect2(k.get_center() - Vector2(28, 34) * o, Vector2(56, 68) * o), Color.WHITE, c)
		p.sigdir("seviye", Rect2(d.position + Vector2(20, 4) * o, Vector2(44, 44) * o), Color.WHITE, c)
		p.yaz("Seviye %d" % int(u.seviye), Rect2(d.position + Vector2(68, 4) * o, Vector2(126, 44) * o), 25 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT, 1, c)
	elif engel:
		p.yaz("Sınıra ulaştın", d, 24 * o, Tuval.KIRMIZI, HORIZONTAL_ALIGNMENT_CENTER, 1, c)
	else: # fiyat düğmenin üstünde; kaynak yetmiyorsa düğme soluk, sayı kırmızı
		var e := _esne(ad, d)
		p.zemin("parcalar/yesil" if yeter else "parcalar/gun_kapali", e, Vector4(62, 58, 62, 60) if yeter else Vector4(40, 40, 40, 40), e.size.y / (120.0 if yeter else 160.0), c)
		p.sigdir(u.tur, Rect2(e.position + Vector2(16, 6) * o, Vector2(50, 36) * o), Color.WHITE, c)
		var t := Rect2(e.position + Vector2(68, 3) * o, Vector2(e.size.x - 84 * o, e.size.y - 9 * o))
		if yeter:
			p.yaz(Arayuz.binlik(int(u.bedel)), Rect2(t.position + Vector2(0, 2 * o), t.size), 26 * o, Color(0.24, 0.3, 0.0, 0.8), HORIZONTAL_ALIGNMENT_CENTER, 1, c)
		p.yaz(Arayuz.binlik(int(u.bedel)), t, 26 * o, Color.WHITE if yeter else Tuval.KIRMIZI, HORIZONTAL_ALIGNMENT_CENTER, 1, c)
	alan.append([r, p._urune_bas.bind(u), ad])


# --- depo

func _depo(g: Rect2, o: float) -> void:
	if p._liste.is_empty():
		p.sigdir("v/cofre.png", Rect2(g.get_center() - Vector2(130, 190) * o, Vector2(260, 230) * o))
		p.yaz("Depon boş", Rect2(g.position + Vector2(0, 410) * o, Vector2(ALAN.x, 60) * o), 42 * o)
		p.yaz("Ödüllerin ve kaldırdığın yapılar burada bekler.", Rect2(g.position + Vector2(0, 470) * o, Vector2(ALAN.x, 44) * o), 27 * o)
		return
	var n := 0
	for u: Array in p._liste:
		n += int(u[3])
	p.sigdir("v/cofre.png", Rect2(g.position + Vector2(4, 2) * o, Vector2(72, 62) * o))
	p.yaz(_haber if _haber_sure > 0.0 else "%d eşya köyüne yerleşmeyi bekliyor" % n, Rect2(g.position + Vector2(90, 6) * o, Vector2(1100, 54) * o), 30 * o,
		Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT)


func _esya(c: CanvasItem, r: Rect2, u: Array, alan: Array) -> void:
	var o := r.size.x / 236.0
	var no := int(u[0])
	p.zemin("parcalar/satir", r, Vector4(36, 84, 36, 36), o * 0.5, c)
	var k := _urun_govde(c, r, no, u[1], u[2], u[5], Color.WHITE, o)
	if int(u[3]) > 1:
		var b := Rect2(k.end - Vector2(66, 44) * o, Vector2(68, 44) * o)
		p.zemin("parcalar/serit", b, Vector4(30, 30, 30, 30), o * 0.45, c)
		p.yaz("x%d" % int(u[3]), b.grow(-6 * o), 24 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_CENTER, 1, c)
	var emin: bool = p.koy._satilacak == no
	var y := Rect2(r.position + Vector2(10, 208) * o, Vector2(138, 48) * o)
	var s := Rect2(r.position + Vector2(150, 208) * o, Vector2(76, 48) * o)
	_yesil(c, "y%d" % no, "Yerleştir", y)
	_yesil(c, "s%d" % no, "Evet" if emin else "Sat", s, false, true)
	alan.append([Rect2(r.position, Vector2(r.size.x, 206 * o)), p.koy.yerlestirmeye_basla.bind(no, true), "y%d" % no])
	alan.append([y.grow(4 * o), p.koy.yerlestirmeye_basla.bind(no, true), "y%d" % no])
	alan.append([s.grow(4 * o), p.koy.depodan_sat.bind(u), "s%d" % no])


# --- adalar: seçilen ada üstte, zorluğu ve ödülüyle; hepsi altta

const ZORLUK := ["Kolay", "Orta", "Zor"]

func _ada_secili() -> Dictionary: # ilk açılışta sıradaki ada: açık olup en az tacı olan
	var ilk := {}
	for u: Dictionary in p._liste:
		if u.no == _ada_no:
			return u
		if u.kilit == "" and (ilk.is_empty() or int(u.yildiz) < int(ilk.yildiz)):
			ilk = u
	return ilk


func _taclar(c: CanvasItem, yer: Vector2, boy: float, dolu: int, toplam: int) -> void:
	for i in toplam:
		p.sigdir("parcalar/tac", Rect2(yer + Vector2(i * boy * 1.08, 0), Vector2(boy, boy * 0.82)), Color.WHITE if i < dolu else Color(0.2, 0.16, 0.12, 0.35), c)


func _adalar(g: Rect2, o: float) -> void:
	if p._liste.is_empty():
		return
	var u := _ada_secili()
	var z := _zorluk if _zorluk > 0 else int(u.secili)
	var s := Rect2(g.position, Vector2(g.size.x, 326 * o))
	var ic := s.grow(-8 * o)
	var deniz := p.resim("v/quests_manager_img_1.jpg")
	if deniz:
		var k := Vector2(deniz.get_size())
		p.draw_texture_rect_region(deniz, ic, Rect2(0, k.y * 0.3, k.x, k.x * ic.size.y / ic.size.x), Color(0.62, 0.62, 0.66))
	p.zemin("parcalar/altin_cerceve", s, Vector4(40, 40, 40, 40), o * 0.62)
	var kilitli: bool = u.kilit != ""
	var cam := Rect2(s.position + Vector2(26, 26) * o, Vector2(274, 274) * o)
	_cerceveli(p, u.resim, cam, o * 1.2, Color(0.45, 0.45, 0.45) if kilitli else Color.WHITE)
	if kilitli:
		p.sigdir("parcalar/kilit", Rect2(cam.get_center() - Vector2(44, 54) * o, Vector2(88, 108) * o))
	var yer := s.position + Vector2(334, 0) * o
	p.yaz(u.ad, Rect2(yer + Vector2(0, 20) * o, Vector2(620, 62) * o), 46 * o, Color.WHITE, HORIZONTAL_ALIGNMENT_LEFT)
	p.yaz(u.yazi, Rect2(yer + Vector2(0, 78) * o, Vector2(840, 40) * o), 27 * o, KREM, HORIZONTAL_ALIGNMENT_LEFT)
	for i in 3: # zorluk: taç sayısı ve ödülü
		var k := Rect2(yer + Vector2(i * 196, 128) * o, Vector2(184, 168) * o)
		var acik: bool = not kilitli and i <= int(u.yildiz)
		var bu: bool = acik and i + 1 == z
		var ad := "z%d" % i
		k = _esne(ad, k)
		p.zemin("v/pvp-units_frame.png" if bu else "parcalar/gun_kapali", k, Vector4(30, 30, 30, 30) if bu else Vector4(40, 40, 40, 40), o * (0.7 if bu else 0.42))
		var renk := Tuval.KAHVE if acik else Color(0.29, 0.15, 0.05, 0.6)
		p.yaz(ZORLUK[i], Rect2(k.position + Vector2(10, 10) * o, Vector2(164, 36) * o), 27 * o, renk)
		_taclar(p, k.position + Vector2(92 - (i + 1) * 23, 52) * o, 42 * o, i + 1 if acik else 0, i + 1)
		p.sigdir("g", Rect2(k.position + Vector2(18, 104) * o, Vector2(52, 42) * o), Color.WHITE if acik else Color(1, 1, 1, 0.5))
		p.yaz(Arayuz.binlik(int(u.odul[i])) if int(u.odul[i]) > 0 else "Bakır", Rect2(k.position + Vector2(70, 104) * o, Vector2(102, 42) * o), 27 * o, renk, HORIZONTAL_ALIGNMENT_LEFT)
		if acik:
			p.alanlar.append([k, _zorluk_sec.bind(i + 1), ad])
	if kilitli:
		p.yaz(u.kilit, Rect2(s.end - Vector2(290, 100) * o, Vector2(262, 70) * o), 27 * o, ALTIN)
	else:
		var d := Rect2(s.end - Vector2(298, 112) * o, Vector2(268, 80) * o)
		_yesil(p, "sefer", "Takımını seç" if u.takimli else "Sefere çık", d)
		p.alanlar.append([d.grow(6 * o), _sefere.bind(u, z), "sefer"])
	var ust := Rect2(g.position + Vector2(8, 340) * o, Vector2(g.size.x - 16 * o, 54 * o))
	p.yaz(_haber if _haber_sure > 0.0 else "Sefer hakkın: %d / %d" % [int(p.veri.hak), int(p.veri.en_cok)], ust, 29 * o,
		Tuval.KIRMIZI if int(p.veri.hak) == 0 or _haber_sure > 0.0 else Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
	if _haber_sure <= 0.0:
		p.yaz("Ordun: %d asker" % int(p.veri.ordu), ust, 29 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_RIGHT)


func _zorluk_sec(z: int) -> void:
	_zorluk = z
	p.tazele()


func _ada_sec(u: Dictionary) -> void:
	_ada_no = u.no
	_zorluk = 0
	p.tazele()


func _sefere(u: Dictionary, z: int) -> void:
	if p._bekliyor:
		return
	if int(p.veri.hak) <= 0:
		haber(p.veri.hak_sozu)
		return
	if u.takimli:
		_ada_no = u.no
		_zorluk = z
		_takim_adasi = u
		p._liste = u.takim
		p._kay = 0.0
		p.tazele()
		return
	if int(p.veri.ordu) == 0:
		haber("Köyünde savaşacak asker yok.")
		return
	_yola_cik(u.no, z, {})


func _yola_cik(no: String, z: int, takim: Dictionary) -> void:
	p._bekliyor = true
	haber("Yelkenler açılıyor…", 30.0)
	var neden: String = await Ada.cik(p.koy, no, z, takim)
	if neden != "":
		p._bekliyor = false
		haber(neden)


func _ada(c: CanvasItem, r: Rect2, u: Dictionary, alan: Array) -> void:
	var o := r.size.x / 195.0
	var bu: bool = u == _ada_secili()
	var kilitli: bool = u.kilit != ""
	var ad := "a" + str(u.no)
	r = _esne(ad, r)
	p.zemin("parcalar/gun_kapali" if kilitli else "parcalar/satir", r, Vector4(40, 40, 40, 40) if kilitli else Vector4(36, 84, 36, 36), o * 0.36, c)
	if bu:
		p.zemin("parcalar/altin_cerceve", r.grow(3 * o), Vector4(40, 40, 40, 40), o * 0.42, c)
	var k := Rect2(r.position + Vector2(36, 10) * o, Vector2(123, 123) * o)
	_cerceveli(c, u.resim, k, o * 0.8, Color(0.42, 0.42, 0.42) if kilitli else Color.WHITE)
	if kilitli:
		p.sigdir("parcalar/kilit", Rect2(k.get_center() - Vector2(22, 27) * o, Vector2(44, 54) * o), Color.WHITE, c)
	p.yaz(u.ad, Rect2(r.position + Vector2(10, 134) * o, Vector2(175, 30) * o), 21 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_CENTER, 1, c)
	_taclar(c, r.position + Vector2(51, 166) * o, 29 * o, int(u.yildiz), 3)
	alan.append([r, _ada_sec.bind(u), ad])


# --- takım seçimi (SelectionTeamWindow): en çok yirmi birlik

func _takim_sayisi() -> int:
	return _takim.values().reduce(func(a: int, b: int) -> int: return a + b, 0)


func _takim_ust(g: Rect2, o: float) -> void:
	var n := _takim_sayisi()
	var tanri := 0
	for u: Array in p._liste:
		tanri += int(_takim.get(int(u[0]), 0)) if u[3] else 0
	var g_ := int(_takim_adasi.gereken)
	var yeter := n > 0 and tanri >= g_
	var metin := "%s için takımın: %d / 20" % [_takim_adasi.ad, n]
	if g_ > 0:
		metin += "   Tanrı ya da dev: %d / %d" % [tanri, g_]
	p.yaz(_haber if _haber_sure > 0.0 else metin, Rect2(g.position + Vector2(8, 10) * o, Vector2(890, 54) * o), 30 * o,
		Tuval.KAHVE if yeter and _haber_sure <= 0.0 else Tuval.KIRMIZI, HORIZONTAL_ALIGNMENT_LEFT)
	var d := Rect2(g.end.x - 284 * o, g.position.y + 2 * o, 280 * o, 72 * o)
	_yesil(p, "sefer", "Sefere çık", d)
	p.alanlar.append([d.grow(6 * o), func() -> void:
		if p._bekliyor:
			return
		if n == 0:
			haber("En az 1 birim seçmelisin.")
		elif tanri < g_:
			haber("En az %d tanrı ya da dev gerekiyor." % g_)
		else:
			_yola_cik(_takim_adasi.no, _zorluk, _takim), "sefer"])


func _asker(c: CanvasItem, r: Rect2, u: Array, alan: Array) -> void:
	var o := r.size.x / 236.0
	var no := int(u[0])
	var n := int(_takim.get(no, 0))
	var ad := "t%d" % no
	p.zemin("v/pvp-units_frame.png" if n > 0 else "parcalar/satir", r, Vector4(30, 30, 30, 30) if n > 0 else Vector4(36, 84, 36, 36), o * (0.8 if n > 0 else 0.5), c)
	_urun_govde(c, r, no, u[1], "", "Tanrı ya da dev" if u[3] else "", Color.WHITE, o)
	p.yaz("%d / %d" % [n, int(u[2])], Rect2(r.position + Vector2(84, 210) * o, Vector2(68, 44) * o), 27 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_CENTER, 1, c)
	var a := Rect2(r.position + Vector2(14, 208) * o, Vector2(66, 48) * o)
	var e := Rect2(r.position + Vector2(156, 208) * o, Vector2(66, 48) * o)
	if n > 0:
		_yesil(c, ad + "-", "-", a, false, true)
	_yesil(c, ad + "+", "+", e, false, true)
	alan.append([r, _takima.bind(no, 1, int(u[2])), ad + "+"])
	alan.append([a.grow(5 * o), _takima.bind(no, -1, int(u[2])), ad + "-"])


func _takima(no: int, kac: int, var_: int) -> void:
	if kac > 0 and _takim_sayisi() >= 20:
		haber("En çok 20 birim seçebilirsin.")
		return
	_takim[no] = clampi(int(_takim.get(no, 0)) + kac, 0, var_)
	p.tazele()


# --- seferin sonucu

func _ada_sonu(g: Rect2, o: float) -> void:
	var v := p.veri
	var s := Rect2(g.position, Vector2(g.size.x, 292 * o))
	var ic := _sahne_zemini(s, o)
	if v.kazandi:
		_isin(p, s.position + Vector2(980, 146) * o, 420 * o, ic)
	p.zemin("parcalar/altin_cerceve", s, Vector4(40, 40, 40, 40), o * 0.62)
	p.sigdir("v/cofre.png", Rect2(s.position + Vector2(850, 30) * o, Vector2(260, 232) * o), Color.WHITE if v.kazandi else Color(0.45, 0.45, 0.45))
	p.yaz(v.ad, Rect2(s.position + Vector2(44, 34) * o, Vector2(780, 44) * o), 31 * o, ALTIN, HORIZONTAL_ALIGNMENT_LEFT)
	p.yaz(v.soz, Rect2(s.position + Vector2(44, 80) * o, Vector2(780, 84) * o), 52 * o, Color.WHITE, HORIZONTAL_ALIGNMENT_LEFT)
	_taclar(p, s.position + Vector2(44, 186) * o, 74 * o, int(v.zorluk) if v.kazandi else 0, 3)
	var k := [["g", "Altın", Arayuz.binlik(int(v.altin))], ["seviye", "XP", Arayuz.binlik(int(v.xp))], ["sure", "Süre", Tuval.sure_yaz(float(v.sure))]]
	for no: String in v.esya:
		k.append(["kesit/" + no, v.esya_adi[no], "x%d" % int(v.esya[no])])
	var en := (ALAN.x - 16.0 * (k.size() - 1)) / k.size()
	for i in k.size():
		var r := Rect2(g.position + Vector2(i * (en + 16), 308) * o, Vector2(en, 128) * o)
		p.zemin("parcalar/gun_kapali", r, Vector4(40, 40, 40, 40), o * 0.45)
		p.sigdir(k[i][0], Rect2(r.position + Vector2(18, 20) * o, Vector2(88, 88) * o))
		p.yaz(k[i][1], Rect2(r.position + Vector2(118, 18) * o, Vector2(en - 134, 36) * o), 24 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
		p.yaz(k[i][2], Rect2(r.position + Vector2(118, 54) * o, Vector2(en - 134, 54) * o), 40 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
	var kayip := 0
	for no: int in v.kayip:
		kayip += int(v.kayip[no])
	p.yaz("Hiç kayıp vermedin." if int(v.olen) == 0 else "%d asker düştü, %d asker iyileşip döndü." % [int(v.olen), int(v.olen) - kayip],
		Rect2(g.position + Vector2(0, 462) * o, Vector2(ALAN.x, 44) * o), 29 * o)
	if not v.esya.is_empty():
		p.yaz("Ödülün deponda bekliyor.", Rect2(g.position + Vector2(0, 510) * o, Vector2(ALAN.x, 40) * o), 27 * o, Color(0.1, 0.42, 0.05))
	var d := Rect2(g.position + Vector2(ALAN.x / 2.0 - 190, 604) * o, Vector2(380, 82) * o)
	_yesil(p, "don", "Köye dön", d)
	p.alanlar.append([d.grow(6 * o), p.kapat, "don"])
