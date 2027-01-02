class_name KoyUstu
extends Tuval
## Köy ekranının sabit yazıları (sahibinin tasarımı, docs/gorev/KOY_EKRANI_ISTEGI.md): üstte seviye, ad ve kaynaklar, sağda düğmeler.
## Ölçüler 1000 birim yüksekliğindedir. Resimler oyunundur; karartma, çizgi ve sayı yuvarlağı sade çizimdir.

const KREM := Color(1.0, 0.95, 0.85)
const ALTIN := Color(1.0, 0.82, 0.42)
const SAYAC := ["g", "w", "s", "f", "c", "nufus"]
const PAZAR := 189
const SANDIK := 177
const MIZRAKCI := 509

var sayi := {} # kaynak -> yazı
var odul_bekleyen := 0
var sade := false # taşırken sağdaki düğmeler kalkar
static var _golge := DukkanRafi._yuvarlak([Color(0.04, 0.03, 0.0, 0.8), Color(0.04, 0.03, 0.0, 0.5), Color(0.04, 0.03, 0.0, 0.0)], [0.0, 0.45, 1.0])
var _yer := {} # sayacın ya da düğmenin yeri
var _buyuk := {} # sayaç -> anlık büyüklüğü


func o() -> float:
	return maxf(0.3, minf(size.y / 1000.0, size.x / 1600.0))


func yeri(ad: String) -> Rect2:
	return _yer.get(ad, Rect2(size / 2.0, Vector2.ZERO))


func esnet(k: String) -> void:
	_buyuk[k] = 1.2
	create_tween().tween_method(func(v: float) -> void:
		_buyuk[k] = v
		queue_redraw(), 1.2, 1.0, 0.25).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_BACK)


## Koyu gölgeli açık yazı: köyün üstünde de okunur.
static func golgeli(t: Tuval, metin: String, r: Rect2, boy: float, renk := KREM, hiza := HORIZONTAL_ALIGNMENT_LEFT, satir := 1) -> void:
	for k: Array in [[Vector2(0, boy * 0.09), Color(0.05, 0.03, 0.0, 0.55)], [Vector2(boy * 0.04, boy * 0.045), Color(0.05, 0.03, 0.0, 0.8)]]:
		t.yaz(metin, Rect2(r.position + k[0], r.size), boy, Color(k[1], k[1].a * renk.a), hiza, satir)
	t.yaz(metin, r, boy, renk, hiza, satir)


func _draw() -> void:
	alanlar.clear()
	_yer.clear()
	if koy.ada or koy.veri.is_empty():
		return
	var m := o()
	var p: Vector4 = koy.arayuz.pay
	DukkanRafi._gecis(self, Rect2(0, 0, size.x, p.y + 170 * m), Color(0.05, 0.035, 0.02, 0.97), Color(0.07, 0.05, 0.03, 0.0))
	_kimlik(Vector2(p.x, p.y), m)
	_kaynaklar(Vector2(size.x - p.z, p.y), m)
	if not sade:
		_sag(Vector2(size.x - p.z, size.y - p.w), m)


func _kimlik(k: Vector2, m: float) -> void:
	sigdir("seviye", Rect2(k + Vector2(30, 14) * m, Vector2(98, 98) * m))
	yaz(str(int(koy.veri.seviye)), Rect2(k + Vector2(44, 42) * m, Vector2(70, 46) * m), 32 * m, KAHVE)
	golgeli(self, koy.veri.ad, Rect2(k + Vector2(136, 20) * m, Vector2(252, 50) * m), 32 * m)
	var a: Array = koy.veri.asama
	var oran := clampf(float(int(koy.kaynak.get("xp", 0)) - int(a[0])) / maxf(1.0, float(int(a[1]) - int(a[0]))), 0.0, 1.0)
	draw_rect(Rect2(k + Vector2(136, 75) * m, Vector2(240, 5) * m), Color(1, 1, 1, 0.28))
	draw_rect(Rect2(k + Vector2(136, 75) * m, Vector2(240 * oran, 5) * m), ALTIN)
	var r := Rect2(k + Vector2(20, 0) * m, Vector2(370, 118) * m)
	_yer["CollButtonGraphic"] = r
	alanlar.append([r, "CollButtonGraphic"])


