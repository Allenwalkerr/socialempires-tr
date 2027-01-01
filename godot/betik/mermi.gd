class_name Mermi
extends Figur
## Havadaki ok, taş, ateş topu: oyunun kendi çizimi. Yol ParabolicProjectile'dan: hız kare başına piksel, tepesi eğri × adım × 4.

var atan: Figur
var _bas: Vector2
var _fark: Vector2
var _adim := 0.0
var _adimlar := 1.0
var _egri := 0.0


func basla(c: Cizim, f: Figur, h: Figur) -> void:
	kur(c, 0)
	atan = f
	hedef = h
	_bas = f.govde()
	var t: Array = f.mermi
	_fark = h.govde() + Vector2(randf() - 0.5, randf() - 0.5) * float(t[3]) - _bas
	_adimlar = maxf(1.0, _fark.length() / float(t[1]))
	_egri = _adimlar * 4.0 * float(t[2])
	_adim = -float(t[4]) # projectileDelay: fırlatma hareketi sürerken bekler
	z_index = 1
	visible = _adim >= 0.0
	_yere()


## false: vardı
func git(delta: float) -> bool:
	_adim += delta * HIZ
	visible = _adim >= 0.0
	if _adim >= _adimlar:
		position = _bas + _fark
		return false
	if visible:
		_yere()
		adimla(_adim / HIZ)
	return true


func _yere() -> void:
	var s := clampf(_adim / _adimlar, 0.0, 1.0)
	position = _bas + _fark * s - Vector2(0, sin(s * PI) * _egri)
	rotation = (_fark - Vector2(0, cos(s * PI) * PI * _egri)).angle() + PI / 2.0
