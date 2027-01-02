class_name DukkanRafi
extends RefCounted
## Dükkânın son düzeni (docs/gorev/DUKKAN_ISTEGI.md): tente, ahşap bölüm düğmeleri, iki raf ve yapının yanında açılan bilgi kartı.
## Tente, raf, fiyat etiketi ve kart zemini burada sade çizilir (sahibinin izni); yapı, asker, simge, tomar ve düğmeler oyunundur.
## Ölçüler örnek resmin 1600 x 1000 birimindedir.

const BOY := Vector2(1500, 972)
const KOSE := Vector2(50, 2) # örnek resimde pencerenin başladığı yer
const LISTE := Rect2(118, 232, 1364, 722)
const SATIR := 337.0
const RAF_Y := 271.0 # satırda tahtanın üstü
const RAF_BOY := 55.0
const ILK_X := 168.0 # satırda ürünlerin başladığı yer (solunda ailenin adı)
const KART_EN := 590.0
const BEYAZ := Color(1.0, 0.95, 0.82)
const SARI := Color(1.0, 0.87, 0.3)
const SONUK := Color(0.42, 0.38, 0.36)

var p: Pencere
var urunler := {} # no -> ürün
var secili := 0
var kart: Kart
var _o := 1.0
var _yer := {} # no -> yapının ekrandaki yeri
static var _isik: GradientTexture2D
static var _golge: GradientTexture2D


func _init(pencere: Pencere) -> void:
	p = pencere
	kart = Kart.new()
	kart.raf = self
	kart.visible = false
	kart.mouse_filter = Control.MOUSE_FILTER_IGNORE
	p.add_child(kart)
	if _isik == null:
		_isik = _yuvarlak([Color(1, 0.86, 0.42, 0.95), Color(1, 0.75, 0.3, 0.45), Color(1, 0.7, 0.25, 0.0)], [0.0, 0.5, 1.0])
		_golge = _yuvarlak([Color(0.72, 0.42, 0.18, 0.55), Color(0.35, 0.16, 0.05, 0.25), Color(0.12, 0.05, 0.01, 0.72)], [0.0, 0.5, 1.0])


static func _yuvarlak(renkler: Array, yerler: Array) -> GradientTexture2D:
	var g := Gradient.new()
	g.colors = PackedColorArray(renkler)
	g.offsets = PackedFloat32Array(yerler)
	var t := GradientTexture2D.new()
	t.gradient = g
	t.fill = GradientTexture2D.FILL_RADIAL
	t.fill_from = Vector2(0.5, 0.5)
	t.fill_to = Vector2(1.0, 0.5)
	t.width = 256
	t.height = 256
	return t


static func kutu(c: CanvasItem, r: Rect2, renk: Color, yuvar: float, kenar := 0.0, kenar_renk := Color.BLACK, golge := 0.0) -> void:
	var s := StyleBoxFlat.new()
	s.bg_color = renk
	s.set_corner_radius_all(roundi(yuvar))
	if kenar > 0.0:
		s.set_border_width_all(maxi(1, roundi(kenar)))
		s.border_color = kenar_renk
	if golge > 0.0:
		s.shadow_color = Color(0, 0, 0, 0.45)
		s.shadow_size = roundi(golge)
		s.shadow_offset = Vector2(0, golge * 0.4)
	c.draw_style_box(s, r)


static func _gecis(c: CanvasItem, r: Rect2, ust: Color, alt: Color) -> void:
	c.draw_polygon(PackedVector2Array([r.position, Vector2(r.end.x, r.position.y), r.end, Vector2(r.position.x, r.end.y)]), PackedColorArray([ust, ust, alt, alt]))


func cerceve(ic: Rect2) -> Rect2:
	_o = minf(ic.size.x / BOY.x, ic.size.y / BOY.y)
	return Rect2(ic.position + Vector2((ic.size.x - BOY.x * _o) / 2.0, 0), BOY * _o)


