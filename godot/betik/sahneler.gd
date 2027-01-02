class_name Sahneler
extends RefCounted
## Menü, Ruh Kazanı, Büyü Kitabı ve seviye atlama pencereleri (docs/gorev/TAM_DENETIM.md, 1. grup). Her pencerenin zemini oyunun o
## pencere için çizdiği resimdir; karartma, çizgi ve kutular sade çizimdir. Ölçüler Duzen.ALAN ile aynı birimdedir.

const TURLER := ["menu", "kazan", "buyu", "seviye"]
const KREM := Color(1.0, 0.95, 0.85)
const MOR := Color(0.85, 0.7, 1.0)
const KITAP := 760.0 / 496.0 # llibre.png
const YARDIM := [["Kazana iki birlik koy.", "", Rect2()], ["Güçlendir, daha iyi birlik çıksın.", "v/yardim-2.png", Rect2(10, 16, 212, 170)],
	["Beklemek istemezsen hemen bitir.", "v/yardim-3.png", Rect2(10, 12, 80, 78)], ["Birliğini al. Koyduğun iki birlik de geri döner.", "v/yardim-4.png", Rect2(12, 14, 190, 84)]] # resimlerin yazısız yerleri
var _duman_ilk := Vector2.ZERO
var _duman_simdi := Vector2.ZERO
var _duman_hedef := Vector2.ZERO
var _duman_an := 0.0
const DUMAN := Vector2(290, 330) # sunucudaki karenin boyu (oyun/sahne.py DUMAN)
const GOLGELER := [509, 511] # boş iki yerin gölgesi: mızrakçı ve okçu

var d: Duzen
var p: Pencere
var yardim := false # kazanın "Nasıl çalışır?" sayfası
var _buyu := 0 # sağ sayfadaki büyü; 0: öğrenilebilen ilk büyü


func _init(duzen: Duzen) -> void:
	d = duzen
	p = d.p


func cerceve(bos: Rect2, kat: float) -> Rect2: # yalnız kitap: tomarı ve kenarı yoktur, sayıların altını doldurur
	bos = bos.grow_individual(0, 34 * kat, 0, 0)
	var b := Vector2(minf(bos.size.x - 90 * kat, bos.size.y * KITAP), 0)
	b.y = b.x / KITAP
	return Rect2(bos.get_center() - b / 2.0, b)


func liste_alani(r: Rect2, o: float) -> Rect2:
	match d.tur():
		"kazan" when not p._liste.is_empty() and not yardim: # boşken yer tutmaz: altındaki düğmelerin dokunuşunu alırdı
			return Rect2(r.position + Vector2(44, 604) * o, Vector2(896, 136) * o)
		"buyu":
			return Rect2(r.position + Vector2(84, 128) * o, Vector2(552, 592) * o)
	return Rect2(r.position, Vector2.ZERO)


func kart_olcusu(o: float) -> Array:
	return [1, Vector2(116, 132) * o, Vector2(128, 136) * o] if d.tur() == "kazan" else [1, Vector2(546, 112) * o, Vector2(552, 118) * o]


func zemin(r: Rect2, o: float) -> void:
	match d.tur():
		"menu":
			p.zemin("parcalar/cerceve", r, Vector4(110, 110, 110, 110), o * 0.62)
		"buyu":
			p.sigdir("v/llibre.png", r)
		"kazan":
			_kapla("v/kazan-SoulMixer-background.jpg", r.grow(-9 * o), 0.28)
		"seviye": # resim yarı saydamdır: altında gökyüzü ve çimen rengi durur
			var ic := r.grow(-9 * o)
			DukkanRafi._gecis(p, Rect2(ic.position, Vector2(ic.size.x, ic.size.y * 0.45)), Color(0.36, 0.78, 0.96), Color(0.8, 0.95, 1.0))
			DukkanRafi._gecis(p, Rect2(ic.position + Vector2(0, ic.size.y * 0.45), Vector2(ic.size.x, ic.size.y * 0.55)), Color(0.72, 0.9, 0.5), Color(0.42, 0.68, 0.2))
			_kapla("v/seviye-background.png", ic, 0.3)


