"""oyun/pisir.py: Flash'ın süzgeç, karışım ve kesme maskesi çizime önceden işlenir. Beklenen değerler Adobe'nin SWF belgesinden
(FILTERLIST, BlendMode, ClipDepth) ve oyunun kendi dosyalarındaki sayılardan gelir."""
import io
import itertools
import os
import pathlib
import re
import struct
import sys
import tempfile
import unittest
from unittest import mock

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from oyun.sunucu import app
from oyun import cizim_boya, godot, pisir, sahne
from oyun.cizim import Cizim, _Bit
from oyun.varliklar import varlik_yolu
from test_godot import _swf

BIRIM = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
KIRMIZI, MAVI, YESIL = (255, 0, 0, 255), (0, 0, 255, 255), (0, 255, 0, 255)


def _sabit(*s):
    return struct.pack("<%di" % len(s), *(round(x * 65536) for x in s))


class Sahte(unittest.TestCase):
    """Düz renk karelerden kurulan küçük filmler; şekiller 1'den, filmler 50'den başlar."""

    def setUp(self):
        self.c = Cizim(_swf())
        self.c.film, self.c.sekil, self.c.ad = {}, {}, {"deneme": 99}

    def kare(self, renk, x0, y0, x1, y1):
        no = len(self.c.sekil) + 1
        self.c.sekil[no] = {"kutu": [x0, y0, x1, y1], "kat": [{"yol": [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]], "dolgu": {"renk": renk}}]}
        return no

    def film(self, *kareler, no=99):
        self.c.film[no] = {"etiket": {}, "kare": [[{"m": BIRIM, "bas": 0, "derin": i + 1, **y} for i, y in enumerate(k)] for k in kareler]}
        return no

    def resim(self, kare=0, ic=0, kutu=(-40, -40, 120, 120), no=99):
        """Pişmiş filmin karesi, düz renkli; (x, y) noktası için resim[x + 40, y + 40]."""
        pisir.pisir(self.c, no, 1)
        return cizim_boya.carpmayi_geri_al(cizim_boya.ciz(self.c, no, kare, list(kutu), 1, ic))

    def yakin(self, r, x, y, beklenen, pay=3):
        p = r.getpixel((x + 40, y + 40))
        self.assertTrue(all(abs(a - b) <= pay for a, b in zip(p, beklenen)), (p, beklenen))


class SuzgecOkuma(Sahte):
    def test_her_tur(self):
        """FILTERLIST: her türün uzunluğu ayrıdır; biri yanlış atlanırsa sonuncusu okunamaz."""
        L = [
            b"\x00" + bytes(KIRMIZI) + _sabit(4, 5, 0.5, 6) + struct.pack("<H", 384) + bytes([0b00100001]),
            b"\x01" + _sabit(7, 8) + bytes([3 << 3]),
            b"\x02" + bytes(MAVI) + _sabit(9, 10) + struct.pack("<H", 407) + bytes([0b10100001]),
            b"\x03" + bytes(KIRMIZI) + bytes(MAVI) + _sabit(4, 5, 0.5, 6) + struct.pack("<H", 256) + bytes([0b00100001]),
            b"\x04\x02" + bytes(8) + bytes(2) + _sabit(1, 1, 1, 1) + b"\x01\x00\x00",  # geçişli parlama: 2 durak
            b"\x05\x03\x03" + bytes(8 + 4 * 9 + 4 + 1),  # evrişim 3x3
            b"\x06" + struct.pack("<20f", *range(20)),
            b"\x07\x01" + bytes(4) + bytes(1) + _sabit(1, 1, 1, 1) + b"\x01\x00\x00",
            b"\x01" + _sabit(2, 2) + bytes([1 << 3]),
        ]
        v = bytes([len(L)]) + b"".join(L) + b"\xab"
        self.c.v = v
        b = _Bit(v, 0)
        s = self.c._suzgec(b)
        self.assertEqual(b.bayt(), 0xab)
        self.assertEqual([x[0] for x in s], [0, 1, 2, 3, 6, 1])
        self.assertEqual(s[0], (0, KIRMIZI, 4.0, 5.0, 1.5, 33, 0.5, 6.0))
        self.assertEqual(s[1], (1, 7.0, 8.0, 3))
        self.assertEqual(s[2], (2, MAVI, 9.0, 10.0, 407 / 256, 161))
        self.assertEqual(s[3][:3], (3, KIRMIZI, MAVI))
        self.assertEqual(s[4][1:], tuple(float(i) for i in range(20)))
        self.assertEqual(self.c.eksik, {"geçişli süzgeç", "evrişim süzgeci"})

    def test_kazanin_dumani(self):
        """SoulMixer_fx_smoke_2.swf: dışta 38 piksel 1,59 güç, içte 204 piksel 0,47 güç, ikisi #00336A (docs/gorev/TAM_DENETIM.md A1, ayrıca okundu)."""
        with open(varlik_yolu(sahne.DUMAN[0]), "rb") as d:
            c = Cizim(d.read())
        s = next(y["suz"] for f in c.film.values() for k in f["kare"] for y in k if y.get("suz"))
        self.assertEqual([(x[0], x[1][:3], x[2], round(x[4], 2), x[5] >> 7) for x in s], [(2, (0, 0x33, 0x6a), 38.0, 1.59, 0), (2, (0, 0x33, 0x6a), 204.0, 0.47, 1)])