func _r(r: Rect2, x: float, y: float, en: float, boy: float) -> Rect2:
	return Rect2(r.position + (Vector2(x, y) - KOSE) * _o, Vector2(en, boy) * _o)


func liste_alani(r: Rect2) -> Rect2:
	return _r(r, LISTE.position.x, LISTE.position.y, LISTE.size.x, LISTE.size.y)


func kart_olcusu(_r_: Rect2) -> Array:
	return [1, Vector2(LISTE.size.x, SATIR) * _o, Vector2(LISTE.size.x, SATIR) * _o]


func raflari_kur() -> Array: # Pencere._suz
	urunler.clear()
	for u: Dictionary in p.veri.urun:
		urunler[int(u.no)] = u
	kapat()
	return p.veri.kategori[p.kategori].raf


func acik() -> bool:
	return secili > 0


func sec(no: int) -> void:
	secili = no
	kart.ac(urunler[no], _yer[no])
	p.tazele()


func kapat() -> void:
	if secili > 0:
		secili = 0
		p.tazele()
	kart.visible = false


# --- pencere

func ciz(r: Rect2) -> void:
	var o := _o
	var d := p.duzen
	var govde := _r(r, 97, 100, 1406, 866)
	kutu(p, govde, Color8(0x6b, 0x38, 0x16), 22 * o, 7 * o, Color8(0x8d, 0x52, 0x26), 26 * o)
	var ic := _r(r, 112, 110, 1376, 842)
	var en := 81.0 * o
	var i := 0
	while i * en < ic.size.x: # duvarın tahtaları
		var t := Rect2(ic.position + Vector2(i * en, 0), Vector2(minf(en, ic.size.x - i * en), ic.size.y))
		p.draw_rect(t, Color8(0x96, 0x55, 0x27).lightened(0.03 * float(i * 7 % 4)))
		for j in 3:
			var x := t.position.x + en * (0.2 + 0.27 * j + 0.03 * (i * 5 % 3))
			if x < ic.end.x:
				p.draw_rect(Rect2(x, t.position.y, maxf(1.0, 1.5 * o), t.size.y), Color(0.3, 0.13, 0.03, 0.1))
		p.draw_rect(Rect2(t.position, Vector2(maxf(1.0, 3 * o), t.size.y)), Color(0.22, 0.09, 0.02, 0.55))
		p.draw_rect(Rect2(t.position + Vector2(3 * o, 0), Vector2(maxf(1.0, 2 * o), t.size.y)), Color(1, 0.8, 0.5, 0.1))
		i += 1
	p.draw_texture_rect(_golge, ic, false)
	kutu(p, ic, Color(0, 0, 0, 0), 12 * o, 3 * o, Color8(0xe0, 0xa0, 0x58))
	_tente(r, o)
	var t := _r(r, 503, 2, 587, 122)
	p.zemin("parcalar/tomar", t, Vector4(110, 60, 110, 60), t.size.y / 161.0)
	p.yaz("Dükkân", Rect2(t.position + Vector2(100, 20) * o, Vector2(387, 72) * o), 50 * o)
	var k := _r(r, 1458, 14, 78, 80)
	p.sigdir("kapat", d._esne("kapat", k))
	p.alanlar.append([k.grow(8 * o), p.kapat, "kapat"])
	if p.veri.is_empty():
		p.yaz("Açılıyor…", ic, 36 * o, BEYAZ)
		return
	for n in p.veri.kategori.size():
		var kat: Dictionary = p.veri.kategori[n]
		var bu: bool = n == p.kategori
		var ad := "kat%d" % n
		var s := d._esne(ad, _r(r, 133 + 225.0 * n, 148, 212, 80 if bu else 74))
		if bu: # seçili düğme ışıklı
			kutu(p, s.grow_individual(3 * o, 2 * o, 0, 1 * o), Color(1.0, 0.8, 0.3, 0.55), 14 * o)
			p.draw_texture_rect(_isik, s.grow_individual(40 * o, 30 * o, 40 * o, 30 * o), false)
		p.zemin("parcalar/ahsap", s, Vector4(40, 40, 40, 44), o * 0.6)
		if bu:
			_gecis(p, s.grow_individual(-15 * o, -14 * o, -19 * o, -21 * o), Color(1.0, 0.62, 0.16, 0.9), Color(0.86, 0.3, 0.02, 0.85))
		var bos: bool = int(kat.simge) == 0 # bu halka satılan ürünü yok
		if not bos:
			p.sigdir("asil/%d" % int(kat.simge), Rect2(s.position + Vector2(10, 7) * o, Vector2(70, 56) * o))
		p.yaz(kat.ad, Rect2(s.position + Vector2(20 if bos else 84, 8) * o, Vector2(172 if bos else 116, 52) * o), 26 * o, Color.WHITE if bu else BEYAZ)
		p.alanlar.append([s, p._kategori_sec.bind(n), ad])
	if p._en_cok() > 4.0: # kaydırma yeri: daha raf var
		var yol := _r(r, 1484, 250, 6, 690)
		var oran := p._ic.size.y / (p._en_cok() + p._ic.size.y)
		kutu(p, yol, Color(0.2, 0.08, 0.02, 0.5), 3 * o)
		kutu(p, Rect2(yol.position + Vector2(0, (yol.size.y * (1.0 - oran)) * p._kay / p._en_cok()), Vector2(yol.size.x, yol.size.y * oran)), Color8(0xe0, 0xa0, 0x58), 3 * o)


