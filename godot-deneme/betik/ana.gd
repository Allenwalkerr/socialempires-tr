extends Node2D
## Köyün Godot denemesi: hazır koy.json ve çizim sayfalarından köyü kurar. Sunucu, kayıt, mağaza ve savaş yok.

const VAKITLER := {
	# ortam, gölge rengi, doygunluk, gece (ışıklar), bulut gölgesi, hale
	"Gündüz": [Color(1, 1, 1), Color(1, 1, 1), 1.0, 0.0, 0.75, 0.0],
	"Sabah": [Color(1.06, 1.0, 0.90), Color(0.84, 0.92, 1.12), 0.94, 0.12, 0.65, 0.10],
	"Gün batımı": [Color(1.10, 0.78, 0.58), Color(0.80, 0.66, 0.98), 1.05, 0.5, 0.55, 0.45],
	"Gece": [Color(0.27, 0.34, 0.62), Color(0.70, 0.80, 1.10), 0.72, 1.0, 0.35, 0.8],
}
const SIRA := ["Gündüz", "Sabah", "Gün batımı", "Gece"]
const EN_UZAK := 0.3
const EN_YAKIN := 2.2
const YAKIN := 150.0 # çizimleri örtüşebilecek iki birliğin en çok uzaklığı
const PAY := 480.0 # çizimler yerinden en çok 441 birim taşar: ekran bu kadar genişletilip görünmeyen işler atlanır
const SINIR := Rect2(-2500, -1150, 5000, 2750)

var koy: Dictionary
var sayfalar: Array[Texture2D] = []
var dokunma: Array[Image] = []
var malzemeler: Array[ShaderMaterial] = []
var nesneler: Array[Dictionary] = [] # {dugum, parcalar, ...}
var hareketliler: Array[Dictionary] = [] # {cizim, ad, sira}
var birlikler: Array[Birlik] = []
var sira_bozuk := true
var siralama_sayisi := 0
var isiklar: Array[Dictionary] = []
var hale_malzemesi: ShaderMaterial
var isik_dunyasi: SubViewport
var dunya: Node2D
var ust: Node2D
var izgara := AStarGrid2D.new()

var olcek := 0.7
var merkez := Vector2.ZERO
var hiz := Vector2.ZERO
var parmaklar := {}
var surukledi := 0.0
var basma_ani := 0
var vakit := "Gündüz"
var durum: Array = []
var gecis: Tween
var efekt := 1.0
var efekt_acik := true
var zaman := 0.0
var gorunen := Rect2(-1e6, -1e6, 2e6, 2e6) # ekrandaki alan (köy birimi, PAY kadar geniş)
var secili: Dictionary = {}
var arayuz: Arayuz
var kare_sayaci := 0
var fps := 0.0
var fps_zamani := 0.0


func _ready() -> void:
	koy = JSON.parse_string(FileAccess.get_file_as_string("res://varlik/koy.json"))
	durum = VAKITLER[vakit].duplicate()
	_malzemeleri_kur()
	dunya = Node2D.new()
	add_child(dunya)
	ust = Node2D.new()
	ust.z_index = 4000
	add_child(ust)
	_zemini_kur()
	_izgarayi_kur()
	_yapilari_kur()
	for b in koy.birlik:
		var n := Birlik.new()
		n.kur(self, b)
		dunya.add_child(n)
		birlikler.append(n)
	_isiklari_kur()
	arayuz = Arayuz.new()
	arayuz.kur(self)
	add_child(arayuz)
	get_viewport().size_changed.connect(_boyut)
	_boyut()
	_efektleri_uygula()
	if OS.get_cmdline_user_args().size() > 0:
		var d := Node.new()
		d.set_script(load("res://betik/cekim.gd"))
		d.set("ana", self)
		add_child(d)


