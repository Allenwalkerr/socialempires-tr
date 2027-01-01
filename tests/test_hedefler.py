"""Godot köyünün görevleri, koleksiyonları ve pencereleri. Beklenenler istemcinin bayt kodundan (GOD-15)."""

import inspect
import json
import random
import unittest
from unittest import mock

from ortak import KomutTesti

from oyun import godot, hedefler, koleksiyon, komutlar, pencereler
from oyun.config import get_client_game_config
from oyun.komutlar import KOLEKSIYON_ODULU
from oyun.sunucu import app

AYAR = get_client_game_config("tr")
BINALAR = {i["id"]: i for i in AYAR["items"]}
HARITA = {"items": [[11, 5, 5, 0, 0, 0], [500, 7, 7, 0, 0, 0]], "level": 1}


def olay(*komutlar):
    return hedefler.komut_olaylari(HARITA, [{"cmd": c, "args": a} for c, a in komutlar], BINALAR)


class Sayim(unittest.TestCase):
    def sayar(self, tur, p, *komut):
        return [bool(hedefler.sayar(tur, p, ad, o)) and adet for ad, o, adet in olay(komut)]

    def test_kurma(self):  # GoalConstructBuilding/onBuild, GoalConstructBuildingSubcat/onBuild
        kur = ("buy", [224, 1, 1, 0, 0, 0, 1, "b"])
        islev = int(BINALAR["224"]["subcat_functional"])
        self.assertEqual(self.sayar("built_id", {"ids": [5, 224]}, *kur), [1])
        self.assertEqual(self.sayar("built_id", {"ids": [5]}, *kur), [False])
        self.assertEqual(self.sayar("built_subcatfunc", {"id": islev}, *kur), [1])
        self.assertEqual(olay(("buy", [81, 1, 1, 0, 0, 0, 1, "b"])), [])  # kesilen taşın yeri yapı kurmak değildir

    def test_egitim_binaya_da_bakar(self):  # GoalTrainedUnit/onUnitTrained: birim ve bina birlikte
        birim = int(BINALAR["38"]["trains"])
        cik = ("pop_queue_unit", ["1", 3, 3, 38])
        self.assertEqual(self.sayar("trained_id", {"ids": [birim], "building_id": 38}, *cik), [1])
        self.assertEqual(self.sayar("trained_id", {"ids": [birim], "building_id": 39}, *cik), [False])

    def test_yapiya_sokma(self):  # GoalBuildingContainUnit/onPushed; yapının numarası haritadan
        sok = ("push_unit", [7, 7, 505, 5, 5, 0])
        self.assertEqual(self.sayar("contained_id", {"ids": [11], "unit_subcat": 75}, *sok), [1])
        self.assertEqual(self.sayar("contained_id", {"ids": [11], "unit_subcat": 71}, *sok), [False])
        self.assertEqual(self.sayar("contained_id", {"ids": [13], "unit_subcat": 75}, *sok), [False])

    def test_dusman_ve_kendi_birligin(self):  # GoalKillEnemy/onKill: id -1 her düşman
        self.assertEqual(self.sayar("killed_enemy", {"id": -1}, "kill", [1, 1, 525, 0, "u"]), [1])
        self.assertEqual(olay(("sell", [1, 1, 510, 0, 1, "KILL", 1])), [])

    def test_sure_dakika_kadar_ilerler(self):  # GoalSelectTimeSubcat/onTimeSelected: _currentStep += dakika
        islev = int(BINALAR["5"]["subcat_functional"])
        self.assertEqual(self.sayar("select_time_subcatfunc", {"id": islev}, "activate", [1, 1, 0, 5, 4]), [480])
        self.assertEqual(olay(("activate", [1, 1, 0, 5, 0])), [])

    def test_pazarda_satis_ve_alis_ayri(self):  # GoalMarketTrade/onResourcesChanged: işaret aynı olmalı
        self.assertEqual(self.sayar("market_trade", {"cost_type": "w", "ammount": 100}, "trade_resource_b", [0, "w", 0, 40]), [40])
        self.assertEqual(self.sayar("market_trade", {"cost_type": "w", "ammount": 100}, "trade_resource_b", [0, "w", 1, 40]), [False])

    def test_her_gorev_turu_taninir(self):
        taninan = {"population", "help_friend_id"}  # nüfus ayrıca sayılır; komşu ziyareti G4'te
        kod = inspect.getsource(hedefler.sayar)
        for h in AYAR["goals"]:
            if h["types"] != "none" and h["types"] not in taninan:
                self.assertIn(f'"{h["types"]}"', kod)


class Etkin(unittest.TestCase):
    def kayit(self, **ps):
        return {"privateState": ps}

    def test_ilk_on_bes_ve_odulu_alinmayan(self):  # MAX_ACTIVE_GOALS
        L = hedefler.etkin(self.kayit(rewardedMissions=[1]), dict(HARITA, level=99), AYAR)
        self.assertEqual(len(L), 15)
        self.assertNotIn(1, [int(h["id"]) for h in L])
        sira = [int(h["orders"]) for h in L]
        self.assertEqual(sira, sorted(sira))

    def test_ilerleme_ve_bitis(self):
        k = self.kayit()
        ayar = {"goals": [{"id": 7, "types": "killed_enemy", "params": '{"id":-1,"ammount":3}', "orders": 1, "min_level": 1, "title": "x"}]}
        o = olay(*[("kill", [1, 1, 525, 0, "u"])] * 2)
        self.assertEqual(hedefler.say(k, HARITA, ayar, o), [])
        self.assertEqual(hedefler.yapilan(k, ayar["goals"][0]), 2)
        self.assertEqual(hedefler.say(k, HARITA, ayar, o), ["x"])
        self.assertEqual(hedefler.yapilan(k, ayar["goals"][0]), 3)  # fazlası yazılmaz
        self.assertEqual(hedefler.say(k, HARITA, ayar, o), [])  # bir kez haber verilir
        self.assertEqual(hedefler.odul_bekleyen(k, HARITA, ayar), 1)

    def test_ada_gorevi_bir_kez(self):  # GoalCompleteQuest: _steps = 1, ammount'a bakmaz
        h = {"types": "complete_quest", "params": '{"id":"100000006","difficulty":2,"ammount":2}'}
        self.assertEqual(hedefler.istenen(h)[2], 1)