func _tente(r: Rect2, o: float) -> void:
	var t := _r(r, 62, 20, 1476, 78)
	var n := 18
	var en := t.size.x / n
	for golge: bool in [true, false]:
		for i in n:
			var x := t.position.x + i * en
			var s := PackedVector2Array([Vector2(x, t.position.y), Vector2(x + en, t.position.y), Vector2(x + en, t.end.y)])
			var ust := Color8(0xd8, 0x32, 0x28) if i % 2 == 0 else Color8(0xff, 0xf6, 0xe2)
			var alt := Color8(0xa8, 0x1c, 0x17) if i % 2 == 0 else Color8(0xe0, 0xcf, 0xae)
			var renk := PackedColorArray([ust.lightened(0.12), ust.lightened(0.12), ust])
			for a in range(1, 12):
				s.append(Vector2(x + en / 2.0, t.end.y) + Vector2(cos(PI * a / 12.0), sin(PI * a / 12.0)) * Vector2(en / 2.0, 40 * o))
				renk.append(ust.lerp(alt, sin(PI * a / 12.0)))
			s.append(Vector2(x, t.end.y))
			renk.append(ust)
			if golge:
				for j in s.size():
					s[j] += Vector2(0, 9 * o)
					renk[j] = Color(0.1, 0.03, 0.0, 0.4)
			p.draw_polygon(s, renk)
	p.draw_rect(Rect2(t.position, Vector2(t.size.x, 5 * o)), Color(1, 1, 1, 0.22))


# --- raf

