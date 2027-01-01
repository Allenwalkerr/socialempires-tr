class_name Figur
extends Node2D
## Haritada duran ya da yürüyen bir çizim. Hareketler oyunun kendi kare hızındadır: saniyede 30.

const HIZ := 30.0

var cizim: Cizim
var isim: String
var hal := Vector2i.ZERO # (kök kare, iç filmin ilk karesi; 0: baştan oynar)
var kayma := Vector2.ZERO
var ters := false
var faz := 0
var sira := 0.0 # zIndex
var no := 0
var tx := 0 # kayıttaki kare
var ty := 0
var boyut := Vector2i.ONE # kapladığı kareler: (tx, ty) ve ondan geriye
var _an := -1
# savaş (savas.gd)
var taraf := 0 # 1: düşman
var can := 0
var en_can := 0
var saldiri := 0
var savunma := 0
var menzil := 0
var aralik := 0 # iki vuruş arası kare
var mermi: Variant # [çizim, hız, eğri, saçılma, gecikme] ya da null: yakın dövüş
var islev := "" # subcat_functional
var ustun := "" # bu işlevdekine 1,35 kat vurur
var uretir := false
var hedef: Figur
var oldu := false
var sapma := randi() % 5 # iDelayAttack
var yenilmez := false # can gösterilir ama eksilmez (DeadlyDragonBossDelegate)
var sersem := false # Incapacitated: kımıldamaz, vurmaz
var cagrilan := false # summoned: ödül getirmez
var ucar := false # yapıların ve suyun üstünden geçer (AStar/findPath flying)
var _bar: Node2D
var _ates: Figur
var _kan: Figur
var kan_karesi := 0


func kur(c: Cizim, kok: int, ic := 0) -> void:
	use_parent_material = true
	cizim = c
	hal = Vector2i(mini(kok, c.kok_sayisi() - 1), ic)
	queue_redraw()


## Yapının yeri (istemci IsoElement/setGraphic): x = -int(en / 2), y = -boy.
func yapi_kaymasi() -> void:
	var k: Array = cizim.bilgi.kutu[mini(hal.x, cizim.bilgi.kutu.size() - 1)]
	kayma = Vector2(-int((k[2] - k[0]) / 2.0), -(k[3] - k[1]))


func kareler(x := tx, y := ty) -> Array[Vector2i]:
	var r: Array[Vector2i] = []
	for i in boyut.x:
		for j in boyut.y:
			r.append(Vector2i(x - i, y - j))
	return r


## Utils$/assignZIndex
func sirasi(x := tx, y := ty) -> float:
	return 20000.0 + 100.0 * (x + y - boyut.x)


func kareyi_sec(k: int) -> void:
	k = mini(k, cizim.kok_sayisi() - 1)
	if k != hal.x:
		hal.x = k
		_an = -1
		queue_redraw()


func adimla(zaman: float) -> void:
	var a := cizim.an(hal, int(zaman * HIZ) + faz)
	if a != _an:
		_an = a
		queue_redraw()


func taban() -> Transform2D:
	return Transform2D(0.0, Vector2(-1.0 if ters else 1.0, 1.0), 0.0, kayma)


func _draw() -> void:
	if cizim:
		cizim.ciz(self, hal, maxi(0, _an), taban())


func dolu_mu(nokta: Vector2) -> bool:
	return cizim.dolu_mu(hal, maxi(0, _an), taban().affine_inverse() * (get_transform().affine_inverse() * nokta))


func sinir() -> Rect2:
	return get_transform() * (taban() * cizim.sinir(hal, maxi(0, _an)))


# --- savaş

func savas_bilgisi(t: Array) -> void:
	islev = str(t[12])
	can = int(t[14])
	en_can = can
	saldiri = int(t[15])
	savunma = int(t[16])
	menzil = int(t[17])
	aralik = int(t[18])
	mermi = t[20]
	ucar = t[19]
	ustun = str(t[23])
	uretir = int(t[7]) > 0


func alan() -> Rect2i:
	return Rect2i(Vector2i(tx, ty) - boyut + Vector2i.ONE, boyut)


func merkez_kare() -> Vector2i:
	return Vector2i(tx, ty)


## Merminin çıktığı ve vurduğu yer: boyunun 0,75'i (Constants.DIST_ALTURA_TIRO).
func govde() -> Vector2:
	var k: Array = cizim.bilgi.kutu[mini(hal.x, cizim.bilgi.kutu.size() - 1)]
	return position - Vector2(0, (k[3] - k[1]) * 0.75)


## Oyunun kendi can çubuğu (BarraVidaMC, 0,6 boy); kırmızısı eksilen can kadar uzar (updateVida).
func cani_goster(koy: Node2D) -> void:
	if _bar == null:
		var c: Cizim = koy.cizimler.get("BarraVidaMC")
		var r: Cizim = koy.cizimler.get("CanKirmizi")
		if c == null or r == null:
			return
		c = c.adli({"barraRoja": 0})
		_bar = Node2D.new()
		_bar.use_parent_material = true
		_bar.scale = Vector2(0.6, 0.6)
		_bar.z_index = 2
		_bar.draw.connect(func() -> void:
			c.ciz(_bar, Vector2i.ZERO, 0, Transform2D.IDENTITY)
			var oran := 1.0 - float(can) / en_can
			r.ciz(_bar, Vector2i.ZERO, 0, Transform2D(0.0, Vector2(1.52 * oran, 1.0), 0.0, Vector2(80.15, -0.65))))
		add_child(_bar)
		var k: Array = cizim.bilgi.kutu[mini(hal.x, cizim.bilgi.kutu.size() - 1)]
		_bar.position = Vector2(-24, -(k[3] - k[1]) - 8)
	_bar.visible = can < en_can and can > 0
	_bar.queue_redraw()


func _ek(c: Cizim, kare: int, y: float) -> Figur:
	if c == null:
		return null
	var f := Figur.new()
	f.kur(c, kare)
	f.position.y = y
	add_child(f)
	return f


## Yangın (IsoBuilding/updateFlamesGraphics): canı eksilince 1, üçte ikinin altında 2, üçte birin altında 3, bitince 4 alev.
static func alev(can_: int, en: int) -> int:
	var y := can_ * 100.0 / en
	return 4 if y == 0 else 3 if y < 34 else 2 if y < 67 else 1 if y < 100 else 0


## Vurulunca: yapı tutuşur, birlik kanar (recibirAtaque @893-953).
func vuruldu(koy: Node2D) -> void:
	cani_goster(koy)
	if self is Yapi:
		var a := alev(can, en_can)
		if _ates == null and a > 0:
			_ates = _ek(koy.cizimler.get("FireMC"), a - 1, 0.0)
		elif _ates:
			_ates.kareyi_sec(a - 1)
	elif _kan == null:
		var k: Array = cizim.bilgi.kutu[mini(hal.x, cizim.bilgi.kutu.size() - 1)]
		_kan = _ek(koy.cizimler.get("BloodSpilled2MC"), 0, -(k[3] - k[1]) / 2.0)
		koy.savas.kanayan.append(self)


func kan_ak(kare: float) -> bool:
	if _kan == null or kare >= _kan.cizim.kok_sayisi():
		if _kan:
			_kan.queue_free()
			_kan = null
		return false
	_kan.kareyi_sec(int(kare))
	return true