func _malzemeleri_kur() -> void:
	var golge: Shader = load("res://golge/dunya.gdshader")
	isik_dunyasi = SubViewport.new()
	isik_dunyasi.transparent_bg = false
	isik_dunyasi.disable_3d = true
	isik_dunyasi.render_target_clear_mode = SubViewport.CLEAR_MODE_ALWAYS
	isik_dunyasi.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	isik_dunyasi.world_2d = World2D.new()
	add_child(isik_dunyasi)
	var fon := ColorRect.new()
	fon.color = Color.BLACK
	fon.position = Vector2(-20000, -20000)
	fon.size = Vector2(40000, 40000)
	isik_dunyasi.add_child(fon)
	for n in koy.maskeli.size() + 1: # sonuncusu zemin içindir
		var m := ShaderMaterial.new()
		m.shader = golge
		m.set_shader_parameter("bulut", _bulut())
		m.set_shader_parameter("isik_dokusu", isik_dunyasi.get_texture())
		if n < koy.maskeli.size():
			sayfalar.append(load("res://varlik/sayfa%d.png" % n))
			dokunma.append(load("res://varlik/dokunma%d.png" % n))
			if koy.maskeli[n]:
				m.set_shader_parameter("maske", load("res://varlik/isik%d.png" % n))
		malzemeler.append(m)


var _bulut_dokusu: ImageTexture


func _bulut() -> Texture2D:
	if _bulut_dokusu == null:
		var g := FastNoiseLite.new()
		g.seed = 11
		g.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
		g.frequency = 0.011
		g.fractal_octaves = 4
		var r := g.get_seamless_image(256, 256, false, false, 0.35) # geniş geçiş: tekrar yerinde düz kesik görünmez
		r.generate_mipmaps()
		_bulut_dokusu = ImageTexture.create_from_image(r)
	return _bulut_dokusu


func _zemini_kur() -> void:
	for z in koy.zemin:
		var s := Node2D.new()
		s.scale = Vector2.ONE / float(koy.zemin_olcek) * 1.003 # parçalar arasında çizgi kalmasın
		s.position = Vector2(z[1], z[2]) - Vector2(3.2, 1.6)
		s.material = malzemeler[-1]
		s.draw.connect(_zemin_ciz.bind(s, load("res://varlik/zemin%d.png" % int(z[0]))))
		dunya.add_child(s)


## Zemin parçası baklava biçimindedir, dikdörtgeninin yarısı boştur: boş köşeler boyanmasın diye şeritlerle çizilir.
func _zemin_ciz(s: Node2D, doku: Texture2D) -> void:
	var b := Vector2(koy.zemin_boy[0], koy.zemin_boy[1]) # dosyanın sağında ve altında boş dolgu var
	const SERIT := 64.0
	var y := 0.0
	while y < b.y:
		var boy := minf(SERIT, b.y - y) # tam sayı kenarlar: komşu şeritle arada ne boşluk ne üst üste binme kalır
		var uzak := clampf(b.y / 2.0, y, y + boy) - b.y / 2.0
		var yari := minf(b.x / 2.0, ceilf(b.x / 2.0 * (1.0 - absf(uzak) / (b.y / 2.0))) + 40.0)
		var r := Rect2(b.x / 2.0 - yari, y, yari * 2.0, boy)
		s.draw_texture_rect_region(doku, r, r)
		y += SERIT


func cizim(kare: Array) -> Sprite2D:
	var s := Sprite2D.new()
	s.centered = false
	s.region_enabled = true
	kareyi_koy(s, kare)
	return s


func kareyi_koy(s: Sprite2D, k: Array) -> void:
	s.texture = sayfalar[int(k[0])]
	s.material = malzemeler[int(k[0])]
	s.region_rect = Rect2(k[1], k[2], k[3], k[4])
	s.offset = Vector2(k[5], k[6]) * k[7]
	s.scale = Vector2.ONE / float(k[7])


func yere(a: float, b: float) -> Vector2:
	return Vector2(54.0 * (a - b) + 84.0, 27.0 * (a + b) - 2733.0)


func _izgarayi_kur() -> void:
	izgara.region = Rect2i(0, 0, 100, 100)
	izgara.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
	izgara.update()
	for n in koy.nesne:
		for i in int(n.w):
			for j in int(n.h):
				var k := Vector2i(int(n.a) - i, int(n.b) - j)
				if izgara.is_in_boundsv(k):
					izgara.set_point_solid(k)


