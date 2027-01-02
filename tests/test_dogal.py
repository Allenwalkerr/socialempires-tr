"""Godot köyünün doğal kaynakları, arazi ve seviye (oyun/dogal.py, oyun/godot.py). Beklenenler istemcinin bayt kodundan (GOD-14)."""

import random
import unittest

import ortak  # noqa: F401 - oyun.* geçici kayıt klasörüyle yüklensin

from oyun import dogal, dukkan, godot
from oyun.config import get_client_game_config, get_item_from_id

AYAR = get_client_game_config("tr")
BINALAR = {i["id"]: i for i in AYAR["items"]}


def koy(**k):
    return {"items": [], "expansions": [13], "race": "h", "level": 5, **k}


class Kesme(unittest.TestCase):
    def test_carpan(self):  # IsoEngine/getResourceMultiplier
        self.assertEqual([dogal.carpan("127", s) for s in (1, 10, 11, 15, 16, 20, 21, 25, 26, 90)], [1, 1, 2, 2, 3, 3, 4, 4, 5, 5])
        self.assertEqual([dogal.carpan(t, 90) for t in ("125", "126")], [1, 1])

    def test_sure_ve_miktar(self):  # IsoElement/tick @300-466: ağaç 1,08 sn, maden 2,16 sn; saniyede bir sayılır
        b = dogal.dogal_bilgi(5, BINALAR, koy())
        self.assertEqual(b, {"125": [2, 20, 4, 0, 1], "126": [3, 10, 5, 81, 1], "127": [3, 10, 2, 80, 1]})
        b = dogal.dogal_bilgi(12, BINALAR, koy(items=[[223, 5, 5, 0, 0, 0]]))
        self.assertEqual((b["125"][:2], b["126"][:2], b["127"][:2]), ([1, 20], [3, 10], [3, 20]))  # kereste ocağı yalnız ağacı hızlandırır
        b = dogal.dogal_bilgi(5, BINALAR, koy(items=[[222, 5, 5, 0, 0, 0]]))
        self.assertEqual((b["125"][0], b["126"][0], b["127"][0]), (2, 1, 1))


class Yenilenme(unittest.TestCase):
    def test_kesilen_maden_suresi_dolunca_doner(self):  # MapInitializer$/regenerateResources
        h = koy(items=[[80, 1, 1, 0, 0, 0], [81, 3, 3, 0, 0, 0], [80, 5, 5, 0, 900, 0]])
        self.assertEqual(dogal.yenilenenler(h, 1000, 500), 2)
        self.assertIn(h["items"][0][0], (73, 74, 75, 76))
        self.assertIn(h["items"][1][0], (69, 70, 71, 72))
        self.assertEqual((h["items"][2][0], h["items"][0][4]), (80, 1000))

    def tamamla(self, h, sinir=20, once=None):
        k = {"privateState": {"arrayAnimals": once or {}}}
        dogal.tamamla(k, h, BINALAR, sinir, random.Random(7))
        return k["privateState"]["arrayAnimals"], h["items"]

    def test_bos_harita_dolar(self):  # spawnInitResources: 3 altın, 3 taş kümesi (5-6), 10 ağaç kümesi (16-19) + 100 dağınık
        _, e = self.tamamla(koy(level=11))
        say = {t: sum(x[0] in n for x in e) for t, n in dogal.TURLER.items()}
        self.assertTrue(15 <= say["127"] <= 18 and 15 <= say["126"] <= 18 and 260 <= say["125"] <= 290, say)
        self.assertEqual([sum(x[0] == n for x in e) for n in (505, 504, 571)], [7, 7, 6])
        self.assertEqual(len({(x[1], x[2]) for x in e}), len(e))  # üst üste binmez

    def test_sahip_olunan_arazide_cikmaz(self):
        _, e = self.tamamla(koy(expansions=[7, 8, 9, 12, 13, 14, 17, 18, 19]))
        ortada = [x for x in e if 20 <= x[1] < 80 and 20 <= x[2] < 80]
        self.assertLess(len(ortada), len(e) * 0.05)  # kümenin sınırdan taşan tek tük karesi olabilir

    def test_hayvan_sinirlari(self):
        g, e = self.tamamla(koy(level=10), once={"75": 15})
        self.assertEqual([sum(x[0] == n for x in e) for n in (505, 504, 571)], [5, 7, 0])  # günde 20; at 11. seviyede
        self.assertEqual((g["75"], g["74"]), (20, 7))
        _, e = self.tamamla(koy(race="t"))
        self.assertEqual([sum(x[0] == n for x in e) for n in (505, 584)], [0, 7])

    def test_dolu_harita_degismez(self):
        h = koy(level=11)
        self.tamamla(h)
        n = len(h["items"])
        self.tamamla(h)
        self.assertLess(len(h["items"]) - n, 25)  # en çok eksik kalan bir küme


