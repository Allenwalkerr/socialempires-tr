class_name Birlik
extends Node2D
## Köyde gezinen bir birlik. Duruşu ve yürüyüşü oyunun kendi kareleridir: kare = (duruş 0, yürüyüş 5) + yön (1..5).

const GEZINTI := 4 # durduğu yerden en çok kaç kare uzaklaşır

var ana: Node2D
var ad: String
var isim: String
var cizim: Sprite2D
var aralik := 0 # hangi yapının hemen arkasında çizilir; ana._birlikleri_sirala iki sınırın arasından seçer
var aralik_alt := 0
var aralik_ust := 0
var ev: Vector2i
var kare: Vector2i
var yol: Array[Vector2i] = []
var yon := 5
var ters := false
var hiz := 40.0
var bekleme := 0.0
var sure := 0.0
var _son := -1 # duruş + yön
var _son_kare := -1
var _kareler: Array = []
var _adim := 1.0
var _son_ters := false


func kur(a: Node2D, b: Dictionary) -> void:
	ana = a
	ad = b.ad
	isim = b.isim
	ev = Vector2i(int(b.a), int(b.b))
	kare = ev
	yon = int(b.yon)
	ters = b.ters
	hiz = 30.0 * float(b.hiz) # istemci (IsoUnit/updateMove): her karede uzun eksende `velocity` piksel, saniyede 30 kare
	position = Vector2(b.x, b.y)
	_araligi_bul()
	cizim = Sprite2D.new()
	cizim.centered = false
	cizim.region_enabled = true
	add_child(cizim)
	bekleme = randf_range(1.0, 12.0)
	sure = randf() * 4.0 # hepsi aynı anda aynı adımı atmasın
	_ciz(0)


func bekle(s: float) -> void:
	bekleme = maxf(bekleme, s)
	if yol.is_empty():
		return
	yol = [yol[0]] # başladığı adımı bitirir


func _process(delta: float) -> void:
	sure += delta
	if yol.is_empty():
		bekleme -= delta
		if bekleme <= 0.0:
			_yol_sec()
		_ciz(0)
		return
	var hedef: Vector2 = ana.yere(yol[0].x, yol[0].y) - Vector2(0, 27)
	var fark := hedef - position
	var uzun := maxf(absf(fark.x), absf(fark.y))
	if uzun <= hiz * delta:
		position = hedef
		kare = yol.pop_front()
		if yol.is_empty():
			bekleme = randf_range(2.0, 9.0)
		else:
			_don(yol[0] - kare)
		_araligi_bul()
		return
	position += fark / uzun * hiz * delta
	_ciz(5)


func _yol_sec() -> void:
	bekleme = randf_range(1.0, 4.0)
	for deneme in 6:
		var h := ev + Vector2i(randi_range(-GEZINTI, GEZINTI), randi_range(-GEZINTI, GEZINTI))
		if h == kare or not ana.izgara.is_in_boundsv(h) or ana.izgara.is_point_solid(h):
			continue
		if ana.birlikler.any(func(b: Birlik) -> bool: return b != self and (b.kare == h or (not b.yol.is_empty() and b.yol[-1] == h))):
			continue
		var y: Array[Vector2i] = ana.izgara.get_id_path(kare, h)
		if y.size() < 2 or y.size() > 14:
			continue
		y.pop_front()
		yol = y
		_don(yol[0] - kare)
		_araligi_bul()
		return


func _don(d: Vector2i) -> void:
	# a artınca ekranda sağ aşağı, b artınca sol aşağı gidilir
	var x := d.x - d.y
	var y := d.x + d.y
	ters = x < 0
	if x == 0:
		yon = 5 if y > 0 else 1
	elif y == 0:
		yon = 3
	else:
		yon = 4 if y > 0 else 2


func _araligi_bul() -> void:
	# iki kare arasındayken arkada kalanın sırası: yapının köşesinden dönerken önüne atlamaz
	var i := kare.x * 100 + kare.y
	aralik_ust = int(ana.koy.derinlik[i])
	aralik_alt = int(ana.koy.derinlik_alt[i])
	if not yol.is_empty():
		i = yol[0].x * 100 + yol[0].y
		aralik_ust = mini(aralik_ust, int(ana.koy.derinlik[i]))
		aralik_alt = mini(maxi(aralik_alt, int(ana.koy.derinlik_alt[i])), aralik_ust)
	ana.sira_bozuk = true


func _ciz(durus: int) -> void:
	if not ana.gorunen.has_point(position): # ekranda değil: görününce o anki karesi konur
		return
	if durus + yon != _son:
		_son = durus + yon
		_son_kare = -1
		var b := "%s:%d" % [ad, _son]
		_kareler = ana.koy.cerceve[b]
		_adim = float(ana.koy.adim[b])
	var k := int(sure * 30.0 / _adim) % _kareler.size()
	if k == _son_kare and ters == _son_ters:
		return
	_son_kare = k
	_son_ters = ters
	ana.kareyi_koy(cizim, _kareler[k])
	if ters:
		cizim.scale.x *= -1.0
