class_name Egitim
extends Tuval
## Seçilenin kartı (istemcinin EP_* panelleri). Asker eğiten yapıda birim, bedeli ve kuyruk (EP_NewBarracksMC); birlik alan
## yapıda içindekiler (EP_REFUGE_MC, EP_Farm_MC); birlikte gücü (EP_UnitMC).

var yapi: Yapi # eğiten ya da içine birlik alan
var birlik: Birlik
var _son := ""


func ac(f: Figur) -> void:
	yapi = f as Yapi
	birlik = f as Birlik
	if yapi and yapi.egitim == null and yapi.siga == 0:
		yapi = null
	visible = yapi != null or birlik != null
	queue_redraw()


func tazele() -> void:
	if visible:
		queue_redraw()


func cerceve() -> Rect2:
	var p: Vector4 = koy.arayuz.pay
	var b := Vector2(430, 150) * kat
	return Rect2(Vector2(p.x + 12 * kat, size.y - p.w - b.y - 186 * kat), b)


func _process(_d: float) -> void:
	if visible and yapi and yapi.egitim != null: # geri sayım değiştikçe çizilir
		var s := "%d %s" % [int(yapi.egitim.adet), sure_yaz(yapi.egitim_kalan(koy.simdi()))]
		if s != _son:
			_son = s
			queue_redraw()


func _draw() -> void:
	alanlar.clear()
	var r := cerceve()
	zemin("serit", r, Vector4(16, 14, 16, 14), kat)
	alanlar.append([r, func() -> void: pass]) # karta dokununca arkadaki seçilmesin
	var o := r.position
	if birlik:
		_gucu(o)
	elif yapi.egitim != null:
		_egit(o, yapi.egitim)
	else:
		_icindekiler(r)


## Saldırı, savunma ve menzil; config'teki değerler.
func _gucu(o: Vector2) -> void:
	var t: Array = koy.veri.tanim[str(birlik.no)]
	sigdir("kucuk/" + str(t[0]), Rect2(o + Vector2(14, 14) * kat, Vector2(120, 120) * kat))
	yaz(birlik.isim, Rect2(o + Vector2(146, 12) * kat, Vector2(270, 28) * kat), 21 * kat, KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
	var i := 0
	for x: Array in [["Can", t[14]], ["Saldırı", t[15]], ["Savunma", t[16]], ["Menzil", t[17]]]:
		var q := o + Vector2(146 + i % 2 * 140, 52 + i / 2 * 42) * kat
		yaz(x[0], Rect2(q, Vector2(74, 30) * kat), 16 * kat, SOLUK, HORIZONTAL_ALIGNMENT_LEFT)
		yaz(Arayuz.binlik(int(x[1])), Rect2(q + Vector2(76, 0) * kat, Vector2(60, 30) * kat), 19 * kat, KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
		i += 1


func _icindekiler(r: Rect2) -> void:
	var n := yapi.icinde.size()
	yaz("İçinde %d / %d" % [n, yapi.siga] + (" · çıkarmak için dokun" if n > 0 else ""), Rect2(r.position + Vector2(14, 8) * kat, Vector2(400, 28) * kat), 18 * kat, KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
	if n == 0:
		yaz("Sokmak için önce birliğe, sonra bu yapıya dokun.", Rect2(r.position + Vector2(14, 50) * kat, Vector2(400, 60) * kat), 17 * kat, SOLUK, HORIZONTAL_ALIGNMENT_LEFT, 2)
	var en := minf(96.0, 402.0 / maxi(1, n)) * kat
	for i in n:
		var k := Rect2(r.position + Vector2(14 * kat + i * en, 42 * kat), Vector2(en - 4 * kat, 96 * kat))
		sigdir("kucuk/" + str(koy.veri.tanim[str(int(yapi.icinde[i]))][0]), k)
		alanlar.append([k, koy.disari_cikar.bind(yapi, i)])


func _egit(o: Vector2, e: Dictionary) -> void:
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