func ciz(r: Rect2, o: float) -> void:
	match d.tur():
		"menu":
			_menu(d.govde(r), o)
		"buyu":
			_kitap(r, o)
		"kazan":
			_kazan(r, o)
		"seviye":
			_seviye(r, o)


func kart(c: CanvasItem, r: Rect2, u: Variant, alan: Array) -> void:
	if d.tur() == "kazan":
		_aday(c, r, u, alan)
	else:
		_satir(c, r, u, alan)


## Sahnenin kenarı: oyunun altın çerçevesi, sahnenin üstüne en son çizilir.
func kenar(r: Rect2, o: float) -> void:
	p.zemin("parcalar/altin_cerceve", r, Vector4(40, 40, 40, 40), o * 0.8)


## Resim kutuyu doldurur, taşan kısmı görünmez. yer: taşan boyun üstten ne kadarı atılır (0 üst, 1 alt).
func _kapla(ad: String, r: Rect2, yer := 0.5, renk := Color.WHITE, kirp := 0.0) -> void:
	var t := p.resim(ad)
	if t == null:
		return
	var b := Vector2(t.get_size()) * (1.0 - 2.0 * kirp)
	var s := r.size / maxf(r.size.x / b.x, r.size.y / b.y)
	p.draw_texture_rect_region(t, r, Rect2(Vector2(t.get_size()) * kirp + Vector2((b.x - s.x) * 0.5, (b.y - s.y) * yer), s), renk)


func _golgeli(metin: String, r: Rect2, boy: float, renk := KREM, hiza := HORIZONTAL_ALIGNMENT_CENTER, satir := 1) -> void:
	KoyUstu.golgeli(p, metin, r, boy, renk, hiza, satir)


## Bedeli ve kaynağının resmi içinde duran düğme. renk: yesil, mavi ya da gri (basılamaz).
func _dugme(ad: String, yazi: String, q: Dictionary, r: Rect2, renk := "yesil", is_ := Callable()) -> void:
	var e := d._esne(ad, r)
	var b: Array = q.bedel
	p.hap(renk, e)
	var ic := Rect2(e.position + Vector2(e.size.y * 0.3, 0), e.size - Vector2(e.size.y * 0.6, e.size.y * 0.12))
	var metin := yazi if b.is_empty() else "%s %s" % [yazi, Arayuz.binlik(int(b[1]))] if yazi != "" else Arayuz.binlik(int(b[1]))
	var boy := e.size.y * 0.42
	if not b.is_empty():
		var en := minf(p.yazi.get_string_size(metin, HORIZONTAL_ALIGNMENT_LEFT, -1, roundi(boy)).x, ic.size.x - e.size.y * 0.86)
		var s := Rect2(ic.get_center().x - (en + e.size.y * 0.86) / 2.0, e.position.y + e.size.y * 0.15, e.size.y * 0.78, e.size.y * 0.58)
		p.sigdir(b[0], s)
		ic = Rect2(s.end.x + e.size.y * 0.08, ic.position.y, en + 2.0, ic.size.y)
	var golge := {"mavi": Color(0.05, 0.1, 0.3, 0.8), "gri": Color(0, 0, 0, 0.4)}.get(renk, Color(0.24, 0.3, 0.0, 0.8)) as Color
	p.yaz(metin, Rect2(ic.position + Vector2(0, e.size.y * 0.035), ic.size), boy, golge)
	p.yaz(metin, ic, boy, Color(1, 1, 1, 0.75) if renk == "gri" else Color.WHITE)
	if renk != "gri":
		p.alanlar.append([r.grow(4.0), is_ if is_.is_valid() else p._kart_dugmesi.bind(q), ad])


# --- menü: altı büyük resim