func _yapilari_kur() -> void:
	for n in koy.nesne:
		var d := Node2D.new()
		d.position = Vector2(n.x, n.y)
		d.z_index = int(n.z) * 8
		var parca: Array[Sprite2D] = []
		for ad: String in [n.ad] + koy.parca.get(n.ad, []):
			var s := cizim(koy.cerceve[ad][0])
			d.add_child(s)
			parca.append(s)
			if koy.sira.has(ad):
				hareketliler.append({"cizim": s, "ad": ad, "sira": koy.sira[ad], "son": -1, "yer": d.position})
		dunya.add_child(d)
		nesneler.append({"dugum": d, "parcalar": parca, "isim": n.isim, "z": d.z_index})


func _isiklari_kur() -> void:
	var g := ShaderMaterial.new()
	g.shader = load("res://golge/hale.gdshader")
	hale_malzemesi = g.duplicate()
	var beyaz := ImageTexture.create_from_image(Image.create_from_data(1, 1, false, Image.FORMAT_RGB8, PackedByteArray([255, 255, 255])))
	for sira_no in koy.nesne.size():
		var n: Dictionary = koy.nesne[sira_no]
		for i: Array in koy.isik.get(n.ad, []):
			var ates := int(i[3]) == 1
			var yer := Vector2(n.x + i[0], n.y + i[1])
			if nesneler.any(func(o: Dictionary) -> bool: return o.z > nesneler[sira_no].z and o.dugum.position.distance_squared_to(yer) < 640000.0 and _degdi(o.dugum, o.parcalar, yer)):
				continue # pencereyi öndeki yapı örtüyor: ışığı onun çatısına vurmasın
			# duvara ve yere düşen ışık: aşağı doğru yayılır, izometrik zemine göre basıktır
			var s := Sprite2D.new()
			s.texture = beyaz
			s.material = g
			s.position = yer + Vector2(0, 26 if ates else 20)
			s.scale = (Vector2(560, 380) if ates else Vector2(210, 150)) * (0.55 + 0.45 * float(i[2]))
			s.modulate = Color(1.0, 0.56, 0.20, 0.62 * float(i[2])) if ates else Color(1.0, 0.68, 0.32, 0.30)
			isik_dunyasi.add_child(s)
			# parıltı: ışığın kendisinin çevresindeki hafif hale
			var h := Sprite2D.new()
			h.texture = beyaz
			h.material = hale_malzemesi
			h.position = Vector2(i[0], i[1])
			h.scale = Vector2.ONE * ((170.0 if ates else 58.0) * (0.5 + 0.5 * float(i[2])))
			h.modulate = Color(1.0, 0.55, 0.18, 0.55) if ates else Color(1.0, 0.72, 0.36, 0.34)
			nesneler[sira_no].dugum.add_child(h) # yapının kendi sırasında: önündeki yapı onu örter
			isiklar.append({"isik": s, "hale": h, "ates": ates, "boy": s.scale, "faz": yer.x * 0.37 + yer.y * 0.11,
				"guc": s.modulate.a})


