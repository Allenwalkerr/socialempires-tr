"""Günlük ödül, görev (GOD-18), koleksiyon ve üretim (GOD-19) pencerelerinin özel düzeni. Kural değişmez: yalnız görünen bilgi sınanır.

Beklenenlerin kaynağı: ödül tablosu config `daily_bonus` (istemcinin 5 günü), düğme PopupNewDailyBonus/onGetClicked (ödülü vermez,
gösterir), görev ödülü GoalsManager/rewardMission komutları, şekil numaraları istemcinin SWF'si.
"""

import copy
import io
import json
import re
import pathlib
import tempfile
import unittest
from datetime import date
from unittest import mock

from ortak import KomutTesti
from PIL import Image

from oyun import bayram_hedefleri, godot, gorev_karti, gunluk_odul, koleksiyon, pencereler, sahne
from oyun.config import get_client_game_config
from oyun.sunucu import app

AYAR = get_client_game_config("tr")
BINALAR = {i["id"]: i for i in AYAR["items"]}


class Gunluk(KomutTesti):
    def ac(self, son, *deger):
        self.kayit["privateState"]["lastDayRewarded"] = son
        once = copy.deepcopy(self.kayit)
        v = pencereler.PENCERELER["gunluk"](pencereler.Ortam(self.kayit, 0, deger))
        self.assertEqual(self.kayit, once)  # pencere ödül vermez
        return v

    def test_durumlar(self):
        self.assertEqual([k["durum"] for k in self.ac(2, 1)["kart"]], ["alindi", "bugun", "kapali", "kapali", "kapali"])
        self.assertEqual([k["durum"] for k in self.ac(2)["kart"]], ["alindi", "alindi", "kapali", "kapali", "kapali"])
        self.assertEqual([k["ozel"] for k in self.ac(0)["kart"]], [False] * 4 + [True])
        self.assertEqual(self.ac(2, 1)["kart"][1]["ad"], "Bugün")

    def test_yazilar_tabloyla_ayni(self):
        k = self.ac(0)["kart"]
        self.assertEqual(k[0]["kaynak"], [["g", 250], ["w", 250], ["f", 250], ["s", 250]])
        self.assertEqual([x["yazi"] for x in k[1:]], [BINALAR["722"]["name"], "10 nakit", "25 iksir", BINALAR["714"]["name"]])
        self.assertEqual(len(k), len(gunluk_odul.tablo()))

    def test_buyuk_odul(self):
        b = self.ac(2)["buyuk"]
        self.assertEqual((b["ad"], b["alt"]), (BINALAR["714"]["name"], "3 gün daha gel, senin olsun!"))
        self.assertNotIn("gün daha", self.ac(5)["buyuk"]["alt"])

    def test_resimler_beyaz_zeminsiz(self):
        for k in self.ac(0)["kart"]:
            y = app.test_client().get("/godot/" + k["resim"], buffered=True)
            self.addCleanup(y.close)
            self.assertEqual(y.status_code, 200)
            with Image.open(io.BytesIO(y.data)) as r:
                self.assertLess(r.convert("RGBA").getpixel((r.width - 1, 0))[3], 16, k["resim"])


class Gorevler(KomutTesti):
    def ac(self, biten):
        self.kayit["privateState"].update(completedMissions=biten, rewardedMissions=[], godot_hedef={})
        return pencereler.PENCERELER["gorevler"](pencereler.Ortam(self.kayit, 0))

    def test_hepsini_al_tek_tek_almanin_aynisi(self):
        v = self.ac([1, 2, 3])
        tek = [c for k in v["kart"] for d in k["dugme"] for c in d["komut"]]
        self.assertEqual(v["hepsi"][0]["komut"], tek)
        self.assertEqual(len(tek), 6)
        altin = self.harita["coins"]
        with mock.patch.object(godot, "_oturumdaki_kayit", return_value=("test", self.kayit)):
            y = app.test_client().post("/godot/komut", json={"first_number": 1, "commands": v["hepsi"][0]["komut"]}).get_json()
        odul = sum(int(h["reward"]) for h in AYAR["goals"] if h["id"] in (1, 2, 3))
        self.assertEqual(y["kaynak"]["g"], altin + odul)
        self.assertEqual(sum(k["odul"] for k in v["kart"] if k["dugme"]), odul)

    def test_tek_gorevde_hepsini_al_yok(self):
        self.assertEqual(self.ac([1])["hepsi"], [])
        self.assertIn("1 görevin ödülü", self.ac([1])["metin"])

    def test_bayram_gorevi(self):
        self.harita["level"] = 20
        with mock.patch("oyun.takvim.bugun", return_value=date(2027, 1, 1)):
            no, (ad, set_, son) = next(iter(bayram_hedefleri.son_gunler().items()))
            self.assertEqual((ad, set_, son), ("Yılbaşı Şenliği", "Çin ya da Göksel", "4 Ocak"))  # takvim.json: 29 Aralık + 7 gün
            self.assertEqual([h["id"] for h in bayram_hedefleri.aktif_hedefler()], [no])


