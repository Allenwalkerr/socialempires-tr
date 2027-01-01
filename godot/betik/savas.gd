class_name Savas
extends Node
## Köydeki savaş. Kurallar istemcinin bayt kodundan: vuruş IsoUnit/updateAttack, hasar IsoFightingElement/calculateDamage ve
## recibirAtaque, hedef IsoEngine/getNearestTarget, davranış IA, saldıran topluluk CollectiveIA, kuşatmalar MapInitializer$.
## Oyun saniyede 30 karede işler; burada da her şey o kareye göredir.

const KARE := 1.0 / 30.0
const KRITIK := 10.0 # PERCENT_CRIT
const KRITIK_KATI := 1.5
const OYNAMA := 8.0 # VARIANCE_DAMAGE
const ELEMENT_KATI := 1.35
const GORUS := 10 # Config.AGGRO_RANGE
const ISABET := 100.0 # Config.DIST_PIXELS_ARROW_DAMAGE
const KUSATMA := "81" # SUBCATFUNC_UNIT_SIEGE
const KONAK := "135"
const SALDIRGAN := 1
const KACAN := 3
const DK := 1800 # 60 * 1000 * 0.03 kare
const OLU_SURESI := 4.0 # TIMER_DEAD_DISAPPEAR
const TARAFSIZ := ["125", "126", "127", "128", "1111"] # ağaç, taş, altın, ada: PLAYER_NEUTRAL, kimse saldırmaz
const MEZARSIZ := ["74", "75", "88", "90"] # hayvanlar; köylüler de girmez (checkPutToGraveyard)

var koy: Node2D
var n := 0 # kare sayacı
var dusmanlar: Array[Figur] = []
var bizim: Array[Figur] = [] # saldırılabilen her şey
var topluluklar: Array[Dictionary] = []
var mermiler: Array[Mermi] = []
var kuleler: Array[Yapi] = []
var kanayan: Array[Figur] = []
var _pay := 0.0
var _uyari := -100000


# --- formüller (rastgele sayılar dışarıdan verilir: sınanabilsin)

## calculateDamage: kritikte (güç + |oynama|) × 1,5; değilse güç + oynama. Savunma düşülür, en az 1.
static func hasar(guc: float, savunma: float, kritik: bool, oynama: float) -> int:
	var h := (guc + absf(oynama)) * KRITIK_KATI if kritik else guc + oynama
	return maxi(1, roundi(h - savunma))


## recibirAtaque @537-700: yalnız birlikler arasında. Kuşatma aracı birliğe yarım vurur, kendisi 1,25 kat yer.
static func kusatma_payi(guc: float, vuran_kusatma: bool, yiyen_kusatma: bool) -> float:
	if vuran_kusatma:
		guc = ceilf(guc / 2.0)
	if yiyen_kusatma:
		guc = ceilf(guc * 1.25)
	return guc


## IsoEngine/distance: kapladıkları karelerin en yakın ikisi arasındaki uzun eksen.
static func uzaklik(a: Rect2i, b: Rect2i) -> int:
	return maxi(0, maxi(maxi(a.position.x - b.end.x, b.position.x - a.end.x), maxi(a.position.y - b.end.y, b.position.y - a.end.y)) + 1)


## IsoEngine/getElementScore; kare uzaklığı yerine gelen u2 uzaklığın karesidir. Değersiz yapı -1: kendiliğinden hedef olmaz.
static func puan(u2: int, birlik: bool, islev: String, uretir: bool, saldiri: int) -> int:
	var p := 1000 - u2 - (0 if saldiri > 0 else GORUS)
	if birlik:
		return p + 150
	if islev == KONAK:
		return p + 100
	if uretir:
		return p + 75
	return p + 50 if saldiri > 0 else -1


# --- döngü

func kur(k: Node2D) -> void:
	koy = k
	for f: Figur in koy.figurler:
		kat(f)


## Haritaya giren her figür (yeni asker, yeni yapı) savaşa da girer.
func kat(f: Figur) -> void:
	if f.en_can <= 0 or f.taraf == 2 or TARAFSIZ.has(f.islev):
		return
	(dusmanlar if f.taraf == 1 else bizim).append(f)
	if f is Yapi and f.mermi != null:
		kuleler.append(f)


