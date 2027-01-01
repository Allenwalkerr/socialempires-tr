extends SceneTree
## Savaş formülleri: beklenen değerler istemcinin bayt kodundan elle hesaplandı (docs/gorev/BULGULAR.json GOD-13).
## Çalıştırma: godot --headless --path godot -s res://sinama/formul.gd (tests/test_savas.py)

var hata := 0


func _esit(ad: String, olan: Variant, beklenen: Variant) -> void:
	if olan != beklenen:
		hata += 1
		print("YANLIS ", ad, ": ", olan, " beklenen ", beklenen)


func _initialize() -> void:
	_esit("düz vuruş", Savas.hasar(12, 1, false, 3.0), 14) # 12 + 3 - 1
	_esit("eksi oynama", Savas.hasar(12, 1, false, -4.0), 7)
	_esit("kritik eksi oynamada da artar", Savas.hasar(12, 1, true, -4.0), 23) # (12 + 4) * 1,5 - 1
	_esit("en az 1", Savas.hasar(2, 50, false, 0.0), 1)
	_esit("araç birliğe yarım", Savas.kusatma_payi(25, true, false), 13.0) # yukarı yuvarlanır
	_esit("araca 1,25 kat", Savas.kusatma_payi(25, false, true), 32.0)
	_esit("araç araca", Savas.kusatma_payi(25, true, true), 17.0) # önce 13, sonra ceil(16,25)
	_esit("yan yana", Savas.uzaklik(Rect2i(5, 5, 1, 1), Rect2i(6, 6, 1, 1)), 1)
	_esit("aynı kare", Savas.uzaklik(Rect2i(5, 5, 1, 1), Rect2i(5, 5, 1, 1)), 0)
	_esit("yapıya uzaklık en yakın karesine", Savas.uzaklik(Rect2i(0, 0, 1, 1), Rect2i(4, 2, 3, 3)), 4)
	_esit("birlik puanı", Savas.puan(4, true, "78", false, 10), 1146)
	_esit("vurmayan birlik on eksik", Savas.puan(4, true, "71", false, 0), 1136)
	_esit("konak", Savas.puan(4, false, "135", true, 0), 1086)
	_esit("üreten yapı", Savas.puan(4, false, "1", true, 5), 1071)
	_esit("kule", Savas.puan(4, false, "211", false, 5), 1046)
	_esit("sur kendiliğinden hedef değil", Savas.puan(4, false, "9", false, 0), -1)
	_esit("alev", [300, 299, 200, 101, 0].map(func(c: int) -> int: return Figur.alev(c, 300)), [0, 1, 2, 3, 4])
	print("TAMAM" if hata == 0 else "HATALI %d" % hata)
	quit(hata)
