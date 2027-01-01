extends Node
## Yalnız bilgisayarda: -- resim <dosya> <vakit> <efekt 0|1> <x> <y> <ölçek> | -- film | -- olcum. Uygulamada hiç yüklenmez.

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
	elif A[0] == "olcum":
		_olcum()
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


## Gerçek ekran kartına da taşınan ölçüler: çizim çağrısı, üst üste binme, betik süresi, doku belleği, açılış.
func _olcum() -> void:
	var vp := get_viewport().get_viewport_rid()
	print("ölçüm açılış: %d ms (motorun başından ilk kareye)" % Time.get_ticks_msec())
	for i in 5:
		await get_tree().process_frame
	print("ölçüm doku: %.1f MB, tampon: %.1f MB, düğüm: %d" % [Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED) / 1e6,
		Performance.get_monitor(Performance.RENDER_BUFFER_MEM_USED) / 1e6, Performance.get_monitor(Performance.OBJECT_NODE_COUNT)])
	RenderingServer.viewport_set_measure_render_time(vp, true)
	for d: Array in [["Gündüz", 1, 0.3], ["Gündüz", 1, 0.7], ["Gündüz", 1, 1.6], ["Gündüz", 0, 0.7], ["Gece", 1, 0.3], ["Gece", 1, 0.7], ["Gece", 1, 1.6]]:
		ana.vakti_sec(d[0], 0.0)
		ana.efektleri_ac(d[1] == 1, 0.0)
		ana.merkez = Vector2.ZERO
		ana.olcek = d[2]
		for i in 4:
			await get_tree().process_frame
		var cpu: Array[float] = []
		var gpu: Array[float] = []
		var kare: Array[float] = []
		var cagri := 0.0
		for i in 15:
			var t0 := Time.get_ticks_usec()
			await get_tree().process_frame
			kare.append((Time.get_ticks_usec() - t0) / 1000.0)
			cpu.append(RenderingServer.viewport_get_measured_render_time_cpu(vp))
			gpu.append(RenderingServer.viewport_get_measured_render_time_gpu(vp))
			cagri += Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME) / 15.0
		for L in [cpu, gpu, kare]:
			L.sort()
		print("ölçüm %s efekt %d ölçek %.1f: çağrı %.0f, nesne %d, çizici cpu %.2f ms, gpu %.1f ms, kare %.1f ms" % [d[0], d[1], d[2], cagri,
			RenderingServer.viewport_get_render_info(vp, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_CANVAS, RenderingServer.VIEWPORT_RENDER_INFO_OBJECTS_IN_FRAME),
			cpu[7], gpu[7], kare[7]])
	_sure("görünüm", ana._gorunumu_kur)
	_sure("sıralama", ana._birlikleri_sirala)
	_sure("ana _process (hepsi)", ana._process.bind(0.016))
	_sure("birlikler _process (%d)" % ana.birlikler.size(), func() -> void:
		for b in ana.birlikler:
			b._process(0.016))
	await _ust_uste()
	get_tree().quit()


func _sure(ad: String, is_: Callable) -> void:
	var L: Array[int] = []
	for i in 300:
		var t0 := Time.get_ticks_usec()
		is_.call()
		L.append(Time.get_ticks_usec() - t0)
	L.sort()
	print("ölçüm betik %s: ortanca %d µs, en kötü %%5 %d µs" % [ad, L[150], L[285]])


func _ust_uste() -> void: # kırmızı: boyanan kat, yeşil: gölgelendiricinin gerçekten iş yaptığı (saydam olmayan) kat
	var m := ShaderMaterial.new()
	m.shader = Shader.new()
	m.shader.code = "shader_type canvas_item; render_mode unshaded, blend_add; void fragment() { COLOR = vec4(8.0 / 255.0, COLOR.a > 0.0 ? 8.0 / 255.0 : 0.0, 0.0, 1.0); }"
	ana.efektleri_ac(false, 0.0)
	ana.arayuz.visible = false
	RenderingServer.set_default_clear_color(Color.BLACK)
	for s in ana.dunya.find_children("*", "Node2D", true, false):
		s.material = m
	ana.process_mode = Node.PROCESS_MODE_DISABLED # kare değişince asıl malzeme geri gelmesin
	for olcek in [0.3, 0.7, 1.6]:
		ana.olcek = olcek
		ana._gorunumu_kur()
		await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var r := get_viewport().get_texture().get_image()
		r.convert(Image.FORMAT_RGB8)
		var v := r.get_data()
		var k := 0
		var y := 0
		var n := 0
		for i in range(0, v.size(), 21):
			k += v[i]
			y += v[i + 1]
			n += 1
		print("ölçüm üst üste ölçek %.1f: piksel başına %.2f kat, saydam olmayan %.2f kat" % [olcek, k / 8.0 / n, y / 8.0 / n])
