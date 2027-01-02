class_name Egitim
extends Tuval
## Seçilenin alt şeridi (sahibinin köy ekranı tasarımı): solda resmi, adı ve durumu; birlikte canı ve gücü (EP_UnitMC).
## Asker eğiten yapıda üst sırada birim, bedeli ve kuyruk (EP_NewBarracksMC), birlik alan yapıda içindekiler (EP_REFUGE_MC) durur.

var yapi: Yapi
var birlik: Birlik
var baslik := "" # seçilenin adı ya da "12 asker"
var _son := ""
var _resim: Figur
var o := 1.0
var k := Vector2.ZERO # şeridin sol alt köşesi


func ac(f: Figur) -> void:
	yapi = f as Yapi
	birlik = f as Birlik
	visible = f != null and koy.ada == null
	queue_redraw()


func tazele() -> void:
	if visible:
		queue_redraw()


## Şeridin dokunulan yeri: resmi, adı ve değerleri. Boş kalan yerden köye dokunulur.
func cerceve() -> Rect2:
	return Rect2(k + Vector2(0, -225) * o, Vector2(690 if yapi else 1200, 225) * o)


func _process(_d: float) -> void:
	if not visible:
		return
	var s := "" # geri sayım ve can değiştikçe çizilir
	if yapi:
		s = "%s %s" % [sure_yaz(yapi.egitim_kalan(koy.simdi())) if yapi.egitim != null else "", _durumu()]
	elif birlik:
		s = str(koy.grup.reduce(func(t: int, b: Figur) -> int: return t + b.can, birlik.can))
	if s != _son:
		_son = s
		queue_redraw()


func _r(x: float, y: float, en: float, boy: float) -> Rect2: # y: 1000 birimlik ekranda
	return Rect2(k + Vector2(x, y - 1000.0) * o, Vector2(en, boy) * o)


func _draw() -> void:
	alanlar.clear()
	if _resim:
		_resim.visible = false
	if yapi == null and birlik == null:
		return
	o = koy.arayuz.ustu.o()
	var p: Vector4 = koy.arayuz.pay
	k = Vector2(p.x, size.y - p.w)
	var ust := k.y - (440 if _ust_sira() else 300) * o
	var orta := minf(size.x, 1250 * o + p.x)
	var koyu := Color(0.07, 0.05, 0.03, 0.92)
	var hafif := Color(0.07, 0.05, 0.03, 0.45)
	var bos := Color(0.07, 0.05, 0.03, 0.0)
	if _ust_sira(): # üstteki satır da koyuda kalsın
		draw_polygon(PackedVector2Array([Vector2(0, ust), Vector2(orta, ust), Vector2(orta, ust + 150 * o), Vector2(0, ust + 150 * o)]), PackedColorArray([bos, bos, Color(koyu, 0.5), Color(koyu, 0.5)]))
		draw_polygon(PackedVector2Array([Vector2(0, ust + 150 * o), Vector2(orta, ust + 150 * o), Vector2(orta, size.y), Vector2(0, size.y)]), PackedColorArray([Color(koyu, 0.5), Color(koyu, 0.5), bos, bos]))
		var son := minf(size.x, orta + 380 * o) # sağ ucu yavaşça açılır
		for y: Array in [[ust, ust + 150 * o, 0.0, 0.5], [ust + 150 * o, size.y, 0.5, 0.0]]:
			draw_polygon(PackedVector2Array([Vector2(orta, y[0]), Vector2(son, y[0]), Vector2(son, y[1]), Vector2(orta, y[1])]), PackedColorArray([Color(koyu, y[2]), bos, bos, Color(koyu, y[3])]))
	draw_polygon(PackedVector2Array([Vector2(0, ust), Vector2(orta, ust), Vector2(orta, size.y), Vector2(0, size.y)]), PackedColorArray([bos, bos, koyu, koyu]))
	draw_polygon(PackedVector2Array([Vector2(orta, ust), Vector2(size.x, ust), size, Vector2(orta, size.y)]), PackedColorArray([bos, bos, hafif, koyu]))
	alanlar.append([cerceve(), func() -> void: pass]) # karta dokununca arkadaki seçilmesin
	if birlik:
		_gucu()
		return
	_resmini_koy()
	_adi(316, 360)
	if yapi.egitim != null:
		_egit(yapi.egitim)
	elif not yapi.icinde.is_empty():
		_icindekiler()