func _menu(g: Rect2, o: float) -> void:
	var b := Vector2((Duzen.ALAN.x - 48.0) / 3.0, 306.0)
	for i: int in p._liste.size():
		var u: Dictionary = p._liste[i]
		var ad := "m%d" % i
		var k := d._esne(ad, Rect2(g.position + Vector2(i % 3 * (b.x + 24.0), 14.0 + i / 3 * (b.y + 16.0)) * o, b * o))
		_kapla(u.resim, k.grow(-9 * o), 0.5, Color.WHITE, 0.02)
		DukkanRafi._gecis(p, Rect2(k.position.x + 9 * o, k.end.y - 120 * o, k.size.x - 18 * o, 111 * o), Color(0.08, 0.04, 0.0, 0.0), Color(0.08, 0.04, 0.0, 0.92))
		p.zemin("parcalar/altin_cerceve", k, Vector4(40, 40, 40, 40), o * 0.55)
		_golgeli(u.ad, Rect2(k.position + Vector2(20 * o, k.size.y - 72 * o), Vector2(k.size.x - 40 * o, 52 * o)), 36 * o)
		if int(u.rozet) > 0:
			var q := Vector2(k.end.x - 38 * o, k.position.y + 38 * o)
			p.draw_circle(q + Vector2(0, 2 * o), 29 * o, Color(0, 0, 0, 0.4))
			p.draw_circle(q, 28 * o, Color.WHITE)
			p.draw_circle(q, 25 * o, Color8(0xd8, 0x23, 0x23))
			p.yaz(str(int(u.rozet)), Rect2(q - Vector2(22, 23) * o, Vector2(44, 42) * o), 30 * o, Color.WHITE)
		p.alanlar.append([k, p._kart_dugmesi.bind(u.dugme[0]), ad])
	var f := Rect2(g.position + Vector2(360, 644) * o, Vector2(500, 56) * o)
	p.yaz("FPS sayacı: %s" % ("açık" if p.koy.arayuz.fps_y.visible else "kapalı"), f, 25 * o, Tuval.SOLUK)
	p.alanlar.append([f.grow_individual(0, 4 * o, 0, 20 * o), _fps, "fps"])


func _fps() -> void:
	p.koy.arayuz.fps_y.visible = not p.koy.arayuz.fps_y.visible
	p.tazele()


# --- ruh kazanı