class Zar:
    def __init__(self, *d):
        self.d = list(d)

    def random(self):
        return self.d.pop(0)


class Koleksiyon(unittest.TestCase):
    def test_tablo(self):
        self.assertEqual({i + 1: k["odul"] for i, k in enumerate(koleksiyon.tablo())}, KOLEKSIYON_ODULU)
        self.assertTrue(all(len(k["parca"]) == 5 for k in koleksiyon.tablo()))

    def test_dusme_orani(self):  # CollectableManager$/getLoot: DROP_RATES 0.5, 2.5, 4
        self.assertIsNotNone(koleksiyon.dusen(koleksiyon.HASAT, "h", Zar(0.0399, 0)))
        self.assertIsNone(koleksiyon.dusen(koleksiyon.HASAT, "h", Zar(0.0401, 0)))
        self.assertIsNone(koleksiyon.dusen(koleksiyon.HASAT, "t", Zar(0, 0)))  # trol köyü
        c, p = koleksiyon.dusen(koleksiyon.HASAT, "h", Zar(0.03, 0))
        self.assertEqual(koleksiyon.tablo()[c - 1]["parca"][p - 1][1:], [koleksiyon.HASAT, 2])
        r = random.Random(3)
        n = sum(koleksiyon.dusen(koleksiyon.PATRON, "h", r) is not None for _ in range(200))
        self.assertEqual(n, 200)  # patrondan her zaman düşer

    def test_nakit(self):  # CollectableManager$/getRealPrice
        k = {"privateState": {"collections": [[0] * 6, [0, 1, 0, 4, 0, 0], [0, 1, 1, 1, 1, 1]] + [[0] * 6] * 7 + [[0, 1, 1, 0, 0, 0]] * 11}}
        self.assertEqual([koleksiyon.nakit(k, c) for c in (1, 2, 3, 10, 20)], [3, 1, 5, 15, 20])


class Uc(KomutTesti):
    def setUp(self):
        super().setUp()
        komutlar._SON_PAKET.clear()
        for m in (godot, pencereler):
            y = mock.patch.object(m, "_oturumdaki_kayit", return_value=("test", self.kayit))
            y.start()
            self.addCleanup(y.stop)
        y = mock.patch.object(godot, "save_session")
        y.start()
        self.addCleanup(y.stop)
        self.istemci = app.test_client()

    def yolla(self, no, *liste):
        return self.istemci.post("/godot/komut", json={"first_number": no, "commands": [{"cmd": c, "args": a} for c, a in liste]}).get_json()

    def test_gorev_sayilir_odulu_alinir(self):
        self.kayit["privateState"].update(rewardedMissions=[], completedMissions=[], godot_hedef={})
        self.harita["coins"] = 1000
        y = self.yolla(1, ("buy", [200, 50, 50, 0, 0, 1, 1, "b"]))
        self.assertEqual(len(y["biten_gorev"]), 1)  # 1. görev: bir tarla kur
        self.assertEqual(self.kayit["privateState"]["godot_hedef"]["1"], 1)
        self.assertEqual(self.yolla(1, ("buy", [200, 50, 50, 0, 0, 1, 1, "b"]))["biten_gorev"], [])  # yinelenen paket sayılmaz
        p = self.istemci.get("/godot/pencere/gorevler").get_json()
        d = next(k["dugme"][0] for k in p["kart"] if k["dugme"])
        self.yolla(2, *[(k["cmd"], k["args"]) for k in d["komut"]])
        self.assertEqual(self.harita["coins"], 1000 + 10)  # goals.json: 1. görevin ödülü 10
        self.assertFalse(any(k["dugme"] for k in self.istemci.get("/godot/pencere/gorevler").get_json()["kart"]))

    def test_pencereler_acilir(self):
        for ad in pencereler.PENCERELER:
            p = self.istemci.get(f"/godot/pencere/{ad}?d=1,1").get_json()
            self.assertTrue(p["baslik"], ad)
            json.dumps(p)
            for k in p["kart"]:
                for d in k["dugme"]:
                    self.assertTrue(d["komut"] or d["ac"], (ad, k["ad"]))  # hiçbir iş yapmayan düğme olmaz
        self.assertEqual(self.istemci.get("/godot/pencere/yok").status_code, 404)
        self.assertEqual(self.istemci.get("/godot/pencere/menu?kasaba=9").status_code, 404)
        self.assertEqual(self.istemci.get("/godot/pencere/menu?d=a").status_code, 400)

    def test_varlik_yolu_disari_cikmaz(self):
        for yol in ("..%2f..%2foyun%2fgodot.py", "a.py", "..jpg"):
            self.assertEqual(self.istemci.get("/godot/v/" + yol).status_code, 404, yol)
        self.assertEqual(self.istemci.get("/godot/parca/99-1.png").status_code, 404)


if __name__ == "__main__":
    unittest.main()