func raf_ciz(c: CanvasItem, r: Rect2, raf: Dictionary, alan: Array) -> void:
	var o := _o
	var sonuk := secili > 0
	var tahta := Rect2(r.position + Vector2(8, RAF_Y) * o, Vector2(r.size.x - 16 * o, RAF_BOY * o))
	_gecis(c, Rect2(tahta.position + Vector2(0, tahta.size.y), Vector2(tahta.size.x, 16 * o)), Color(0.1, 0.03, 0.0, 0.5), Color(0.1, 0.03, 0.0, 0.0))
	_gecis(c, Rect2(tahta.position, Vector2(tahta.size.x, 14 * o)), Color8(0xe2, 0x9c, 0x58), Color8(0xc2, 0x7a, 0x3c))
	_gecis(c, Rect2(tahta.position + Vector2(0, 14 * o), tahta.size - Vector2(0, 14 * o)), Color8(0xa8, 0x62, 0x2e), Color8(0x74, 0x3d, 0x18))
	c.draw_rect(Rect2(tahta.position, Vector2(tahta.size.x, maxf(1.0, 2 * o))), Color(1, 0.88, 0.65, 0.6))
	if raf.ozel: # özel raf altın kenarlı
		for y: float in [0.0, RAF_BOY - 6.0]:
			_gecis(c, Rect2(tahta.position + Vector2(0, y * o), Vector2(tahta.size.x, 6 * o)), Color8(0xff, 0xe0, 0x7a), Color8(0xc8, 0x86, 0x1c))
	var yazi_ := Color(1, 1, 1, 0.45) if sonuk else Color.WHITE
	var iki: bool = p.yazi.get_string_size(raf.ad, HORIZONTAL_ALIGNMENT_LEFT, -1, roundi(28 * o)).x > 138 * o
	p.yaz(raf.ad, Rect2(r.position + Vector2(8, 66 if iki else 126) * o, Vector2(138, 100 if iki else 40) * o), 28 * o, (SARI if raf.ozel else BEYAZ) * yazi_, HORIZONTAL_ALIGNMENT_CENTER, 2 if iki else 1, c)
	p.yaz(raf.alt, Rect2(r.position + Vector2(8, 164 if iki else 158) * o, Vector2(138, 32) * o), 22 * o, Color(1, 0.9, 0.72, 0.85) * yazi_, HORIZONTAL_ALIGNMENT_CENTER, 1, c)
	var n := maxi(3 if raf.ozel else 4, raf.urun.size())
	var en := (LISTE.size.x - ILK_X - 34.0) / n
	for yalniz_yapi: bool in [true, false]: # önce bütün yapılar: komşusunun köşesi askerin üstüne binmesin
		for i in raf.urun.size():
			_urun(c, Rect2(r.position + Vector2(ILK_X + i * en, 0) * o, Vector2(en, SATIR) * o), urunler[int(raf.urun[i][0])], raf.urun[i], raf.ozel, alan, yalniz_yapi)


