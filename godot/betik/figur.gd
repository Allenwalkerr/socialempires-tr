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