func cikar(f: Figur) -> void:
	(dusmanlar if f.taraf == 1 else bizim).erase(f)
	if f is Yapi:
		kuleler.erase(f)


func ilerle(delta: float) -> void:
	for m: Mermi in mermiler.duplicate():
		if not m.git(delta):
			mermiler.erase(m)
			_isabet(m)
			m.queue_free()
	_pay = minf(_pay + delta, 4.0 * KARE)
	while _pay >= KARE:
		_pay -= KARE
		n += 1
		_kare()


func _kare() -> void:
	for f: Variant in kanayan.duplicate():
		if not is_instance_valid(f):
			kanayan.erase(f)
			continue
		f.kan_karesi += 1
		if not f.kan_ak(f.kan_karesi):
			f.kan_karesi = 0
			kanayan.erase(f)
	for t: Dictionary in topluluklar:
		_topluluk(t)
	for L: Array in [dusmanlar, bizim]:
		if L == bizim and dusmanlar.is_empty():
			break
		for f: Figur in L.duplicate():
			if not f is Birlik or f.oldu or f.sersem or f == koy.tasinan:
				continue
			var b := f as Birlik
			if (n + b.sapma * 12) % 61 == 0: # istemcide hepsi aynı karede; yükü yaymak için beşe bölündü
				_dusun(b)
			if b.hedef and (n + b.sapma) % 5 == 0:
				_vurus(b)
	for y: Yapi in kuleler:
		if y.aralik > 0 and n % y.aralik == 0 and not y.oldu:
			_kule(y)


## IA/Update
func _dusun(b: Birlik) -> void:
	if b.hedef or b.zorla or b.davranis != SALDIRGAN:
		return
	var h := en_yakin(b, b.gorus)
	if h:
		saldir(b, h)


## IsoEngine/getNearestTarget: menzildekilerin en yüksek puanlısı.
func en_yakin(f: Figur, menzil: int, yalniz := 0) -> Figur: # yalniz 1: birlik, 2: yapı
	var en: Figur = null
	var en_puan := -1
	var k := f.merkez_kare()
	for h: Figur in (bizim if f.taraf == 1 else dusmanlar):
		if h.oldu or (yalniz == 1 and not h is Birlik) or (yalniz == 2 and not h is Yapi):
			continue
		var u2 := (h.merkez_kare() - k).length_squared()
		if u2 > menzil * menzil:
			continue
		var p := puan(u2, h is Birlik, h.islev, h.uretir, h.saldiri)
		if p > en_puan:
			en = h
			en_puan = p
	return en


## IsoUnit/IA_Attack
func saldir(b: Birlik, h: Figur) -> bool:
	if b.oldu or h.oldu or h.taraf == b.taraf:
		return false
	b.hedef = h
	b.birak()
	b.zorla = false
	b.girecek = null
	b.son_emir = n
	if uzaklik(b.alan(), h.alan()) <= b.menzil:
		return true
	if not b.yaklas(h):
		b.hedef = null
		if b.taraf == 1: # surla çevriliyse önündeki yapıyı kırar (CollectiveIA/groupAttackNearestBuilding)
			var s := _engel(b, h)
			if s and s != h and b.yaklas(s):
				b.hedef = s
				return true
		return false
	return true


func _engel(b: Birlik, h: Figur) -> Figur:
	var g: AStarGrid2D = koy.izgara
	var yol := g.get_id_path(b.kare, h.merkez_kare(), true) # hedefe varamayan en yakın yol
	if yol.is_empty():
		return null
	var son: Vector2i = yol[-1]
	var en: Figur = null
	for y: Yapi in koy.yapilar:
		if not y.oldu and y.en_can > 0 and y.taraf == 0:
			if en == null or uzaklik(y.alan(), Rect2i(son, Vector2i.ONE)) < uzaklik(en.alan(), Rect2i(son, Vector2i.ONE)):
				en = y
	return en


