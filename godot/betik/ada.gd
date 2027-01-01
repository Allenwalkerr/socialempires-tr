class_name Ada
extends Node
## Görev adası. Haritayı ve sayıları sunucu verir (oyun/adalar.py); düşmanı, patronu ve bitişi buradaki kurallar yürütür.
## Kaynak istemcinin bayt kodu: QuestBase, QuestIsla*, QuestBoss*, IADragon, IARockdriller, DeadlyDragonBossDelegate.
## Adadayken köyün hiçbir komutu sunucuya gitmez (Sunucu.sessiz); dönerken yalnız end_quest yollanır.

const BITIS_SURESI := 1.0
const ANKA := {"golem": Vector2i(49, 54), "solucan": Vector2i(49, 49)}
const YETI_MERKEZ := [Vector2i(18, 38), Vector2i(18, 59), Vector2i(29, 79), Vector2i(58, 78)]
const KAPI_ALANI := [[54, 75, 71, 96], [19, 74, 36, 95], [19, 50, 37, 65], [54, 50, 73, 65], [54, 24, 71, 40], [19, 24, 35, 40], [30, 1, 60, 16]]
const HAYVANLAR := ["74", "75", "88", "90"]
const YUMURTA := 434
const DEV_YUMURTA := 437
const YUMURTALAR := [[69, 52], [67, 55], [64, 53], [67, 49], [94, 54], [93, 50], [92, 7], [94, 10]]

static var sefer := {} # sunucunun verdiği ada; boşsa köydeyiz

var koy: Node2D
var b: Dictionary # koy.veri.ada
var altin := 0.0
var xp := 0
var kalan := 0 # yenilmesi gereken düşman, konak ya da yakılacak taş
var bitti := false
var kazandi := false
var sure := 0.0
var olen := {} # kendi ölen birlikler: no -> adet
var ciktilar := 0
var ust: AdaUstu
var gruplar: Array[Array] = [[], [], [], []]
var etkin: Array = [null, null, null, null] # uyandırılan taş, anahtar, mangal
var hazirlar: Array[Yapi] = [] # parmak bekleyenler
var acilan := 0
var patronlar: Array[Birlik] = []
var _birim_altin := 0.0
var _evre := 0
var _evre_suresi := 0.0
var _sayac := 0
var _ofke := 0.0
var _ates := {} # yanan kare -> söneceği an
var _alevler: Array = [] # [Figur, söneceği an]
var _yakma := 0.0
var _kapilar: Array = [] # kahraman adası: [alan, kapı, düşmanlar]
var _yumurta := 0
var _tas_y := 29
var _yavru := 0
var _saldiran := 0.0


static func renk(kip: String) -> Color: # QuestBase BG_COLOR_*
	return Color8(0x86, 0x37, 0x24) if kip == "ocak" else Color.BLACK if kip == "ejder2" else Color8(0x2e, 0x94, 0xe6)


## Köyden: bekleyen komutlar gidince ada açılır.
static func cik(k: Node2D, no: String, zorluk: int, takim := {}) -> String:
	var t := ",".join(takim.keys().map(func(n: Variant) -> String: return "%d:%d" % [int(n), int(takim[n])]))
	var y: Array = await k.sunucu.iste("/godot/ada?no=%s&zorluk=%d&takim=%s" % [no, zorluk, t])
	var v: Variant = JSON.parse_string((y[1] as PackedByteArray).get_string_from_utf8()) if not (y[1] as PackedByteArray).is_empty() else null
	if y[0] != 200 or not v is Dictionary:
		return v.hata if v is Dictionary and v.has("hata") else "Adaya ulaşılamadı, yeniden dene."
	var L := []
	if not takim.is_empty():
		L.append({"cmd": "set_attack_team", "args": ["quest", JSON.stringify(takim), ""]})
	L.append({"cmd": "start_quest", "args": [no, int(k.veri.kasaba)]})
	L.append({"cmd": "start_quest_new", "args": []})
	k.sunucu.komutlar(L)
	while k.sunucu._yolluyor:
		await k.get_tree().process_frame
	sefer = v
	k.get_tree().reload_current_scene()
	return ""


# --- kuruluş

