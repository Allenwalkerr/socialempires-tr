class_name Yapi
extends Figur
## Duran yapı. Üretimi bitince üstünde oyunun "topla" simgesi durur.

var no := 0
var tx := 0
var ty := 0
var hazir := 0.0 # üretimin biteceği an (sunucu saati), 0: üretmez
var birim := 0 # içindeki işçi sayısı
var odun := 0 # hasatta harcanan
var simge: Figur
var _kaynak := 0
var _yukseklik := 0.75 # Constants.DIST_ALTURA_TIRO; tarlada 0,5 (IsoElement/addIconoCollect @126-196)
var _ic := 1
var _ic_hazir := 1


func basla(e: Array, t: Array) -> void:
	no = int(e[0])
	tx = int(e[1])
	ty = int(e[2])
	_kaynak = int(t[7])
	odun = int(t[8])
	if float(t[6]) < 0.0:
		_yukseklik = 0.5
	guncelle(e)


func guncelle(e: Array) -> void:
	_ic = int(e[4])
	_ic_hazir = int(e[7])
	hazir = float(e[5])
	birim = int(e[6])


func bak(simdi: float, koy: Node2D) -> void:
	var bitti := hazir > 0.0 and simdi >= hazir
	_ic_kare(_ic_hazir if bitti else _ic)
	if bitti and not simge and _kaynak > 0:
		var c: Cizim = koy.simge(_kaynak)
		if c:
			simge = Figur.new()
			simge.kur(c, 0)
			var k: Array = cizim.bilgi.kutu[mini(hal.x, cizim.bilgi.kutu.size() - 1)]
			simge.position = Vector2(0, -(k[3] - k[1]) * _yukseklik)
			add_child(simge)
	elif not bitti and simge:
		simge.queue_free()
		simge = null


## Yanıt gelene kadar simge dönmesin diye süre ileri alınır; gerçek süreyi sunucunun yanıtı yazar.
func toplandi(simdi: float) -> void:
	hazir = simdi + 60.0
	if simge:
		simge.queue_free()
		simge = null


func _ic_kare(k: int) -> void:
	if k != hal.y:
		hal.y = k
		_an = -1
		queue_redraw()


func dolu_mu(nokta: Vector2) -> bool:
	return super(nokta) or (simge != null and simge.dolu_mu(get_transform().affine_inverse() * nokta))