func _process(delta: float) -> void:
	zaman += delta
	kare_sayaci += 1
	fps_zamani += delta
	if fps_zamani >= 0.5:
		fps = kare_sayaci / fps_zamani
		kare_sayaci = 0
		fps_zamani = 0.0
	if parmaklar.size() == 1: # hız kare başına ölçülür: aynı karede yığılan olaylar sahte hız üretmez
		hiz = hiz.lerp((_birikim / delta).limit_length(6000.0), 1.0 - exp(-25.0 * delta))
	_birikim = Vector2.ZERO
	if parmaklar.is_empty() and hiz.length() > 4.0: # parmak kalkınca kayarak durur
		var kalan := exp(-4.2 * delta)
		merkez -= hiz * (1.0 - kalan) / 4.2 / olcek # kare hızı ne olursa olsun aynı yerde durur
		hiz *= kalan
	_gorunumu_kur()
	var adim := int(zaman * 15.0)
	for h in hareketliler:
		if not gorunen.has_point(h.yer):
			continue
		var k := int(h.sira[adim % h.sira.size()])
		if k != h.son:
			h.son = k
			kareyi_koy(h.cizim, koy.cerceve[h.ad][k])
	_birlikleri_sirala()
	if efekt > 0.0:
		for m in malzemeler:
			m.set_shader_parameter("hava", Vector4(durum[4], zaman * 0.0050, zaman * 0.0026, 0.0))
		var gece: bool = durum[3] > 0.01
		for i in isiklar:
			if i.ates and gece and gorunen.has_point(i.isik.position):
				var t: float = 0.86 + 0.09 * sin(zaman * 11.0 + i.faz) + 0.07 * sin(zaman * 23.7 + i.faz * 2.1)
				i.isik.modulate.a = i.guc * t
				i.isik.scale = i.boy * (0.94 + 0.06 * t)
	if not secili.is_empty():
		_seciliyi_izle()


## Yalnızca yakın iki birliğin önü arkası ya da birinin karesi değişince yeniden dizer.
func _birlikleri_sirala() -> void:
	for i in range(1, birlikler.size()): # liste hep yere göre sıralı tutulur; kareden kareye en çok birkaç yer değişir
		var b := birlikler[i]
		var j := i - 1
		while j >= 0 and birlikler[j].position.y > b.position.y:
			sira_bozuk = sira_bozuk or absf(birlikler[j].position.x - b.position.x) < YAKIN
			birlikler[j + 1] = birlikler[j]
			j -= 1
		birlikler[j + 1] = b
	if not sira_bozuk:
		return
	sira_bozuk = false
	siralama_sayisi += 1
	# önden arkaya: birlik, yapıların izin verdiği sınırlar içinde önündeki birlikten daha öne konmaz
	for i in range(birlikler.size() - 1, -1, -1):
		var b := birlikler[i]
		b.aralik = b.aralik_ust
		for j in range(i + 1, birlikler.size()):
			var o := birlikler[j]
			if o.position.y - b.position.y > YAKIN:
				break
			if o.aralik < b.aralik and absf(o.position.x - b.position.x) < YAKIN:
				b.aralik = maxi(o.aralik, b.aralik_alt)
	# aynı aralığa düşenler kendi aralarında yere göre dizilir
	var sayac := {}
	for b in birlikler:
		var n: int = sayac.get(b.aralik, 0)
		sayac[b.aralik] = n + 1
		var z := b.aralik * 8 - 7 + mini(n, 6)
		if z != b.z_index: # yalnızca sırası değişen taşınır
			b.z_index = z
		if n >= 6:
			dunya.move_child(b, -1) # 6'dan sonrası ağaç sırasıyla ayrılır


func _gorunumu_kur() -> void:
	merkez = merkez.clamp(SINIR.position, SINIR.end)
	var boyut := get_viewport_rect().size
	get_viewport().canvas_transform = Transform2D(0.0, Vector2.ONE * olcek, 0.0, boyut / 2.0 - merkez * olcek)
	gorunen = Rect2(merkez - boyut / 2.0 / olcek, boyut / olcek).grow(PAY)
	isik_dunyasi.canvas_transform = Transform2D(0.0, Vector2.ONE * olcek / 4.0, 0.0, (boyut / 2.0 - merkez * olcek) / 4.0)


func _boyut() -> void:
	var b := get_viewport_rect().size
	isik_dunyasi.size = Vector2i(b / 4.0).max(Vector2i(8, 8))
	for m in malzemeler:
		m.set_shader_parameter("ekran", Vector4(b.x, b.y, efekt, 0.0))
	arayuz.boyut(b)


# --- dokunma