func kur(k: Node2D) -> void:
	koy = k
	b = k.veri.ada
	k.sunucu.sessiz = true
	ust = AdaUstu.new()
	ust.ada = self
	ust.koy = k
	k.arayuz.add_child(ust)
	k.arayuz.ada_kipi(ust)
	for f: Figur in k.savas.bizim: # adada kurtarılan birlikler kayıptan sayılmaz (getFreeUnits)
		f.cagrilan = true
	_ordu()
	_cogalt()
	var n: int = k.savas.dusmanlar.filter(_altinli).size() + (10 if b.kip == "ejder2" else 0)
	_birim_altin = float(b.odul) / 2.0 / maxi(1, n)
	match b.kip:
		"golem", "yeti", "solucan":
			_gruplari_kur()
		"kahraman":
			_kapilari_kur()
		"ejder2":
			_ejderleri_kur()
	_say()
	ust.haber(b.soz, 6.0)


func _altinli(f: Figur) -> bool:
	return f is Birlik and not f.cagrilan and b.altin.has(float(f.no))


func _ordu() -> void:
	var bas := Vector2i(int(b.bas[0]), int(b.bas[1]))
	for no: Variant in b.asker:
		if koy.birlik_koy(int(no), bas, 0):
			ciktilar += 1


## QuestBase/set difficulty: her düşman birliğinden zorluk - 1 tane daha. Patronlu adalarda patron güçlenir, asker çoğalmaz.
func _cogalt() -> void:
	if b.kip in ["golem", "yeti", "solucan", "ejder", "ejder2"]:
		return
	for f: Figur in koy.savas.dusmanlar.duplicate():
		if f is Birlik and not (b.kip == "konak" and HAYVANLAR.has(f.islev)):
			for i in int(b.zorluk) - 1:
				koy.birlik_koy(f.no, (f as Birlik).kare, 1)


func _gruplari_kur() -> void:
	for y: Yapi in koy.yapilar:
		if y.islev == "812" and (b.kip != "solucan" or y.no == 287):
			etkin[_bolge(Vector2i(y.tx, y.ty))] = y
	for f: Figur in koy.savas.dusmanlar:
		if b.kip == "solucan":
			if koy.veri.tanim[str(f.no)][21] in ["t", "e"] or f.islev == "85":
				gruplar[_bolge(f.merkez_kare())].append(f)
		elif f.islev == "84":
			patronlar.append(f)
		elif f is Birlik:
			gruplar[_bolge(f.merkez_kare())].append(f)
	for i in 4:
		if gruplar[i].is_empty():
			_yak(i)
	if b.kip == "yeti" and not patronlar.is_empty():
		_guclendir(patronlar[0], 1.0 if int(b.zorluk) == 1 else 2.0)
		if int(b.zorluk) == 3:
			var ikinci: Birlik = koy.birlik_koy(patronlar[0].no, patronlar[0].kare + Vector2i(0, 3), 1)
			_guclendir(ikinci, 2.0)
			patronlar.append(ikinci)


func _bolge(k: Vector2i) -> int:
	if b.kip == "yeti":
		var en := 0
		for i in 4:
			if (k - YETI_MERKEZ[i]).length_squared() < (k - YETI_MERKEZ[en]).length_squared():
				en = i
		return en
	if b.kip == "golem":
		return (0 if k.x <= 50 else 1) + (0 if k.y <= 54 else 2)
	return (0 if k.x < 50 else 1) + (0 if k.y < 50 else 2)


func _guclendir(p: Birlik, kat: float) -> void:
	p.en_can = roundi(p.en_can * kat)
	p.can = p.en_can


func _kapilari_kur() -> void:
	for a: Array in KAPI_ALANI:
		_kapilar.append([Rect2i(a[0], a[1], a[2] - a[0] + 1, a[3] - a[1] + 1), null, []])
	for f: Figur in koy.savas.dusmanlar:
		if f is Birlik:
			for k: Array in _kapilar:
				if k[0].has_point((f as Birlik).kare):
					k[2].append(f)
					break
	for y: Yapi in koy.yapilar:
		if y.islev == koy.KAPI:
			var en := -1
			for i in _kapilar.size():
				if en < 0 or _uzak(_kapilar[i][0], Vector2i(y.tx, y.ty)) < _uzak(_kapilar[en][0], Vector2i(y.tx, y.ty)):
					en = i
			if en >= 0:
				_kapilar[en][1] = y


static func _uzak(r: Rect2i, k: Vector2i) -> int:
	return (k - k.clamp(r.position, r.end - Vector2i.ONE)).length_squared()


