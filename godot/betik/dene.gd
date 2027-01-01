extends Node
## Yalnız bilgisayarda: -- ... dene resim <dosya> <x> <y> <ölçek> | dene olcum <dosya.json>. Uygulamada yüklenmez.

var koy: Node2D
var A: PackedStringArray


func _ready() -> void:
	seed(5)
	while not koy.hazir:
		await get_tree().process_frame
	print("açılış: ", koy.acilis, " figür: ", koy.figurler.size(), " çizilmeyen: ", koy.veri.tanimsiz)
	if A[0] == "resim":
		for f: Figur in koy.figurler:
			if f is Birlik:
				f.bekleme = 1e9
		koy.merkez = Vector2(float(A[2]), float(A[3]))
		koy.olcek = float(A[4])
		koy.arayuz.visible = false
		for i in 5:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(A[1])
	elif A[0] == "topla": # hazır her yapıya dokunur; sonuç kayıtla karşılaştırılır
		await get_tree().create_timer(1.0).timeout
		var hepsi := []
		for y: Yapi in koy.yapilar:
			if y.simge:
				hepsi.append([y.no, y.tx, y.ty])
				koy.merkez = y.position
				koy.olcek = 1.0
				await get_tree().process_frame
				await get_tree().process_frame
				koy.sec(koy.get_canvas_transform() * y.to_global(y.simge.position + Vector2(0, -38)))
		print("once ", JSON.stringify(koy.kaynak), " dokunulan ", hepsi.size(), " ", JSON.stringify(hepsi))
		await koy.sunucu.uygulandi
		while koy.sunucu._yolluyor:
			await get_tree().process_frame
		await get_tree().create_timer(0.7).timeout
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png(A[1])
		print("sonra ", JSON.stringify(koy.kaynak), " simge kalan ", koy.yapilar.filter(func(y: Yapi) -> bool: return y.simge != null).size())
	elif A[0] == "olcum":
		koy.olcek = float(A[1]) if A.size() > 1 else 1.0
		var t0 := Time.get_ticks_usec()
		var islem := 0.0
		var en := 0.0
		for i in 120:
			koy.merkez.x += 2.0
			await get_tree().process_frame
			var s: float = koy.islem_us / 1000.0
			islem += s
			en = maxf(en, s)
		print("120 kare %.1f ms, betik ort %.2f en çok %.2f ms, çizim çağrısı %d, doku %.0f MB" % [(Time.get_ticks_usec() - t0) / 1000.0, islem / 120.0, en,
			Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME), Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED) / 1048576.0])
	get_tree().quit()
