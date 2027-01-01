extends Node
## Yalnız bilgisayarda: -- resim <dosya> <vakit> <efekt 0|1> <x> <y> <ölçek> | -- film | -- olcum
## -- jest: parmak hareketlerini gerçek dokunma olaylarıyla denetler | -- birim <sn>: yürüyüşü denetler. Uygulamada hiç yüklenmez.

var ana: Node2D
var t := 0.0
var A := OS.get_cmdline_user_args()
var yapilan := {}


func _ready() -> void:
	seed(5)
	if OS.has_environment("SE_EKRAN"): # telefon taklidi: dpi,sol,üst,sağ,alt
		var e := OS.get_environment("SE_EKRAN").split_floats(",")
		ana.arayuz.deneme_dpi = e[0]
		ana.arayuz.deneme_pay = Vector4(e[1], e[2], e[3], e[4])
		ana._boyut()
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
	elif A[0] == "dizi": # dizi <klasör> <x> <y> <ölçek> <adet>: yürüyüşü görmek için art arda kareler
		ana.merkez = Vector2(float(A[2]), float(A[3]))
		ana.olcek = float(A[4])
		for b in ana.birlikler:
			b.bekleme = randf_range(0.0, 1.0)
		for i in int(A[5]):
			for j in 4:
				await get_tree().process_frame
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png("%s/%03d.png" % [A[1], i])
		get_tree().quit()
	elif A[0] == "jest":
		_jest()
	elif A[0] == "birim":
		_birim()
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


# --- denetimler

var kalan := 0


func _olc(ad: String, dogru: bool, ek := "") -> void:
	kalan += int(not dogru)
	print("yoklama ", "TAMAM" if dogru else "HATA", " ", ad, " ", ek)


func _nokta(e: Vector2) -> Vector2: # ekrandaki yerin köydeki karşılığı
	return (e - ana.get_viewport_rect().size / 2.0) / ana.olcek + ana.merkez


func _dur() -> void:
	ana.hiz = Vector2.ZERO
	ana.merkez = Vector2(0, 100)
	ana.olcek = 0.8
	ana.birak()
	await _bekle(0.1)