func _ejderleri_kur() -> void:
	for k: Vector2i in [Vector2i(29, 43), Vector2i(31, 43)]:
		koy.yapi_koy(945, k, 2)
	var z := int(b.zorluk) - 1
	for d: Array in [[739, 12, 90, 20], [739, 16, 79, 20], [1532, 79, 33, 25]]:
		var e: Birlik = koy.birlik_koy(d[0], Vector2i(d[1], d[2]), 1)
		e.scale = Vector2(2, 2)
		e.gorus = d[3]
		e.en_can = 30000 if d[0] == 1532 else [8000, 10000, 12000][z]
		e.can = e.en_can
		e.saldiri = [100, 120, 140][z] if d[0] == 1532 else [40, 45, 50][z]
		e.hiz = 30.0 * ([7, 8, 9][z] if d[0] == 1532 else [4, 5, 6][z])
		e.yenilmez = d[0] == 1532
		patronlar.append(e)
	for k: Array in YUMURTALAR:
		var y: Yapi = koy.yapi_koy(YUMURTA, Vector2i(k[0], k[1]), 1)
		y.en_can = [5000, 7000, 9000][z]
		y.can = y.en_can
		_yumurta += 1


# --- sayım ve bitiş

func _birlikler() -> Array:
	return koy.savas.dusmanlar.filter(func(f: Figur) -> bool: return f is Birlik and not f.oldu and not f.cagrilan)


func _say() -> void:
	match b.kip:
		"konak", "kamikaze":
			kalan = koy.savas.dusmanlar.filter(func(f: Figur) -> bool: return f.islev == Savas.KONAK and not f.oldu).size()
		"golem", "yeti", "solucan":
			kalan = 4 - acilan if acilan < 4 else patronlar.size()
		"ejder":
			kalan = 1
		"ejder2":
			kalan = _yumurta + patronlar.filter(func(p: Birlik) -> bool: return not p.yenilmez).size()
		_:
			kalan = _birlikler().size()
	ust.queue_redraw()


func sayac_sozu() -> String:
	match b.kip:
		"konak", "kamikaze":
			return "%d konak kaldı" % kalan
		"golem":
			return "%d kudret taşı kaldı" % kalan if acilan < 4 else "Golem'i yen!"
		"yeti":
			return "%d anahtar kaldı" % kalan if acilan < 4 else "Yeti'yi yen!"
		"solucan":
			return "%d mangal kaldı" % kalan if acilan < 4 else "Kaya Delen'i yen!"
		"ejder":
			return "Dev yumurtayı kır!" if patronlar.is_empty() else "Ejderhayı yen!"
		"ejder2":
			return "%d yumurta kaldı" % _yumurta if patronlar.size() == 1 else "Altın ejderhaları yen!"
	return "%d düşman kaldı" % kalan


## Savas.oldur'dan, figür kalkmadan hemen önce.
func oldu(h: Figur) -> void:
	if bitti:
		return
	if h.taraf == 0:
		if h is Birlik:
			if not h.cagrilan:
				olen[h.no] = int(olen.get(h.no, 0)) + 1
			_yenildi_mi.call_deferred()
		return
	if h is Yapi: # IsoBuilding/popAll: yıkılan yapıdakiler dışarı çıkar
		for no: Variant in (h as Yapi).icinde:
			var c: Birlik = koy.birlik_koy(int(no), Vector2i(h.tx, h.ty), 1)
			if c:
				c.cagrilan = true
	if not h.cagrilan:
		if _altinli(h) or h.no == YUMURTA:
			altin += _birim_altin
		var gruplu: bool = b.kip in ["golem", "yeti", "solucan"]
		if not b.kip in ["ejder", "ejder2"] and (not gruplu or gruplar.any(func(g: Array) -> bool: return g.has(h))):
			xp = mini(int(b.en_cok_xp), xp + int(b.xp.get(str(h.no), 0)))
	match b.kip:
		"golem", "yeti", "solucan":
			for i in 4:
				if gruplar[i].has(h):
					gruplar[i].erase(h)
					if gruplar[i].is_empty():
						_yak(i)
			if patronlar.has(h):
				patronlar.erase(h)
				if patronlar.is_empty():
					bitir(true)
		"kahraman":
			for k: Array in _kapilar:
				k[2].erase(h)
				if k[2].is_empty() and k[1] != null and not (k[1] as Yapi).acik:
					_kapiyi_ac(k[1])
		"ejder":
			if h.no == DEV_YUMURTA:
				_evre = 1
				ust.haber("Anne ejderha geliyor!", 4.0)
			elif patronlar.has(h):
				patronlar.erase(h)
				bitir(true)
		"ejder2":
			_ejder2_oldu(h)
	_bak.call_deferred()