## Yapının haritadaki o anki çizimi: sunakta yatan, tarladaki ekin burada da görünür.
func _resmini_koy() -> void:
	if _resim == null:
		_resim = Figur.new()
		_resim.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		add_child(_resim)
		_resim.use_parent_material = false
		var m := CanvasItemMaterial.new()
		m.blend_mode = CanvasItemMaterial.BLEND_MODE_PREMULT_ALPHA
		_resim.material = m
	_resim.visible = true
	if _resim.cizim != yapi.cizim or _resim.hal != yapi.hal:
		_resim.kur(yapi.cizim, yapi.hal.x, yapi.hal.y)
	var s := _resim.cizim.sinir(_resim.hal, 0)
	var r := _r(40, 786, 256, 180)
	var b := minf(r.size.x / s.size.x, r.size.y / s.size.y)
	_resim.ters = yapi.ters
	_resim.scale = Vector2(b, b)
	_resim.position = r.get_center() - Vector2(-s.get_center().x if yapi.ters else s.get_center().x, s.get_center().y) * b


func _ust_sira() -> bool:
	return yapi != null and (yapi.egitim != null or not yapi.icinde.is_empty())


func _golgeli_resim(ad: String, r: Rect2) -> void:
	sigdir(ad, Rect2(r.position + Vector2(3, 7) * o, r.size), Color(0, 0, 0, 0.35))
	sigdir(ad, r)


func _adi(x: float, en: float) -> void:
	var uzun: bool = yazi.get_string_size(baslik, HORIZONTAL_ALIGNMENT_LEFT, -1, roundi(41 * o)).x > en * o * 1.15
	KoyUstu.golgeli(self, baslik, _r(x, (816 if uzun else 838) + (0 if birlik or _durumu() != "" else 24), en, 86 if uzun else 58), (31 if uzun else 41) * o, KoyUstu.KREM, HORIZONTAL_ALIGNMENT_LEFT, 2 if uzun else 1)
	if yapi:
		KoyUstu.golgeli(self, _durumu(), _r(x, 900, en, 62), 24 * o, KoyUstu.ALTIN, HORIZONTAL_ALIGNMENT_LEFT, 2)


func _durumu() -> String:
	var kalan: float = yapi.hazir - koy.simdi()
	if yapi.mesgul == 2:
		return "Yapımı sürüyor"
	var karisan: Dictionary = koy.veri.get("karisan", {})
	var yeri := "%d,%d" % [yapi.tx, yapi.ty]
	if karisan.has(yeri):
		var ruh: float = karisan[yeri] - koy.simdi()
		return "Ruhlar karışıyor: %s" % sure_yaz(ruh) if ruh > 0.0 else "Yeni birlik hazır, dokun ve al"
	if yapi.egitim != null:
		return "%d asker sırada" % int(yapi.egitim.adet) if int(yapi.egitim.adet) > 0 else ""
	if kalan > 0.0:
		return "%s sonra hazır" % sure_yaz(kalan)
	if not yapi.icinde.is_empty():
		return "İçinde %d birlik" % yapi.icinde.size()
	if yapi.siga > 0:
		return "İçi boş. Önce birliğe, sonra buraya dokun."
	return "Canı %d / %d" % [yapi.can, yapi.en_can] if yapi.can < yapi.en_can else ""


## Can, saldırı, savunma, menzil ve hız; config'teki değerler.
func _gucu() -> void:
	var t: Array = koy.veri.tanim[str(birlik.no)]
	_golgeli_resim("asil/%d" % birlik.no, _r(70, 762, 200, 205))
	_adi(280, 372)
	var can := 0 # toplu seçimde hepsinin canı
	var en_can := 0
	var hepsi: Array = koy.grup if koy.grup.size() > 1 else [birlik]
	for b: Figur in hepsi:
		can += b.can
		en_can += b.en_can
	KoyUstu.golgeli(self, "Can %s / %s" % [Arayuz.binlik(can), Arayuz.binlik(en_can)], _r(280, 886, 300, 34), 25 * o, KoyUstu.ALTIN)
	var c := _r(279, 929, 276, 15)
	DukkanRafi.kutu(self, c, Color(0.1, 0.05, 0.02, 0.8), 8 * o, 2 * o, Color(1, 1, 1, 0.9))
	var oran := clampf(float(can) / maxf(1.0, en_can), 0.0, 1.0)
	if oran > 0.03:
		DukkanRafi.kutu(self, Rect2(c.position + Vector2(2, 2) * o, (c.size - Vector2(4, 4) * o) * Vector2(oran, 1.0)), Color8(0xe8, 0x3a, 0x2e), 6 * o)
	if hepsi.size() > 1: # değerler birliğe göre değişir, toplamı anlamsızdır
		return
	var x := 668.0
	for d: Array in [["Saldırı", int(t[15])], ["Savunma", int(t[16])], ["Menzil", int(t[17])], ["Hız", int(t[5])]]:
		draw_rect(_r(x, 868, 2, 84), Color(1, 1, 1, 0.3))
		KoyUstu.golgeli(self, Arayuz.binlik(d[1]), _r(x + 32, 866, 110, 54), 37 * o)
		KoyUstu.golgeli(self, d[0], _r(x + 32, 920, 130, 34), 24 * o, KoyUstu.ALTIN)
		x += 64.0 + maxf(yazi.get_string_size(d[0], HORIZONTAL_ALIGNMENT_LEFT, -1, 100).x * 0.24, 44.0)