func _kazan(r: Rect2, o: float) -> void:
	var v: Dictionary = p.veri
	var n: int = v.icinde.size()
	if yardim:
		_yardim(r, o)
		return
	DukkanRafi._gecis(p, Rect2(r.position + Vector2(9, 9) * o, Vector2(r.size.x - 18 * o, 150 * o)), Color(0.05, 0.02, 0.05, 0.75), Color(0.05, 0.02, 0.05, 0.0))
	DukkanRafi._gecis(p, Rect2(r.position + Vector2(9 * o, 470 * o), Vector2(r.size.x - 18 * o, r.size.y - 479 * o)), Color(0.1, 0.02, 0.16, 0.0), Color(0.1, 0.02, 0.16, 0.96))
	for i in 2:
		_ruh(Rect2(r.position + Vector2(160 if i == 0 else 860, 170) * o, Vector2(310, 330) * o), i, v.icinde[i] if i < n else [], o)
	var soru := Rect2(r.position + Vector2(34, 50) * o, Vector2(264, 72) * o)
	_mavi("yardim", "Nasıl çalışır?", soru, _yardim_ac.bind(true))
	var orta := Rect2(r.position + Vector2(505, 130) * o, Vector2(320, 320) * o)
	var alt := r.position + Vector2(0, 604) * o
	var is_ := Rect2(alt + Vector2(970, 20) * o, Vector2(316, 92) * o)
	var q: Dictionary = v.kart[0] if not v.kart.is_empty() else {}
	_dumanla(Vector2(orta.get_center().x, r.position.y + 500 * o), 1.75 * o, 2 if v.durum in ["hazir", "pisiyor", "al"] else n)
	_golgeli(v.metin, Rect2(r.position + Vector2(150, 64) * o, Vector2(r.size.x - 300 * o, 50 * o)), 33 * o)
	match v.durum:
		"hazir":
			_cikan(orta, int(v.sonuc), 1.0)
			_golgeli(q.ad, Rect2(alt + Vector2(50, 10) * o, Vector2(520, 56) * o), 40 * o, Color.WHITE, HORIZONTAL_ALIGNMENT_LEFT)
			_golgeli(q.yazi, Rect2(alt + Vector2(50, 68) * o, Vector2(530, 44) * o), 27 * o, KREM, HORIZONTAL_ALIGNMENT_LEFT)
			_dugme("guclendir", "Güçlendir", q.dugme[1], Rect2(alt + Vector2(590, 20) * o, Vector2(364, 92) * o), "mavi")
			_dugme("karistir", "Karıştır", q.dugme[0], is_, "yesil" if q.dugme[0].acik else "gri")
		"pisiyor":
			var kalan := maxf(0.0, float(q.sure) - p.koy.simdi())
			var oran := clampf(1.0 - kalan / maxf(1.0, float(v.toplam)), 0.0, 1.0)
			_cikan(orta, int(v.sonuc), oran)
			_golgeli(q.ad, Rect2(alt + Vector2(50, 0) * o, Vector2(600, 50) * o), 34 * o, Color.WHITE, HORIZONTAL_ALIGNMENT_LEFT)
			d._cubuk(p, Rect2(alt + Vector2(50, 60) * o, Vector2(860, 56) * o), oran, Tuval.sure_yaz(kalan), o)
			_dugme("hemen", "Hemen", q.dugme[0], is_)
		"al":
			_cikan(orta, int(v.sonuc), 1.0)
			_golgeli(q.ad, Rect2(alt + Vector2(50, 36) * o, Vector2(860, 60) * o), 42 * o, Color.WHITE, HORIZONTAL_ALIGNMENT_LEFT)
			_dugme("al", "Birliği al", q.dugme[0], is_, "yesil" if q.dugme[0].acik else "gri")
		_:
			if v.durum != "sec":
				p.sigdir("parcalar/kilit", Rect2(orta.get_center() - Vector2(52, 90) * o, Vector2(104, 126) * o))
			_dugme("karistir", "Karıştır", {"bedel": []}, is_, "gri")


## PopupSoulMixer/switchEnabledElements: ruh yokken duman yok; biri seçilince %70 görünür ve 0,75 boy, ikisi de seçilince tam boy.
func _dumanla(dip: Vector2, b: float, ruh: int) -> void:
	var hedef := [Vector2.ZERO, Vector2(0.7, 0.75), Vector2(0.7, 1.0)][clampi(ruh, 0, 2)] as Vector2 # (görünürlük, boy)
	if hedef != _duman_hedef:
		_duman_ilk = _duman_simdi
		_duman_hedef = hedef
		_duman_an = d._saat
	var g := clampf((d._saat - _duman_an) / 0.3, 0.0, 1.0)
	_duman_simdi = _duman_ilk.lerp(_duman_hedef, 1.0 - (1.0 - g) * (1.0 - g))
	b *= _duman_simdi.y
	var t := p.resim("ruh/duman")
	if t and _duman_simdi.x > 0.01:
		var i := int(d._saat * 24.0) % 28
		p.draw_texture_rect_region(t, Rect2(dip - Vector2(140, 290) * b, DUMAN * b), Rect2(Vector2(i % 7, i / 7) * DUMAN, DUMAN), Color(1, 1, 1, _duman_simdi.x))


func _mavi(ad: String, yazi: String, k: Rect2, f: Callable) -> void:
	d._yesil(p, ad, yazi, k, false, true)
	p.alanlar.append([k.grow(4.0), f, ad])


func _yardim_ac(acik: bool) -> void:
	yardim = acik
	p.tazele()


