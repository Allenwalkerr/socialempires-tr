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
var kesilen: Yapi # kestiği ağaç, taş ya da altın
var _kesme := 0.0
var davranis := 0 # 1 saldırgan, 2 edilgen, 3 kaçan (IA.CONDITION_*)
var zorla := false # oyuncunun emriyle yürüyor: varana kadar dövüşmez (IA.STATE_FORCE_MOVE)
var cekildi := false
var cikis := Vector2i.ZERO # düşmanın geldiği yer
var son_emir := 0
var gorus := Savas.GORUS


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
	if oldu or sersem:
		return
	if yol.is_empty():
		if hedef or taraf == 1 or koy.ada:
			return
		if kesilen:
			_kes(delta)
			return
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
		zorla = false
		if girecek:
			var y := girecek
			girecek = null
			kareyi_sec(yon - 1)
			koy.iceri_gir(self, y)
			return
		kareyi_sec(yon - 1)
		if kesilen:
			_kesme = float(koy.veri.dogal[kesilen.islev][0]) if is_instance_valid(kesilen) else 0.0
		elif kare != ev and (kare - ev).length_squared() > GEZINTI * GEZINTI * 2 and taraf == 0: # savaşta yeri değişti
			koy.yerlesti(self)
	else:
		_don(yol[0] - kare)


## Oyuncunun emriyle yürür. Yapıya gidiyorsa kenarına kadar. Yol yoksa false.
func git(h: Vector2i, y: Yapi = null) -> bool:
	var g: AStarGrid2D = koy.gok if ucar else koy.izgara
	var basi: Vector2i = yol[0] if not yol.is_empty() else kare # yarım adım geri dönülmez
	var r: Array[Vector2i] = []
	if y:
		for k in y.kareler(): # yapının kareleri dolu: geçici açılır, yol ilk yapı karesinden önce biter
			g.set_point_solid(k, false)
		r = g.get_id_path(basi, h)
		for k in y.kareler():
			g.set_point_solid(k, not ucar)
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


# --- doğal kaynak

## Köylü ağaca, taşa ya da altına gider, yanında durup keser; biri biter bitmez en yakındaki aynı türe geçer (IsoElement/tick).
func kes(y: Yapi) -> bool:
	hedef = null
	kesilen = null
	if not git(Vector2i(y.tx, y.ty), y):
		return false
	girecek = null # içine girmez, yanında durur
	kesilen = y
	y.kesen = self
	return true


func _kes(delta: float) -> void:
	if not is_instance_valid(kesilen) or kesilen.kesen != self:
		kesilen = null
		return
	_don((kesilen.merkez_kare() - kare).sign())
	kareyi_sec((9 if kesilen.islev == "125" else 19) + yon) # ANIMATION_ATTACKING, ANIMATION_HARVESTING
	_kesme -= delta
	if _kesme > 0.0:
		return
	var y := kesilen
	kesilen = null
	koy.kesildi(self, y)


func birak() -> void:
	if kesilen and is_instance_valid(kesilen):
		kesilen.kesen = null
	kesilen = null


# --- savaş

func savas_bilgisi(t: Array) -> void:
	super(t)
	davranis = int(t[22])


func alan() -> Rect2i:
	return Rect2i(kare, Vector2i.ONE)


func merkez_kare() -> Vector2i:
	return kare


## Dövüşürken hedefine döner ve vurur (ANIMATION_ATTACKING: 10. kareden).
func bak_yone(d: Vector2i) -> void:
	_don(d.sign())
	kareyi_sec(9 + yon)


## ANIMATION_DYING: 15. kareden; ölüm bir kez oynar.
func ol() -> void:
	yol = []
	faz = -int(koy.zaman * HIZ)
	kareyi_sec(14 + yon)
	if _bar:
		_bar.visible = false


## Hedefin yanında, başka birliğin gitmediği en yakın kareye yürür; menzilliyse menzile girince durur (getAttackFormationTiles).
func yaklas(h: Figur) -> bool:
	var a := h.alan().grow(1)
	var tutulan: Dictionary = koy.varislar(self)
	var aday: Array[Vector2i] = []
	for x in range(a.position.x, a.end.x):
		for y in range(a.position.y, a.end.y):
			var k := Vector2i(x, y)
			if (x == a.position.x or y == a.position.y or x == a.end.x - 1 or y == a.end.y - 1) and koy.izgara.is_in_boundsv(k) \
					and (ucar or not koy.izgara.is_point_solid(k)) and (menzil > 1 or not tutulan.has(k)):
				aday.append(k)
	aday.sort_custom(func(p: Vector2i, q: Vector2i) -> bool: return p.distance_squared_to(kare) < q.distance_squared_to(kare))
	for k in aday.slice(0, 3):
		if git(k):
			if menzil > 1:
				for i in yol.size():
					if Savas.uzaklik(Rect2i(yol[i], Vector2i.ONE), h.alan()) <= menzil:
						yol = yol.slice(0, i + 1)
						break
			return true
	return false