func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventScreenTouch:
		if e.canceled: # sistem dokunuşu aldı (bildirim perdesi, çağrı): parmaklar artık yok, seçme de olmaz
			parmaklar.clear()
			hiz = Vector2.ZERO
		else:
			_parmak(e.index, e.position, e.pressed)
	elif e is InputEventScreenDrag:
		_surukle(e.index, e.position)
	elif e is InputEventMouseButton:
		if e.button_index == MOUSE_BUTTON_LEFT:
			_parmak(0, e.position, e.pressed)
		elif e.pressed and e.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
			yakinlastir(e.position, 1.12 if e.button_index == MOUSE_BUTTON_WHEEL_UP else 1 / 1.12)
	elif e is InputEventMouseMotion and parmaklar.has(0):
		_surukle(0, e.position)


var _birikim := Vector2.ZERO # bu karede tek parmağın aldığı yol


func _parmak(no: int, yer: Vector2, basili: bool) -> void:
	if basili:
		if parmaklar.is_empty():
			surukledi = 0.0
			basma_ani = Time.get_ticks_msec()
			hiz = Vector2.ZERO
		else:
			surukledi = 1e6 # iki parmak: dokunma sayılmaz
		parmaklar[no] = yer
		return
	parmaklar.erase(no)
	if parmaklar.is_empty():
		if surukledi < 14.0 * DisplayServer.screen_get_scale() and Time.get_ticks_msec() - basma_ani < 500:
			sec(yer)
		if hiz.length() < 60.0: # parmak durduktan sonra kalktı
			hiz = Vector2.ZERO
	else:
		hiz = Vector2.ZERO


func _surukle(no: int, yer: Vector2) -> void:
	if not parmaklar.has(no):
		return
	var eski: Vector2 = parmaklar[no]
	if parmaklar.size() == 1:
		parmaklar[no] = yer
		var fark := yer - eski
		surukledi += fark.length()
		merkez -= fark / olcek
		_birikim += fark
		return
	var oteki: Vector2
	for k in parmaklar:
		if k != no:
			oteki = parmaklar[k]
			break
	parmaklar[no] = yer
	var once := eski.distance_to(oteki)
	if once > 1.0:
		merkez -= (yer - eski) / 2.0 / olcek
		yakinlastir((yer + oteki) / 2.0, yer.distance_to(oteki) / once)


func yakinlastir(nokta: Vector2, kat: float) -> void:
	var yeni := clampf(olcek * kat, EN_UZAK, EN_YAKIN)
	var fark := nokta - get_viewport_rect().size / 2.0
	merkez += fark / olcek - fark / yeni
	olcek = yeni


## Ekrandaki noktada en üstte görünen yapıyı ya da birliği bulur: saydam yerler sayılmaz.
func bul(ekran: Vector2) -> Dictionary:
	var nokta := get_canvas_transform().affine_inverse() * ekran
	var en_ust := {}
	for n in nesneler:
		if (en_ust.is_empty() or n.z > en_ust.z) and _degdi(n.dugum, n.parcalar, nokta):
			en_ust = n
	for b in birlikler:
		if (en_ust.is_empty() or b.z_index > en_ust.z) and _degdi(b, [b.cizim], nokta):
			en_ust = {"dugum": b, "parcalar": [b.cizim] as Array[Sprite2D], "isim": b.isim, "z": b.z_index}
	return en_ust


func _degdi(d: Node2D, parcalar: Array, nokta: Vector2) -> bool:
	for s: Sprite2D in parcalar:
		var p := s.get_global_transform().affine_inverse() * nokta - s.offset
		var r := s.region_rect
		if p.x < 0 or p.y < 0 or p.x >= r.size.x or p.y >= r.size.y:
			continue
		var im := dokunma[sayfalar.find(s.texture)]
		var q := Vector2i((p + r.position) / 4.0).clamp(Vector2i.ZERO, im.get_size() - Vector2i.ONE)
		if im.get_pixelv(q).r > 0.4:
			return true
	return false