class Suzgec(Sahte):
    def test_bulaniklik(self):
        """Kutu bulanıklığı rengi dağıtır, toplamını değiştirmez; kenar yarıya iner."""
        no = self.kare(KIRMIZI, 0, 0, 40, 40)
        self.film([{"no": no, "suz": ((1, 9.0, 9.0, 1),)}])
        r = self.resim()
        self.yakin(r, 20, 20, KIRMIZI)
        self.assertAlmostEqual(r.getpixel((40, 60))[3], 128, delta=22)
        self.assertEqual(r.getpixel((40 - 8, 60))[3], 0)
        self.assertAlmostEqual(sum(r.getchannel("A").getdata()) / 255, 1600, delta=40)

    def test_dis_parlama_altta_kalir(self):
        no = self.kare(KIRMIZI, 0, 0, 40, 40)
        self.film([{"no": no, "suz": ((2, MAVI, 20.0, 20.0, 2.0, 0b00100001),)}])
        r = self.resim()
        self.yakin(r, 20, 20, KIRMIZI, 0)
        self.yakin(r, 2, 20, KIRMIZI, 0)  # kenarı da kendi rengi: keskin
        p = r.getpixel((40 - 3, 60))
        self.assertEqual(p[:3], (0, 0, 255))
        self.assertGreater(p[3], 120)
        self.assertEqual(r.getpixel((40 - 14, 60))[3], 0)

    def test_ic_parlama_disari_tasmaz(self):
        no = self.kare(KIRMIZI, 0, 0, 40, 40)
        self.film([{"no": no, "suz": ((2, MAVI, 12.0, 12.0, 2.0, 0b10100001),)}])
        r = self.resim()
        self.yakin(r, 20, 20, KIRMIZI)
        self.assertGreater(r.getpixel((42, 60))[2], 100)
        self.assertLess(r.getpixel((40 - 2, 60))[3], 10)

    def test_oyuk_parlama_kendisini_gostermez(self):
        no = self.kare(KIRMIZI, 0, 0, 40, 40)
        self.film([{"no": no, "suz": ((2, MAVI, 12.0, 12.0, 2.0, 0b01100001),)}])
        r = self.resim()
        self.assertEqual(r.getpixel((60, 60))[3], 0)
        self.assertEqual(r.getpixel((40 - 2, 60))[:3], (0, 0, 255))

    def test_golge_acinin_yonune_duser(self):
        """Açı radyandır, 0 sağdır."""
        no = self.kare(KIRMIZI, 0, 0, 40, 40)
        self.film([{"no": no, "suz": ((0, MAVI, 2.0, 2.0, 1.0, 0b00100001, 0.0, 10.0),)}])
        r = self.resim()
        self.yakin(r, 45, 20, MAVI)
        self.assertEqual(r.getpixel((40 - 5, 60))[3], 0)

    def test_kabartma_isigi_geldigi_yanda(self):
        """BevelFilter: 45 derecede ışık sol üstte, gölge sağ alttadır."""
        no = self.kare((128, 128, 128, 255), 0, 0, 40, 40)
        self.film([{"no": no, "suz": ((3, (0, 0, 0, 255), (255, 255, 255, 255), 4.0, 4.0, 1.0, 0b10100001, 0.785, 6.0),)}])
        r = self.resim()
        self.assertGreater(r.getpixel((42, 60))[0], 180)
        self.assertLess(r.getpixel((40 + 37, 60))[0], 80)

    def test_renk_matrisi(self):
        """Gri tonlama: üç kanal da aynı satır. Son sütun eklenir."""
        satir = [0.5, 0, 0, 0, 10]
        no = self.kare((200, 40, 80, 255), 0, 0, 40, 40)
        self.film([{"no": no, "suz": ((6, *map(float, satir * 3 + [0, 0, 0, 1, 0])),)}])
        self.yakin(self.resim(), 20, 20, (110, 110, 110, 255))

    def test_icteki_film_oynar(self):
        """Süzgeçli filmin her karesi ayrı pişer; içteki film kaldığı yerden ilerler."""
        a, b = self.kare(KIRMIZI, 0, 0, 10, 10), self.kare(YESIL, 30, 0, 40, 10)
        self.film([{"no": a}], [{"no": b}], no=50)
        self.film([{"no": 50, "suz": ((1, 3.0, 3.0, 1),)}])
        self.yakin(self.resim(ic=0), 5, 5, KIRMIZI)
        r = self.resim(ic=1)
        self.yakin(r, 35, 5, YESIL)
        self.assertEqual(r.getpixel((45, 45))[3], 0)

    def test_degisen_suzgec_sinirli_sayida_piser(self):
        no = self.kare(KIRMIZI, 0, 0, 40, 40)
        self.film(*[[{"no": no, "suz": ((2, (i, 255 - i, i, 255), 2.0 + i, 2.0 + i, 0.5 + i / 50, 33),)}] for i in range(100)])
        once = len(self.c.sekil)
        pisir.pisir(self.c, 99, 1)
        self.assertLessEqual(len(self.c.sekil) - once, pisir.EN_CESIT)


