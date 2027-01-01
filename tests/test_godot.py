"""Godot istemcisinin sunucu tarafı (docs/YOL_HARITASI_GODOT.md G1).

Beklenen değerlerin kaynağı istemcinin bayt kodudur (1.4.07): IsoElement/setGraphic @253-268, IsoElement/controlAnimation
@547-1424, Base/IsBeingBuilt; çizim biçimi için SWF belirtimi (tam sayılar elle hesaplandı).
"""

import struct
import unittest
import zlib
from unittest import mock

from oyun import cizim_boya, godot
from oyun.cizim import Cizim
from oyun.sunucu import app

TARLA = {"subcat_functional": "122", "activation": "60"}
CIFTLIK = {"subcat_functional": "123", "activation": "60"}
SIRADAN = {"subcat_functional": "1", "activation": "0"}


class IcKare(unittest.TestCase):
    def kare(self, esya, bina, sosyal=(), simdi=1000):
        return godot.ic_kare(esya, bina, set(sosyal), simdi)

    def test_siradan_yapi_birinci_karede_durur(self):
        self.assertEqual(self.kare([1, 5, 5, 0, 0], SIRADAN), 1)

    def test_isci_isteyen_yapi(self):
        """@609-652: IsBeingBuilt ise 2 (iskele), değilse 1. Yapım attrs.si dururken sürer; boş liste de sürüyor demektir."""
        self.assertEqual(self.kare([224, 5, 5, 0, 0, 0, [], {"si": [0]}], SIRADAN, [224]), 2)
        self.assertEqual(self.kare([224, 5, 5, 0, 0, 0, [], {"si": []}], SIRADAN, [224]), 2)
        self.assertEqual(self.kare([224, 5, 5, 0, 0, 0, [], {}], SIRADAN, [224]), 1)
        self.assertEqual(self.kare([224, 5, 5, 0, 0, 0, [], {"si": [0]}], SIRADAN), 1)

    def test_tarla(self):
        """Boşsa 1; çalışan varsa 2'den ya da 22'den oynar; ürün hazırsa 44 (erkek) ya da 45'te durur."""
        self.assertEqual(self.kare([200, 5, 5, 0, 999, 0, []], TARLA), 1)
        self.assertEqual(self.kare([200, 5, 5, 0, 999, 0, [500]], TARLA), -2)
        self.assertEqual(self.kare([200, 5, 5, 0, 999, 0, [501]], TARLA), -22)
        self.assertEqual(self.kare([200, 5, 5, 0, 0, 0, [580]], TARLA), 44)
        self.assertEqual(self.kare([200, 5, 5, 0, 0, 0, [501]], TARLA), 45)

    def test_ciftlik_icindeki_kadar_ilerler(self):
        self.assertEqual(self.kare([11, 5, 5, 0, 0, 0, [1, 1, 1]], CIFTLIK), 4)
        self.assertEqual(self.kare([11, 5, 5, 0, 0, 0, []], CIFTLIK), 1)

    def test_sunak(self):
        self.assertEqual(self.kare([225, 5, 5, 0, 0, 0, [512]], SIRADAN), -2)


class Uclar(unittest.TestCase):
    def test_koy_oturumsuz_verilmez(self):
        self.assertEqual(app.test_client().get("/godot/koy").status_code, 401)

    def test_cizim_adi_denetlenir(self):
        c = app.test_client()
        with mock.patch.object(godot, "cizim_paketi", side_effect=AssertionError("ad denetlenmedi")):
            for ad in ("..%2f..%2fserver.json", "a.b.json", ".json", "castillo333.swf", "a%2fb.0.png", "a b.json"):
                self.assertEqual(c.get("/godot/cizim/" + ad).status_code, 404, ad)

    def test_koy_bilgisi(self):
        """Tanımsız eşya köyü bozmaz; tarla istemcideki gibi 20000 geriye alınır; zemin "skin" alanına göredir."""
        b = godot.koy_bilgisi({"playerInfo": {"name": "x"}, "maps": [{"skin": 2, "expansions": [13], "items": [
            [200, 50, 50, 0, 0], [999999, 1, 1, 0, 0], [224, 60, 60, 1, 0, 0, [], {}]]}]})
        self.assertEqual([e[:4] for e in b["esya"]], [[200, 50, 50, 0], [224, 60, 60, 1]])
        self.assertEqual(b["tanimsiz"], ["999999"])
        self.assertEqual(b["arazi"], "1002")
        self.assertEqual(b["tanim"]["1002"][0], "terrenohielo")
        self.assertEqual((b["tanim"]["200"][6], b["tanim"]["224"][6]), (-20000, 0))


