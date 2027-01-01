class_name AdaUstu
extends Tuval
## Adadayken üstteki çubuk: hedef, toplanan altın ve XP, geri çekilme düğmesi.

var ada: Ada
var cekil: Rect2
var _haber := ""
var _haber_sure := 0.0


func haber(metin: String, sure_ := 4.0) -> void:
	_haber = metin
	_haber_sure = sure_
	queue_redraw()


func _process(d: float) -> void:
	if _haber_sure > 0.0:
		_haber_sure -= d
		if _haber_sure <= 0.0:
			queue_redraw()


func _draw() -> void:
	var p: Vector4 = koy.arayuz.pay
	var ust := p.y + 8 * kat
	var t := Rect2(p.x + 12 * kat, ust, 380 * kat, 84 * kat)
	zemin("parcalar/gun_kapali", t, Vector4(40, 40, 40, 40), kat * 0.45)
	yaz(koy.veri.ad, Rect2(t.position + Vector2(20, 8) * kat, Vector2(340, 34) * kat), 25 * kat, KAHVE, HORIZONTAL_ALIGNMENT_LEFT)
	yaz(ada.sayac_sozu(), Rect2(t.position + Vector2(20, 42) * kat, Vector2(340, 32) * kat), 22 * kat, KIRMIZI, HORIZONTAL_ALIGNMENT_LEFT)
	var x := t.end.x + 12 * kat
	for s: Array in [["g", Arayuz.binlik(roundi(ada.altin))], ["seviye", Arayuz.binlik(ada.xp) + " XP"]]:
		var k := Rect2(x, ust + 6 * kat, 164 * kat, 48 * kat)
		zemin("parcalar/gun_kapali", k, Vector4(40, 40, 40, 40), kat * 0.32)
		sigdir(s[0], Rect2(k.position + Vector2(8, 5) * kat, Vector2(44, 38) * kat))
		yaz(s[1], Rect2(k.position + Vector2(56, 4) * kat, Vector2(98, 40) * kat), 22 * kat)
		x += 174 * kat
	cekil = Rect2(size.x - p.z - 212 * kat, size.y - p.w - 74 * kat, 200 * kat, 62 * kat)
	koy.arayuz.pencere.duzen._yesil(self, "cekil", "Geri çekil", cekil, false, true)
	if _haber_sure > 0.0:
		var h := Rect2(size.x / 2.0 - 340 * kat, ust + 104 * kat, 680 * kat, 62 * kat)
		zemin("parcalar/kurdele", h, Vector4(70, 10, 70, 10), kat * 0.9)
		yaz(_haber, h.grow_individual(-76 * kat, -8 * kat, -76 * kat, -10 * kat), 27 * kat, Color.WHITE)
