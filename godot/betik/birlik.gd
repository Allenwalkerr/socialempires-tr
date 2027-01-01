class_name Birlik
extends Figur
## Köyde gezinen bir birlik. Duruş ve yürüyüş oyunun kendi kareleridir: kök kare = (duruş 0, yürüyüş 5) + yön - 1 (yön 1..5).

const GEZINTI := 4 # durduğu yerden en çok kaç kare uzaklaşır

var koy: Node2D
var ev: Vector2i
var kare: Vector2i
var yol: Array[Vector2i] = []
var yon := 5
var hiz := 30.0
var bekleme := 0.0
var girecek: Yapi # varınca içine girer


func basla(k: Node2D, yer: Vector2, hiz_: float) -> void:
	koy = k
	ev = Vector2i(yer)
	kare = ev
	tx = ev.x
	ty = ev.y
	hiz = 30.0 * hiz_ # IsoUnit/updateMove: her karede uzun eksende `velocity` piksel, saniyede 30 kare
	faz = randi() % 97 # hepsi aynı anda aynı adımı atmasın
	bekleme = randf_range(1.0, 12.0)
	_don([Vector2i(1, 0), Vector2i(0, 1), Vector2i(1, 1), Vector2i(1, -1), Vector2i(-1, 1)].pick_random()) # IsoUnit/<kurucu> @671: yön rastgele
	kareyi_sec(yon - 1)


func yuru(delta: float) -> void:
	if yol.is_empty():
		bekleme -= delta
		if bekleme <= 0.0:
			_yol_sec()
		return
	var hedef: Vector2 = koy.yer(yol[0].x, yol[0].y) - Vector2(0, 27)
	var fark := hedef - position
	var uzun := maxf(absf(fark.x), absf(fark.y))
	if uzun > hiz * delta:
		position += fark / uzun * hiz * delta
		return
	position = hedef
	kare = yol.pop_front()
	koy.siraya_koy(self, 20000.0 + 100.0 * (kare.x + kare.y - 1))
	if yol.is_empty():
		bekleme = randf_range(2.0, 9.0)
		if girecek:
			var y := girecek
			girecek = null
			kareyi_sec(yon - 1)
			koy.iceri_gir(self, y)
			return
		kareyi_sec(yon - 1)
	else:
		_don(yol[0] - kare)


## Oyuncunun emriyle yürür. Yapıya gidiyorsa kenarına kadar. Yol yoksa false.
func git(h: Vector2i, y: Yapi = null) -> bool:
	var g: AStarGrid2D = koy.izgara
	var basi: Vector2i = yol[0] if not yol.is_empty() else kare # yarım adım geri dönülmez
	var r: Array[Vector2i] = []
	if y:
		for k in y.kareler(): # yapının kareleri dolu: geçici açılır, yol ilk yapı karesinden önce biter
			g.set_point_solid(k, false)
		r = g.get_id_path(basi, h)
		for k in y.kareler():
			g.set_point_solid(k, true)
		for i in r.size():
			if y.kareler().has(r[i]):
				r = r.slice(0, i)
				break
	elif g.is_in_boundsv(h) and not g.is_point_solid(h):
		r = g.get_id_path(basi, h)
	if r.is_empty():
		return false
	girecek = y
	if yol.is_empty():
		r.pop_front()
	yol = r
	if yol.is_empty(): # zaten yanında
		yol = [kare]
	else:
		_don(yol[0] - kare)
	return true


func _yol_sec() -> void:
	bekleme = randf_range(1.0, 4.0)
	if hiz <= 0.0:
		return
	for deneme in 6:
		var h := ev + Vector2i(randi_range(-GEZINTI, GEZINTI), randi_range(-GEZINTI, GEZINTI))
		if h == kare or not koy.izgara.is_in_boundsv(h) or koy.izgara.is_point_solid(h):
			continue
		var y: Array[Vector2i] = koy.izgara.get_id_path(kare, h)
		if y.size() < 2 or y.size() > 14:
			continue
		y.pop_front()
		yol = y
		_don(yol[0] - kare)
		return


## a artınca ekranda sağ aşağı, b artınca sol aşağı gidilir.
func _don(d: Vector2i) -> void:
	var x := d.x - d.y
	var y := d.x + d.y
	if ters != (x < 0):
		ters = x < 0
		queue_redraw()
	if x == 0:
		yon = 5 if y > 0 else 1
	elif y == 0:
		yon = 3
	else:
		yon = 4 if y > 0 else 2
	kareyi_sec(4 + yon)
