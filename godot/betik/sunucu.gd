class_name Sunucu
extends Node
## Uygulamanın içindeki Python sunucusuyla konuşur. Adres ve oturum çerezi açılışta komut satırından gelir.

const ES_ZAMANLI := 6

var adres := "http://127.0.0.1:5050"
static var cerez := "" # adaya gidip gelince yenilenmiş çerez durur
var sessiz := false # adadayken: köyün hiçbir komutu gitmez
var _bekleyen: Array = []
var _paket_no := Time.get_ticks_usec() # sunucu aynı numaralı aynı paketi ikinci kez uygulamaz (komutlar.command)
var _yolluyor := false
var _acik := 0


func _init() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("sunucu="):
			adres = a.trim_prefix("sunucu=")
		elif a.begins_with("cerez=") and cerez == "":
			cerez = a.trim_prefix("cerez=")


## GET ya da (veri boş değilse) POST; [durum, baytlar] döner. Aynı anda en çok ES_ZAMANLI istek açıktır.
func iste(yol: String, veri := "") -> Array:
	while _acik >= ES_ZAMANLI:
		await get_tree().process_frame
	_acik += 1
	var h := HTTPRequest.new()
	h.use_threads = true
	h.timeout = 900.0 if yol.begins_with("/godot/cizim/") else 60.0 # çizim ilk istekte çevrilir, yavaş cihazda uzun sürebilir
	add_child(h)
	var b := PackedStringArray(["Cookie: " + cerez])
	if veri != "":
		b.append("Content-Type: application/json")
	var sonuc := [0, PackedByteArray()]
	if h.request(adres + yol, b, HTTPClient.METHOD_POST if veri != "" else HTTPClient.METHOD_GET, veri) == OK:
		var y: Array = await h.request_completed
		if y[0] == HTTPRequest.RESULT_SUCCESS:
			sonuc = [y[1], y[3]]
			for s: String in y[2]:
				if s.to_lower().begins_with("set-cookie: session="):
					cerez = s.substr(12).get_slice(";", 0)
	h.queue_free()
	_acik -= 1
	return sonuc


signal uygulandi(yanit: Dictionary)
signal ulasilamadi


## Komutları sırayla yollar; yanıt gelmezse aynı paket yeniden denenir, hiçbir işlem kaybolmaz ve iki kez yapılmaz.
func komut(ad: String, degerler: Array) -> void:
	komutlar([{"cmd": ad, "args": degerler}])


## Hepsi aynı pakette gider: biri uygulanıp öteki uygulanmamış olmaz.
func komutlar(yeni: Array) -> void:
	if sessiz:
		return
	_bekleyen.append_array(yeni)
	if _yolluyor:
		return
	_yolluyor = true
	while not _bekleyen.is_empty():
		var giden := _bekleyen.duplicate()
		_paket_no += 1
		while true:
			var y: Variant = await json("/godot/komut", JSON.stringify({"first_number": _paket_no, "commands": giden}))
			if y != null:
				_bekleyen = _bekleyen.slice(giden.size())
				if _bekleyen.is_empty(): # arada yeni işlem yapıldıysa ekrandaki daha yenidir
					uygulandi.emit(y)
				break
			ulasilamadi.emit()
			await get_tree().create_timer(2.0).timeout
	_yolluyor = false


func json(yol: String, veri := "") -> Variant:
	var y: Array = await iste(yol, veri)
	return JSON.parse_string((y[1] as PackedByteArray).get_string_from_utf8()) if y[0] == 200 else null
