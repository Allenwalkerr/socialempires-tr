extends Node
## Yalnız bilgisayarda: -- ... dene resim <dosya> <x> <y> <ölçek> | dene olcum <dosya.json>. Uygulamada yüklenmez.

var koy: Node2D
var A: PackedStringArray
static var tekrar := 0 # adaya gidip gelince sahne yeniden açılır


func _ready() -> void:
	seed(5)
	tekrar += 1
	while not koy.hazir or koy.savas.koy == null:
		await get_tree().process_frame
	print("açılış: ", koy.acilis, " figür: ", koy.figurler.size(), " çizilmeyen: ", koy.veri.tanimsiz)
	if A[0] == "ada":
		await _ada()
	elif A[0] == "resim":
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
	elif A[0] == "yapi": # bir yapıyı parmakla taşır, çevirir, depoya kaldırır: dene yapi <önek> <no>
		var y: Yapi = koy.yapilar.filter(func(q: Yapi) -> bool: return q.no == int(A[2]) and q.birim == 0 and q.mesgul == 0)[0]
		koy.olcek = 1.0
		koy.merkez = y.position - Vector2(0, 60)
		for i in 3:
			await get_tree().process_frame
		koy.secili = y
		koy.arayuz.goster(y.isim)
		koy.arayuz.dugmeleri_goster(true)
		await _foto(A[1] + "1.png")
		print("once ", [y.no, y.tx, y.ty, y.hal.x])
		await _bas(koy.arayuz._dugmeler["BotonFlip_MC"][1].position + Vector2(40, -10))
		await _bas(koy.arayuz._dugmeler["BotonMove_MC"][1].position + Vector2(40, -10))
		var hedef := Vector2i.ZERO # en yakın boş yer
		for r in range(3, 30):
			for a in range(-r, r + 1):
				for k: Vector2i in [Vector2i(y.tx + a, y.ty + r), Vector2i(y.tx + r, y.ty + a), Vector2i(y.tx + a, y.ty - r)]:
					if hedef == Vector2i.ZERO and koy.yerlesir(y, k):
						hedef = k
		var t: Transform2D = koy.get_canvas_transform()
		var tut := t * (y.position - Vector2(0, 30))
		var son: Vector2 = tut + (koy.yer(hedef.x, hedef.y) - y.position) * koy.olcek
		koy._parmak(0, tut, true)
		for i in 10:
			koy._surukle(0, tut.lerp(son, (i + 1) / 10.0))
			await get_tree().process_frame
		await _foto(A[1] + "2.png")
		koy._parmak(0, son, false)
		print("hedef ", hedef, " tutuldu ", koy.tasinan == null, " sonra ", [y.no, y.tx, y.ty, y.hal.x])
		await get_tree().create_timer(1.0).timeout
		if A.size() > 3 and A[3] == "yukselt":
			koy.sec(koy.get_canvas_transform() * (y.position - Vector2(0, 30)))
			await _foto(A[1] + "2.png")
			print("kaynak ", JSON.stringify(koy.kaynak), " yükseltme ", y.yukseltme, " yapı ", koy.yapilar.size())
			await _bas(koy.arayuz._dugmeler["BotonSell_MC"][1].position + Vector2(40, -10))
			await get_tree().create_timer(3.0).timeout
			print("kaynak ", JSON.stringify(koy.kaynak), " yapı ", koy.yapilar.size(), " orada ", koy.dolu.get(hedef).no)
		elif A.size() > 3:
			koy.sec(koy.get_canvas_transform() * (y.position - Vector2(0, 30)))
			await _bas(koy.arayuz._dugmeler["BotonDepo"][1].position + Vector2(40, -10))
			await get_tree().create_timer(1.0).timeout
		await _foto(A[1] + "3.png")
	elif A[0] == "ekran": # dene ekran <önek> <yapı no,...>: köy ekranının üç hali; her yapıya ve bir birliğe gerçekten dokunur
		await get_tree().create_timer(1.0).timeout
		await _foto(A[1] + "-bos.png")
		var L: Array = []
		for n: String in A[2].split(","):
			L.append_array(koy.yapilar.filter(func(q: Yapi) -> bool: return q.no == int(n)).slice(0, 1))
		L.append_array(koy.figurler.filter(func(q: Figur) -> bool: return q is Birlik and q.taraf == 0 and q.saldiri > 0).slice(0, 1))
		for f: Figur in L:
			koy.merkez = f.position - Vector2(0, 60)
			koy._secimi_kaldir()
			for i in 3:
				await get_tree().process_frame
			koy.sec(koy.get_canvas_transform() * (f.sinir().get_center() if f is Birlik else f.position - Vector2(0, 40)))
			await get_tree().create_timer(0.5).timeout
			print("secili ", f.no, " ", koy.arayuz.egitim.baslik)
			await _foto("%s-%d.png" % [A[1], f.no])
	elif A[0] == "dugmeler": # dene dugmeler <önek>: köy ekranının her düğmesine gerçekten basar
		for ad: String in ["CollButtonGraphic", "gunluk", "NewsButtonGraphic", "GiftButtonGraphic", "StoreButtonGraphic"]:
			await _bas(koy.arayuz.ustu.yeri(ad).get_center())
			await get_tree().create_timer(1.5).timeout
			var q: Pencere = koy.arayuz.pencere
			print("düğme %s -> %s açık=%s" % [ad, q._ad if q.tur == "kartlar" else q.tur, q.visible])
			if ad == "CollButtonGraphic":
				await _foto(A[1] + "-menu.png")
			q.kapat()
			await get_tree().process_frame
		for i in 2: # boş yere basınca altta bir şey kalmaz; birlik seçince Ordu düğmesi çıkar
			var b: Figur = koy.figurler.filter(func(q: Figur) -> bool: return q is Birlik and q.taraf == 0 and q.davranis == Savas.SALDIRGAN)[0]
			koy.merkez = b.position
			for j in 3:
				await get_tree().process_frame
			koy.sec(koy.get_canvas_transform() * b.sinir().get_center())
			await get_tree().process_frame
			print("seçili ", koy.arayuz.egitim.baslik, " ordu düğmesi ", koy.arayuz._sabit["IconAssaultObjectivMC"][1].visible)
			if i == 0:
				await _bas(koy.arayuz._sabit["IconAssaultObjectivMC"][1].position + Vector2(40, -10))
				await get_tree().create_timer(0.4).timeout
				print("ordu: ", koy.grup.size(), " ", koy.arayuz.egitim.baslik)
				await _foto(A[1] + "-ordu.png")
		var y: Yapi = koy.yapilar.filter(func(q: Yapi) -> bool: return q.no == 1529)[0]
		koy.merkez = y.position
		for j in 3:
			await get_tree().process_frame
		koy.sec(koy.get_canvas_transform() * (y.position - Vector2(0, 40)))
		await get_tree().process_frame
		await _bas(koy.arayuz._dugmeler["BotonMove_MC"][1].position + Vector2(40, -10))
		await get_tree().create_timer(0.4).timeout
		print("taşınıyor ", koy.tasinan.isim if koy.tasinan else "yok")
		await _foto(A[1] + "-tasi.png")
	elif A[0] == "pencerehiz": # dene pencerehiz <önek>: saniyedeki kare, köyde ve pencere açıkken; pencere arkası durgun resim mi
		for ad: String in ["", "StoreButtonGraphic", "GiftButtonGraphic", "NewsButtonGraphic", ""]:
			if ad == "" or koy.arayuz.pencere.visible:
				koy.arayuz.pencere.kapat()
			if ad != "":
				koy.islem(ad)
			await get_tree().create_timer(1.5).timeout
			var n0 := Engine.get_frames_drawn()
			await get_tree().create_timer(4.0).timeout
			print("hiz %s: %.1f kare/sn, çizim çağrısı %d, köy çiziliyor %s, işlem %d us" % [ad if ad else "köy", (Engine.get_frames_drawn() - n0) / 4.0,
				RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME), koy.dunya.visible, koy.islem_us])
			if ad != "": # aynı pencere, arkadaki köy eskisi gibi çizilirken
				koy.dunya.visible = true
				koy.arayuz._donuk.visible = false
				await get_tree().create_timer(0.5).timeout
				n0 = Engine.get_frames_drawn()
				await get_tree().create_timer(3.0).timeout
				print("   köy arkada çizilirken: %.1f" % ((Engine.get_frames_drawn() - n0) / 3.0))
				koy.dunya.visible = false
				koy.arayuz._donuk.visible = true
			await _foto("%s-hiz-%s.png" % [A[1], ad if ad else "koy"])
	elif A[0] == "savas": # dene savas <önek> [akin|kusatma] <saniye>: düşman gelir, sonuç sayılır
		var once: int = koy.figurler.size()
		if A[2] == "kusatma":
			await koy.savas.kusat(true)
		else:
			await koy.savas.akin(0.02)
		var t: Dictionary = koy.savas.topluluklar[-1]
		if A.size() > 4 and A[4] == "dis": # beklemeden yürüsün
			t.sure[0] = 30
		elif A.size() > 4: # köyün içine koy: dövüş hemen başlasın
			var k: Yapi = koy.yapilar.filter(func(q: Yapi) -> bool: return q.islev == Savas.KONAK)[0]
			for b: Birlik in t.uyeler:
				var q: Vector2i = koy.yakin_bos(Vector2i(k.tx + 6 + randi() % 6, k.ty + 6 + randi() % 6))
				b.kare = q
				b.position = koy.yer(q.x, q.y)
		print("dusman ", t.uyeler.map(func(b: Birlik) -> Array: return [b.no, b.kare]), " figür ", once, " -> ", koy.figurler.size(), " sayaç ", koy.savas.bizim.size(), " kule ", koy.savas.kuleler.size())
		koy.olcek = 1.0
		if A.size() > 5: # emirle: ordu seçilir, düşmana dokunulur
			koy.merkez = t.uyeler[0].position
			for i in 3:
				await get_tree().process_frame
			koy.orduyu_sec()
			print("ordu ", koy.grup.size(), " dokunulan ", koy.bul(koy.get_canvas_transform() * (t.uyeler[0].position - Vector2(0, 20))), " ", t.uyeler[0])
			koy.sec(koy.get_canvas_transform() * (t.uyeler[0].position - Vector2(0, 20)))
			print("emir ", koy.grup.filter(func(b: Birlik) -> bool: return b.hedef != null and b.hedef.taraf == 1).size())
			koy._secimi_kaldir()
			koy.orduyu_sec()
			koy.sec(koy.get_canvas_transform() * (t.uyeler[0].position + Vector2(-260, 60)))
			print("yürüyen ", koy.grup.filter(func(b: Birlik) -> bool: return b.zorla).size(), " varışlar ", koy.grup.map(func(b: Birlik) -> Vector2i: return b.yol[-1] if not b.yol.is_empty() else b.kare).slice(0, 6))
		var bas := Time.get_ticks_msec()
		var foto := 1
		while Time.get_ticks_msec() - bas < float(A[3]) * 1000.0:
			var sag: Array = t.uyeler.filter(func(b: Variant) -> bool: return is_instance_valid(b) and not b.oldu)
			if not sag.is_empty():
				koy.merkez = sag[0].position
			await get_tree().create_timer(float(A[3]) / 5.0).timeout
			await _foto(A[1] + str(foto) + ".png")
			foto += 1
			print("kare ", koy.savas.n, " adim ", t.adim, " sag ", sag.size(), " mermi ", koy.savas.mermiler.size(), " yıkılan ", t.yikilan, " ölen ", t.olen, " ",
				sag.slice(0, 3).map(func(b: Variant) -> Array: return [b.kare, b.can, b.hedef.isim if b.hedef else "-"] if is_instance_valid(b) else []), " fps ", Engine.get_frames_per_second())
		print("kaynak ", JSON.stringify(koy.kaynak), " figür ", koy.figurler.size())
	elif A[0] == "kapi": # dene kapi <önek>: kapıyı açar, bir birlik içinden geçer
		var y: Yapi = koy.yapilar.filter(func(q: Yapi) -> bool: return q.islev == "222")[0]
		koy.merkez = y.position
		koy.olcek = 1.0
		koy.secili = y
		koy._dugmeleri_goster()
		await _foto(A[1] + "1.png")
		await _bas(koy.arayuz._dugmeler["BotonKapi"][1].position + Vector2(40, -10))
		await _foto(A[1] + "2.png")
		print("acik ", y.acik, " kare ", y.hal, " yol ", koy.izgara.is_point_solid(Vector2i(y.tx, y.ty)))
	elif A[0] == "pencere": # dene pencere <önek> <ad> [düğme sırası]: sunucudan gelen pencereyi açar, istenirse kartın düğmesine basar
		for ad: String in A[2].split(","):
			koy.pencere_ac(ad)
			await get_tree().create_timer(2.5).timeout
			await _foto(A[1] + ad + ".png")
			print(ad, " ", koy.arayuz.pencere._liste.size())
			koy.arayuz.pencere.kapat()
		koy.pencere_ac(A[2].get_slice(",", 0))
		await get_tree().create_timer(2.0).timeout
		await _foto(A[1] + "1.png")
		print("pencere ", koy.arayuz.pencere._liste.size(), " ", koy.kaynak)
		if A.size() > 3:
			var K: Array = koy.arayuz.pencere._liste.filter(func(u: Dictionary) -> bool: return not u.dugme.is_empty())
			print(K[int(A[3])].ad, " ", K[int(A[3])].dugme)
			koy.arayuz.pencere._kart_dugmesi(K[int(A[3])].dugme[0])
			await get_tree().create_timer(2.5).timeout
			await _foto(A[1] + "2.png")
			print("pencere ", koy.arayuz.pencere._liste.size(), " ", koy.kaynak)
	elif A[0] == "duzen": # dene duzen <önek>: günlük ödül (ödül bu girişte verilmiş gibi) ile görevler; düğmelere gerçekten basar
		var q: Pencere = koy.arayuz.pencere
		q.kapat()
		koy.pencere_ac("gunluk", [1])
		await get_tree().create_timer(3.0).timeout
		await _foto(A[1] + "gunluk.png")
		for a: Array in q.alanlar:
			if a[2] == "al":
				q.bas(a[0].get_center())
				await get_tree().create_timer(0.1).timeout
				await _foto(A[1] + "gunluk_basili.png")
				q.birak(a[0].get_center())
		await get_tree().create_timer(0.6).timeout
		await _foto(A[1] + "gunluk_ucan.png")
		await get_tree().create_timer(1.0).timeout
		print("kapandi ", not q.visible)
		koy.pencere_ac("gorevler")
		await get_tree().create_timer(3.0).timeout
		await _foto(A[1] + "gorev.png")
		print("gorev ", q._liste.size(), " ", koy.kaynak)
		for ad: String in ["gorev0", "hepsi"]:
			for a: Array in q.alanlar + q._ic_alan.map(func(b: Array) -> Array: return [Rect2(b[0].position + q._ic.position, b[0].size), b[1], b[2]]):
				if a[2] == ad:
					q.bas(a[0].get_center())
					q.birak(a[0].get_center())
					break
			await get_tree().create_timer(0.45).timeout
			await _foto(A[1] + ad + "_ucan.png")
			await get_tree().create_timer(2.5).timeout
			await _foto(A[1] + ad + ".png")
			print(ad, " ", q._liste.size(), " ", koy.kaynak)
	elif A[0] == "album": # dene album <önek>: koleksiyonlar ve üretim; düğmelere gerçekten basar
		var q: Pencere = koy.arayuz.pencere
		q.kapat()
		koy.pencere_ac("koleksiyonlar")
		await get_tree().create_timer(4.0).timeout
		await _foto(A[1] + "kol.png")
		for ad: String in ["al", "hepsi", "sec"]:
			for a: Array in q.alanlar + q._ic_alan.map(func(b: Array) -> Array: return [Rect2(b[0].position + q._ic.position, b[0].size), b[1], b[2]]):
				if a[2] == ad or ad == "sec" and a[2] == "k%d" % int(q._liste[4].no):
					q.bas(a[0].get_center())
					q.birak(a[0].get_center())
					break
			await get_tree().create_timer(0.3).timeout
			await _foto(A[1] + "kol_" + ad + "_ucan.png")
			await get_tree().create_timer(2.5).timeout
			await _foto(A[1] + "kol_" + ad + ".png")
			print(ad, " ", q.veri.metin, " ", koy.kaynak.c)
		q.kapat()
		for y: Yapi in koy.yapilar.filter(func(w: Yapi) -> bool: return w.no in [7, 15, 18, 79]):
			koy.pencere_ac("uretim", [y.tx, y.ty])
			await get_tree().create_timer(3.0).timeout
			await _foto(A[1] + "ur%d.png" % y.no)
			for ad: String in ["s2", "basla"]:
				for a: Array in q.alanlar:
					if a[2] == ad:
						q.bas(a[0].get_center())
						q.birak(a[0].get_center())
						break
				await get_tree().create_timer(1.0).timeout
				if ad == "s2":
					await _foto(A[1] + "ur%d_s2.png" % y.no)
			print("uretim ", y.no, " açık ", q.visible)
	elif A[0] == "ordu": # dene ordu <önek>: dükkânın Ordu bölümü: açılış, seçme, kaydırma, kilitli, sınırdaki, alma
		var q: Pencere = koy.arayuz.pencere
		q.kapat()
		await _bas(koy.arayuz.ustu.yeri("StoreButtonGraphic").get_center())
		await get_tree().create_timer(2.0).timeout
		_dokun(q, "kat2")
		await get_tree().create_timer(6.0).timeout
		await _foto(A[1] + "1.png")
		var orta := func(ad: String) -> Vector2:
			for a: Array in q._ic_alan:
				if a[2] == ad:
					return (a[0] as Rect2).get_center() + q._ic.position
			return Vector2.ZERO
		for no: int in [136, 41, 40, 43, 390]: # dokunarak; sonuncusu kilitli
			await _bas(orta.call("u%d" % no))
			await get_tree().create_timer(1.3).timeout
			print(no, " seçili ", q.duzen.raf.secili, " kart ", q.duzen.raf.kart.r, " al ", q.duzen.raf.kart.al.size)
			await _foto(A[1] + "k%d.png" % no)
		await _bas(Vector2(q._ic.position.x + 60 * q.duzen.raf._o, q._ic.position.y + 20))
		print("boşa dokundu: seçili ", q.duzen.raf.secili, " açık ", q.visible)
		for i in [2, 4, 6]:
			q._kay = minf(q._en_cok(), i * q.duzen.raf.SATIR * q.duzen.raf._o)
			q.tazele()
			await get_tree().create_timer(2.5).timeout
			await _foto(A[1] + "r%d.png" % i)
		await _bas(orta.call("u371"))
		await get_tree().create_timer(1.3).timeout
		await _foto(A[1] + "k371.png")
		if OS.get_environment("SE_YENI") != "": # onaydan önce öteki bölümde görünüş: SE_YENI=5
			Duzen.RAFLI.append(int(q.veri.kategori[5].id))
			_dokun(q, "kat5")
			for i in 4:
				await get_tree().create_timer(4.0).timeout
				await _foto(A[1] + "y%d.png" % i)
				q._kay = minf(q._en_cok(), (i + 1) * 2 * q.duzen.raf.SATIR * q.duzen.raf._o)
				q.tazele()
			return get_tree().quit()
		q._kay = 0.0
		q.duzen.raf.kapat()
		await get_tree().create_timer(0.3).timeout
		await _bas(orta.call("u38"))
		await get_tree().create_timer(0.5).timeout
		await _bas(q.duzen.raf.kart.al.get_center())
		await get_tree().create_timer(1.5).timeout
		print("taşınan ", koy.tasinan.isim if koy.tasinan else "yok", " açık ", q.visible)
	elif A[0] == "satis": # dene satis <önek>: dükkânın üç kategorisi, kaydırma, alma; depoda satma ve yerleştirme
		var q: Pencere = koy.arayuz.pencere
		q.kapat()
		await _bas(koy.arayuz.ustu.yeri("StoreButtonGraphic").get_center())
		for ad: String in ["", "kat2", "kat5", "kat0"]:
			if ad != "":
				_dokun(q, ad)
			await get_tree().create_timer(3.0).timeout
			await _foto(A[1] + "duk%s.png" % ad)
		_dokun(q, "u%d" % int(q._liste.filter(func(u: Dictionary) -> bool: return not u.kilit and u.engel == "" and koy.yeter(int(u.bedel), u.tur))[0].no))
		await get_tree().create_timer(1.5).timeout
		await _foto(A[1] + "duk_al.png")
		print("taşınan ", koy.tasinan, " açık ", q.visible)
		await _bas(koy.arayuz._kur.vazgec.get_center())
		await _bas(koy.arayuz.ustu.yeri("GiftButtonGraphic").get_center())
		await get_tree().create_timer(3.0).timeout
		await _foto(A[1] + "depo.png")
		if not q._liste.is_empty():
			var no := int(q._liste[0][0])
			print("once ", koy.kaynak, " ", q._liste.map(func(u: Array) -> Array: return [u[0], u[3]]))
			_dokun(q, "s%d" % no)
			await get_tree().create_timer(0.5).timeout
			await _foto(A[1] + "depo_sor.png")
			_dokun(q, "s%d" % no)
			await get_tree().create_timer(1.5).timeout
			await _foto(A[1] + "depo_sat.png")
			print("sonra ", koy.kaynak, " ", q._liste.map(func(u: Array) -> Array: return [u[0], u[3]]))
			_dokun(q, "y%d" % int(q._liste[0][0]))
			await get_tree().create_timer(1.5).timeout
			print("taşınan ", koy.tasinan, " açık ", q.visible)
	elif A[0] == "yapipencere": # dene yapipencere <önek> <yapı no,...>: yapıya dokunur, "Aç"a ve penceredeki ilk etkin düğmeye basar
		for no: String in A[2].split(","):
			var y: Yapi = koy.yapilar.filter(func(q: Yapi) -> bool: return q.no == int(no))[0]
			koy._secimi_kaldir()
			koy.olcek = 1.0
			koy.merkez = y.position - Vector2(0, 60)
			for i in 3:
				await get_tree().process_frame
			koy.secili = y
			koy.arayuz.goster(y.isim)
			koy._dugmeleri_goster()
			await get_tree().create_timer(0.8).timeout
			await _foto(A[1] + no + "a.png")
			await _bas(koy.arayuz._dugmeler["pencere"][1].position + Vector2(40, -10))
			await get_tree().create_timer(1.5).timeout
			await _foto(A[1] + no + "b.png")
			var p: Pencere = koy.arayuz.pencere
			var once: int = koy.figurler.size()
			var basilan := ""
			for k: Dictionary in p._liste:
				var l: Array = k.dugme.filter(func(d: Dictionary) -> bool: return d.acik)
				if not l.is_empty():
					basilan = "%s: %s" % [k.ad, l[0].yazi]
					p._kart_dugmesi(l[0])
					break
			await get_tree().create_timer(2.0).timeout
			await _foto(A[1] + no + "c.png")
			print(no, " ", p.visible, " bastı ", basilan, " figür farkı ", koy.figurler.size() - once)
			p.kapat()
	elif A[0] == "sahnehiz": # dene sahnehiz: saniyedeki kare, 1. grubun pencereleri açıkken
		for ad: String in ["", "menu", "kazan", "buyuler", "seviye"] + Duzen.SUNUCUDAN.keys().slice(8):
			var q: Pencere = koy.arayuz.pencere
			q.kapat()
			if ad == "seviye":
				q.seviye_atladi({"seviye": 17, "unvan": "-", "odul": ["g", 10], "yapi": koy.veri.asama[5], "mana": koy.veri.asama[6]})
			elif ad != "":
				var y: Yapi = koy.yapilar.filter(func(z: Yapi) -> bool: return z.no == 1529)[0]
				koy.pencere_ac(ad, [y.tx, y.ty] if ad == "kazan" else [])
			await get_tree().create_timer(2.5).timeout
			var n0 := Engine.get_frames_drawn()
			await get_tree().create_timer(3.0).timeout
			print("hiz %s: %.1f kare/sn, çizim çağrısı %d" % [ad if ad else "köy", (Engine.get_frames_drawn() - n0) / 3.0,
				RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)])
	elif A[0] == "kazan": # dene kazan <önek>: Ruh Kazanı'nı baştan sona dokunarak dener
		var q: Pencere = koy.arayuz.pencere
		var y: Yapi = koy.yapilar.filter(func(z: Yapi) -> bool: return z.no == 1529)[0]
		koy.pencere_ac("kazan", [y.tx, y.ty])
		await get_tree().create_timer(4.0).timeout
		await _foto(A[1] + "0-sec.png")
		var once: int = koy.figurler.size()
		for i: String in ["1-biri", "2-hazir"]:
			_dokun(q, q._ic_alan[0 if i[0] == "1" else 2][2])
			await get_tree().create_timer(3.0).timeout
			await _foto(A[1] + i + ".png")
			print("kazan ", i, " ", y.icinde, " ", q.veri.durum, " birlik ", koy.figurler.size() - once)
		_dokun(q, "ruh0")
		await get_tree().create_timer(2.0).timeout
		print("kazan çıkar ", y.icinde, " ", q.veri.durum, " birlik ", koy.figurler.size() - once)
		_dokun(q, q._ic_alan[1][2])
		await get_tree().create_timer(2.0).timeout
		for i: String in ["guclendir", "karistir"]:
			_dokun(q, i)
			await get_tree().create_timer(3.0).timeout
			await _foto(A[1] + "3-" + i + ".png")
			print("kazan ", i, " ", q.veri.durum, " nakit ", koy.kaynak.c, " ", q.veri.metin, " ", q.veri.kart[0].dugme[0].bedel)
			if i == "guclendir" and q.veri.kart[0].dugme[0].bedel.is_empty():
				print("HATA: Güçlendir düğmesi çalışmadı")
		_dokun(q, "hemen")
		await get_tree().create_timer(3.0).timeout
		await _foto(A[1] + "4-al.png")
		print("kazan hemen ", q.veri.durum, " nakit ", koy.kaynak.c)
		_dokun(q, "al")
		await get_tree().create_timer(3.0).timeout
		await _foto(A[1] + "5-koy.png")
		print("kazan al açık mı ", q.visible, " ", y.icinde, " birlik ", koy.figurler.size() - once)
	elif A[0] == "odul": # dene odul <önek> <pencere> <düğme,...> [sn]: pencereyi açar, sırayla dokunur, her dokunuştan sonra [sn] aralıkla iki (KARE) görüntü
		var q: Pencere = koy.arayuz.pencere
		q.kapat()
		koy.pencere_ac(A[2], [])
		await get_tree().create_timer(4.0).timeout
		await _foto(A[1] + A[2] + "-ilk.png")
		var i := 0
		for ad: String in (A[3].split(",", false) if A.size() > 3 else PackedStringArray()):
			var depo := int(koy.veri.depo)
			var once: Dictionary = koy.kaynak.duplicate()
			_dokun(q, ad)
			var kac := int(OS.get_environment("KARE")) if OS.get_environment("KARE") != "" else 2
			for j in kac:
				await get_tree().create_timer(float(A[4]) if A.size() > 4 else 1.5).timeout
				await _foto(A[1] + "%s-%d%s%s.png" % [A[2], i, ad, String.chr(97 + j)])
			print("odul %s %s: açık %s, çıkan %s, depo %+d, nakit %+d, altın %+d, düğmeler %s" % [A[2], ad, q.visible, q.duzen.odul._cikan, int(koy.veri.depo) - depo,
				int(koy.kaynak.c) - int(once.c), int(koy.kaynak.g) - int(once.g), q.alanlar.slice(-4).map(func(a: Array) -> String: return a[2])])
			i += 1
	elif A[0] == "film": # dene film <adım,...> (--write-movie ile): her adım "pencere", "@düğme", "#sıra" (listedeki), "!duyuru" ya da bekleme süresi
		var q: Pencere = koy.arayuz.pencere
		q.kapat()
		for ad: String in A[1].split(","):
			if ad.is_valid_float():
				await get_tree().create_timer(float(ad)).timeout
			elif ad.begins_with("@"):
				_dokun(q, ad.substr(1))
			elif ad.begins_with("#"):
				_dokun(q, q._ic_alan[int(ad)][2])
			elif ad == "kapat":
				q.kapat()
			elif ad.begins_with("!"): # köy duyurusu
				koy.arayuz.haber(koy.veri.savas.soz[ad.substr(1)])
			elif ad.begins_with("dukkan"):
				Duzen.RAFLI = [3, 12]
				q.ac("dukkan")
				await get_tree().create_timer(0.6).timeout
				_dokun(q, "kat" + ad.right(1))
			else:
				var dg := []
				for y: Figur in koy.figurler:
					if y is Yapi and koy._penceresi(y) == ad:
						dg = [y.tx, y.ty]
				koy.pencere_ac(ad, dg)
	elif A[0] == "hatalar": # dene hatalar <önek>: savaş duyurusu pencere açıkken birikir, kapanınca söylenir; yapı penceresinin düğmesi
		var q: Pencere = koy.arayuz.pencere
		await _foto(A[1] + "0-koy.png")
		koy.pencere_ac("menu", [])
		await get_tree().create_timer(3.0).timeout
		for s: String in ["1", "2", "3"]:
			koy.arayuz.haber(koy.veri.savas.soz[s])
		await get_tree().create_timer(0.5).timeout
		print("haber pencere açıkken: '%s'" % koy.arayuz.durum.text)
		await _foto(A[1] + "1-acik.png")
		q.kapat()
		await get_tree().create_timer(0.8).timeout
		print("haber kapanınca: '%s'" % koy.arayuz.durum.text)
		await _foto(A[1] + "2-kapali.png")
		await get_tree().create_timer(4.0).timeout
		var gor := {}
		for y: Figur in koy.figurler.duplicate():
			if y is Yapi and koy._penceresi(y) != "" and not gor.has(koy._penceresi(y)):
				gor[koy._penceresi(y)] = y
		for ad: String in gor:
			koy._secimi_kaldir()
			koy.secili = gor[ad]
			koy.arayuz.goster(koy.secili.isim)
			koy._dugmeleri_goster()
			koy.merkez = koy.secili.position
			await get_tree().create_timer(0.7).timeout
			await _foto(A[1] + "3-%s.png" % ad)
		print("pencereli yapılar: ", gor.keys())
	elif A[0] == "denetim": # dene denetim <önek> <pencere,...>: her pencerede taşan, küçülen, üst üste binen yazıyı ve düğmeyi sayar
		var q: Pencere = koy.arayuz.pencere
		q.kapat()
		for ad: String in A[2].split(","):
			if ad.begins_with("dukkan"):
				Duzen.RAFLI = [3, 12]
				q.ac("dukkan")
			elif ad == "depo":
				q.ac("depo")
			elif ad == "arazi":
				koy._arazi_sor(Vector2i(no_arazi() % 5 * 20 + 9, no_arazi() / 5 * 20 + 9))
			elif ad == "seviye":
				q.seviye_atladi({"seviye": int(koy.veri.seviye) + 1, "unvan": koy.veri.asama[4], "odul": [koy.veri.asama[2], koy.veri.asama[3]], "yapi": koy.veri.asama[5], "mana": koy.veri.asama[6]})
			elif ad == "ada_sonu":
				q.ada_sonu({"baslik": "Geri çekildin", "kazandi": true, "zorluk": 2, "ad": "Karanlık Ejderha Mağarası", "soz": "Ejderhayı yendin, ada artık senin!",
					"altin": 12500.0, "xp": 7500, "kayip": {510: 4}, "olen": 145, "sure": 4754, "esya": {"1": 2}, "esya_adi": {"1": "Küçük Köylü Evi"}})
			else:
				var dg := []
				for y: Figur in koy.figurler:
					if y is Yapi and (koy._penceresi(y) == ad or ad == "uretim" and y.no in [7, 15, 18, 79]):
						dg = [y.tx, y.ty]
				koy.pencere_ac(ad, [1] if ad == "gunluk" else dg)
				if ad == "kazan" and OS.get_environment("YARDIM") != "":
					await get_tree().create_timer(1.0).timeout
					_dokun(q, "yardim")
			await get_tree().create_timer(1.2).timeout
			if ad.begins_with("dukkan"):
				_dokun(q, "kat" + ad.right(1))
				await get_tree().create_timer(0.3).timeout
			var n := 0
			while q.visible:
				await _denetle(ad + str(n), q)
				if OS.get_environment("FOTO") != "":
					await get_tree().create_timer(1.3).timeout
					await _foto(A[1] + "%s-%d.png" % [ad, n])
				if q._kay >= q._en_cok() - 2.0 or n > 9 or q.duzen.tur() in Duzen.KAYMAZ:
					break
				n += 1
				q._kay = minf(q._en_cok(), q._kay + q._ic.size.y * 0.9)
				q.tazele()
			if q.duzen.rafli(): # her ürünün kartı
				for sira: Array in q._liste.map(func(x: Dictionary) -> Array: return x.urun.map(func(y: Array) -> int: return int(y[0]))).reduce(func(t: Array, x: Array) -> Array: return t + x, []).map(func(x: int) -> Array: return [x]):
					var s: int = sira[0]
					for i in q._liste.size():
						if q._liste[i].urun.any(func(x: Array) -> bool: return int(x[0]) == s):
							q._kay = clampf(i * q._olcu()[2].y, 0.0, q._en_cok())
					q.duzen.raf.kapat()
					q.tazele()
					await get_tree().process_frame
					await get_tree().process_frame
					q.duzen.raf.sec(s)
					var k: Rect2 = q.duzen.raf.kart.r
					q.duzen.raf.kart._an = 1.0
					await _denetle("%s kart %d" % [ad, s], q)
					if k.intersects((q.duzen.raf._yer[s] as Rect2).grow(-2.0)) or not Rect2(Vector2.ZERO, q.size).encloses(k):
						print("KART ", s, " ", k, " yapı ", q.duzen.raf._yer[s])
			if ad == "ada_sonu":
				q.visible = false # gerçek ada yok, dönüş çağrılmasın
			else:
				q.kapat()
		print("denetim bitti")
	elif A[0] == "arazi": # dene arazi <önek>: ilk açılabilir araziyi açar
		var no: int = koy.ACILABILIR.filter(func(q: int) -> bool: return not koy.veri.zemin.has(float(q)))[0] - 1
		koy._arazi_sor(Vector2i(no % 5 * 20 + 9, no / 5 * 20 + 9))
		koy.merkez = koy.yer(no % 5 * 20 + 9, no / 5 * 20 + 9)
		await _foto(A[1] + "1.png")
		print("arazi ", koy.veri.arazi_bedeli, " ", koy.veri.zemin, " ", koy.kaynak)
		koy.arayuz.pencere._sec(koy.arayuz.pencere.veri.secenek[0])
		await get_tree().create_timer(2.0).timeout
		await _foto(A[1] + "2.png")
		print("arazi ", koy.veri.arazi_bedeli, " ", koy.veri.zemin, " ", koy.kaynak)
		koy.veri.asama[1] = koy.kaynak.xp # eşiği geçmiş gibi
		await get_tree().create_timer(2.0).timeout
		await _foto(A[1] + "3.png")
		print("seviye ", koy.veri.seviye, " ", koy.veri.asama)
	elif A[0] == "ahir": # dene ahir <okçu no>: sahipsiz atı yakalar, ahıra sokar, okçuyu atlandırır
		for d: Figur in koy.savas.dusmanlar.duplicate():
			koy._kaldir(d)
		var h: Birlik = koy.figurler.filter(func(q: Figur) -> bool: return q.taraf == 2 and q.islev == "88")[0]
		var y: Yapi = koy.yapilar.filter(func(q: Yapi) -> bool: return q.no == 227)[0]
		var k := Vector2i(y.tx + 1, y.ty + 1)
		h.kare = k
		h.position = koy.yer(k.x, k.y)
		var b: Birlik = koy.figurler.filter(func(q: Figur) -> bool: return q is Birlik and q.taraf == 0 and q.no == int(A[1]))[0]
		b.kare = koy.yakin_bos(k)
		b.position = koy.yer(b.kare.x, b.kare.y)
		print("ahir ", y.icinde, " ", y.girebilen)
		for i in 8:
			await get_tree().create_timer(1.0).timeout
			if y.icinde.size() > 0 and y.girebilen.has(float(b.no)):
				break
		print("ahir ", y.icinde, " ", y.girebilen)
		koy._emret(b, y, k)
		await get_tree().create_timer(4.0).timeout
		print("ahir ", y.icinde, " atlı ", koy.figurler.filter(func(q: Figur) -> bool: return q.no == koy.veri.binici[A[1]]).size())
	elif A[0] == "kes": # dene kes <önek> <işlev>: bir köylü en yakın kaynağa yollanır
		var b: Birlik = koy.figurler.filter(func(q: Figur) -> bool: return q is Birlik and q.islev == "71")[0]
		for d: Figur in koy.savas.dusmanlar.duplicate(): # yakındaki düşman köylüyü öldürmesin
			koy._kaldir(d)
		var y: Yapi = koy._kesilecek(A[2], b.kare, 100)
		print("kaynak ", JSON.stringify(koy.kaynak), " ağaç ", koy.yapilar.filter(func(q: Yapi) -> bool: return q.islev == A[2]).size(), " ", y, " ", koy.veri.dogal)
		koy.olcek = 1.0
		b.kare = koy.yakin_bos(Vector2i(y.tx, y.ty)) # yanına koy
		b.position = koy.yer(b.kare.x, b.kare.y)
		koy.merkez = y.position
		await get_tree().process_frame
		koy._secimi_kaldir()
		koy.secili = b
		koy.grup = [b] as Array[Birlik]
		koy.sec(koy.get_canvas_transform() * y.sinir().get_center())
		print("emir ", b.kesilen, " ", b.yol)
		for i in 5:
			await get_tree().create_timer(2.5).timeout
			if i == 1:
				await _foto(A[1] + ".png")
		print("kaynak ", JSON.stringify(koy.kaynak), " ağaç ", koy.yapilar.filter(func(q: Yapi) -> bool: return q.islev == A[2]).size(), " kesilen ", b.kesilen, " ", b.kare)
	elif A[0] == "dukkan": # dene dukkan <önek> <no>: dükkânı açar, alır, yerleştirir; depoyu açar, yerleştirir; asker eğitir
		await _foto(A[1] + "0.png")
		await _bas(koy.arayuz.ustu.yeri("StoreButtonGraphic").get_center())
		await get_tree().create_timer(3.0).timeout
		await _foto(A[1] + "1.png")
		print("once ", JSON.stringify(koy.kaynak), koy.veri.nufus)
		var u: Dictionary = koy.arayuz.pencere.veri.urun.filter(func(q: Dictionary) -> bool: return int(q.no) == int(A[2]))[0]
		print(u)
		koy.arayuz.pencere._urune_bas(u)
		await get_tree().create_timer(2.0).timeout
		await _foto(A[1] + "2.png")
		print("yer ", koy._tasima_yeri)
		await _bas(koy.arayuz._kur.kur.get_center())
		await get_tree().create_timer(1.0).timeout
		print("sonra ", JSON.stringify(koy.kaynak), koy.veri.nufus, " taşınan ", koy.tasinan)
		if koy.tasinan:
			await _bas(koy.arayuz._kur.vazgec.get_center())
		await _bas(koy.arayuz.ustu.yeri("GiftButtonGraphic").get_center())
		await get_tree().create_timer(3.0).timeout
		await _foto(A[1] + "3.png")
		if A.size() > 3: # depodan
			koy.yerlestirmeye_basla(int(A[3]), true)
			await get_tree().create_timer(1.5).timeout
			await _bas(koy.arayuz._kur.kur.get_center())
			await get_tree().create_timer(1.0).timeout
			print("depodan ", JSON.stringify(koy.kaynak), koy.veri.nufus)
		koy.arayuz.pencere.kapat()
		if A.size() > 4: # eğitim
			var y: Yapi = koy.yapilar.filter(func(q: Yapi) -> bool: return q.no == int(A[4]))[0]
			koy.merkez = y.position
			koy.olcek = 1.0
			koy.secili = y
			koy.arayuz.goster(y.isim)
			koy._dugmeleri_goster()
			await _foto(A[1] + "4.png")
			var n: int = koy.figurler.size()
			for i in 2:
				await _bas((koy.arayuz.egitim.alanlar[1][0] as Rect2).get_center())
			await get_tree().create_timer(0.7).timeout
			await _foto(A[1] + "5.png")
			print("eğitimde ", y.egitim, koy.kaynak, koy.veri.nufus)
			await _bas((koy.arayuz.egitim.alanlar[3][0] as Rect2).get_center())
			await get_tree().create_timer(1.5).timeout
			await _foto(A[1] + "6.png")
			print("bitti ", y.egitim.adet, " figür ", n, " -> ", koy.figurler.size(), koy.kaynak, koy.veri.nufus)
	elif A[0] == "birlik": # dene birlik <önek> <yapı no> <birlik no>: çıkar, yürüt, sok
		var y: Yapi = koy.yapilar.filter(func(q: Yapi) -> bool: return q.no == int(A[2]))[0]
		koy.merkez = y.position
		koy.olcek = 1.0
		koy.secili = y
		koy.arayuz.goster(y.isim)
		koy._dugmeleri_goster()
		await _foto(A[1] + "1.png")
		print("once ", y.icinde, " ", koy.figurler.size())
		if not y.icinde.is_empty():
			koy.disari_cikar(y, 0)
		await get_tree().create_timer(2.5).timeout
		print("cikti ", y.icinde, " ", koy.figurler.size(), " girebilen ", y.girebilen)
		var b: Birlik
		for f: Figur in koy.figurler:
			if f is Birlik and f.no == int(A[3]) and (b == null or f.position.distance_to(y.position) < b.position.distance_to(y.position)):
				b = f
		koy._secimi_kaldir()
		koy.secili = b
		koy._dugmeleri_goster()
		var k: Vector2i = koy._bos_yer(b, b.kare + Vector2i(5, 3))
		print("emir ", b.kare, " -> ", k, koy._emret(b, null, k))
		await get_tree().create_timer(4.0).timeout
		await _foto(A[1] + "2.png")
		print("vardi ", b.kare, " gir ", koy._emret(b, y, k))
		for i in 10:
			await get_tree().create_timer(1.0).timeout
			if not is_instance_valid(b):
				break
			print(b.kare, b.yol.size(), b.girecek != null, koy.fps)
		await _foto(A[1] + "3.png")
		print("sonra ", y.icinde, " ", koy.figurler.size())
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