## IsoUnit/updateAttack
func _vurus(b: Birlik) -> void:
	var h := b.hedef
	if not is_instance_valid(h) or h.oldu:
		b.hedef = null
		_dusun(b)
		return
	if uzaklik(b.alan(), h.alan()) <= b.menzil and (b.yol.is_empty() or b.menzil >= 2):
		if b.yol.is_empty():
			b.bak_yone(h.merkez_kare() - b.kare)
		if b.aralik > 0 and (n + b.sapma) % b.aralik == 0:
			if b.mermi != null:
				_at(b, h)
			else:
				vur(b, h)
	elif n - b.son_emir >= 9 and (b.yol.is_empty() or (h is Birlik and not (h as Birlik).yol.is_empty())): # TIMER_REPOSITION 300 ms
		saldir(b, h)


## IsoBuilding/Update @118-599
func _kule(y: Yapi) -> void:
	if y.hedef and (not is_instance_valid(y.hedef) or y.hedef.oldu or uzaklik(y.alan(), y.hedef.alan()) * 2 > y.menzil):
		y.hedef = null
	if y.hedef == null:
		y.hedef = en_yakin(y, y.menzil)
	if y.hedef:
		_at(y, y.hedef)


func _at(f: Figur, h: Figur) -> void:
	var c: Cizim = koy.mermi_cizimi(f.mermi[0])
	if c == null: # çizimi henüz gelmedi: vuruş kaybolmaz
		vur(f, h)
		return
	var m := Mermi.new()
	m.basla(c, f, h)
	mermiler.append(m)
	koy.dunya.add_child(m)


func _isabet(m: Mermi) -> void:
	if is_instance_valid(m.hedef) and not m.hedef.oldu and is_instance_valid(m.atan) and m.position.distance_to(m.hedef.govde()) <= ISABET:
		vur(m.atan, m.hedef)


## recibirAtaque
func vur(f: Figur, h: Figur) -> void:
	var g := float(f.saldiri)
	if f.ustun != "" and f.ustun == h.islev:
		g *= ELEMENT_KATI
	if f is Birlik and h is Birlik:
		g = kusatma_payi(g, f.islev == KUSATMA, h.islev == KUSATMA)
	if h.yenilmez:
		return
	var kritik := randf() * 100.0 < KRITIK
	h.can = maxi(0, h.can - hasar(g, h.savunma, kritik, randf() * OYNAMA - OYNAMA / 2.0))
	h.vuruldu(koy)
	if h.can <= 0:
		oldur(h, f)
		return
	if h.taraf == 0 and n - _uyari > DK / 2.0:
		_uyari = n
		koy.saldiri_var(h)
	if h is Birlik:
		_saldirildi(h, f)
	for d: Figur in (dusmanlar if h.taraf == 1 else bizim): # CallForHelp: üç kare çevresindeki birlikler yardıma gelir
		if d is Birlik and d != h and not d.oldu and (d as Birlik).davranis == SALDIRGAN and d.hedef == null and not (d as Birlik).zorla \
				and uzaklik(d.alan(), h.alan()) <= 3:
			saldir(d, f)


## IA/BeingAttacked
func _saldirildi(b: Birlik, f: Figur) -> void:
	if b.zorla:
		return
	if b.davranis == SALDIRGAN:
		if b.hedef == null or not is_instance_valid(b.hedef) or b.hedef.saldiri == 0 \
				or uzaklik(b.alan(), f.alan()) * 2 < uzaklik(b.alan(), b.hedef.alan()):
			saldir(b, f)
	elif b.davranis == KACAN and b.yol.is_empty(): # haritanın ortasına doğru beş kare kaçar
		var y := Vector2(50 - b.kare.x, 50 - b.kare.y).normalized() * 5.0
		var k: Vector2i = koy.yakin_bos(b.kare + Vector2i(y.round()))
		if k.x >= 0 and b.git(k):
			b.zorla = true