func _icindekiler() -> void:
	var n := yapi.icinde.size()
	var en := minf(104.0, 960.0 / n)
	for i in n:
		var r := _r(316 + i * en, 690, en - 8, 104)
		_golgeli_resim("asil/%d" % int(yapi.icinde[i]), r)
		alanlar.append([r, koy.disari_cikar.bind(yapi, i)])
	KoyUstu.golgeli(self, "Çıkarmak için dokun", _r(316, 794, 360, 30), 21 * o, KoyUstu.ALTIN)


func _egit(e: Dictionary) -> void:
	var n := int(e.adet)
	_golgeli_resim("asil/%d" % int(e.birim), _r(316, 690, 104, 116))
	KoyUstu.golgeli(self, e.ad, _r(432, 692, 300, 40), 29 * o)
	var x := 432.0
	for b: Array in [[e.tur, int(e.bedel)], ["f", int(e.yemek)], ["nufus_simge", int(e.nufus)]]:
		if b[1] > 0:
			var s := Arayuz.binlik(b[1])
			sigdir(b[0], _r(x, 740, 42, 34))
			KoyUstu.golgeli(self, s, _r(x + 48, 738, 120, 38), 25 * o, KoyUstu.KREM if b[0] == "nufus_simge" or koy.yeter(b[1], b[0]) else Color(1.0, 0.45, 0.35))
			x += 66.0 + yazi.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, 100).x * 0.25
	sigdir("sure", _r(x, 738, 34, 38))
	KoyUstu.golgeli(self, sure_yaz(float(e.sure)), _r(x + 40, 738, 150, 38), 25 * o)
	x = maxf(800.0, x + 60.0 + yazi.get_string_size(sure_yaz(float(e.sure)), HORIZONTAL_ALIGNMENT_LEFT, -1, 100).x * 0.25)
	_dugmesi("yesil", "Eğit", "", _r(x, 700, 190, 78), koy.egit.bind(yapi), n < int(e.sinir))
	if n > 0:
		var kalan := yapi.egitim_kalan(koy.simdi())
		KoyUstu.golgeli(self, "%d / %d · %s" % [n, int(e.sinir), sure_yaz(kalan)], _r(316, 786, 470, 34), 24 * o, KoyUstu.ALTIN)
		_dugmesi("mavi", "Çıkar", "", _r(x + 204, 704, 150, 70), koy.egitimden_cikar.bind(yapi))
		_dugmesi("mavi", "Bitir %d" % ceili(kalan / 3600.0), "c", _r(x + 368, 704, 200, 70), koy.egitimi_bitir.bind(yapi))


func _dugmesi(renk: String, metin: String, para: String, r: Rect2, is_: Callable, acik := true) -> void:
	zemin("parcalar/" + renk, r, Vector4(62, 58, 62, 60), r.size.y / 120.0)
	var s := Rect2(r.position + Vector2(r.size.y * 0.3, 0), r.size - Vector2(r.size.y * (1.3 if para != "" else 0.6), r.size.y * 0.12))
	if para != "":
		sigdir(para, Rect2(r.end.x - r.size.y * 1.0, r.position.y + r.size.y * 0.18, r.size.y * 0.74, r.size.y * 0.55))
	yaz(metin, s, r.size.y * 0.4, Color(1, 1, 1, 1.0 if acik else 0.45))
	alanlar.append([r.grow(4 * o), is_])