class Karisim(Sahte):
    FORMUL = {  # alttaki b, üstteki s, 0..1 (SWF belgesi, BlendMode)
        3: lambda b, s: b * s, 4: lambda b, s: 1 - (1 - b) * (1 - s), 5: max, 6: min,
        13: lambda b, s: 2 * b * s if b < 0.5 else 1 - 2 * (1 - b) * (1 - s), 14: lambda b, s: 2 * b * s if s < 0.5 else 1 - 2 * (1 - b) * (1 - s)}

    def test_formuller(self):
        for (kip, f), alt, ust in itertools.product(self.FORMUL.items(), ((200, 60, 120), (20, 250, 128)), ((90, 180, 240), (255, 0, 30))):
            self.setUp()
            a, u = self.kare((*alt, 255), 0, 0, 40, 40), self.kare((*ust, 255), 10, 10, 30, 30)
            self.film([{"no": a}, {"no": u, "karisim": kip}])
            r = self.resim()
            self.yakin(r, 20, 20, [round(255 * f(b / 255, s / 255)) for b, s in zip(alt, ust)] + [255], 4)
            self.yakin(r, 5, 5, (*alt, 255), 0)

    def test_yari_saydam_karisim(self):
        """Saydamlık karışımın sonucuyla altı arasında orta yoldur."""
        a, u = self.kare((200, 200, 200, 255), 0, 0, 40, 40), self.kare((0, 0, 0, 128), 0, 0, 40, 40)
        self.film([{"no": a}, {"no": u, "karisim": 3}])
        self.yakin(self.resim(), 20, 20, (100, 100, 100, 255), 4)

    def test_icteki_filmde_alti_disaridan_gelir(self):
        """Karışım üst filmin altında kalanlara da uygulanır."""
        alt, ust = (200, 100, 50), (64, 64, 64)  # kaplamanın yaması altındaki renge bağlıdır: çime göre pişse renk tutmaz
        a, u = self.kare((*alt, 255), 0, 0, 40, 40), self.kare((*ust, 255), 0, 0, 40, 40)
        self.film([{"no": u, "karisim": 13}], no=50)
        self.film([{"no": a}, {"no": 50}])
        self.yakin(self.resim(), 20, 20, [round(255 * self.FORMUL[13](b / 255, s / 255)) for b, s in zip(alt, ust)] + [255], 4)