class AraziSeviye(unittest.TestCase):
    def test_arazi_bedeli(self):  # Base/purchaseLand: expansion_prices[açık arazi - 1]
        k = {"playerInfo": {"pid": "x"}}
        b = godot.arazi_bedeli(k, koy(expansions=[13, 12]), {"expansion_prices": [{"coins": "1", "cash": "2", "neighbors": "3"},
                                                                                  {"coins": "4", "cash": "5", "neighbors": "6"},
                                                                                  {"coins": "7", "cash": "8", "neighbors": "9"}]})
        self.assertEqual(b[:3], [4, 5, 6])
        self.assertEqual(godot.arazi_bedeli(k, koy(expansions=list(dogal.ORTA)), AYAR), [])

    def test_seviye(self):  # PlayerStatus/checkForLevelUp: arLevelList[iLevel].exp_required; ödül yeni seviyenin satırında
        ham = AYAR["levels"]
        a = godot.seviye_bilgisi({"level": 1}, AYAR)
        self.assertEqual(a[:5], [ham[0]["exp_required"], 29, "w", 50, ham[1]["name"]])
        # PopupLevelUp/_getUnlockedBuildings: min_level yeni seviye, tür yapı, in_store > 0, ırk insan (istemci config'inin 16. seviyesi elle sayıldı)
        b = {int(i["id"]): i for i in AYAR["items"]}
        acilan = godot.seviye_bilgisi({"level": 15}, AYAR)[5]
        self.assertEqual(len(acilan), 4)
        self.assertEqual({(b[n]["min_level"], b[n]["type"], b[n]["race"], b[n]["in_store"]) for n, _ in acilan}, {("16", "b", "h", "1")})
        self.assertEqual({b[n]["race"] for n, _ in godot.seviye_bilgisi({"level": 7, "race": "t"}, AYAR)[5]}, {"t"})
        self.assertEqual(godot.seviye_bilgisi({"level": 99}, AYAR)[2], "")
        self.assertEqual([godot.seviye_bilgisi({"level": n}, AYAR)[6] for n in (34, 35, 99)], [0, 2, 0])  # MagicManager/onLevelUp: 36. seviyeden

    def test_atlandirma(self):  # IsoUnit/updateMove @1164-1276; @934: ahırda at yoksa giremez
        ahir = get_item_from_id(227)
        self.assertFalse(dukkan.girebilir(get_item_from_id(516), ahir, []))
        self.assertTrue(dukkan.girebilir(get_item_from_id(516), ahir, [571]))
        for yaya, atli in dukkan.BINICI.items():  # okçu atlı okçu, piyade şövalye olur; atlı daha hızlıdır
            y, b = get_item_from_id(yaya), get_item_from_id(atli)
            self.assertEqual(b["subcat_functional"], "80" if int(y["attack_range"]) > 1 else "79", yaya)
            self.assertGreater(float(b["velocity"]), float(y["velocity"]))


if __name__ == "__main__":
    unittest.main()