func _bak() -> void:
	_say()
	if bitti or kalan > 0:
		return
	if b.kip in ["konak", "kamikaze", "kahraman", "hepsi", "ocak"]:
		bitir(true)
	elif b.kip == "trol" and hazirlar.is_empty(): # sandık açılır; dokununca sefer biter
		for y: Yapi in koy.yapilar:
			if y.islev == "811":
				_parlat(y)
				ust.haber("Sandık açıldı, dokun!", 8.0)
				return
		bitir(true)


func _yenildi_mi() -> void:
	if not bitti and not koy.savas.bizim.any(func(f: Figur) -> bool: return f is Birlik and not f.oldu):
		bitir(false)


func _parlat(y: Yapi) -> void:
	hazirlar.append(y)
	y.hazir = 1.0
	y._kaynak = 1
	y.bak(koy.simdi(), koy)


func _yak(i: int) -> void:
	if etkin[i] == null:
		acilan += 1
		return
	_parlat(etkin[i])
	ust.haber({"golem": "Kudret taşı uyandı, dokun!", "yeti": "Anahtar açıldı, dokun!", "solucan": "Mangal yandı, dokun!"}[b.kip], 6.0)


func _kapiyi_ac(y: Yapi) -> void:
	y.acik = true
	y.kareyi_sec(y.hal.x + 2)
	for k in y.kareler():
		koy.izgara.set_point_solid(k, false)
	ust.haber("Bir kapı açıldı!", 4.0)


## Hazır sandık ve taşlara parmak. true: dokunuş kullanıldı.
func dokun(f: Figur) -> bool:
	if bitti:
		return true
	if not f is Yapi or not hazirlar.has(f):
		return false
	hazirlar.erase(f)
	if b.kip == "trol":
		bitir(true)
		return true
	var i := etkin.find(f)
	var k := Vector2i(f.tx, f.ty)
	koy._kaldir(f)
	acilan += 1
	if b.kip == "yeti" and acilan < 4:
		for n in 3:
			if koy.birlik_koy(546, k, 0):
				ciktilar += 1
		ust.haber("Üç penguen sana katıldı!", 4.0)
	etkin[i] = null
	if acilan == 4:
		_patronu_uyandir()
	_say()
	return true


func _patronu_uyandir() -> void:
	var z := int(b.zorluk)
	for y: Yapi in koy.yapilar.duplicate():
		if y.islev == "813":
			koy._kaldir(y)
	if b.kip == "yeti":
		ust.haber("Kapı açıldı, Yeti uyandı!", 5.0)
		return
	var no := 538 if b.kip == "golem" else 566
	var yer: Vector2i = ANKA[b.kip]
	for i in 2 if z == 3 else 1:
		var p: Birlik = koy.birlik_koy(no, yer + Vector2i(3 * i, 0), 1)
		if b.kip == "solucan": # IARockdriller/<kurucu>
			p.en_can = 25000
			p.aralik = 20
			p.saldiri = 22
			p.hiz = 0.0
			p.gorus = p.menzil
			_guclendir(p, 0.8 if z == 1 else 2.0)
		else:
			_guclendir(p, 1.0 if z == 1 else 2.0)
			p.gorus = 30
		patronlar.append(p)
	_evre = 1
	_evre_suresi = 15.0
	koy.merkez = koy.yer(yer.x, yer.y)
	ust.haber("Golem uyandı!" if b.kip == "golem" else "Kaya Delen uyandı!", 5.0)


# --- patronların hareketi

func _process(delta: float) -> void:
	if koy == null or bitti:
		return
	sure += delta
	match b.kip:
		"solucan":
			if not patronlar.is_empty():
				_solucan(delta)
		"ejder":
			_ejder(delta)
		"ejder2":
			_saldiran -= delta
			_yavrular(delta)


## IARockdriller: 15 saniyede bir yer altına girip gezer ve yavru çıkarır; 300 saniye sonra öfkelenir.
func _solucan(delta: float) -> void:
	_ofke += delta
	_evre_suresi -= delta
	if _evre_suresi <= 0.0:
		_evre_suresi = 15.0
		_evre = 3 - _evre
		for p in patronlar:
			p.hedef = null
			p.birak()
			p.yol = []
			p.davranis = Savas.SALDIRGAN if _evre == 1 else 2
			p.hiz = 0.0 if _evre == 1 else 360.0
			p.zorla = _evre == 2
			if _evre == 2:
				var y: Birlik = koy.birlik_koy(567, p.kare, 1)
				if y:
					y.cagrilan = true
					y.saldiri = 100
					y.hiz = 60.0
					y.gorus = 20
	for p in patronlar:
		if _evre == 2 and p.yol.is_empty():
			p.git(Vector2i(randi_range(40, 59), randi_range(40, 59)))
			p.zorla = true
		if _ofke > 300.0:
			p.aralik = 5
			p.saldiri = 100


