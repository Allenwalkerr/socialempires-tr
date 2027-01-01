"""Günlük ödül ile görev pencerelerinin özel düzeni (GOD-18). Kural değişmez: yalnız görünen bilgi sınanır.

Beklenenlerin kaynağı: ödül tablosu config `daily_bonus` (istemcinin 5 günü), düğme PopupNewDailyBonus/onGetClicked (ödülü vermez,
gösterir), görev ödülü GoalsManager/rewardMission komutları, şekil numaraları istemcinin SWF'si.
"""

import copy
import io
import json
import tempfile
import unittest
from datetime import date
from unittest import mock

from ortak import KomutTesti
from PIL import Image

from oyun import bayram_hedefleri, godot, gorev_karti, gunluk_odul, pencereler, sahne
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
                if ad in ("altin_cerceve", "ozel", "cubuk"):
                    self.assertEqual(orta, 0, ad)

    def test_kesit(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(godot, "CIZIM_DIR", d):
            with Image.open(sahne.kesit(["38", "509"], BINALAR)) as iki, Image.open(sahne.kesit(["38"], BINALAR)) as bir:
                self.assertEqual((iki.size, iki.mode), ((320, 320), "RGB"))
                self.assertEqual(iki.getpixel((20, 300)), bir.getpixel((20, 300)))  # solda yalnız yapı ve çim
                self.assertNotEqual(iki.getpixel((240, 260)), bir.getpixel((240, 260)))  # sağ önde birlik
            self.assertIsNone(sahne.kesit(["999999"], BINALAR))
        self.assertEqual(app.test_client().get("/godot/kesit/..%2f1.png").status_code, 404)


if __name__ == "__main__":
    unittest.main()