class Koleksiyonlar(KomutTesti):
    def ac(self, **parca):
        L = [[0] * 6 for _ in range(24)]
        for c, v in parca.items():
            L[int(c[1:])] = v
        self.kayit["privateState"].update(collections=L, gifts=[])
        return pencereler.PENCERELER["koleksiyonlar"](pencereler.Ortam(self.kayit, 0))

    def yolla(self, komutlar):
        with mock.patch.object(godot, "_oturumdaki_kayit", return_value=("test", self.kayit)):
            self.assertEqual(app.test_client().post("/godot/komut", json={"first_number": 1, "commands": komutlar}).status_code, 200)

    def test_durum_ve_sira(self):  # popupCollections: beş parça da varsa takas; alınmamış olan nakitle alınabilir
        v = self.ac(c2=[0, 1, 1, 1, 1, 1], c5=[0, 1, 1, 1, 0, 2], c7=[1, 1, 1, 1, 1, 0], c9=[0, 0, 1, 0, 0, 0])
        k = v["kart"]
        self.assertEqual([(x["no"], x["durum"]) for x in k[:3]], [(2, "hazir"), (5, "eksik"), (9, "eksik")])
        self.assertEqual((k[-1]["no"], k[-1]["durum"], k[-1]["dugme"]), (7, "alindi", []))
        self.assertEqual((k[1]["oran"], k[1]["dugme"][0]["bedel"]), ([4, 5], ["c", 1]))  # getRealPrice: 5 - 4 farklı parça
        self.assertEqual([u[1:] for u in k[1]["ufak"]], [["", False], ["", False], ["", False], ["", True], ["x2", False]])
        self.assertEqual((v["metin"], v["hepsi"]), ("1 ödül seni bekliyor", []))

    def test_hepsini_al(self):
        """CollectableManager$/getReward: ödül depoya konur, her parça bir azalır. Yapı 177 ve 179."""
        v = self.ac(c2=[0, 1, 1, 1, 1, 1], c4=[0, 2, 1, 1, 3, 1])
        tek = [c for x in v["kart"] if x["durum"] == "hazir" for c in x["dugme"][0]["komut"]]
        self.assertEqual(v["hepsi"][0]["komut"], tek)
        self.yolla(tek)
        ps = self.kayit["privateState"]
        self.assertEqual((ps["gifts"][177], ps["gifts"][179]), (1, 1))
        self.assertEqual((ps["collections"][2], ps["collections"][4]), ([1, 0, 0, 0, 0, 0], [1, 1, 0, 0, 2, 0]))

    def test_sahip_olunan_birlik(self):  # checkCanComplete: aynı birlik (551) kasabadaysa takas olmaz (AVISO_UNIDAD_UNICA)
        self.harita["items"].append([551, 40, 40, 0, 0, 0])
        u = next(x for x in self.ac(c6=[1, 1, 1, 1, 1, 1])["kart"] if x["no"] == 6)
        self.assertEqual((u["durum"], u["dugme"]), ("var", []))
        self.assertIn("sende zaten var", u["yazi"])

    def test_dusme_yeri(self):  # config/koleksiyonlar.json: 1 hep kesmeden, 21 hep zor adadan, 7 yalnız savaştan
        bos = [0] * 6
        self.assertEqual(pencereler.dusme_yeri(1, bos), "Ağaç keserken, taş ve altın çıkarırken düşer.")
        self.assertEqual(pencereler.dusme_yeri(21, bos), "Zor adalarda düşer.")
        self.assertEqual(pencereler.dusme_yeri(7, bos), "Savaşta düşer.")
        p = [0, 1, 1, 1, 1, 1]
        for i, t in enumerate(koleksiyon.tablo()[14]["parca"], 1):  # yalnız eksik parçanın yeri yazılır
            self.assertEqual(pencereler.dusme_yeri(15, p[:i] + [0] + p[i + 1:]).lower().count(" ve "), int(t[1] == koleksiyon.HASAT))

    def test_her_odulun_kesiti_var(self):
        """1410'un çizim dosyası boştur: dükkân resmi kullanılır."""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(godot, "CIZIM_DIR", d):
            for t in koleksiyon.tablo():
                self.assertIsNotNone(sahne.kesit([str(t["odul"])], BINALAR), t["odul"])