## QuestBossDragon: yumurta kırılınca giriş kapanır (cerrarEntrada), anne iner; IADragon: 20 sn dövüş, ateş geçişi, yavrular.
func _ejder(delta: float) -> void:
	_evre_suresi -= delta
	_alevleri_isle(delta)
	if _evre == 1 and _evre_suresi <= 0.0:
		_evre_suresi = 0.5
		if _tas_y >= 20:
			koy.yapi_koy(946, Vector2i(61, _tas_y), 2)
			_tas_y -= 1 if _tas_y % 2 == 0 else 2
			return
		var z := int(b.zorluk) - 1
		var p: Birlik = koy.birlik_koy(657, Vector2i(49, 26), 1)
		p.en_can = [12000, 20000, 30000][z]
		p.can = p.en_can
		p.saldiri = [35, 40, 47][z]
		p.hiz = 30.0 * [10, 13, 20][z]
		p.gorus = 40
		p.ucar = true
		patronlar.append(p)
		koy.merkez = p.position
		_evre = 2
		_evre_suresi = 20.0
	if patronlar.is_empty():
		return
	var e := patronlar[0]
	if _evre == 2 and _evre_suresi <= 0.0:
		_evre = 3
		_sayac = int(b.zorluk)
		e.hedef = null
		e.yol = []
		e.git(Vector2i([42, 47, 52, 57].pick_random(), 20 if e.kare.y < 40 else 59))
		e.zorla = true
	elif _evre == 3 and e.yol.is_empty(): # bombardımanın başına geldi
		_evre = 4
		e.git(Vector2i(e.kare.x, 59 if e.kare.y < 40 else 20))
		e.zorla = true
	elif _evre == 4:
		_yak_yere(e.kare)
		if e.yol.is_empty():
			_sayac -= 1
			if _sayac > 0:
				_evre = 3
				e.git(Vector2i([42, 47, 52, 57].pick_random(), e.kare.y))
				e.zorla = true
			else:
				_evre = 5
				_sayac = 2 * int(b.zorluk)
				_evre_suresi = 0.5
				e.zorla = false
				e.sersem = true
	elif _evre == 5 and _evre_suresi <= 0.0:
		_evre_suresi = 0.5
		_sayac -= 1
		_yavru_cikar(638, e.kare, 2)
		if _sayac <= 0:
			_evre = 2
			_evre_suresi = 20.0
			e.sersem = false


func _yavru_cikar(no: int, k: Vector2i, uzak: int) -> void:
	var y: Birlik = koy.birlik_koy(no, k + Vector2i(randi_range(-2, 2), randi_range(-2, 2)) * uzak, 1)
	if y:
		y.cagrilan = true
		y.gorus = 30


## Ateş izi: ejderin geçtiği karenin iki yanı on saniye yanar.
func _yak_yere(k: Vector2i) -> void:
	if float(_ates.get(k, 0.0)) > sure + 9.0:
		return
	for x in range(-2, 3):
		for y in range(-2, 3):
			_ates[k + Vector2i(x, y)] = sure + 10.0
	if k.y % 2 == 0:
		for x in [-2, 0, 2]:
			var c: Cizim = koy.cizimler.get("FireMC")
			if c:
				var f := Figur.new()
				f.kur(c, 1)
				f.position = koy.yer(k.x + x, k.y)
				koy.dunya.add_child(f)
				_alevler.append([f, sure + 10.0])


func _alevleri_isle(delta: float) -> void:
	for a: Array in _alevler.duplicate():
		if sure > a[1]:
			_alevler.erase(a)
			a[0].queue_free()
		else:
			a[0].adimla(koy.zaman)
	_yakma += delta
	if _yakma < 1.0 or _ates.is_empty() or patronlar.is_empty():
		return
	_yakma = 0.0
	for f: Figur in koy.savas.bizim.duplicate():
		if f is Birlik and not f.oldu and float(_ates.get((f as Birlik).kare, 0.0)) > sure:
			koy.savas.vur(patronlar[0], f)


