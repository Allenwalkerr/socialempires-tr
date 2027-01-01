class_name Sunucu
extends Node
## Uygulamanın içindeki Python sunucusuyla konuşur. Adres ve oturum çerezi açılışta komut satırından gelir.

const ES_ZAMANLI := 6

var adres := "http://127.0.0.1:5050"
var cerez := ""
var _bekleyen: Array = []
var _acik := 0


func _init() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("sunucu="):
			adres = a.trim_prefix("sunucu=")
		elif a.begins_with("cerez="):
			cerez = a.trim_prefix("cerez=")


## GET ya da (veri boş değilse) POST; [durum, baytlar] döner. Aynı anda en çok ES_ZAMANLI istek açıktır.
func iste(yol: String, veri := "") -> Array:
	while _acik >= ES_ZAMANLI:
		await get_tree().process_frame
	_acik += 1
	var h := HTTPRequest.new()
	h.use_threads = true
	h.timeout = 60.0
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


func json(yol: String, veri := "") -> Variant:
	var y: Array = await iste(yol, veri)
	return JSON.parse_string((y[1] as PackedByteArray).get_string_from_utf8()) if y[0] == 200 else null