## IsoFightingElement/kill
func oldur(h: Figur, _f: Figur) -> void:
	h.oldu = true
	h.can = 0
	h.hedef = null
	var kasaba := int(koy.veri.kasaba)
	for t: Dictionary in topluluklar:
		if h.taraf == 0:
			if t.uyeler.any(func(b: Variant) -> bool: return is_instance_valid(b) and b.hedef == h):
				t["yikilan" if h is Yapi else "olen"] += 1
	if koy.ada:
		koy.ada.oldu(h)
	if h is Yapi:
		if h.taraf == 0: # kendi yapın kendi köyünde kayıttan silinmez (@1187-1272: NORMAL kip); içindekiler çıkar
			while not (h as Yapi).icinde.is_empty():
				var once: int = (h as Yapi).icinde.size()
				koy.disari_cikar(h, 0)
				if (h as Yapi).icinde.size() == once:
					break
			return
		koy.sunucu.komut("kill", [h.tx, h.ty, h.no, kasaba, "b"])
		koy._kaldir(h)
		return
	var b := h as Birlik
	cikar(b)
	koy.birlik_oldu(b)
	if b.taraf == 1:
		koy.sunucu.komut("kill", [b.tx, b.ty, b.no, kasaba, "u"])
	else:
		var mezar := 0 if MEZARSIZ.has(b.islev) or b.no in [500, 501] else 1
		koy.sunucu.komut("sell", [b.tx, b.ty, b.no, kasaba, 1, "KILL", mezar])
	b.ol()
	await get_tree().create_timer(OLU_SURESI).timeout
	if is_instance_valid(b):
		koy._kaldir(b)


# --- köye saldıranlar (MapInitializer$/attacksInit)

func saldirilari_baslat() -> void:
	var s := int(koy.veri.seviye)
	var insan: bool = koy.veri.savas.irk == "h"
	if s >= 35 and randf() < 0.1:
		await _ordu()
	if s >= 30 and randf() < 0.1:
		await _dev_akini(insan)
	if s >= 25 and randf() < 0.1:
		await kusat(insan)
	for x: Array in [[10, 7], [15, 14], [20, 21]]:
		if s >= x[0]:
			await akin(x[1])


func _yeni(tur: String, x: int, y: int, bekleme: float) -> Dictionary:
	var a := 1 if int(koy.veri.seviye) <= 5 else 2 if int(koy.veri.seviye) <= 10 else 3 if int(koy.veri.seviye) <= 15 else 4
	var sureler: Dictionary = {"akin": [bekleme * DK, INF], "kusatma": [bekleme * DK, 150, 450, 2 * DK], "dev": [bekleme * DK, 300],
		"ordu": [bekleme * DK, 150, 300]}
	var t := {"tur": tur, "x": x, "y": y, "adim": 0, "son": n, "sure": sureler[tur], "uyeler": [], "silah": [], "g1": [], "g2": [],
		"yikilan": 0, "olen": 0, "kota": a}
	topluluklar.append(t)
	return t


func _dusman(t: Dictionary, no: int, x: int, y: int, gruplar := [], taraf := 1) -> void:
	var b: Birlik = koy.dusman_koy(no, Vector2i(x, y), taraf)
	if b == null:
		return
	b.cikis = Vector2i(t.x, t.y)
	t.uyeler.append(b)
	for g: String in gruplar:
		t[g].append(b)


## spawnRemainingMenaces: haritanın bir kenarında toplanır, dakikası gelince iner.
func akin(dakika: float) -> void:
	var s := int(koy.veri.seviye)
	var adet := maxi(1, ceili(s / (4.0 if koy.veri.savas.irk == "h" else 2.0)))
	var r := randi() % 100
	var k: Vector2i = [Vector2i(0, r), Vector2i(99, r), Vector2i(r, 0), Vector2i(r, 99)].pick_random()
	await koy.cizimleri_getir(koy.veri.savas.dusman)
	var t := _yeni("akin", k.x, k.y, dakika)
	var L: Array = koy.veri.savas.dusman
	for i in adet:
		_dusman(t, int(L[roundi(randf() * (L.size() - 1))]), k.x, k.y)