func _urun(c: CanvasItem, r: Rect2, u: Dictionary, sira: Array, ozel: bool, alan: Array, yalniz_yapi: bool) -> void:
	var o := _o
	var no := int(u.no)
	var bu := no == secili
	var ad := "u%d" % no
	var renk := Color.WHITE if secili == 0 or bu else SONUK
	var kilitli: bool = u.kilit or u.engel != ""
	var asker: int = int(u.kart.asker) if u.kart != null and u.tip == "b" else 0
	var e := p.duzen._esne(ad, r)
	var b := e.size.x / r.size.x # esneyince tabanı rafta kalır
	var taban := r.position.y + (RAF_Y + 7.0) * o
	var en := r.size.x
	var yapi_renk := renk * Color(0.5, 0.47, 0.45) if kilitli and not bu else renk
	yapi_renk.a = 1.0
	if yalniz_yapi:
		# Yapılar eşkenar dörtgendir, köşeleri boştur: komşusunun boş köşesine taşarak büyür. Asker önünde durduğu için özel ocakta yer bırakılır.
		var pay := 0.86 if ozel and asker else 1.34 if en < 210.0 * o else 1.2
		var tasan := en * maxf(0.0, pay - 1.0) / 2.0
		var yapi := Rect2(e.position.x - tasan * b, taban - 262 * o * b, en * pay * b, 262 * o * b)
		var isik := Rect2(Vector2(yapi.get_center().x, taban - 105 * o) - Vector2(190, 170) * o, Vector2(380, 340) * o)
		c.draw_texture_rect(_isik, isik, false, Color(1, 1, 1, 0.95 if bu else 0.0 if secili else 0.28))
		var boy := _dur(c, "asil/%d" % no, yapi, yapi_renk)
		if u.kilit:
			p.sigdir("parcalar/kilit", Rect2(Vector2(yapi.get_center().x - 26 * o, taban - boy / 2.0 - 32 * o), Vector2(52, 64) * o), renk, c)
		return
	_yer[no] = Rect2(r.position + p._ic.position + Vector2(0, 26 * o), Vector2(en, (RAF_Y + RAF_BOY - 26) * o))
	if asker:
		var a := Vector2(0.42, 180) if ozel else Vector2(0.3, 118) # özel ocakta asıl merak edilen askeridir: büyük ve önde
		_dur(c, "asil/%d" % asker, Rect2(e.end.x - en * (a.x + 0.01) * b, taban - (a.y - 4) * o * b, en * a.x * b, a.y * o * b), yapi_renk)
	# rafın önü: seviye ve fiyat
	var fiyat := Arayuz.binlik(int(u.bedel))
	var fw := p.yazi.get_string_size(fiyat, HORIZONTAL_ALIGNMENT_LEFT, -1, roundi(24 * o)).x + 72 * o
	var on := r.position.y + (RAF_Y + 6) * o
	var sen := en - fw - 14 * o
	var soz: String = sira[1]
	if en < 210.0 * o: # altı seviyeli trol kışlası
		soz = soz.replace("Seviye ", "") # yalnız sayısı sığar
	var soz_renk := SARI if bu else Color(1.0, 0.95, 0.82, 0.5 if secili else 1.0)
	if sira[2] != "": # adı ve altında nasıl dövüştüğü
		p.yaz(soz, Rect2(r.position.x + 6 * o, on - 5 * o, sen, 34 * o), 27 * o, soz_renk, HORIZONTAL_ALIGNMENT_CENTER, 1, c)
		p.yaz(sira[2], Rect2(r.position.x + 6 * o, on + 21 * o, sen, 29 * o), 22 * o, soz_renk * Color(1, 0.93, 0.8, 0.85), HORIZONTAL_ALIGNMENT_CENTER, 1, c)
		soz = ""
	var uzun: bool = en >= 210.0 * o and p.yazi.get_string_size(soz, HORIZONTAL_ALIGNMENT_LEFT, -1, roundi(25 * o)).x > sen * 1.3
	p.yaz(soz, Rect2(r.position.x + 6 * o, on - 5 * o if uzun else on + 2 * o, sen, (56 if uzun else 44) * o), (20 if uzun else 25) * o, soz_renk, HORIZONTAL_ALIGNMENT_CENTER, 2 if uzun else 1, c)
	var t := Rect2(r.end.x - fw - 2 * o, on + 2 * o, fw, 44 * o)
	_etiket(c, t, (Color8(0xff, 0xd9, 0x3c) if bu else Color8(0xff, 0xf4, 0xd8)) * renk)
	p.sigdir(u.tur, Rect2(t.position + Vector2(20, 8) * o, Vector2(36, 28) * o), renk, c)
	var yeter: bool = p.koy.yeter(int(u.bedel), u.tur)
	p.yaz(fiyat, Rect2(t.position + Vector2(58, 2) * o, t.size - Vector2(64, 6) * o), 24 * o, Tuval.KAHVE if yeter else Tuval.KIRMIZI, HORIZONTAL_ALIGNMENT_CENTER, 1, c)
	alan.append([Rect2(r.position + Vector2(0, 26 * o), Vector2(en, (RAF_Y + RAF_BOY - 26) * o)), sec.bind(no), ad])


## Sol ucu sivri fiyat etiketi.
func _etiket(c: CanvasItem, t: Rect2, renk: Color) -> void:
	renk.a = 1.0
	var u := 16 * _o
	for k: Array in [[Vector2(0, 3 * _o), Color(0.1, 0.03, 0.0, 0.5)], [Vector2.ZERO, renk]]:
		var q: PackedVector2Array = [Vector2(t.position.x, t.get_center().y), t.position + Vector2(u, 0)]
		for a: Array in [[Vector2(t.end.x - 8 * _o, t.position.y + 8 * _o), -PI / 2.0], [Vector2(t.end.x - 8 * _o, t.end.y - 8 * _o), 0.0]]:
			for i in 5:
				q.append(a[0] + Vector2.from_angle(a[1] + PI / 8.0 * i) * 8 * _o)
		q.append(Vector2(t.position.x + u, t.end.y))
		for i in q.size():
			q[i] += k[0]
		c.draw_colored_polygon(q, k[1])


