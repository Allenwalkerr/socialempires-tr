class_name Cizim
extends RefCounted
## Oyunun bir çizimi: parçalar ve zaman çizelgeleri (oyun/cizim_boya.py paketi). Bir karenin parçaları bir kez hesaplanıp saklanır.

const EN_UZUN := 600 # bundan uzun ortak döngü saklanmaz, her karede hesaplanır

var ad: String
var bilgi: Dictionary
var sayfalar: Array[Texture2D] = []
var dokunma: Array[Image] = [] # dörtte bir boy: dokunulan yerin dolu olup olmadığı
var _parca: Array = [] # [sayfa, kaynak Rect2, Transform2D]
var _sira := {} # Vector2i(film no, ilk kare) -> [PackedInt32Array kareler, döngünün başı]
var _donem := {} # hal -> Vector2i(giriş, ortak döngü)
var durumlar := {} # yerleştirme adı -> o filmin durduğu kare (0: gizli); istemcinin "ad.gotoAndStop" ve "ad.visible"ı
var boya := {} # yerleştirme adı -> renk (istemcinin TweenMax tint'i); yalnız sahne_ciz kullanır
var _hazir := {} # Vector3i(kök kare, iç kare, an) -> [[parça no, Transform2D, Color]...]


static func olustur(ad_: String, b: Dictionary, resimler: Array) -> Cizim:
	var c := Cizim.new()
	c.ad = ad_
	c.bilgi = b
	for r: Image in resimler:
		var k := r.duplicate() as Image
		k.resize(maxi(1, k.get_width() / 4), maxi(1, k.get_height() / 4), Image.INTERPOLATE_BILINEAR)
		c.dokunma.append(k)
		r.generate_mipmaps()
		c.sayfalar.append(ImageTexture.create_from_image(r))
	for p: Array in b.parca:
		c._parca.append([int(p[0]), Rect2(p[1], p[2], p[3], p[4]), _donusum(p, 5)])
	return c


## Aynı resimleri paylaşan, adlı parçaları başka karede duran kopya.
func adli(d: Dictionary) -> Cizim:
	var c := Cizim.new()
	c.ad = ad
	c.bilgi = bilgi
	c.sayfalar = sayfalar
	c.dokunma = dokunma
	c._parca = _parca
	c.durumlar = d
	return c


static func _donusum(p: Array, i: int) -> Transform2D:
	return Transform2D(Vector2(p[i], p[i + 1]), Vector2(p[i + 2], p[i + 3]), Vector2(p[i + 4], p[i + 5]))


## Filmin başladıktan `an` kare sonra gösterdiği kare; "dur" ve "git" betikleri işlenmiş olarak.
func kare(no: int, an: int, ilk := 0) -> int:
	return _dizide(_dizi(no, ilk), an)


static func _dizide(s: Array, an: int) -> int:
	var d: PackedInt32Array = s[0]
	return d[an] if an < d.size() else d[s[1] + (an - s[1]) % (d.size() - s[1])]


## [gösterilen kareler, döngünün başı]. ilk > 0: o karede durur (1'den başlar); ilk < 0: o kareden başlayıp oynar.
func _dizi(no: int, ilk := 0) -> Array:
	var anahtar := Vector2i(no, ilk)
	if not _sira.has(anahtar):
		var f: Dictionary = bilgi.film[str(no)]
		var b: Dictionary = f.get("betik", {})
		var n: int = f.kare.size()
		var dizi := PackedInt32Array()
		var gorulen := {}
		var k := clampi(absi(ilk) - 1, 0, n - 1)
		var bas := 0
		if ilk > 0:
			b = {str(k): -1}
		while true:
			var z := 0
			while b.has(str(k)) and int(b[str(k)]) >= 0 and z < 8: # "git" betikli kare görünmeden hedefe geçilir
				k = int(b[str(k)]) % n
				z += 1
			if gorulen.has(k):
				bas = gorulen[k]
				break
			gorulen[k] = dizi.size()
			dizi.append(k)
			if b.has(str(k)) and int(b[str(k)]) < 0:
				bas = dizi.size() - 1
				break
			k = (k + 1) % n
		_sira[anahtar] = [dizi, bas]
	return _sira[anahtar]


## Hal (kök kare, iç filmin ilk karesi) için (giriş süresi, ortak döngü): giriş bir kez, döngü sürekli oynar.
func dongu(hal: Vector2i) -> Vector2i:
	if not _donem.has(hal):
		var giris := 0
		var d := 1
		var bakilan := {}
		var ilk: Array = bilgi.film[str(int(bilgi.kok))].liste[int(bilgi.film[str(int(bilgi.kok))].kare[hal.x])]
		var ic := -1 if ilk.is_empty() else int(ilk[0][0]) # boş kare: filmin sonu
		var yigin := _icindekiler(int(bilgi.kok), [hal.x])
		while not yigin.is_empty():
			var no: int = yigin.pop_back()
			if bakilan.has(no) or not bilgi.film.has(str(no)):
				continue
			bakilan[no] = true
			var s := _dizi(no, hal.y if no == ic else 0)
			giris = maxi(giris, s[1])
			d = _okek(d, s[0].size() - int(s[1]))
			yigin.append_array(_icindekiler(no, Array(s[0])))
		_donem[hal] = Vector2i(giris, d)
	return _donem[hal]


## Aynı görünen anlar tek sayıya iner; döngü çok uzunsa an olduğu gibi kalır.
func an(hal: Vector2i, a: int) -> int:
	var d := dongu(hal)
	return a if a < d.x or d.y > EN_UZUN else d.x + (a - d.x) % d.y