func sec(ekran: Vector2) -> void:
	birak()
	secili = bul(ekran)
	if secili.is_empty():
		return
	secili.z_eski = secili.dugum.z_index
	var m := ShaderMaterial.new()
	m.shader = load("res://golge/secili.gdshader")
	var kenarlar: Array[Sprite2D] = []
	for s: Sprite2D in secili.parcalar:
		var k := s.duplicate() as Sprite2D
		k.material = m
		s.get_parent().add_child(k)
		s.get_parent().move_child(k, 0) # çizimin altında: hareketli parçaların kesim yerleri kutu gibi parlamaz
		kenarlar.append(k)
	secili.kenarlar = kenarlar
	var d: Node2D = secili.dugum
	var t := create_tween()
	t.tween_property(d, "scale", Vector2(1.05, 1.07), 0.09)
	t.tween_property(d, "scale", Vector2.ONE, 0.28).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	if d is Birlik:
		d.bekle(4.0)
	arayuz.goster(secili.isim)


func _seciliyi_izle() -> void:
	var kutu := Rect2()
	for i in secili.kenarlar.size(): # kenar, çizimin o anki karesini izler
		var s: Sprite2D = secili.parcalar[i]
		var k: Sprite2D = secili.kenarlar[i]
		if k.region_rect != s.region_rect or k.scale != s.scale or k.texture != s.texture:
			k.texture = s.texture
			k.region_rect = s.region_rect
			k.offset = s.offset
			k.scale = s.scale
		if i == 0:
			kutu = get_canvas_transform() * s.get_global_transform() * Rect2(s.offset, s.region_rect.size)
	# kenar uzaktan da ekranda görünür kalınlıkta; sayfadaki 8 piksellik payı aşmaz
	secili.kenarlar[0].material.set_shader_parameter("kalin", clampf(3.5 * arayuz.kat * 2.0 / olcek, 3.0, 7.5))
	arayuz.etiketi_koy(Vector2(kutu.get_center().x, kutu.position.y), kutu)


func birak() -> void:
	if secili.is_empty():
		return
	for k: Sprite2D in secili.kenarlar:
		k.queue_free()
	secili = {}
	arayuz.goster("")


# --- vakit ve efektler

func vakti_sec(yeni: String, sure := 1.6) -> void:
	vakit = yeni
	if gecis:
		gecis.kill()
	var bas := durum.duplicate()
	var son: Array = VAKITLER[yeni]
	if sure <= 0.0:
		durum = son.duplicate()
		_efektleri_uygula()
		return
	gecis = create_tween()
	gecis.tween_method(func(t: float) -> void:
		for i in durum.size():
			durum[i] = lerp(bas[i], son[i], t)
		_efektleri_uygula(), 0.0, 1.0, sure).set_trans(Tween.TRANS_SINE)


func efektleri_ac(acik: bool, sure := 0.5) -> void:
	efekt_acik = acik
	if sure <= 0.0:
		efekt = 1.0 if acik else 0.0
		_efektleri_uygula()
		return
	create_tween().tween_method(func(v: float) -> void:
		efekt = v
		_efektleri_uygula(), efekt, 1.0 if acik else 0.0, sure)


func _efektleri_uygula() -> void:
	var o: Color = durum[0]
	var g: Color = durum[1]
	var b := get_viewport_rect().size
	for m in malzemeler:
		m.set_shader_parameter("ortam", Vector4(o.r, o.g, o.b, durum[2]))
		m.set_shader_parameter("golge_rengi", Vector4(g.r, g.g, g.b, durum[3]))
		m.set_shader_parameter("ekran", Vector4(b.x, b.y, efekt, 0.0))
	hale_malzemesi.set_shader_parameter("guc", durum[5] * efekt)
	for i in isiklar:
		i.hale.visible = durum[5] * efekt > 0.01
	isik_dunyasi.render_target_update_mode = SubViewport.UPDATE_ALWAYS if durum[3] * efekt > 0.01 else SubViewport.UPDATE_DISABLED
	var z := Color(0.4, 0.6117647, 0.17254902)
	RenderingServer.set_default_clear_color(z.lerp(z * o * Color(g.r, g.g, g.b).lerp(Color.WHITE, 0.75), efekt))