## Penceredeki adlı düğmeye gerçekten basar.
func _dokun(q: Pencere, ad: String) -> void:
	for a: Array in q.alanlar + q._ic_alan.map(func(b: Array) -> Array: return [Rect2(b[0].position + q._ic.position, b[0].size), b[1], b[2]]):
		if a[2] == ad:
			q.bas(a[0].get_center())
			q.birak(a[0].get_center())
			return
	print("düğme yok: ", ad)


func _foto(ad: String) -> void:
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(ad)


func _bas(nokta: Vector2) -> void:
	koy._parmak(0, nokta, true)
	await get_tree().process_frame
	koy._parmak(0, nokta, false)


## dene ada <önek> <no> <zorluk> [adam]: pencereden adaya gider, orduyu düşmanların üstüne sürer, sonucu bekler, köye döner.
func _ada() -> void:
	var p: Pencere = koy.arayuz.pencere
	if koy.ada == null:
		if tekrar > 1:
			await _foto(A[1] + "5.png")
			print("köye dönüldü ", koy.kaynak, " depo ", koy.sunucu.sessiz)
			get_tree().quit()
			return
		koy.pencere_ac("adalar")
		await get_tree().create_timer(4.0).timeout
		await _foto(A[1] + "1.png")
		var u: Dictionary = p._liste.filter(func(x: Dictionary) -> bool: return A[2] in [x.no, "ilk"])[0]
		p.duzen._ada_sec(u)
		p.duzen._zorluk = int(A[3])
		await get_tree().create_timer(0.6).timeout
		p.duzen._sefere(u, int(A[3]))
		if u.takimli:
			for t: Array in u.takim:
				for i in int(t[2]):
					p.duzen._takima(int(t[0]), 1, int(t[2]))
			await get_tree().create_timer(2.0).timeout
			await _foto(A[1] + "2.png")
			p.duzen._yola_cik(u.no, int(A[3]), p.duzen._takim)
		await get_tree().create_timer(20.0).timeout
		print("gidilemedi ", p.duzen._haber)
		return
	var ada: Ada = koy.ada
	print("adada ", koy.veri.ad, " düşman ", koy.savas.dusmanlar.size(), " bizim ", koy.savas.bizim.size(), " ", ada.sayac_sozu())
	await get_tree().create_timer(1.5).timeout
	await _foto(A[1] + "3.png")
	if A.size() > 4: # sınama: ordu güçlendirilir, adanın sonu görülür
		for f: Figur in koy.savas.bizim:
			if f is Birlik:
				f.can = 1000000
				f.en_can = f.can
				f.saldiri = int(A[4])
				f.hiz = 900.0
	if A.size() > 5:
		Engine.time_scale = float(A[5])
	var kare := 0
	var son := Time.get_ticks_msec()
	var yazi_ := ""
	while not p.visible:
		await get_tree().create_timer(0.5).timeout
		kare += 1
		for y: Yapi in ada.hazirlar.duplicate():
			koy.sec(koy.get_canvas_transform() * y.position) if false else ada.dokun(y)
		for f: Figur in koy.savas.bizim:
			if f is Birlik and f.saldiri > 0 and f.hedef == null and not f.oldu and f.yol.is_empty():
				var h: Figur = null
				for q: Figur in koy.savas.dusmanlar:
					if not q.yenilmez and (h == null or (q.merkez_kare() - f.kare).length_squared() < (h.merkez_kare() - f.kare).length_squared()):
						h = q
				if h:
					koy.savas.saldir(f, h)
		if ada.sayac_sozu() != yazi_:
			yazi_ = ada.sayac_sozu()
			print("  %d sn %s altın %d xp %d fps %d işlem %d us ölen %s" % [ada.sure, yazi_, ada.altin, ada.xp, koy.fps, koy.islem_us, ada.olen])
		if kare == 12:
			if not koy.savas.bizim.is_empty():
				koy.merkez = koy.savas.bizim[0].position
			await get_tree().process_frame
			await _foto(A[1] + "4.png")
		if Time.get_ticks_msec() - son > 100000:
			print("bitmedi: ", ada.sayac_sozu(), " bizim ", koy.savas.bizim.size())
			ada.bitir(false, true)
			son += 1000000
	Engine.time_scale = 1.0
	await get_tree().create_timer(1.5).timeout
	await _foto(A[1] + "son.png")
	print("sonuç ", p.veri)
	p.kapat()


