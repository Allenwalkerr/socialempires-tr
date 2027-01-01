extends Node
## Yalnız bilgisayarda: -- resim <dosya> <vakit> <efekt 0|1> <x> <y> <ölçek> | -- film. Uygulamada hiç yüklenmez.

var ana: Node2D
var t := 0.0
var A := OS.get_cmdline_user_args()
var yapilan := {}


func _ready() -> void:
	seed(5)
	if A[0] == "resim":
		for b in ana.birlikler: # kıyas için birimler yerinde dursun
			b.bekleme = 1e9
		ana.vakti_sec(A[2], 0.0)
		ana.efektleri_ac(A[3] == "1", 0.0)
		ana.merkez = Vector2(float(A[4]), float(A[5]))
		ana.olcek = float(A[6])
		ana.arayuz._yaz()
		ana.arayuz.visible = A.size() > 7
		for i in 4:
			await get_tree().process_frame
		if A.size() > 8:
			var p := A[8].split(",")
			ana.sec(Vector2(float(p[0]), float(p[1])))
			for i in 30:
				await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(A[1])
		get_tree().quit()
	elif A[0] == "secme": # her yapıyı görünen bir pikselinden dokunup seçer
		for i in 3:
			await get_tree().process_frame
		var tamam := 0
		var ortulu := 0
		for n in ana.nesneler:
			ana.merkez = n.dugum.position
			ana.olcek = 1.0
			await get_tree().process_frame
			var s: Sprite2D = n.parcalar[0]
			var bulundu := false
			for k in 400:
				var p := s.get_global_transform() * (s.offset + Vector2(randf(), randf()) * s.region_rect.size)
				if ana._degdi(n.dugum, n.parcalar, p) and ana.bul(ana.get_canvas_transform() * p).get("dugum") == n.dugum:
					bulundu = true
					break
			if bulundu:
				tamam += 1
			else:
				ortulu += 1
				print("seçilemedi: ", n.isim, n.dugum.position)
		var bos: Dictionary = ana.bul(Vector2(-5000, -5000))
		print("seçme: ", tamam, " yapı seçildi, ", ortulu, " seçilemedi, boş yer: ", bos.is_empty())
		get_tree().quit()
	elif A[0] == "film":
		ana.merkez = Vector2(-420, 120)
		ana.olcek = float(A[1])
		for b in ana.birlikler:
			b.bekleme = randf_range(0.0, 5.0)
		_film()


func _dokunus(no: int, yer: Vector2, basili: bool) -> void:
	var e := InputEventScreenTouch.new()
	e.index = no
	e.position = yer
	e.pressed = basili
	Input.parse_input_event(e)


func _kaydir(no: int, yer: Vector2) -> void:
	var e := InputEventScreenDrag.new()
	e.index = no
	e.position = yer
	Input.parse_input_event(e)


func _bekle(sn: float) -> void:
	for i in roundi(sn * 30.0):
		await get_tree().process_frame


func _hareket(sn: float, yollar: Array) -> void: # [[başlangıç, bitiş], ...] parmak başına bir yol, gerçek dokunma olaylarıyla
	for i in yollar.size():
		_dokunus(i, yollar[i][0], true)
	var n := roundi(sn * 30.0)
	for k in range(1, n + 1):
		await get_tree().process_frame
		for i in yollar.size():
			_kaydir(i, yollar[i][0].lerp(yollar[i][1], smoothstep(0.0, 1.25, float(k) / n)))
	for i in range(yollar.size() - 1, -1, -1):
		_dokunus(i, yollar[i][1], false)


func _dokun(yer: Vector2) -> void:
	_dokunus(0, yer, true)
	await _bekle(0.07)
	_dokunus(0, yer, false)


func _film() -> void:
	var b := ana.get_viewport_rect().size
	await _bekle(1.2)
	await _hareket(0.8, [[b * Vector2(0.75, 0.55), b * Vector2(0.42, 0.45)]])
	await _bekle(1.2)
	await _hareket(1.4, [[b * Vector2(0.44, 0.56), b * Vector2(0.27, 0.72)], [b * Vector2(0.56, 0.46), b * Vector2(0.73, 0.30)]])
	await _bekle(1.0)
	for ad in ["Kilise", "Konak III"]:
		for n in ana.nesneler:
			if n.isim != ad:
				continue
			var yer := _gorunen_yer(n, b)
			if yer == Vector2.INF:
				print("dokunulan: ", ad, " ekranda yok")
				continue
			await _dokun(yer)
			await _bekle(0.1)
			print("dokunulan: ", ad, " seçilen: ", ana.secili.get("isim", "-"))
			break
		await _bekle(1.3)
	ana.birak()
	for i in 3: # sabah, gün batımı, gece
		ana.arayuz.vakit_d.pressed.emit()
		await _bekle(2.3)
	await _hareket(1.2, [[b * Vector2(0.28, 0.72), b * Vector2(0.41, 0.58)], [b * Vector2(0.72, 0.30), b * Vector2(0.59, 0.43)]])
	await _bekle(0.9)
	ana.arayuz.efekt_d.pressed.emit()
	await _bekle(1.2)
	ana.arayuz.efekt_d.pressed.emit()
	await _bekle(3.0)
	get_tree().quit()


func _gorunen_yer(n: Dictionary, b: Vector2) -> Vector2: # yapının ekranda görünen, üstü örtülmemiş bir noktası
	var s: Sprite2D = n.parcalar[0]
	for k in 3000:
		var p := s.get_global_transform() * (s.offset + Vector2(randf(), randf()) * s.region_rect.size)
		var e: Vector2 = ana.get_canvas_transform() * p
		if Rect2(b * 0.08, b * 0.72).has_point(e) and ana.bul(e).get("dugum") == n.dugum:
			return e
	return Vector2.INF
