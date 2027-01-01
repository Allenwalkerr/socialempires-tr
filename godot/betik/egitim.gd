class_name Egitim
extends Tuval
## Asker eğiten yapı seçilince açılan kart: birim, bedeli, kuyruk (istemcinin BuildingQueueManager'ı).

var yapi: Yapi
var _son := ""


func ac(y: Yapi) -> void:
	yapi = y if y and y.egitim != null else null
	visible = yapi != null
	queue_redraw()


func tazele() -> void:
	if visible:
		queue_redraw()


func cerceve() -> Rect2:
	var p: Vector4 = koy.arayuz.pay
	var b := Vector2(430, 150) * kat
	return Rect2(Vector2(p.x + 12 * kat, size.y - p.w - b.y - 186 * kat), b)


func _process(_d: float) -> void:
	if visible: # geri sayım değiştikçe çizilir
		var s := "%d %s" % [int(yapi.egitim.adet), sure_yaz(yapi.egitim_kalan(koy.simdi()))]
		if s != _son:
			_son = s
			queue_redraw()


func _draw() -> void:
	alanlar.clear()
	var e: Dictionary = yapi.egitim
	var r := cerceve()
	zemin("serit", r, Vector4(16, 14, 16, 14), kat)
	alanlar.append([r, func() -> void: pass]) # karta dokununca arkadaki seçilmesin
	var o := r.position
	sigdir("kucuk/" + str(e.resim), Rect2(o + Vector2(14, 14) * kat, Vector2(90, 90) * kat))
	yaz(e.ad, Rect2(o + Vector2(112, 10) * kat, Vector2(190, 26) * kat), 20 * kat, KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
	bedel(e.tur, int(e.bedel), Rect2(o + Vector2(112, 40) * kat, Vector2(95, 26) * kat))
	if int(e.yemek) > 0:
		bedel("f", int(e.yemek), Rect2(o + Vector2(212, 40) * kat, Vector2(95, 26) * kat))
	sigdir("nufus", Rect2(o + Vector2(112, 70) * kat, Vector2(36, 26) * kat))
	yaz(str(int(e.nufus)), Rect2(o + Vector2(151, 70) * kat, Vector2(50, 26) * kat), 19 * kat, KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
	sigdir("sure", Rect2(o + Vector2(212, 70) * kat, Vector2(36, 26) * kat))
	yaz(sure_yaz(float(e.sure)), Rect2(o + Vector2(251, 70) * kat, Vector2(60, 26) * kat), 19 * kat, KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
	var n := int(e.adet)
	dugme("Eğit", Rect2(o + Vector2(312, 12) * kat, Vector2(108, 48) * kat), koy.egit.bind(yapi), n < int(e.sinir))
	if n > 0:
		var kalan := yapi.egitim_kalan(koy.simdi())
		yaz("Sırada %d / %d · %s" % [n, int(e.sinir), sure_yaz(kalan)], Rect2(o + Vector2(14, 108) * kat, Vector2(200, 30) * kat), 17 * kat, KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
		dugme("Çıkar", Rect2(o + Vector2(312, 62) * kat, Vector2(108, 40) * kat), koy.egitimden_cikar.bind(yapi))
		dugme("Hemen bitir: %d nakit" % ceili(kalan / 3600.0), Rect2(o + Vector2(218, 104) * kat, Vector2(202, 40) * kat), koy.egitimi_bitir.bind(yapi))
	else:
		yaz("Sıra boş.", Rect2(o + Vector2(14, 108) * kat, Vector2(200, 30) * kat), 17 * kat, SOLUK, HORIZONTAL_ALIGNMENT_LEFT)