class Uretim(KomutTesti):
    def ac(self, *esya):
        self.harita["items"].append(list(esya))
        return pencereler.PENCERELER["uretim"](pencereler.Ortam(self.kayit, 0, esya[1:3]))

    def test_miktarlar(self):
        """PopupCollect$/doShit: taban x COLLECT_MULTIPLIER (0.5, 1, 2, 3); değirmen 5'in tabanı 250. Kısa kayıtta da (6 alan) aynı."""
        for esya in ([5, 41, 41, 0, 0, 0], [5, 41, 41, 0, 0, 0, []]):
            v = self.ac(*esya)
            self.harita["items"].pop()
            self.assertEqual([k["miktar"] for k in v["kart"]], [125, 250, 500, 750])
            self.assertEqual([k["ad"] for k in v["kart"]], ["5 dakika", "1 saat", "4 saat", "8 saat"])
            self.assertEqual([k["yazi"] for k in v["kart"]], ["Saatte 1.500", "Saatte 250", "Saatte 125", "Saatte 93"])
            self.assertEqual([k["dugme"][0]["komut"][0]["args"] for k in v["kart"]], [[41, 41, 0, 5, i] for i in (1, 2, 3, 4)])

    def test_resimler_zeminsiz(self):
        """Köylü resimleri beyaz zeminli JPEG'dir: köşeler saydam, kızın beyaz elbisesi dolu kalır."""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(godot, "CIZIM_DIR", d):
            for tur in "fgsw":
                for i in range(4):
                    y = app.test_client().get(f"/godot/net/collect_{tur}{i}.png", buffered=True)
                    self.addCleanup(y.close)
                    with Image.open(io.BytesIO(y.data)) as r:
                        self.assertEqual((r.size, r.mode), ((300, 300), "RGBA"))
                        self.assertEqual([r.getpixel(k)[3] for k in ((0, 0), (299, 0))], [0, 0])
                        a = r.getchannel("A").histogram()
                        self.assertGreater(a[255], 15000)  # figür dolu
                        beyaz = sum(p[3] == 255 and min(p[:3]) > 245 for p in r.getdata())
                        self.assertEqual(sum(p[3] > 200 and min(p[:3]) > 250 for p in r.crop((0, 0, 300, 6)).getdata()), 0)
                    if (tur, i) == ("f", 0):
                        self.assertGreater(beyaz, 300)
            self.assertEqual(app.test_client().get("/godot/net/cofre.png").status_code, 404)


class Kart(unittest.TestCase):
    def test_yazi_kisa_ve_dokunmaya_gore(self):
        for h in AYAR["goals"]:
            if h["types"] == "none" or bayram_hedefleri.bayram_kimligi_mi(h["id"]):
                continue
            _, y = gorev_karti.yazi(h, BINALAR)
            self.assertLessEqual(len(y), 46, y)
            self.assertNotRegex(y.lower(), "tıkla|fare|tuş", h["id"])
            self.assertNotIn("#0#", gorev_karti.yazi(h, BINALAR)[0])

    def test_her_kesitin_esyasi_var(self):
        kesitsiz = {"popup_opened_collections", "buy_unit_pack"}  # köyde karşılığı olan bir yapı yok: taç resmi çıkar
        for h in AYAR["goals"]:
            k = gorev_karti.kesit(h, BINALAR)
            if h["types"] != "none" and h["types"] not in kesitsiz:
                self.assertRegex(k, r"^\d+(i\d+)?(-\d+)?$", h["title"])

    def test_istenen_esya(self):
        def kesit(tur, **p):

            return gorev_karti.kesit({"types": tur, "params": json.dumps(p)}, BINALAR)
        self.assertEqual(kesit("built_id", ids=[38, 39]), "38")
        self.assertEqual(kesit("trained_id", building_id=38, ids=[509]), "38-509")
        self.assertEqual(kesit("complete_quest", id="100000006"), "148")  # PopupQuestsManager questIdConversor: QUEST_TROLLS_1 -> 148
        self.assertEqual(kesit("built_id", ids=[999999]), "")