func _icindekiler(no: int, kareler: Array) -> Array:
	var L := {}
	var f: Dictionary = bilgi.film[str(no)]
	for k: int in kareler:
		for y: Array in f.liste[int(f.kare[k])]:
			L[int(y[0])] = true
	return L.keys()


static func _okek(a: int, b: int) -> int:
	var x := a
	var y := b
	while y:
		var z := x % y
		x = y
		y = z
	return a / x * b


func kok_sayisi() -> int:
	return bilgi.film[str(int(bilgi.kok))].kare.size()


func parcalar(hal: Vector2i, a: int) -> Array:
	var d := dongu(hal)
	if d.x + d.y > EN_UZUN:
		return _duzle(hal, a)
	var k := Vector3i(hal.x, hal.y, an(hal, a))
	if not _hazir.has(k):
		_hazir[k] = _duzle(hal, k.z)
	return _hazir[k]


func _duzle(hal: Vector2i, a: int) -> Array:
	var L := []
	var f: Dictionary = bilgi.film[str(int(bilgi.kok))]
	_ekle(f.liste[int(f.kare[hal.x])], a, 0, Transform2D.IDENTITY, Color.WHITE, L, hal.y)
	return L


func _ekle(liste: Array, an: int, yer: int, t: Transform2D, renk: Color, L: Array, ilk := 0, ekle := Color(0, 0, 0)) -> void:
	for y: Array in liste:
		var r := renk
		var a := ekle
		var bas := 0
		var ozel := 0
		if y.size() > 7:
			var e: Dictionary = y[7]
			if e.has("kes"):
				continue
			if durumlar.has(e.get("ad", "")):
				ozel = durumlar[e.ad]
				if ozel == 0:
					continue
			if not boya.is_empty() and boya.has(e.get("ad", "")):
				r *= boya[e.ad]
			if e.has("r"):
				r *= Color(e.r[0], e.r[1], e.r[2], e.r[3])
				a += renk * Color(e.r[4], e.r[5], e.r[6], 0.0) / 255.0 # eksi değer yok sayılmaz, toplamda düşer
			if int(e.get("karisim", 0)) >= 13: # kaplama ve sert ışık: henüz uygulanmıyor, düz boyansa çizimi örter (G1 eksiği)
				continue
			bas = int(e.get("bas", 0))
		var m := t * _donusum(y, 1)
		var no := str(int(y[0]))
		if bilgi.film.has(no):
			var ic := an if bas == 0 else maxi(0, yer - bas)
			var k := kare(int(y[0]), ic, ozel if ozel else (ilk if y == liste[0] else 0))
			var f: Dictionary = bilgi.film[no]
			_ekle(f.liste[int(f.kare[k])], ic, k, m, r, L, 0, a)
		elif bilgi.sekil.has(no):
			for p in bilgi.sekil[no]:
				L.append([int(p), m * (_parca[int(p)][2] as Transform2D), r])
			if maxf(a.r, maxf(a.g, a.b)) > 0.002 and bilgi.golge.has(no):
				for p in bilgi.golge[no]:
					L.append([int(p), m * (_parca[int(p)][2] as Transform2D), Color(maxf(a.r, 0), maxf(a.g, 0), maxf(a.b, 0), r.a)])


func ciz(d: CanvasItem, hal: Vector2i, a: int, taban := Transform2D.IDENTITY) -> void:
	_boya(d, parcalar(hal, a), taban)


func _boya(d: CanvasItem, L: Array, taban: Transform2D) -> void:
	for p: Array in L:
		var k: Array = _parca[p[0]]
		var r: Color = p[2]
		d.draw_set_transform_matrix(taban * (p[1] as Transform2D))
		d.draw_texture_rect_region(sayfalar[k[0]], Rect2(Vector2.ZERO, k[1].size), k[1], Color(r.r * r.a, r.g * r.a, r.b * r.a, r.a))


## Kök filmi baştan oynayan sahne: içteki filmler sahneye girdikleri kareden sayar. Saklanmaz, renkler değişebilir.
func sahne_ciz(d: CanvasItem, k: int, taban: Transform2D) -> void:
	var L := []
	var f: Dictionary = bilgi.film[str(int(bilgi.kok))]
	_ekle(f.liste[int(f.kare[k])], k, k, Transform2D.IDENTITY, Color.WHITE, L)
	_boya(d, L, taban)


## Kök karede bu adla duran parçanın [dönüşümü, saydamlığı].
func yerlestirme(k: int, ad_: String) -> Array:
	var f: Dictionary = bilgi.film[str(int(bilgi.kok))]
	for y: Array in f.liste[int(f.kare[k])]:
		if y.size() > 7 and y[7].get("ad", "") == ad_:
			return [_donusum(y, 1), y[7].r[3] if y[7].has("r") else 1.0]
	return []


func dolu_mu(hal: Vector2i, a: int, nokta: Vector2) -> bool:
	for p: Array in parcalar(hal, a):
		var k: Array = _parca[p[0]]
		var q := (p[1] as Transform2D).affine_inverse() * nokta
		if Rect2(Vector2.ZERO, k[1].size).has_point(q):
			var im := dokunma[k[0]]
			if im.get_pixelv(Vector2i((q + k[1].position) / 4.0).clamp(Vector2i.ZERO, im.get_size() - Vector2i.ONE)).a * p[2].a > 0.4:
				return true
	return false


func sinir(hal: Vector2i, a: int) -> Rect2:
	var s := Rect2()
	for p: Array in parcalar(hal, a):
		var r := (p[1] as Transform2D) * Rect2(Vector2.ZERO, _parca[p[0]][1].size)
		s = r if s.size == Vector2.ZERO else s.merge(r)
	return s