func no_arazi() -> int:
	for i in 25:
		if not koy.veri.zemin.any(func(g: Variant) -> bool: return int(g) == i or int(g) == i + 1):
			return i
	return 6


## Son çizimin yazılarını ve dokunma yerlerini denetler: BOY (istenenden çok küçüldü ya da okunmaz), TAŞTI, BİNDİ, DIŞARIDA.
func _denetle(ad: String, q: Pencere) -> void:
	Tuval.denetim = []
	q.queue_redraw()
	q._ic.queue_redraw()
	q.duzen.raf.kart.queue_redraw()
	koy.arayuz.egitim.queue_redraw()
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var L: Array = Tuval.denetim
	Tuval.denetim = null
	var ekran := Rect2(Vector2.ZERO, q.size)
	var gercek := []
	var gorulen := {}
	for x: Array in L:
		var c: CanvasItem = x[0]
		if x[1] == "" or not c.is_visible_in_tree() or gorulen.has([c, x[1], x[2]]):
			continue
		gorulen[[c, x[1], x[2]]] = true
		var r: Rect2 = x[2]
		var o: Vector2 = x[5]
		var s := Rect2(Vector2(r.position.x + (0.0 if x[6] == HORIZONTAL_ALIGNMENT_LEFT else r.size.x - o.x if x[6] == HORIZONTAL_ALIGNMENT_RIGHT else (r.size.x - o.x) / 2.0), r.position.y + (r.size.y - o.y) / 2.0), o)
		s.position += (c as Control).global_position
		if c == q._ic and not Rect2(q._ic.position, q._ic.size).intersects(s):
			continue
		if x[4] < 0.72 * x[3] or x[4] < q.size.y * 0.0145:
			print("BOY ", ad, " '", x[1].left(50), "' ", roundi(x[3]), "→", x[4])
		if o.x > r.size.x + 1.0 or o.y > r.size.y + 2.0:
			print("TAŞTI ", ad, " '", x[1].left(50), "' ", o, " kutu ", r.size)
		if not (c == q._ic) and not ekran.encloses(s):
			print("DIŞARIDA ", ad, " '", x[1].left(50), "' ", s)
		gercek.append([c, x[1], s.grow_individual(0, -o.y * 0.22, 0, -o.y * 0.22)])
	for i in gercek.size():
		for j in range(i + 1, gercek.size()):
			if gercek[i][0] == gercek[j][0] and gercek[i][1] != gercek[j][1]:
				var k: Rect2 = gercek[i][2].intersection(gercek[j][2])
				if k.size.x > 2.0 and k.size.y > 2.0:
					print("BİNDİ ", ad, " '", gercek[i][1].left(40), "' ile '", gercek[j][1].left(40), "' ", k.size)
	if q.visible and not ekran.grow(1.0).encloses(q.cerceve()):
		print("DIŞARIDA ", ad, " pencere ", q.cerceve())
	for a: Array in q.alanlar:
		if q._ic.size.x > 0.0 and Rect2(q._ic.position, q._ic.size).has_point((a[0] as Rect2).get_center()):
			print("DOKUNULMAZ ", ad, " listenin altında kalan düğme ", a[0], " ", a[2] if a.size() > 2 else "")
		if not ekran.grow(12.0).encloses(a[0]):
			print("DIŞARIDA ", ad, " dokunma ", a[0], a.slice(2))
