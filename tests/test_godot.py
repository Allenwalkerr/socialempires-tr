"""Godot istemcisinin sunucu tarafı (docs/YOL_HARITASI_GODOT.md G1).

Beklenen değerlerin kaynağı istemcinin bayt kodudur (1.4.07): IsoElement/setGraphic @253-268, IsoElement/controlAnimation
@547-1424, Base/IsBeingBuilt; çizim biçimi için SWF belirtimi (tam sayılar elle hesaplandı).
"""

import os
import struct
import tempfile
import unittest
import zlib
from unittest import mock

from PIL import Image

from ortak import KomutTesti

from oyun import cizim_boya, godot, komutlar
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

    def test_resim_adi_denetlenir(self):
        c = app.test_client()
        for ad in ("resim/yok.png", "resim/..%2fx.png", "kucuk/..%2f..%2fserver.jpg"):
            self.assertEqual(c.get("/godot/" + ad).status_code, 404, ad)
        self.assertEqual(c.get("/godot/dukkan").status_code, 401)

    def test_koy_bilgisi(self):
        """Tanımsız eşya köyü bozmaz; tarla istemcideki gibi 20000 geriye alınır; zemin "skin" alanına göredir."""
        b = godot.koy_bilgisi({"playerInfo": {"name": "x", "pid": "x"}, "maps": [{"skin": 2, "expansions": [13], "items": [
            [200, 50, 50, 0, 0], [999999, 1, 1, 0, 0], [224, 60, 60, 1, 0, 0, [], {}]]}]})
        self.assertEqual([e[:4] for e in b["esya"]], [[200, 50, 50, 0], [224, 60, 60, 1]])
        self.assertEqual(b["tanimsiz"], ["999999"])
        self.assertEqual(b["arazi"], "1002")
        self.assertEqual(b["tanim"]["1002"][0], "terrenohielo")
        self.assertEqual((b["tanim"]["200"][6], b["tanim"]["224"][6]), (-20000, 0))


class HazirOlma(unittest.TestCase):
    """IsoElement/canCollect: collected_at >= activation > 0. Kaynak kareleri: GameStatic/typeCostToFrame."""
    BINA = {"type": "b", "activation": "60", "subcat_functional": "1", "collect_type": "g"}

    def setUp(self):
        y = mock.patch("oyun.komutlar.zaman_olcegi", return_value=1)
        y.start()
        self.addCleanup(y.stop)

    def test_ureten_yapi(self):
        self.assertEqual(godot.hazir_olma([14, 1, 1, 0, 1000], self.BINA), 1060)

    def test_toplanmayanlar(self):
        """266 ve 352 dost pazarı, 389 Yuvarlak Masa (IsoElement/collect @140 döner); ağaç (125) işçiyle kesilir."""
        for no in (266, 352, 389):
            self.assertEqual(godot.hazir_olma([no, 1, 1, 0, 1000], self.BINA), 0, no)
        for degisen in ({"type": "u"}, {"activation": "0"}, {"subcat_functional": "125"}, {"collect_type": "none"}):
            self.assertEqual(godot.hazir_olma([14, 1, 1, 0, 1000], {**self.BINA, **degisen}), 0, degisen)

    def test_hasat_odunu(self):
        """Math.round(collect / 3) (IsoElement/collect @3438-3505): 40 -> 13, 5 -> 2; tarla değilse 0."""
        self.assertEqual(godot.hasat_odunu({"subcat_functional": "122", "collect": "40"}), 13)
        self.assertEqual(godot.hasat_odunu({"subcat_functional": "122", "collect": "5"}), 2)
        self.assertEqual(godot.hasat_odunu({"subcat_functional": "1", "collect": "40"}), 0)