## QuestBossDragon2: iki altın ejderha ölünce kayalar açılır; her yumurta ölümcül ejderhayı yaralar.
func _ejder2_oldu(h: Figur) -> void:
	if patronlar.has(h):
		patronlar.erase(h)
		if patronlar.size() == 1 and patronlar[0].yenilmez:
			for y: Yapi in koy.yapilar.duplicate():
				if y.no == 945 and y.ty == 43:
					koy._kaldir(y)
			ust.haber("Yol açıldı, yumurtaları kır!", 5.0)
	elif h.no == YUMURTA:
		_yumurta -= 1
		for p in patronlar:
			if p.yenilmez:
				p.can = maxi(1, p.can - (30000 / 8 - 100))
				p.vuruldu(koy)
				if _yumurta == 0:
					p.yenilmez = false
					koy.savas.oldur(p, null)
					patronlar.erase(p)
					bitir(true)
	elif h.no == 725:
		_yavru -= 1


## DeadlyDragonBossDelegate: yumurtaya vurana döner (20 sn'de bir); savaşırken en çok üç kara yavru çıkarır.
func _yavrular(delta: float) -> void:
	for p in patronlar:
		if not p.yenilmez or p.oldu:
			continue
		if p.hedef == null and _saldiran <= 0.0:
			for y: Yapi in koy.yapilar:
				if y.no == YUMURTA and y.can < y.en_can and not y.oldu:
					for f: Figur in koy.savas.bizim:
						if f is Birlik and not f.oldu and is_instance_valid(f.hedef) and f.hedef == y:
							koy.savas.saldir(p, f)
							_saldiran = 20.0
							break
		if p.hedef:
			_evre_suresi -= delta
			if _evre_suresi <= 0.0 and _yavru < 3:
				_evre_suresi = 5.0
				_yavru += 1
				_yavru_cikar(725, p.kare, 2)


# --- sonuç

## Quest$/recoverUnits: ölenlerin yüzde 60'ı (patronlarda 70'i) iyileşir, kazara hangileri olduğu rastgele.
static func kayip(olenler: Dictionary, yuzde: int) -> Dictionary:
	var L := []
	for no: int in olenler:
		for i in int(olenler[no]):
			L.append(no)
	L.shuffle()
	var d := {}
	for no: int in L.slice(0, L.size() - ceili(L.size() * yuzde / 100.0)):
		d[no] = int(d.get(no, 0)) + 1
	return d


func bitir(kazanildi: bool, gonullu := false) -> void:
	if bitti:
		return
	bitti = true
	kazandi = kazanildi
	if kazanildi:
		altin += float(b.odul) / 2.0
	altin = minf(altin, float(b.odul))
	_say()
	await get_tree().create_timer(0.1 if gonullu else 3.0 if b.kip == "kahraman" and not kazanildi else BITIS_SURESI).timeout
	var s := {"map": 0, "resources": {"g": roundi(altin), "x": xp}, "units": [], "win": int(kazanildi), "duration": int(sure),
		"voluntary_end": int(gonullu), "quest_id": b.no, "difficulty": int(b.zorluk), "set_unlocked_index": int(b.sirali)}
	if kazanildi and not b.esya_odulu.is_empty():
		s["item_rewards"] = b.esya_odulu
	var L := [{"cmd": "end_quest", "args": [JSON.stringify(s)]}]
	if kazanildi and b.kip == "ocak" and b.ilk: # CollectGameManager/onQuestEnd
		L.append({"cmd": "collect_game_add_item", "args": [1, 0]})
	koy.sunucu.sessiz = false
	koy.sunucu.komutlar(L)
	koy.sunucu.sessiz = true
	koy.arayuz.pencere.ada_sonu({"baslik": "Zafer!" if kazanildi else "Geri çekildin" if gonullu else "Yenildin", "kazandi": kazanildi, "zorluk": int(b.zorluk),
		"ad": koy.veri.ad, "soz": b.bitis if kazanildi else "Ordunu topla, yeniden dene!", "altin": roundi(altin), "xp": xp,
		"kayip": kayip(olen, int(b.kurtarma)), "olen": olen.values().reduce(func(p: int, q: int) -> int: return p + q, 0), "sure": int(sure),
		"esya": b.esya_odulu if kazanildi else {}, "esya_adi": b.odul_adi})


func koye_don() -> void:
	while koy.sunucu._yolluyor:
		await get_tree().process_frame
	sefer = {}
	get_tree().reload_current_scene()