func _jest() -> void:
	RenderingServer.render_loop_enabled = false # çizim gerekmez; --fixed-fps ister
	for b in ana.birlikler:
		b.bekleme = 1e9
	var b := ana.get_viewport_rect().size
	var o := b / 2.0
	await _dur()
	var p0 := _nokta(o)
	var m0: Vector2 = ana.merkez
	_dokunus(0, o, true)
	for k in 10:
		await get_tree().process_frame
		_kaydir(0, o + Vector2(20, 9) * (k + 1))
	await get_tree().process_frame
	_olc("tek parmak: tutulan nokta parmakta", _nokta(o + Vector2(200, 90)).distance_to(p0) < 0.5)
	var m: Vector2 = ana.merkez
	_dokunus(0, o + Vector2(200, 90), false)
	await _bekle(0.3)
	_olc("bırakınca kayarak sürer", (ana.merkez - m).dot(Vector2(-20, -9)) > 30.0, str(ana.merkez - m))
	await _bekle(3.0)
	m = ana.merkez
	await _bekle(0.3)
	_olc("kayma durur", m == ana.merkez)
	_olc("kayma parmağın hızıyla orantılı", absf(ana.merkez.x - m0.x - -200 / 0.8 + 600 / 4.2 / 0.8) < 90.0, str(ana.merkez - m0))
	_dokunus(0, o, true)
	for k in 10:
		await get_tree().process_frame
		_kaydir(0, o + Vector2(20, 0) * (k + 1))
	await _bekle(0.4)
	m = ana.merkez
	_dokunus(0, o + Vector2(200, 0), false)
	await _bekle(0.3)
	_olc("durup kalkan parmak kaydırmaz", m.distance_to(ana.merkez) < 1.0, str(ana.merkez - m))
	_olc("kaydırma seçmez", ana.secili.is_empty())
	await _dur()
	var yol := [[o + Vector2(-90, 20), o + Vector2(-160, 60)], [o + Vector2(110, -10), o + Vector2(170, -50)]]
	var orta0 := _nokta((yol[0][0] + yol[1][0]) / 2.0)
	for i in 2:
		_dokunus(i, yol[i][0], true)
	for k in range(1, 21):
		await get_tree().process_frame
		for i in 2:
			_kaydir(i, yol[i][0].lerp(yol[i][1], k / 20.0))
	await get_tree().process_frame
	_olc("iki parmak: orta nokta sabit", _nokta((yol[0][1] + yol[1][1]) / 2.0).distance_to(orta0) < 1.0)
	_olc("iki parmak: ölçek açıklık kadar", absf(ana.olcek / 0.8 - yol[0][1].distance_to(yol[1][1]) / yol[0][0].distance_to(yol[1][0])) < 0.01, str(ana.olcek))
	m = ana.merkez
	_dokunus(1, yol[1][1], false)
	await get_tree().process_frame
	_kaydir(0, yol[0][1] + Vector2(3, 0))
	await get_tree().process_frame
	_olc("bir parmak kalkınca sıçramaz", ana.merkez.distance_to(m) < 4.0, str(ana.merkez - m))
	_dokunus(0, yol[0][1] + Vector2(3, 0), false)
	await _bekle(0.2)
	_olc("iki parmak seçmez", ana.secili.is_empty())
	# sınırlar
	for yon: Vector2 in [Vector2(1, 1), Vector2(-1, -1)]:
		await _dur()
		ana.olcek = ana.EN_UZAK
		for k in 12:
			_dokunus(0, o, true)
			_kaydir(0, o + yon * 400.0)
			_dokunus(0, o + yon * 400.0, false)
			await get_tree().process_frame
		await _bekle(0.5)
		_olc("harita sınırı", ana.SINIR.grow(0.1).has_point(ana.merkez) and ana.hiz.length() < 6001.0, str(ana.merkez))
	for kat: float in [3.0, 0.2]:
		await _dur()
		_dokunus(0, o - Vector2(100, 0), true)
		_dokunus(1, o + Vector2(100, 0), true)
		for k in 10:
			_kaydir(1, o + Vector2(-100 + 200 * pow(kat, (k + 1) / 10.0), 0))
		_dokunus(1, o, false)
		_dokunus(0, o, false)
		await get_tree().process_frame
		_olc("ölçek sınırı", ana.olcek >= ana.EN_UZAK and ana.olcek <= ana.EN_YAKIN, str(ana.olcek))
	# dokunma
	await _dur()
	var bina: Dictionary
	for n in ana.nesneler:
		if n.isim == "Konak III":
			bina = n
	var yer := _gorunen_yer(bina, b)
	await _dokun(yer)
	await _bekle(0.05)
	await _dokun(yer)
	await _bekle(0.6)
	_olc("art arda iki dokunuş", ana.secili.get("isim") == "Konak III" and bina.dugum.scale.is_equal_approx(Vector2.ONE))
	_olc("etiket ekranda", ana.arayuz.etiket.visible and Rect2(Vector2.ZERO, b).encloses(ana.arayuz.etiket.get_rect()))
	ana.merkez = Vector2(2400, 1500)
	ana.olcek = 2.0
	await _bekle(0.1)
	_olc("uzaktaki seçilinin etiketi görünmez", not ana.arayuz.etiket.visible)
	await _dur()
	var v: String = ana.vakit
	var d: Button = ana.arayuz.vakit_d
	await _dokun(d.position + d.size / 2.0)
	await _bekle(0.1)
	_olc("vakit düğmesi parmakla çalışır", ana.vakit != v, ana.vakit)
	_olc("düğme köye geçirmez", ana.secili.is_empty() and ana.parmaklar.is_empty())
	d = ana.arayuz.efekt_d
	await _dokun(d.position + d.size / 2.0)
	await _bekle(0.1)
	_olc("efekt düğmesi parmakla çalışır", not ana.efekt_acik)
	m = ana.merkez
	_dokunus(0, d.position + d.size / 2.0, true)
	_kaydir(0, o)
	await get_tree().process_frame
	_dokunus(0, o, false)
	await _bekle(0.1)
	_olc("düğmeden başlayan kaydırma köyü oynatmaz", ana.merkez == m and not ana.efekt_acik)
	var e := InputEventScreenTouch.new()
	_dokunus(0, yer, true)
	await get_tree().process_frame
	e.index = 0
	e.position = yer
	e.canceled = true
	e.pressed = false
	Input.parse_input_event(e)
	await _bekle(0.1)
	_olc("iptal edilen dokunuş seçmez", ana.secili.is_empty() and ana.parmaklar.is_empty())
	var kenar: Vector4 = ana.arayuz.pay
	var ic := Rect2(kenar.x, kenar.y, b.x - kenar.x - kenar.z, b.y - kenar.y - kenar.w)
	for x: Control in [ana.arayuz.vakit_d, ana.arayuz.efekt_d, ana.arayuz.fps_y]:
		_olc("arayüz güvenli alanda", ic.encloses(x.get_rect()))
	for k in 60: # rastgele yerlerde seçilen her şeyin adı ekranda ve düğmelerden ayrı
		ana.merkez = ana.nesneler[randi() % ana.nesneler.size()].dugum.position
		ana.olcek = randf_range(0.3, 2.2)
		await get_tree().process_frame
		ana.sec(Vector2(randf(), randf()) * b)
		await get_tree().process_frame
		var r: Rect2 = ana.arayuz.etiket.get_rect()
		if ana.arayuz.etiket.visible and (not ic.encloses(r) or r.intersects(ana.arayuz.vakit_d.get_rect()) or r.intersects(ana.arayuz.efekt_d.get_rect()) or r.intersects(ana.arayuz.fps_y.get_rect())):
			_olc("etiket yeri", false, str(ana.secili.isim, r))
	for x: Control in [ana.arayuz.vakit_d, ana.arayuz.efekt_d, ana.arayuz.fps_y]:
		print("yoklama yer ", x.get_rect())
	print("yoklama sonuç: ", kalan, " hata")
	get_tree().quit(kalan)