## PopupSoulMixer/openPopupHelp: dört adım, oyunun yardım resimleriyle.
func _yardim(r: Rect2, o: float) -> void:
	p.draw_rect(r.grow(-9 * o), Color(0.08, 0.02, 0.12, 0.72))
	for i in 4:
		var y := r.position.y + (76 + i * 138) * o
		var k := Rect2(r.position.x + 150 * o, y, 250 * o, 124 * o)
		if i == 0:
			for j in 2:
				p.sigdir("siluet/%d" % GOLGELER[j], Rect2(k.position.x + j * 125 * o, y, 125 * o, 124 * o))
		else:
			var t := p.resim(YARDIM[i][1])
			if t:
				var b: Rect2 = YARDIM[i][2]
				var s := b.size * minf(k.size.x / b.size.x, k.size.y / b.size.y)
				var ic := Rect2(k.get_center() - s / 2.0, s)
				p.draw_texture_rect_region(t, ic.grow(-5 * o), b)
				p.zemin("parcalar/altin_cerceve", ic, Vector4(40, 40, 40, 40), o * 0.45)
		_golgeli("%d" % (i + 1), Rect2(r.position.x + 70 * o, y, 70 * o, 124 * o), 54 * o, MOR)
		_golgeli(YARDIM[i][0], Rect2(r.position.x + 440 * o, y, 830 * o, 124 * o), 36 * o, KREM, HORIZONTAL_ALIGNMENT_LEFT)
	var b2 := Rect2(r.get_center().x - 130 * o, r.end.y - 126 * o, 260 * o, 88 * o)
	d._yesil(p, "anladim", "Anladım", b2)
	p.alanlar.append([b2.grow(8 * o), _yardim_ac.bind(false), "anladim"])


## Kazana giren birlik; boşsa koyu gölge. Dokununca geri çıkar.
func _ruh(k: Rect2, i: int, u: Array, o: float) -> void:
	var yazi := Rect2(k.position.x - 40 * o, k.end.y + 2 * o, k.size.x + 80 * o, 44 * o)
	if u.is_empty():
		p.sigdir("siluet/%d" % GOLGELER[i], k, Color(1, 1, 1, 0.85 + 0.15 * sin(d._saat * 2.5)))
		if not p._liste.is_empty():
			_golgeli("Aşağıdan seç", yazi, 30 * o, MOR)
		return
	var ad := "ruh%d" % i
	p.sigdir("parlak/%d" % int(u[0]), d._esne(ad, k))
	_golgeli(u[1], yazi, 30 * o)
	if p.veri.durum in ["sec", "hazir", "kilitli"]:
		p.sigdir("kapat", Rect2(k.end.x - 52 * o, k.position.y + 6 * o, 56 * o, 56 * o))
		p.alanlar.append([k, _cikar.bind(i), ad])


func _cikan(k: Rect2, no: int, belirgin: float) -> void:
	d._isin(p, k.get_center(), k.size.x * 0.75, k.grow(k.size.x * 0.2), Color(1, 1, 1, 0.35 * belirgin))
	p.sigdir("parlak/%d" % no, k)
	if belirgin < 1.0: # onUpdateMixingBar: bekleyen ruh siyaha boyanır, süre doldukça (tintAmount = 1 - geçen pay) rengi açılır
		p.sigdir("siluet/%d" % no, k, Color(1, 1, 1, 1.0 - belirgin))


