class_name Tuval
extends Control
## Pencere ve kartların ortak çizim araçları. Zeminler oyunun kendi resimleridir (/godot/resim).

const KAHVE := Color(0.29, 0.15, 0.05)
const SOLUK := Color(0.29, 0.15, 0.05, 0.55)
const KIRMIZI := Color(0.72, 0.1, 0.05)

var koy: Node2D
var kat := 1.0
var alanlar := [] # [Rect2, Callable]: dokunulabilir yerler, çizerken yazılır
var yazi: Font
static var resimler := {} # ad -> Texture2D; küçük resimler "kucuk/<ad>"
static var _istenen := {}
static var denetim: Variant = null # dene denetim: çizilen yazılar [tuval, yazı, kutu, istenen boy, boy, ölçü, hiza, satır]


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false


## Resim geldiyse döner; gelmediyse ister ve gelince yeniden çizdirir.
func resim(ad: String) -> Texture2D:
	if resimler.has(ad):
		return resimler[ad]
	if not _istenen.has(ad):
		_istenen[ad] = true
		_getir(ad)
	return null


func _getir(ad: String) -> void:
	var yol := ad + ".jpg" if ad.begins_with("kucuk/") else ad if ad.begins_with("v/") else ad + ".png" if "/" in ad else "resim/%s.png" % ad
	var y: Array = await koy.sunucu.iste("/godot/" + yol)
	var im := Image.new()
	if y[0] == 200 and _coz(im, y[1]) == OK:
		im.generate_mipmaps()
		resimler[ad] = ImageTexture.create_from_image(im)
	elif y[0] == 0:
		_istenen.erase(ad) # ulaşılamadı: sonraki çizimde yeniden istenir
	koy.arayuz.tazele()


## Türü adından değil içeriğinden anlaşılır: oyunun küçük resimlerinden 13'ü .jpg adlı ama PNG'dir (ör. 2147_whirlwind_minion).
static func _coz(im: Image, b: PackedByteArray) -> Error:
	if b.size() < 4:
		return ERR_FILE_CORRUPT
	return im.load_jpg_from_buffer(b) if b[0] == 0xff and b[1] == 0xd8 else im.load_png_from_buffer(b)


## Kenarları bozulmadan uzayan zemin. olcek: resmin kenar kalınlığı ekranda kaç kat.
func zemin(ad: String, r: Rect2, kenar: Vector4, olcek := 1.0, c: CanvasItem = self) -> void:
	var t := resim(ad)
	if t == null:
		return
	var b := Vector2(t.get_size())
	var kx := [0.0, kenar.x, b.x - kenar.z, b.x]
	var ky := [0.0, kenar.y, b.y - kenar.w, b.y]
	var o := minf(olcek, minf(r.size.x / (kenar.x + kenar.z + 1.0), r.size.y / (kenar.y + kenar.w + 1.0)))
	var hx := [r.position.x, r.position.x + kenar.x * o, r.end.x - kenar.z * o, r.end.x]
	var hy := [r.position.y, r.position.y + kenar.y * o, r.end.y - kenar.w * o, r.end.y]
	for i in 3:
		for j in 3:
			c.draw_texture_rect_region(t, Rect2(hx[i], hy[j], hx[i + 1] - hx[i], hy[j + 1] - hy[j]),
				Rect2(kx[i], ky[j], kx[i + 1] - kx[i], ky[j + 1] - ky[j]))


## Oyunun hap biçimli düğmesi. Mavisi ötekilerden alçaktır: kenarları onun boyuna göre kesilir, yoksa ortasında çizgi kalır.
func hap(renk: String, r: Rect2, c: CanvasItem = self) -> void:
	var mavi := renk == "mavi"
	zemin("parcalar/" + renk, r, Vector4(42, 41, 42, 42) if mavi else Vector4(62, 58, 62, 60), r.size.y / (85.0 if mavi else 120.0), c)


## Resmi kutuya oranını bozmadan sığdırır.
func sigdir(ad: String, r: Rect2, renk := Color.WHITE, c: CanvasItem = self) -> void:
	var t := resim(ad)
	if t == null:
		return
	var b := Vector2(t.get_size())
	b *= minf(r.size.x / b.x, r.size.y / b.y)
	c.draw_texture_rect(t, Rect2(r.get_center() - b / 2.0, b), false, renk)


## Kutunun ortasına, sığmazsa küçülerek yazar.
func yaz(metin: String, r: Rect2, boy: float, renk := KAHVE, hiza := HORIZONTAL_ALIGNMENT_CENTER, satir := 1, c: CanvasItem = self) -> void:
	var b := maxi(8, roundi(boy))
	var o := Vector2.ZERO
	while true:
		o = yazi.get_multiline_string_size(metin, hiza, r.size.x, b) if satir > 1 else yazi.get_string_size(metin, hiza, -1, b)
		if b <= 8 or o.x <= r.size.x and o.y <= r.size.y + 1.0:
			break
		b -= 1
	if denetim != null:
		denetim.append([c, metin, r, boy, b, o, hiza, satir])
	var y := r.position.y + (r.size.y - o.y) / 2.0 + yazi.get_ascent(b)
	if satir > 1:
		c.draw_multiline_string(yazi, Vector2(r.position.x, y), metin, hiza, r.size.x, b, -1, renk)
	else:
		c.draw_string(yazi, Vector2(r.position.x, y), metin, hiza, r.size.x, b, renk)


func dugme(metin: String, r: Rect2, is_: Callable, acik := true) -> void:
	dugme_ciz(metin, r, self, acik)
	alanlar.append([r, is_])


func dugme_ciz(metin: String, r: Rect2, c: CanvasItem, acik := true, para := "") -> void:
	zemin("dugme", r, Vector4(44, 40, 50, 44), r.size.y / 85.0, c)
	var s := 0.0
	if para != "": # kaynağın resmi düğmenin içinde, yazının sağında
		s = r.size.y * 0.78
		sigdir(para, Rect2(r.end.x - r.size.y * 0.38 - s, r.position.y + r.size.y * 0.16, s, r.size.y * 0.58), Color.WHITE, c)
	yaz(metin, Rect2(r.position + Vector2(r.size.y * 0.35, 0), r.size - Vector2(r.size.y * 0.75 + s, r.size.y * 0.1)), r.size.y * 0.42,
		Color.WHITE if acik else Color(1, 1, 1, 0.45), HORIZONTAL_ALIGNMENT_CENTER, 1, c)


## Bedel: kaynağın resmi ve sayısı; yetmiyorsa kırmızı.
func bedel(tur: String, n: int, r: Rect2) -> void:
	var s := Arayuz.binlik(n)
	sigdir(tur, Rect2(r.position, Vector2(r.size.y * 1.4, r.size.y)))
	yaz(s, Rect2(r.position + Vector2(r.size.y * 1.5, 0), r.size - Vector2(r.size.y * 1.5, 0)), r.size.y * 0.72,
		KAHVE if koy.yeter(n, tur) else KIRMIZI, HORIZONTAL_ALIGNMENT_LEFT)


func dokunulan(nokta: Vector2) -> Callable:
	for i in range(alanlar.size() - 1, -1, -1):
		if (alanlar[i][0] as Rect2).has_point(nokta):
			return alanlar[i][1]
	return Callable()


static func sure_yaz(sn: float) -> String:
	var s := maxi(0, ceili(sn))
	if s < 60:
		return "%d sn" % s
	if s < 3600:
		return "%d dk %d sn" % [s / 60, s % 60]
	return "%d sa %d dk" % [s / 3600, s / 60 % 60]