class _Bit:
    def __init__(self):
        self.b = ""

    def u(self, v, n):
        self.b += format(v, "0%db" % n) if n else ""

    def s(self, v, n):
        self.u(v & ((1 << n) - 1), n)

    def al(self):
        b = self.b + "0" * (-len(self.b) % 8)
        return bytes(int(b[i:i + 8], 2) for i in range(0, len(b), 8))


def _kutu(x0, x1, y0, y1):
    b = _Bit()
    b.u(16, 5)
    for v in (x0, x1, y0, y1):
        b.s(v, 16)
    return b.al()


def _etiket(tur, veri):
    return struct.pack("<HI", tur << 6 | 63, len(veri)) + veri


def _kare_sekil(no, kenar, renk):
    """kenar piksellik düz renkli kare (DefineShape3)."""
    k = kenar * 20
    b = _Bit()
    b.u(1, 4)  # dolgu bitleri
    b.u(0, 4)
    b.u(0, 1)
    b.u(0b00010, 5)  # dolgu0
    b.u(1, 1)
    for dx, dy in ((k, 0), (0, k), (-k, 0), (0, -k)):
        b.u(0b11, 2)
        b.u(14, 4)
        b.u(1, 1)
        b.s(dx, 16)
        b.s(dy, 16)
    b.u(0, 6)
    return _etiket(32, struct.pack("<H", no) + _kutu(0, k, 0, k) + b"\x01\x00" + bytes(renk) + b"\x00" + b.al())


def _koy(no, derin, x, ekle=0):
    """PlaceObject2: x piksel sağa; ekle: yeşile eklenen değer."""
    m = _Bit()
    m.u(0, 1)
    m.u(0, 1)
    m.u(16, 5)
    m.s(x * 20, 16)
    m.s(0, 16)
    v = bytes([0b00001110 if ekle else 0b00000110]) + struct.pack("<HH", derin, no) + m.al()
    if ekle:
        r = _Bit()
        r.u(1, 1)
        r.u(0, 1)
        r.u(9, 4)
        for q in (0, ekle, 0, 0):
            r.s(q, 9)
        v += r.al()
    return _etiket(26, v)


def _swf():
    """Kök film (no 2, adı deneme) iki kare: kırmızı kare solda; sonra 10 piksel sağda ve yeşile 40 eklenmiş."""
    film = struct.pack("<HH", 2, 2) + _koy(1, 1, 0) + _etiket(1, b"") + _etiket(28, struct.pack("<H", 1)) + _koy(1, 1, 10, 40) \
        + _etiket(1, b"") + _etiket(0, b"")
    ad = struct.pack("<HH", 1, 2) + b"deneme\0"
    govde = _kutu(0, 2000, 0, 2000) + struct.pack("<HH", 24 << 8, 1) + _kare_sekil(1, 20, (255, 0, 0, 255)) \
        + _etiket(39, film) + _etiket(76, ad) + _etiket(1, b"") + _etiket(0, b"")
    return b"CWS\x0a" + struct.pack("<I", len(govde) + 8) + zlib.compress(govde)


class Paket(unittest.TestCase):
    def setUp(self):
        self.c = Cizim(_swf())
        self.bilgi, self.sayfalar = cizim_boya.paketle(self.c, "deneme", 2, {"deneme": {"1": -1}})

    def test_film_ve_kutu(self):
        self.assertEqual(self.bilgi["kok"], 2)
        self.assertEqual(self.bilgi["kutu"], [[0, 0, 20, 20], [10, 0, 30, 20]])
        self.assertEqual(self.bilgi["film"][2]["betik"], {"1": -1})

    def test_renk_ekleme_ayri_golge_ile(self):
        self.assertEqual(list(self.bilgi["golge"]), [1])
        sayfa, x, y, en, boy = self.bilgi["parca"][self.bilgi["golge"][1][0]][:5]
        self.assertEqual(self.sayfalar[sayfa].getpixel((x + en // 2, y + boy // 2)), (255, 255, 255, 0))

    def test_sekil_iki_kat_boyanir(self):
        sayfa, x, y, en, boy = self.bilgi["parca"][self.bilgi["sekil"][1][0]][:5]
        self.assertTrue(40 <= en <= 42 and 40 <= boy <= 42, (en, boy))
        self.assertEqual(self.sayfalar[sayfa].getpixel((x + 20, y + 20)), (255, 0, 0, 255))

    def test_dev_sekil_sayfaya_sigar(self):
        self.assertLessEqual(cizim_boya._olcek([0, 0, 8000, 100], 2) * 8000, cizim_boya.SAYFA)

    def test_kucuk_gosterilen_sekil_kucuk_boyanir(self):
        self.c.film[2]["kare"] = [[dict(y, m=[0.1, 0, 0, 0.1, 0, 0])] for k in self.c.film[2]["kare"] for y in k]
        b, _ = cizim_boya.paketle(self.c, "deneme", 2)
        self.assertLess(b["parca"][0][3], 8)


if __name__ == "__main__":
    unittest.main()