func _aday(c: CanvasItem, r: Rect2, u: Array, alan: Array) -> void:
	var o := r.size.x / 116.0
	var ad := "a%d" % int(u[0])
	r = d._esne(ad, r)
	var s := StyleBoxFlat.new()
	var icinde: bool = p.veri.icinde.any(func(x: Array) -> bool: return int(x[0]) == int(u[0]))
	s.bg_color = Color(0.99, 0.87, 0.6, 0.95) if icinde else Color(0.16, 0.06, 0.22, 0.72)
	s.border_color = Color(1.0, 0.97, 0.88) if icinde else Color(0.8, 0.68, 0.95, 0.75)
	s.set_border_width_all(maxi(1, roundi(2 * o)))
	s.set_corner_radius_all(roundi(12 * o))
	c.draw_style_box(s, r)
	p.sigdir("asil/%d" % int(u[0]), r.grow(-9 * o), Color(0.5, 0.5, 0.5) if u[3] else Color.WHITE, c)
	if u[3]:
		p.sigdir("parcalar/kilit", Rect2(r.get_center() - Vector2(24, 30) * o, Vector2(48, 60) * o), Color.WHITE, c)
	if int(u[2]) > 1:
		var k := Rect2(r.end - Vector2(58, 40) * o, Vector2(50, 36) * o)
		p.yaz("x%d" % int(u[2]), Rect2(k.position + Vector2(0, 2 * o), k.size), 25 * o, Color(0.05, 0.0, 0.08), HORIZONTAL_ALIGNMENT_RIGHT, 1, c)
		p.yaz("x%d" % int(u[2]), k, 25 * o, Color.WHITE, HORIZONTAL_ALIGNMENT_RIGHT, 1, c)
	alan.append([r, _kilitli if u[3] else _sok.bind(int(u[0])), ad])


func _kilitli() -> void:
	p.koy.arayuz.bildir("Bu ejderha 20. seviyede karışır.", 2.5)


func _yapi() -> Yapi:
	for y: Yapi in p.koy.yapilar:
		if not p.veri.yer.is_empty() and y.tx == int(p.veri.yer[0]) and y.ty == int(p.veri.yer[1]):
			return y
	return null


## Seçilen birlik kazana yürümüş gibi girer (PopupSoulMixer/onUnitSelected -> IsoBuilding/PushUnit).
func _sok(no: int) -> void:
	var y := _yapi()
	var aday: Array = p.koy.figurler.filter(func(f: Figur) -> bool: return f is Birlik and f.taraf == 0 and not f.oldu and f.no == no)
	if p._bekliyor or y == null or aday.is_empty():
		return
	p.koy.iceri_gir(aday[0], y)
	_bekle()


func _cikar(i: int) -> void:
	var y := _yapi()
	if p._bekliyor or y == null:
		return
	var n := y.icinde.size()
	p.koy.disari_cikar(y, i)
	if y.icinde.size() == n:
		p.koy.arayuz.bildir("Kazanın yanında boş yer yok.", 2.5)
		return
	_bekle()


func _bekle() -> void:
	p._bekliyor = true
	await p.koy.sunucu.uygulandi
	p._bekliyor = false
	if p.visible and p._ad == "kazan" and p.tur == "kartlar":
		p.sunucudan("kazan", p._deger.slice(0, 2)) # güçlendirme yeni birlikle sıfırlanır (onUnitChooseConfirmed)


# --- büyü kitabı

func _acik_buyu() -> Dictionary:
	var ilk := {}
	for u: Dictionary in p._liste:
		if int(u.no) == _buyu:
			return u
		if ilk.is_empty() and u.durum == "acik":
			ilk = u
	return p._liste[0] if ilk.is_empty() else ilk