## siegeTown, siegeTrollTown
func kusat(insan: bool) -> void:
	var yakin := [510] if insan else [525, 526, 527, 528, 529, 530, 531, 547, 600]
	var uzak := [517] if insan else [598, 589]
	var silah := [520] if insan else [585, 586, 587, 588]
	await koy.cizimleri_getir(yakin + uzak + silah + [513 if insan else 601])
	var t := _yeni("kusatma", 47, 96, 1.0)
	for i in 11:
		if i != 5:
			_dusman(t, yakin.pick_random(), 47 + i, 96, ["g1"] if i < 5 else ["g2"])
			_dusman(t, uzak.pick_random(), 47 + i, 97, ["g1"] if i < 5 else ["g2"])
	for i in 5:
		_dusman(t, silah.pick_random(), 50 + i, 99, ["silah"])
	_dusman(t, 513 if insan else 601, 52, 94)


## assaultTownStampede
func _dev_akini(insan: bool) -> void:
	await koy.cizimleri_getir([601, 597] if insan else [603, 541])
	var t := _yeni("dev", 47, 96, 1.0)
	for i in 6:
		_dusman(t, 601 if insan else 603, 47 + i % 3 + i / 3, 96 + i / 3, ["g1"] if i < 3 else ["g2"])
	_dusman(t, 597 if insan else 541, 49, 93)


## siegeTownArmy: batı kenarından 10 kuşatma aracı, iki sıra asker
func _ordu() -> void:
	var silah := [585, 586] if koy.veri.savas.irk == "h" else [521, 520]
	await koy.cizimleri_getir(silah + koy.veri.savas.dusman)
	var t := _yeni("ordu", 5, 41, 1.0)
	for s in 3:
		for i in 11:
			if i != 5:
				_dusman(t, silah.pick_random() if s == 0 else int(koy.veri.savas.dusman.pick_random()), 5 - s, 41 + i, ["silah"] if i < 5 else ["g1"])


## CollectiveIA/update
func _topluluk(t: Dictionary) -> void:
	if t.adim < t.sure.size() and n >= t.son + t.sure[t.adim]:
		t.adim += 1
		t.son = n
		_adim(t)
	elif t.tur == "akin" and t.adim == 1 and n % 30 == 0:
		_akina_hedef(t)


func _sag(L: Array) -> Array:
	return L.filter(func(b: Variant) -> bool: return is_instance_valid(b) and not b.oldu)


func _adim(t: Dictionary) -> void:
	if (t.tur == "akin" and t.adim == 2) or (t.tur == "kusatma" and t.adim == 4): # geri çekilme
		_soyle(t, "geri")
		for b: Birlik in _sag(t.uyeler):
			b.hedef = null
			b.zorla = b.git(koy.yakin_bos(b.cikis))
			b.cekildi = true
		return
	match t.tur:
		"akin":
			_akina_hedef(t)
		"kusatma":
			_soyle(t, str(t.adim))
			_hepsi(_sag(t.silah) if t.adim == 1 else _sag(t.silah) + _sag(t.g1) if t.adim == 2 else _sag(t.g2), 2 if t.adim == 1 else 0)
		"dev":
			_soyle(t, "dev")
			_hepsi(_sag(t["g%d" % t.adim]), 1)
		"ordu":
			if t.adim < 3:
				_hepsi(_sag(t[["silah", "g1"][t.adim - 1]]), 0)


func _hepsi(L: Array, yalniz: int) -> void:
	for b: Birlik in L:
		var h := en_yakin(b, 100, yalniz)
		if h:
			saldir(b, h)


## obtenirNouTargetBanditsAssault: yarı yarıya yapı ya da birlik; kota dolunca döner.
func _akina_hedef(t: Dictionary) -> void:
	if t.yikilan >= t.kota and t.olen >= t.kota:
		t.adim = 2
		t.sure = [0, 0]
		_adim(t)
		return
	for b: Birlik in _sag(t.uyeler):
		if b.hedef:
			continue
		var tur := 2 if randf() < 0.5 else 1
		if t.yikilan >= t.kota:
			tur = 1
		elif t.olen >= t.kota:
			tur = 2
		var h := en_yakin(b, 100, tur)
		if h:
			saldir(b, h)


func _soyle(t: Dictionary, soz: String) -> void:
	if not _sag(t.uyeler).is_empty() and koy.veri.savas.soz.has(soz):
		koy.arayuz.bildir(koy.veri.savas.soz[soz], 4.0)