class Maske(Sahte):
    def test_kesme(self):
        """ClipDepth: maske kendi üstünden o derinliğe kadar olanları keser, kendisi görünmez; sonrakilere karışmaz."""
        m, a, b = self.kare(YESIL, 0, 0, 20, 20), self.kare(KIRMIZI, 10, 0, 40, 20), self.kare(MAVI, 50, 0, 60, 20)
        self.film([{"no": m, "kes": 2}, {"no": a}, {"no": b}])
        r = self.resim()
        self.assertEqual(r.getpixel((45, 50))[3], 0)  # maskenin kendisi
        self.yakin(r, 15, 10, KIRMIZI)
        self.assertEqual(r.getpixel((40 + 30, 50))[3], 0)
        self.yakin(r, 55, 10, MAVI)

    def test_maske_altinda_oynayan_film(self):
        m, a, b = self.kare(YESIL, 0, 0, 20, 20), self.kare(KIRMIZI, 0, 0, 40, 20), self.kare(MAVI, 0, 0, 40, 20)
        self.film([{"no": a}], [{"no": b}], no=50)
        self.film([{"no": m, "kes": 2}, {"no": 50}])
        self.yakin(self.resim(ic=0), 10, 10, KIRMIZI)
        self.yakin(self.resim(ic=1), 10, 10, MAVI)
        self.assertEqual(self.resim(ic=1).getpixel((70, 50))[3], 0)

    def test_dondurulan_an(self):
        """Durgun resim: içteki filmin istenen karesi kalır, film artık oynamaz."""
        a, b = self.kare(KIRMIZI, 0, 0, 40, 40), self.kare(MAVI, 0, 0, 40, 40)
        self.film([{"no": a}], [{"no": b}], no=50)
        self.film([{"no": 50}])
        no = pisir.dondur(self.c, 99, 0, 1)
        self.yakin(self.resim(no=no), 20, 20, MAVI)
        self.yakin(self.resim(ic=1, no=no), 20, 20, MAVI)