func _kutu(s: Sprite2D) -> Rect2: # çizimin köydeki kutusu, kenar payı hariç
	return (s.get_global_transform() * Rect2(s.offset, s.region_rect.size)).grow(-14.0)


func _birim() -> void:
	RenderingServer.render_loop_enabled = false # çizim gerekmez; --fixed-fps ister
	var onceki := {}
	var say := {"kare": 0, "yuruyen": 0, "duvarda": 0, "sicrama": 0, "ters_yon": 0, "sira": 0, "birlik_sira": 0, "gezen": {}}
	var ornek := {}
	var kutular := {}
	for i in ana.nesneler.size():
		var n: Dictionary = ana.nesneler[i]
		kutular[ana.koy.nesne[i].ad] = Rect2(_kutu(n.parcalar[0]).position - n.dugum.position, _kutu(n.parcalar[0]).size)
	for k in roundi(float(A[1]) * 30.0):
		for b: Birlik in ana.birlikler:
			onceki[b] = [b.position, b.yon, b.ters]
		await get_tree().process_frame
		say.kare += 1
		for b: Birlik in ana.birlikler:
			var d: Vector2 = b.position - onceki[b][0]
			if d == Vector2.ZERO:
				continue
			say.yuruyen += 1
			say.gezen[b] = true
			if maxf(absf(d.x), absf(d.y)) > b.hiz / 30.0 + 0.1:
				say.sicrama += 1
			# ayağın bastığı kare, koy.json'daki taban ölçüsüyle
			var q := b.position + Vector2(0, 27) - Vector2(84, -2733)
			var fa := (q.y / 27.0 + q.x / 54.0) / 2.0
			var fb := (q.y / 27.0 - q.x / 54.0) / 2.0
			var yon: int = onceki[b][1]
			var ters: bool = onceki[b][2]
			if yon == b.yon and ters == b.ters and (d.x < -0.01 and not ters or d.x > 0.01 and ters or d.y > 0.01 and yon < 4 or d.y < -0.01 and yon > 2):
				say.ters_yon += 1
			for n in ana.koy.nesne:
				if n.ad.begins_with("granja") or absf(n.a - fa) > 12 or absf(n.b - fb) > 12:
					continue
				var a0: float = n.a - n.w + 0.5
				var b0: float = n.b - n.h + 0.5
				if fa > a0 + 0.05 and fa < n.a + 0.45 and fb > b0 + 0.05 and fb < n.b + 0.45:
					say.duvarda += 1
					ornek["duvarda " + b.ad + " " + n.ad] = Vector2(fa, fb)
				var onunde: bool = fa >= n.a + 0.95 and fb > b0 or fb >= n.b + 0.95 and fa > a0 # birlik yapının önünde
				var arkada: bool = fa <= a0 - 0.45 and fb < n.b + 0.5 or fb <= b0 - 0.45 and fa < n.a + 0.5
				if not _kutu(b.cizim).intersects(Rect2(kutular[n.ad].position + Vector2(n.x, n.y), kutular[n.ad].size)):
					continue
				if onunde and b.z_index < n.z * 8 or arkada and b.z_index > n.z * 8:
					say.sira += 1
					ornek["sıra " + b.ad + " " + n.ad] = [Vector2(fa, fb), n.a, n.b, n.w, n.h, "önde" if onunde else "arkada"]
		for i in range(1, ana.birlikler.size()):
			for j in i:
				var p: Birlik = ana.birlikler[j]
				var r: Birlik = ana.birlikler[i]
				if absf(p.position.x - r.position.x) < 40 and absf(p.position.y - r.position.y) < 50 and p.z_index > r.z_index and r.position.y - p.position.y > 2.0:
					say.birlik_sira += 1
	say.gezen = say.gezen.size()
	say.siralama = ana.siralama_sayisi
	print("yoklama ", say)
	for o in ornek:
		print("yoklama örnek ", o, " ", ornek[o])
	get_tree().quit()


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