class Parcalar(unittest.TestCase):
    def test_istemciden(self):
        """Tomar 356x80 ve çerçeve 573x415 birimliktir (şekil 616 ve 1397), iki kat büyük çıkar; içleri boş çerçevenin ortası saydamdır."""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(godot, "CIZIM_DIR", d):
            for ad in sahne.PARCALAR:
                with Image.open(sahne.parca_resmi(ad)) as r:
                    self.assertEqual(r.mode, "RGBA", ad)
                    boy, orta = r.size, r.getpixel((r.width // 2, r.height // 2))[3]
                if ad == "tomar":
                    self.assertTrue(abs(boy[0] - 712) < 6 and abs(boy[1] - 160) < 6, boy)
                if ad.startswith("balon_"):  # balloon01…: 4 kare, 104 birimlik kutu, 3 kat; şişkin balon ortasını doldurur, patlayınca lastiği kalır
                    self.assertEqual(boy, (4 * 312, 312))
                    with Image.open(sahne.parca_resmi(ad)) as r:
                        dolu = [sum(a > 0 for a in r.getchannel("A").crop((i * 312, 0, i * 312 + 312, 312)).tobytes()) for i in range(4)]
                    self.assertTrue(dolu[0] > 312 * 312 / 5 and 0 < dolu[3] < dolu[0] / 2, dolu)
                if ad == "dart":  # DartTargetMC: atış 7 kare (2-8)
                    self.assertEqual(boy, (7 * 240, 708))
                if ad.startswith("hediye"):  # komşu kutu gelmez
                    self.assertTrue(330 < boy[0] < 480 and 400 < boy[1] < 576, (ad, boy))  # kutusu 160x192 birim, 3 kat: kenarına değmez
                if ad in ("altin_cerceve", "ozel", "cubuk"):
                    self.assertEqual(orta, 0, ad)

    def test_koy_ekraninin_dugme_resimleri(self):
        """Sahibinin tasarımı: hediye ve sandık kutusuz durur, çevresi beyaz çizgidir. Hediye NoGiftsIcon.png'de gri kartın üstündedir: kart gelmemeli."""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(godot, "CIZIM_DIR", d):
            for ad in ("hediye", "177", "189"):
                y = app.test_client().get(f"/godot/cevreli/{ad}.png")
                self.assertEqual(y.status_code, 200, ad)
                with Image.open(io.BytesIO(y.data)) as r:
                    r = r.convert("RGBA")
                self.assertEqual([r.getpixel((x, k))[3] for x in (0, r.width - 1) for k in (0, r.height - 1)], [0] * 4, ad)
                satir = [r.getpixel((x, r.height // 2)) for x in range(r.width)]
                ilk = next(i for i, p in enumerate(satir) if p[3] > 200)
                self.assertGreater(min(satir[ilk + 2][:3]), 235, ad)  # dıştan girince önce beyaz çizgi
                self.assertLess(min(satir[r.width // 2][:3]), 200, ad)  # ortası resmin kendisi
            self.assertEqual(app.test_client().get("/godot/cevreli/yok.png").status_code, 404)

    def test_ruhun_isigi_ve_golgesi(self):
        """Ruh Kazanı: gölge tek renktir (birliğin kendisi görünmez), ışıklıda birliğin renkleri durur; ikisinin boyu aynıdır, üst üste çizilir."""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(godot, "CIZIM_DIR", d):
            r = {}
            for tur in ("parlak", "siluet"):
                with Image.open(io.BytesIO(app.test_client().get(f"/godot/{tur}/509.png").data)) as x:
                    r[tur] = x.convert("RGBA")
            self.assertEqual(r["parlak"].size, r["siluet"].size)
            ic = [(x, y) for x in range(0, r["siluet"].width, 7) for y in range(0, r["siluet"].height, 7) if r["siluet"].getpixel((x, y))[3] == 255]
            govde = [p for p in ic if r["siluet"].getpixel(p)[:3] == sahne.SILUET]
            self.assertGreater(len(govde), len(ic) * 0.9)
            self.assertGreater(len({r["parlak"].getpixel(p)[:3] for p in govde}), 20)
            self.assertEqual(app.test_client().get("/godot/siluet/999999.png").status_code, 404)
            with Image.open(sahne.parca_resmi("gri")) as x:
                self.assertEqual(len(set(x.convert("RGBA").getpixel((x.width // 2, x.height // 2))[:3])), 1)  # basılamayan düğme renksizdir

    def test_pencere_sahnelerinin_resimleri(self):
        """Sahneler.gd'nin istediği her resim oyunun varlıklarında vardır ve sunulur."""
        kod = "".join(pathlib.Path(__file__).parents[1].joinpath(f"godot/betik/{ad}.gd").read_text("utf-8") for ad in ("sahneler", "odul_sahneleri"))
        L = {a.replace("%d", str(n)) for a in re.findall(r'"(v/[^"]+)"', kod) for n in range(1, 7)}
        self.assertGreater(len(L), 12)
        for ad in L:
            self.assertEqual(app.test_client().get("/godot/" + ad).status_code, 200, ad)
        for ad in re.findall(r'"parcalar/(\w+)"', kod) + ["hediye0", "hediye1", "hediye2", "yumurta0", "yumurta1", "yumurta2", "balon_k", "balon_y", "balon_s", "balon_m"]:
            if ad == "balon_":
                continue
            self.assertIn(ad, sahne.PARCALAR)

    def test_paket_acilisi(self):
        """PopupOpenPack/loadAnim: externalized/UnitPacks/openPackAnimationF.swf, 24 kare/sn; motor bu filmin etiket karelerini bekler (sonu 209)."""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(godot, "CIZIM_DIR", d):
            for ad in ("openPackAnimationF", "rayDragonPack"):
                y = app.test_client().get(f"/godot/cizim/{ad}.json")
                self.assertEqual(y.status_code, 200, ad)
                self.assertGreater(len(y.get_json()), 2)

    def test_kesit(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(godot, "CIZIM_DIR", d):
            with Image.open(sahne.kesit(["38", "509"], BINALAR)) as iki, Image.open(sahne.kesit(["38"], BINALAR)) as bir:
                self.assertEqual((iki.size, iki.mode), ((320, 320), "RGB"))
                self.assertEqual(iki.getpixel((20, 300)), bir.getpixel((20, 300)))  # solda yalnız yapı ve çim
                self.assertNotEqual(iki.getpixel((240, 260)), bir.getpixel((240, 260)))  # sağ önde birlik
            self.assertIsNone(sahne.kesit(["999999"], BINALAR))
        self.assertEqual(app.test_client().get("/godot/kesit/..%2f1.png").status_code, 404)

    def test_dukkandaki_asil_cizim(self):
        """Sahibinin ölçüsü: zemini yok, kesik değil (sınırına kadar dolu), iskelesiz. İçteki film 640 sınırını biraz aşabilir. buildingsprites'ın yapı karesi köyde duran yapının aynısıdır."""
        from oyun.cizim import Cizim
        from oyun.varliklar import varlik_yolu
        with tempfile.TemporaryDirectory() as d, mock.patch.object(godot, "CIZIM_DIR", d):
            for no in ("38", "136", "370", "9101"):
                with Image.open(sahne.asil(BINALAR[no])) as r:
                    self.assertEqual((r.mode, max(r.size) < 680, r.getbbox()), ("RGBA", True, (0, 0, *r.size)), no)
                    self.assertGreater(max(r.size), 500, no)
                    self.assertEqual([r.getpixel((x, y))[3] for x in (0, r.width - 1) for y in (0, r.height - 1)], [0] * 4, no)
                with open(varlik_yolu(f"buildingsprites/{BINALAR[no]['img_name']}.swf"), "rb") as s:
                    c = Cizim(s.read())
                f = c.ad.get(BINALAR[no]["img_name"]) or c.kok["kare"][0][0]["no"]
                k = [1e9, 1e9, -1e9, -1e9]
                from oyun import cizim_boya
                cizim_boya._sinir(c, f, 0 if no != "9101" else sahne.ONDEN, [1, 0, 0, 1, 0, 0], k)
                self.assertAlmostEqual(r.width / r.height, (k[2] - k[0]) / (k[3] - k[1]), delta=0.12, msg=no)  # ezilmedi
            self.assertIsNone(sahne.asil({"id": "0", "img_name": "yok", "type": "b"}))
        self.assertEqual(app.test_client().get("/godot/asil/999999.png").status_code, 404)


if __name__ == "__main__":
    unittest.main()