func _kaynaklar(k: Vector2, m: float) -> void:
	var en := {}
	var top := 50.0 # aradaki çizgi
	for a: String in SAYAC:
		en[a] = yazi.get_string_size(sayi.get(a, "0"), HORIZONTAL_ALIGNMENT_LEFT, -1, 100).x * 0.29
		top += 54.0 + en[a] + 34.0
	var s := minf(1.0, (k.x / m - 400.0 - koy.arayuz.pay.x / m) / top) # dar ekranda hepsi birden küçülür
	var x := k.x / m - 46.0 + 34.0 * s
	for i in range(SAYAC.size() - 1, -1, -1):
		var a: String = SAYAC[i]
		x -= (54.0 + en[a] + 34.0) * s
		var r := Rect2(Vector2(x, k.y / m + 30) * m, Vector2(54.0 + en[a], 48) * s * m)
		var b: float = _buyuk.get(a, 1.0)
		r = Rect2(r.get_center() - r.size * b / 2.0, r.size * b)
		_yer[a] = r
		sigdir("asil/%d" % MIZRAKCI if a == "nufus" else a, Rect2(r.position, Vector2(46, 46) * s * m * b))
		golgeli(self, sayi.get(a, "0"), Rect2(r.position + Vector2(54 * s * m * b, 0), Vector2(r.size.x, 46 * s * m * b)), 29 * s * m * b)
		if a == "c":
			x -= 16.0 * s
			draw_rect(Rect2(Vector2(x - 2, k.y / m + 38) * m, Vector2(2, 32) * m), Color(1, 1, 1, 0.3))
			x -= 34.0 * s


func _sag(k: Vector2, m: float) -> void:
	var x := k.x / m - 102.0
	var alt := k.y / m - 1000.0
	_dugme("gunluk", Rect2(x - 50, alt + 236, 100, 100), "Ödül", m, 0)
	_dugme("NewsButtonGraphic", Rect2(x - 74, alt + 417, 148, 50), "Görevler", m, odul_bekleyen)
	_dugme("GiftButtonGraphic", Rect2(x - 50, alt + 532, 100, 100), "Depo", m, int(koy.veri.get("depo", 0)))
	var r := Rect2(Vector2(k.x / m - 212, alt + 878) * m, Vector2(198, 78) * m)
	sigdir("cevreli/%d" % PAZAR, Rect2(Vector2(k.x / m - 206, alt + 762) * m, Vector2(186, 136) * m))
	zemin("parcalar/ahsap", r, Vector4(40, 40, 40, 44), m * 0.62)
	golgeli(self, "Dükkân", Rect2(r.position, r.size - Vector2(0, 8 * m)), 28 * m, KREM, HORIZONTAL_ALIGNMENT_CENTER)
	_yer["StoreButtonGraphic"] = r
	alanlar.append([Rect2(r.position - Vector2(0, 116) * m, r.size + Vector2(14, 160) * m), "StoreButtonGraphic"])


func _dugme(ad: String, r: Rect2, yazi_: String, m: float, n: int) -> void:
	r = Rect2(r.position * m, r.size * m)
	draw_texture_rect(_golge, r.grow_individual(r.size.x * 0.25, r.size.y * 0.15, r.size.x * 0.25, r.size.y * 0.5), false, Color(1, 1, 1, 0.5)) # köyün üstünde seçilsin
	match ad:
		"NewsButtonGraphic": # tomar: pencerelerin başlığındaki
			zemin("parcalar/tomar", r, Vector4(110, 60, 110, 60), r.size.y / 161.0)
		"GiftButtonGraphic":
			sigdir("cevreli/%d" % SANDIK, r)
		"gunluk":
			sigdir("cevreli/hediye", r)
	var g := yazi.get_string_size(yazi_, HORIZONTAL_ALIGNMENT_LEFT, -1, 100).x * 0.25 * m + 26 * m
	DukkanRafi.kutu(self, Rect2(r.get_center().x - g / 2.0, r.end.y + 3 * m, g, 34 * m), Color(0.09, 0.045, 0.02, 0.85), 15 * m) # altındaki balon ve duvar yazıya karışmasın
	golgeli(self, yazi_, Rect2(r.get_center().x - 90 * m, r.end.y + 2 * m, 180 * m, 34 * m), 25 * m, KREM, HORIZONTAL_ALIGNMENT_CENTER)
	if n > 0:
		var s := str(n) if n < 100 else "99+"
		var q := Vector2(r.end.x - 4 * m, r.position.y + 8 * m)
		draw_circle(q + Vector2(0, 2 * m), 20 * m, Color(0, 0, 0, 0.35))
		draw_circle(q, 19 * m, Color8(0xd8, 0x23, 0x23))
		yaz(s, Rect2(q - Vector2(18, 20) * m, Vector2(36, 38) * m), 21 * m, Color.WHITE)
	_yer[ad] = r
	var d := Rect2(r.get_center().x - 92 * m, r.position.y - 16 * m, 184 * m, maxf(r.size.y + 54 * m, 118 * m))
	alanlar.append([d, ad])


func dugmesi(nokta: Vector2) -> String:
	for a: Array in alanlar:
		if (a[0] as Rect2).has_point(nokta):
			return a[1]
	return ""