class Mesgul(unittest.TestCase):
    """AbstractEpIsoElement/moveItem ve putItemInStorage: bTrainingUnit ya da fauxBar varken iş yapılmaz."""

    def test_egitim_ve_yapim(self):
        kuyruk = {"3": {"ts": 1, "amount": 2, "unit": 5}, "4": {"ts": 1, "amount": 0, "unit": 5}}
        for ozellik, beklenen in (({}, 0), ({"bq": 3}, 1), ({"bq": 4}, 0), ({"bq": 9}, 0), ({"si": []}, 2), ({"si": None}, 0)):
            self.assertEqual(godot.mesgul([14, 1, 1, 0, 1, 0, [], ozellik], kuyruk), beklenen, ozellik)
        self.assertEqual(godot.mesgul([14, 1, 1, 0], None), 0)


class Simgeler(unittest.TestCase):
    """Yapı menüsünün düğmeleri istemcinin kendi SWF'sindendir (EP_House_MC içindeki menuTools)."""

    def test_dugmeler_cizilir(self):
        if not os.environ.get("SE_ISTEMCI_SWF"):
            self.skipTest("SE_ISTEMCI_SWF yok")
        with open(os.environ["SE_ISTEMCI_SWF"], "rb") as d:
            c = Cizim(d.read())
        no = godot._icinden(c, "EP_House_MC", "menuTools", "btFlip")
        self.assertEqual(no, c.ad["BotonFlip_MC"])
        for k in (no, c.ad["BotonMove_MC"], godot._icinden(c, *godot.ARAYUZ["BotonDepo"])):
            self.assertEqual(len(c.film[k]["kare"]), 4)  # DefineButton2: duruş, üstünde, basılı, dokunma alanı
            self.assertTrue(c.film[k]["kare"][0])


    def test_pencere_zeminleri(self):
        """StoreMC'nin zemini 665x457'lik tek resimdir (şekil 980); köşesi opak, kartların dışı saydam kalır."""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(godot, "CIZIM_DIR", d):
            with Image.open(godot.arayuz_resmi("pencere")) as r:
                self.assertEqual((r.size, r.mode), ((665, 457), "RGBA"))
                self.assertEqual(r.getpixel((332, 228))[3], 255)
            for ad in godot.RESIMLER:
                self.assertTrue(os.path.getsize(godot.arayuz_resmi(ad)) > 200, ad)