func _kitap(r: Rect2, o: float) -> void:
	p.yaz(p.veri.baslik, Rect2(r.position + Vector2(100, 44) * o, Vector2(520, 72) * o), 48 * o)
	var u := _acik_buyu()
	var x := 718.0
	var en := 490.0
	p.sigdir(u.buyuk, Rect2(r.position + Vector2(x, 54) * o, Vector2(en, 286) * o), Color(0.62, 0.6, 0.58) if u.durum == "kilitli" else Color.WHITE)
	if u.durum == "kilitli":
		p.sigdir("parcalar/kilit", Rect2(r.position + Vector2(x + en / 2.0 - 42, 146) * o, Vector2(84, 102) * o))
	p.yaz(u.ad, Rect2(r.position + Vector2(x, 346) * o, Vector2(en, 54) * o), 40 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
	p.yaz(u.yazi, Rect2(r.position + Vector2(x, 400) * o, Vector2(en, 72) * o), 24 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT, 3)
	p.yaz("Bedeli %d mana" % int(u.mana), Rect2(r.position + Vector2(x, 476) * o, Vector2(en, 38) * o), 27 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
	if u.durum == "acik":
		for i in 2:
			_dugme("ogren%d" % i, "Öğren", u.dugme[i], Rect2(r.position + Vector2(x + i * 282 - 6, 514) * o, Vector2(274 if i == 0 else 218, 70) * o))
	else:
		p.yaz("%d. seviyede açılır" % int(u.seviye) if u.durum == "kilitli" else "Bu büyüyü biliyorsun", Rect2(r.position + Vector2(x, 520) * o, Vector2(en, 42) * o), 29 * o,
			Tuval.KIRMIZI if u.durum == "kilitli" else Color(0.1, 0.45, 0.05), HORIZONTAL_ALIGNMENT_LEFT)
	p.draw_rect(Rect2(r.position + Vector2(x, 592) * o, Vector2(en, 2) * o), Color(0.29, 0.15, 0.05, 0.3))
	p.yaz(p.veri.metin, Rect2(r.position + Vector2(x, 598) * o, Vector2(en, 38) * o), 25 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
	for i in 2: # asıl iş büyü öğrenmekse mana düğmesi ikinci derecedir
		_dugme("mana%d" % i, "", p.veri.hepsi[i], Rect2(r.position + Vector2(x + i * 282 - 6, 638) * o, Vector2(274 if i == 0 else 218, 70) * o), "mavi" if u.durum == "acik" else "yesil")


func _satir(c: CanvasItem, r: Rect2, u: Dictionary, alan: Array) -> void:
	var o := r.size.x / 546.0
	var ad := "b%d" % int(u.no)
	r = d._esne(ad, r)
	if u == _acik_buyu():
		var s := StyleBoxFlat.new()
		s.bg_color = Color(0.93, 0.76, 0.42, 0.55)
		s.set_corner_radius_all(roundi(12 * o))
		c.draw_style_box(s, r)
	p.sigdir(u.resim, Rect2(r.position + Vector2(8, 7) * o, Vector2(98, 98) * o), Color(0.7, 0.68, 0.66) if u.durum == "kilitli" else Color.WHITE, c)
	p.yaz(u.ad, Rect2(r.position + Vector2(126, 12) * o, Vector2(350, 48) * o), 31 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT, 1, c)
	p.yaz({"bilinen": "Biliyorsun", "acik": "Öğrenebilirsin"}.get(u.durum, "Seviye %d" % int(u.seviye)), Rect2(r.position + Vector2(126, 60) * o, Vector2(350, 36) * o), 24 * o,
		Color(0.62, 0.36, 0.1) if u.durum == "kilitli" else Color(0.1, 0.45, 0.05), HORIZONTAL_ALIGNMENT_LEFT, 1, c)
	if u.durum == "bilinen":
		p.sigdir("parcalar/tik", Rect2(r.position + Vector2(480, 26) * o, Vector2(54, 60) * o), Color.WHITE, c)
	elif u.durum == "kilitli":
		p.sigdir("parcalar/kilit", Rect2(r.position + Vector2(490, 32) * o, Vector2(38, 48) * o), Color.WHITE, c)
	alan.append([r, _buyu_sec.bind(int(u.no)), ad])


func _buyu_sec(no: int) -> void:
	_buyu = no
	p.tazele()


# --- seviye atlama (PopupLevelUp)

func _seviye(r: Rect2, o: float) -> void:
	var v: Dictionary = p.veri
	var birlik := mini(6, ceili(float(v.seviye) / 10.0)) # PopupLevelUp$/preloadUnits: her on seviyede bir değişir
	var yapi: Array = v.yapi
	var x := r.get_center().x
	var y := r.position.y + (58 if not yapi.is_empty() else 92) * o
	p.draw_texture_rect(KoyUstu._golge, Rect2(x - 420 * o, y + 190 * o, 840 * o, 320 * o), false, Color(1, 1, 1, 0.55)) # yazılar açık manzarada seçilsin
	d._isin(p, Vector2(x, y + 125 * o), 430 * o, r.grow(-10 * o), Color(1, 1, 1, 0.6))
	p.sigdir("v/seviye-unit_left_%d.png" % birlik, Rect2(r.position + Vector2(60, 220) * o, Vector2(330, 500) * o))
	p.sigdir("v/seviye-unit_right_%d.png" % birlik, Rect2(r.end - Vector2(390, 564) * o, Vector2(330, 500) * o))
	var s := 250.0 * o * (1.0 + 0.03 * sin(d._saat * 3.0))
	p.sigdir("seviye", Rect2(x - s / 2.0, y + 125 * o - s / 2.0, s, s))
	p.yaz(str(int(v.seviye)), Rect2(x - 80 * o, y + 76 * o, 160 * o, 110 * o), 84 * o)
	_golgeli("Yeni unvanın", Rect2(x - 260 * o, y + 252 * o, 520 * o, 38 * o), 29 * o, Color(1.0, 0.95, 0.62))
	_golgeli(v.unvan, Rect2(x - 260 * o, y + 286 * o, 520 * o, 64 * o), 50 * o, Color.WHITE)
	var odul := "+" + Arayuz.binlik(int(v.odul[1]))
	var en := p.yazi.get_string_size(odul, HORIZONTAL_ALIGNMENT_LEFT, -1, roundi(42 * o)).x
	p.sigdir(v.odul[0], Rect2(x - (en + 88 * o) / 2.0, y + 360 * o, 76 * o, 56 * o))
	if int(v.get("mana", 0)) > 0: # START_LEVEL_MANA_REWARD: asıl ödülün yanında
		p.sigdir("m", Rect2(x + (en + 88 * o) / 2.0 + 30 * o, y + 362 * o, 50 * o, 52 * o))
		_golgeli("+%d" % int(v.mana), Rect2(x + (en + 88 * o) / 2.0 + 88 * o, y + 358 * o, 90 * o, 58 * o), 42 * o, Color.WHITE, HORIZONTAL_ALIGNMENT_LEFT)
	_golgeli(odul, Rect2(x - (en + 88 * o) / 2.0 + 88 * o, y + 358 * o, en + 4.0, 58 * o), 42 * o, Color.WHITE)
	if not yapi.is_empty(): # _addUnlockedBuildings: en çok dördü
		var n := mini(4, yapi.size())
		_golgeli("Dükkâna %d yeni yapı geldi" % yapi.size(), Rect2(x - 260 * o, y + 424 * o, 520 * o, 36 * o), 27 * o, Color(1.0, 0.95, 0.62))
		for i in n:
			var k := Rect2(x + (i - n / 2.0) * 124 * o + 4 * o, y + 464 * o, 116 * o, 116 * o)
			var z := StyleBoxFlat.new()
			z.bg_color = Color(1.0, 0.98, 0.88, 0.75)
			z.set_corner_radius_all(roundi(14 * o))
			p.draw_style_box(z, k)
			p.sigdir("asil/%d" % int(yapi[i][0]), k.grow(-8 * o))
	var b := Rect2(x - 160 * o, r.end.y - 128 * o, 320 * o, 92 * o)
	d._yesil(p, "al", "Ödülü al", b)
	p.alanlar.append([b.grow(8 * o), _odulu_al.bind(Vector2(x, y + 388 * o)), "al"])


## Ödül pencere açılırken yazılmıştır (PopupLevelUp/<kurucu> adjustStatByType); düğme istemcideki gibi gösterir ve kapatır.
func _odulu_al(yer: Vector2) -> void:
	p.koy.arayuz.ucan(p.veri.odul[0], yer, int(p.veri.odul[1]))
	await p.get_tree().create_timer(0.18).timeout
	p.kapat()