class Oyundan(unittest.TestCase):
    """Oyunun kendi dosyaları."""

    def test_yanardag_lav_seridi_degil(self):
        """1457_vulcano: lav 24 satır uzunluğunda bir şerittir, dağın ağzına göre kesilir. Dağın kendi resmi 432x301'dir (şekil 2)."""
        r = sahne._film("1457_vulcano", kat=1)
        self.assertLess(r.height, 400)
        koyu = sum(1 for p in r.getdata() if p[3] > 200 and max(p[:3]) < 90)
        self.assertGreater(koyu, 0.3 * sum(1 for p in r.getdata() if p[3] > 200))

    def test_soluk_duman_yapiyi_kucultmez(self):
        r = sahne._film("1457_vulcano", kat=1)
        self.assertGreater(r.width, r.height)

    def test_kesitte_tepe_kesilmez(self):
        """Kesit karesinin en üst satırları yalnız çimdir: 1456 ve 120 Ejderha Heykeli."""
        from oyun.config import get_client_game_config
        b = {i["id"]: i for i in get_client_game_config("tr")["items"]}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(godot, "CIZIM_DIR", d):
            for no in ("1456", "120"):
                with Image.open(sahne.kesit([no], b)) as r:
                    for y in range(10):
                        for x in range(0, r.width, 3):
                            p = r.getpixel((x, y))
                            self.assertTrue(p[1] > p[0] and p[1] > p[2], (no, x, y, p))

    def test_bos_kucuk_resim_cizimden_gelir(self):
        """2147'nin küçük resmi kaynakta 0 bayttır; köyde dönen kasırga beyazdır, çimin yeşiliyle karışmaz."""
        self.assertEqual(os.path.getsize(varlik_yolu("buildingthumbs/2147_whirlwind_minion.jpg")), 0)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(godot, "CIZIM_DIR", d):
            y = app.test_client().get("/godot/kucuk/2147_whirlwind_minion.jpg")
            self.assertEqual(y.status_code, 200)
            with Image.open(io.BytesIO(y.data)) as r:
                P = list(r.convert("RGB").getdata())
            y.close()
        self.assertGreater(sum(1 for p in P if min(p) > 170) / len(P), 0.03)

    def test_dumanin_rengi(self):
        """Duman lacivert ve siyahtır; eflatun çevresi yoktur. Filmin dışına taşan parlama hücrenin kenarında kesilmez."""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(godot, "CIZIM_DIR", d):
            with Image.open(io.BytesIO(app.test_client().get("/godot/ruh/duman.png").data)) as r:
                r = r.convert("RGBA")
        self.assertEqual(r.size, (290 * 7, 330 * 4))
        for i in (0, 9, 20):
            k = r.crop((i % 7 * 290, i // 7 * 330, i % 7 * 290 + 290, i // 7 * 330 + 330))
            P = [p for p in k.getdata() if p[3] > 60]
            self.assertGreater(len(P), 2000)
            self.assertLess(max(p[0] for p in P), 40)
            self.assertLess(max(p[2] for p in P), 135)
            self.assertGreater(sum(1 for p in P if p[2] > 80) / len(P), 0.15)  # ışıma
            a = k.getchannel("A")
            kenar = max(max(a.crop(c).getdata()) for c in ((0, 0, 1, 330), (289, 0, 290, 330), (0, 0, 290, 1), (0, 329, 290, 330)))
            self.assertLess(kenar, 25, i)

    def test_dondurulan_ani_ayni_gorunur(self):
        """Durgun resim için kopyalanan an, filmin o karesidir."""
        with open(varlik_yolu("buildingsprites/1449_chained_chest.swf"), "rb") as d:
            v = d.read()
        L = []
        for dondur in (False, True):
            c = Cizim(v)
            no, kare, ic = c.ad["1449_chained_chest"], 0, 9
            if dondur:
                no, ic = pisir.dondur(c, no, kare, ic), 0
            pisir.pisir(c, no, 1)
            L.append(cizim_boya.ciz(c, no, 0, [-20, -20, 380, 320], 1, ic))
        fark = [abs(a - b) for p, q in zip(L[0].getdata(), L[1].getdata()) for a, b in zip(p, q)]
        self.assertLess(sum(fark) / len(fark), 0.5)

    def test_dugme_simgesinde_ingilizce_levha_yok(self):
        """RecuadroInfo resimlerinin altında İngilizce yazılı levha durur (GET ALLIES, LET'S SAIL): PencereDugmesi.LEVHA onun ilk satırıdır."""
        kod = pathlib.Path(__file__).parents[1].joinpath("godot/betik/arayuz.gd").read_text("utf-8")
        govde = kod[kod.index("class PencereDugmesi"):]
        levha = {a: int(n) for a, n in re.findall(r'"(\w+)": (\d+)', govde[:govde.index("func _draw")])}
        istenen = set(re.findall(r': "(\w+)"', govde[:govde.index("const LEVHA")])) | {"dragonnest"}
        self.assertEqual(istenen, set(levha))
        for ad, y0 in levha.items():
            with Image.open(varlik_yolu(f"externalized/RecuadroInfo/{ad}.png")) as r:
                r = r.convert("RGBA")
            # levhanın üst çizgisi: satırın neredeyse tamamında tek renk
            ilk = next(y for y in range(r.height) if _duz(r, y) > 0.8 * r.width)
            self.assertLessEqual(abs(ilk - y0), 3, (ad, ilk, y0))


def _duz(r, y):
    """Satırdaki en uzun tek renkli dilim."""
    en = n = 0
    for x in range(1, r.width):
        p, q = r.getpixel((x - 1, y)), r.getpixel((x, y))
        n = n + 1 if q[3] > 200 and max(abs(a - b) for a, b in zip(p, q)) < 40 else 0
        en = max(en, n)
    return en


if __name__ == "__main__":
    unittest.main()