class Komut(KomutTesti):
    """/godot/komut, command.php ile aynı işleyicilere gider; yanıt ekrandaki sayıların kaynağıdır."""

    def yolla(self, no, *komutlar, **secenek):
        with mock.patch.object(godot, "_oturumdaki_kayit", return_value=("test", self.kayit)):
            return app.test_client().post("/godot/komut", **(secenek or {"json": {"first_number": no, "commands": [
                {"cmd": c, "args": a} for c, *a in komutlar]}}))

    def test_depo_sayisi(self):
        """Köy ekranındaki kırmızı sayı: depodaki eşyaların toplamı (privateState.gifts, sıra = eşya no); depoya kaldırınca artar."""
        self.kayit["privateState"]["gifts"] = [0, 2, 0, 3]
        self.assertEqual(godot.koy_bilgisi(self.kayit)["depo"], 5)

    def test_hasat(self):
        """Tarla (200): 40 yiyecek, Math.round(40 / 3) = 13 odun gider; süre baştan başlar."""
        self.harita["items"].append([200, 50, 50, 0, 1, 0, []])
        once = self.harita["food"]
        y = self.yolla(1, ["collect_new", 50, 50, 0, 200, 0, 1, 0]).get_json()
        self.assertEqual((y["kaynak"]["f"], y["kaynak"]["w"]), (once + 40, 1000 - 13))
        tarla = next(e for e in y["esya"] if e[0] == 200)
        self.assertGreater(tarla[5], y["simdi"])

    def test_ayni_paket_iki_kez_uygulanmaz(self):
        komutlar._SON_PAKET.clear()
        self.harita["items"].append([200, 50, 50, 0, 1, 0, []])
        for _ in range(2):
            y = self.yolla(7, ["collect_new", 50, 50, 0, 200, 0, 1, 0]).get_json()
        self.assertEqual(y["kaynak"]["w"], 1000 - 13)

    def test_tasi_cevir_depola(self):
        """Komut sıraları: Base/mouseUsed @1983 (move), IsoElement/changeDirection @83 (orient), Base/storeItem @267 (store_item)."""
        self.harita["items"].append([129, 50, 50, 0, 1, 0, []])
        y = self.yolla(11, ["orient", 50, 50, 1, 0], ["move", 50, 50, 129, 60, 61, 1, 0, "mouseUsed"]).get_json()
        self.assertEqual([e[:4] for e in y["esya"] if e[0] == 129], [[129, 60, 61, 1]])
        y = self.yolla(12, ["store_item", 60, 61, 0, 129]).get_json()
        self.assertEqual([e for e in y["esya"] if e[0] == 129], [])
        self.assertEqual(self.ps["gifts"][129], 1)

    def test_yukselt(self):
        """Ev I (1) -> Ev II (2): bedel yeni binanın tam bedeli, eskiden iade; yanıt yeni binanın tanımını da taşır."""
        binalar = {i["id"]: i for i in godot.get_client_game_config("tr")["items"]}
        g = godot.yukseltme(binalar["1"], binalar)
        yeni = binalar["2"]
        self.assertEqual(g, [2, int(yeni["cost"]), yeni["cost_type"], int(yeni["min_level"]), "b"])
        self.assertIsNone(godot.yukseltme({**binalar["1"], "upgrades_to": "0"}, binalar))
        self.assertIsNone(godot.yukseltme({**binalar["1"], "type": "u"}, binalar))
        y = self.yolla(13, ["sell", 10, 10, 1, 0, 0, "UPGR"], ["buy", 2, 10, 10, 1, 0, 0, 1, "b"]).get_json()
        self.assertEqual(y["kaynak"][yeni["cost_type"]], 1000 + int(binalar["1"]["cost"]) // 20 - g[1])
        self.assertIn([2, 10, 10, 1], [e[:4] for e in y["esya"]])
        self.assertEqual(y["tanim"]["2"][0], yeni["img_name"])

    def test_form_ile_ve_bozuk_paket_reddedilir(self):
        """Başka bir sayfa form ile komut yollayamaz: yalnızca application/json okunur."""
        self.assertEqual(self.yolla(0, data='{"commands": []}', content_type="text/plain").status_code, 400)
        self.assertEqual(self.yolla(0, json={"commands": "x"}).status_code, 400)

    def test_oturumsuz(self):
        self.assertEqual(app.test_client().post("/godot/komut", json={"commands": []}).status_code, 401)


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

    def test_dugme_halleri(self):
        """DefineButton2 kayıtları: 1 duruş, 2 üstünde, 4 basılı, 8 dokunma alanı (SWF belgesi, ButtonRecord)."""
        duz = b"\x00" + b"\x00"  # birim matris, boş renk dönüşümü
        kayit = bytes([1]) + struct.pack("<HH", 7, 1) + duz + bytes([6]) + struct.pack("<HH", 8, 2) + duz + b"\x00"
        v = struct.pack("<HBH", 5, 0, 0) + kayit
        self.c.v = v
        self.c._dugme(0, len(v))
        self.assertEqual([[y["no"] for y in k] for k in self.c.film[5]["kare"]], [[7], [8], [8], []])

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

    def test_carpma_geri_alinir(self):
        r = Image.new("RGBA", (1, 1), (200, 100, 50, 128))
        g = cizim_boya.carpmayi_geri_al(cizim_boya.onceden_carp(r)).getpixel((0, 0))
        self.assertTrue(all(abs(a - b) <= 2 for a, b in zip(g, (200, 100, 50, 128))), g)

    def test_dev_sekil_sayfaya_sigar(self):
        self.assertLessEqual(cizim_boya._olcek([0, 0, 8000, 100], 2) * 8000, cizim_boya.SAYFA)

    def test_kucuk_gosterilen_sekil_kucuk_boyanir(self):
        self.c.film[2]["kare"] = [[dict(y, m=[0.1, 0, 0, 0.1, 0, 0])] for k in self.c.film[2]["kare"] for y in k]
        b, _ = cizim_boya.paketle(self.c, "deneme", 2)
        self.assertLess(b["parca"][0][3], 8)


if __name__ == "__main__":
    unittest.main()