## Resmi oranını bozmadan sığdırır, altı kutunun altına basar. Çizilen boyu döner.
func _dur(c: CanvasItem, ad: String, r: Rect2, renk: Color) -> float:
	var t := p.resim(ad)
	if t == null:
		return 0.0
	var b := Vector2(t.get_size())
	b *= minf(r.size.x / b.x, r.size.y / b.y)
	c.draw_texture_rect(t, Rect2(r.get_center().x - b.x / 2.0, r.end.y - b.y, b.x, b.y), false, renk)
	return b.y


# --- bilgi kartı

class Kart extends Control:
	var raf: DukkanRafi
	var u: Dictionary
	var r: Rect2
	var al := Rect2() # "Al" düğmesi; alınamıyorsa boş
	var _uc: Vector2 # okun ucu
	var _solda := false # kart yapının solunda
	var _asker: Figur
	var _an := 1.0
	var _saat := 0.0

	func ac(urun: Dictionary, yapi: Rect2) -> void:
		u = urun
		var o := raf._o
		var boy := (412.0 + (40.0 if u.kart != null and u.kart.aciklama != "" else 0.0)) * o
		var en := KART_EN * o
		var s := raf.p.size
		var ok := 26.0 * o
		_solda = s.x - yapi.end.x < yapi.position.x # geniş olan yana
		var x := yapi.position.x - ok - en if _solda else yapi.end.x + ok
		x = clampf(x, 6 * o, s.x - en - 6 * o)
		var ic := raf.cerceve(Rect2(raf.p.duzen_alani()))
		var y := clampf(yapi.get_center().y - boy * 0.5, ic.position.y + 236 * o, ic.end.y - boy - 14 * o)
		r = Rect2(x, y, en, boy)
		_uc = Vector2(yapi.position.x if _solda else yapi.end.x, clampf(yapi.position.y + yapi.size.y * 0.5, y + 50 * o, y + boy - 50 * o))
		size = s
		pivot_offset = _uc
		visible = true
		_an = 0.0
		_askeri_koy()
		queue_redraw()

	func _askeri_koy() -> void:
		if _asker:
			_asker.queue_free()
			_asker = null
		if u.kart == null:
			return
		var ad: String = u.kart.cizim
		var koy: Node2D = raf.p.koy
		if koy.cizimler.get(ad) == null:
			var istenen := u
			await koy._getir(ad, [1])
			if istenen != u or not visible or koy.cizimler.get(ad) == null:
				return
		_asker = Figur.new()
		_asker.kur(koy.cizimler[ad], 8) # InfoButtonOver/previewAnimationLoaded: yürüyüş * 5 + sağ öne bakan (4), ilk kare 1
		var k: Rect2 = _asker.cizim.sinir(_asker.hal, 0)
		var o := raf._o
		var yer := Rect2(r.position + Vector2(22, 24) * o, Vector2(190, 196) * o)
		var b := minf(yer.size.x / k.size.x, yer.size.y / k.size.y)
		_asker.scale = Vector2(b, b)
		_asker.position = Vector2(yer.get_center().x, yer.end.y) - Vector2(k.get_center().x, k.end.y) * b
		_asker.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		add_child(_asker)

	func _process(delta: float) -> void:
		if not visible:
			return
		_saat += delta
		if _asker:
			_asker.adimla(_saat)
		if _an < 1.0: # oktan büyüyerek açılır
			_an = minf(1.0, _an + delta * 6.0)
			scale = Vector2.ONE * (1.0 - 0.35 * pow(1.0 - _an, 2.0))
			modulate.a = _an

	func _draw() -> void:
		var p := raf.p
		var o := raf._o
		var krem := Color8(0xfb, 0xe3, 0xb0)
		DukkanRafi.kutu(self, r.grow(7 * o), Color8(0x8d, 0x4f, 0x22), 20 * o, 0.0, Color.BLACK, 22 * o)
		var kx := r.end.x if _solda else r.position.x
		var yon := 1.0 if _solda else -1.0
		draw_colored_polygon(PackedVector2Array([Vector2(kx + 6 * o * yon, _uc.y - 34 * o), _uc, Vector2(kx + 6 * o * yon, _uc.y + 34 * o)]), Color8(0x8d, 0x4f, 0x22))
		DukkanRafi.kutu(self, r, krem, 14 * o, 3 * o, Color8(0xff, 0xf3, 0xd2))
		draw_colored_polygon(PackedVector2Array([Vector2(kx - 4 * o * yon, _uc.y - 24 * o), _uc - Vector2(9 * o * yon, 0), Vector2(kx - 4 * o * yon, _uc.y + 24 * o)]), krem)
		draw_texture_rect(DukkanRafi._isik, Rect2(r.position + Vector2(14, 10) * o, Vector2(206, 220) * o), false, Color(1, 1, 1, 0.55))
		var q := r.position + Vector2(232, 0) * o
		var en := r.size.x - 250 * o
		var k: Variant = u.kart
		var uzun: bool = p.yazi.get_string_size(u.ad, HORIZONTAL_ALIGNMENT_LEFT, -1, roundi(42 * o)).x > en * 1.2 # uzun ad iki satırda
		p.yaz(u.ad, Rect2(q + Vector2(0, 2 if uzun else 22) * o, Vector2(en, (80 if uzun else 56) * o)), (30 if uzun else 42) * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT, 2 if uzun else 1, self)
		p.yaz(k.baslik if k != null and k.baslik != "" else u.bilgi, Rect2(q + Vector2(0, 78) * o, Vector2(en, 34 * o)), 26 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_LEFT, 1, self)
		if k != null:
			_degerler(k, q, en, o)
		_altlik(o)

	func _degerler(k: Dictionary, q: Vector2, en: float, o: float) -> void:
		var p := raf.p
		if not k.bedel.is_empty():
			p.yaz("Asker başına", Rect2(q + Vector2(0, 122) * o, Vector2(en, 30 * o)), 23 * o, Color(0.29, 0.15, 0.05, 0.75), HORIZONTAL_ALIGNMENT_LEFT, 1, self)
			var x := q.x
			for b: Array in k.bedel:
				var s := Arayuz.binlik(int(b[1]))
				p.sigdir(b[0], Rect2(x, q.y + 156 * o, 44 * o, 34 * o), Color.WHITE, self)
				p.yaz(s, Rect2(x + 50 * o, q.y + 152 * o, 110 * o, 42 * o), 29 * o, Tuval.KAHVE if p.koy.yeter(int(b[1]), b[0]) else Tuval.KIRMIZI, HORIZONTAL_ALIGNMENT_LEFT, 1, self)
				x += 66 * o + p.yazi.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, roundi(29 * o)).x
		var y := r.position.y + 234 * o
		var n: int = k.deger.size()
		var bas_x := r.position.x + 18 * o
		var pay: Array = k.deger.map(func(d: Array) -> float: return 46.0 + p.yazi.get_string_size(d[0], HORIZONTAL_ALIGNMENT_LEFT, -1, 22).x) # kutunun eni yazısına göre
		var birim: float = (r.size.x - 36 * o - (n - 1) * 7 * o) / pay.reduce(func(t: float, x: float) -> float: return t + x, 0.0)
		for i in n:
			var d: Array = k.deger[i]
			var w: float = pay[i] * birim
			var s := Rect2(bas_x, y, w, 80 * o)
			bas_x += w + 7 * o
			DukkanRafi.kutu(self, s, Color8(0xff, 0xf8, 0xe4), 12 * o, 2.5 * o, Color8(0xc8, 0x8a, 0x4c))
			p.yaz(d[1], Rect2(s.position + Vector2(4, 8) * o, Vector2(w - 8 * o, 40 * o)), 31 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_CENTER, 1, self)
			p.yaz((d[0] as String).left(1).to_upper() + (d[0] as String).substr(1), Rect2(s.position + Vector2(4, 43) * o, Vector2(w - 8 * o, 32 * o)), 22 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_CENTER, 1, self)
			if d[2] != "":
				var bw := p.yazi.get_string_size(d[2], HORIZONTAL_ALIGNMENT_LEFT, -1, roundi(22 * o)).x + 18 * o
				var b := Rect2(s.end.x - bw + 5 * o, s.position.y - 18 * o, bw, 32 * o)
				DukkanRafi.kutu(self, b, Color8(0x5c, 0x9a, 0x12), 13 * o, 2 * o, Color8(0xe4, 0xf2, 0xb8))
				p.yaz(d[2], b.grow_individual(0, 0, 0, -2 * o), 22 * o, Color.WHITE, HORIZONTAL_ALIGNMENT_CENTER, 1, self)
		if k.aciklama != "":
			p.yaz(k.aciklama, Rect2(r.position.x + 18 * o, y + 84 * o, r.size.x - 36 * o, 36 * o), 23 * o, Tuval.KAHVE, HORIZONTAL_ALIGNMENT_CENTER, 1, self)

	## "Al" düğmesi; alınamıyorsa yerinde nedeni.
	func _altlik(o: float) -> void:
		var p := raf.p
		var d := Rect2(r.get_center().x - 152 * o, r.end.y - 90 * o, 304 * o, 84 * o)
		al = Rect2()
		var neden := ""
		if u.kilit:
			neden = "%d. seviyede açılır" % int(u.seviye)
		elif u.engel != "":
			neden = u.engel
		elif not p.koy.yeter(int(u.bedel), u.tur):
			neden = "Yeterli %s yok" % p.koy.veri.yazi.get(u.tur, "kaynak")
		if neden != "":
			var x := 18 * o
			if u.kilit:
				p.sigdir("parcalar/kilit", Rect2(r.position.x + 96 * o, d.position.y + 2 * o, 54 * o, 74 * o), Color.WHITE, self)
				x = 84 * o
			p.yaz(neden, Rect2(r.position.x + x, d.position.y, r.size.x - x - 18 * o, 80 * o), 28 * o, Tuval.KIRMIZI, HORIZONTAL_ALIGNMENT_CENTER, 2 if neden.length() > 34 else 1, self)
			return
		al = d
		var e := p.duzen._esne("al", d)
		p.zemin("parcalar/yesil", e, Vector4(62, 58, 62, 60), e.size.y / 120.0, self)
		var fiyat := Arayuz.binlik(int(u.bedel))
		var b := roundi(36 * o)
		var wa := p.yazi.get_string_size("Al", HORIZONTAL_ALIGNMENT_LEFT, -1, b).x
		var wf := p.yazi.get_string_size(fiyat, HORIZONTAL_ALIGNMENT_LEFT, -1, b).x
		var x := e.get_center().x - (wa + wf + 84 * o) / 2.0
		for g: Array in [[3 * o, Color(0.24, 0.3, 0.0, 0.8)], [0.0, Color.WHITE]]:
			p.yaz("Al", Rect2(x, e.position.y + 6 * o + g[0], wa + 2, 62 * o), b, g[1], HORIZONTAL_ALIGNMENT_LEFT, 1, self)
			p.yaz(fiyat, Rect2(x + wa + 84 * o, e.position.y + 6 * o + g[0], wf + 2, 62 * o), b, g[1], HORIZONTAL_ALIGNMENT_LEFT, 1, self)
		p.sigdir(u.tur, Rect2(x + wa + 12 * o, e.position.y + 14 * o, 60 * o, 46 * o), Color.WHITE, self)
