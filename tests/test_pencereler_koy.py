"""Yapı pencereleri (oyun/pencereler_koy.py). Ana sınama bir değişmezdir: düğmede yazan bedel kayıttan aynen düşer, yanına birlik konan
düğme o birliği haritaya koyar. Sayıların kaynağı istemcinin bayt kodudur (pencerelerin belge dizeleri)."""

import copy
import json
import unittest
from unittest import mock

from ortak import KomutTesti

from oyun import pencereler_koy as pk
from oyun.ekonomi import timestamp_now
from oyun.pencereler import PENCERELER, Ortam
from oyun.sunucu import app

ALAN = {"g": "coins", "w": "wood", "f": "food", "s": "stone"}
YAPILAR = [23, 150, 239, 486, 416, 1463, 1233, 1255, 1345, 1346, 1394, 1284]


class PencereTemel(KomutTesti):
    def setUp(self):
        super().setUp()
        self.harita["items"] += [[n, 30 + i * 3, 40, 0, 0, 0, []] for i, n in enumerate(YAPILAR)]
        self.harita.update(coins=5_000_000, wood=500_000, stone=500_000, food=500_000, level=50)
        self.kayit["playerInfo"]["cash"] = 5000
        self.ps.update(potion=500, mana=500, deadHeroes={"533": 1, "511": 2}, resurrectableUnits=[511, 511], dragonNestActive=1, monsterNestActive=1,
                       countTimePacket=[1] * 6)
        self.harita["warehousedUnits"] = [511]

    def ac(self, ad, *deger):
        return PENCERELER[ad](Ortam(self.kayit, 0, deger))

    def var(self, tur):
        return self.ps["mana"] if tur == "m" else self.ps["potion"] if tur == "p" else self.kayit["playerInfo"]["cash"] if tur == "c" \
            else self.harita[ALAN[tur]]

    def bas(self, d):
        for k in d["komut"]:
            self.komut(k["cmd"], *[90 if a == "@x" else 91 if a == "@y" else a for a in k["args"]])

    def kart(self, ad, sira=0):
        return [k for k in self.ac(ad)["kart"] if k["dugme"]][sira]

    def hepsini_bas(self, ad):
        """Penceredeki her açık düğme, kaydın ayrı bir kopyasında."""
        n = 0
        asil = copy.deepcopy(self.kayit)
        for k in self.ac(ad).get("kart", []):
            for d in k["dugme"]:
                if not d["acik"] or not d["komut"]:
                    continue
                self.kayit.clear()
                self.kayit.update(copy.deepcopy(asil))
                once = {t: self.var(t) for t in "gwfscmp"}
                self.bas(d)
                with self.subTest(pencere=ad, kart=k["ad"], dugme=d["yazi"]):
                    self.assertNotEqual(self.kayit, asil)
                    if d["bedel"]:
                        tur, bedel = d["bedel"]
                        self.assertEqual(self.var(tur), once[tur] - bedel)
                    else:
                        self.assertGreaterEqual(self.var("c"), once["c"])
                    if d["yakin"]:
                        self.assertTrue([e for e in self.harita["items"] if e[1:3] == [90, 91]])
                n += 1
        self.kayit.clear()
        self.kayit.update(asil)
        return n

    @property
    def harita(self):
        return self.kayit["maps"][0]

    @property
    def ps(self):
        return self.kayit["privateState"]


class Pencere(PencereTemel):
    def test_bedel_dugmede_yazandir(self):
        self.assertGreaterEqual(sum(self.hepsini_bas(ad) for ad in sorted(set(pk.YAPI_PENCERESI.values()) | {"pazar", "birlikler"})), 60)

    def test_pazar_fiyati(self):  # ButtonMarket/refreshCost: taban + taban * n * 0.02; satış 0.75 katı
        o = Ortam(self.kayit)
        self.assertEqual([pk.takas_bedeli(o, "s", s, 100) for s in (False, True)], [150, 113])
        self.harita["resourcesTraded"] = {"s": 10}
        self.assertEqual([pk.takas_bedeli(o, "s", s, 100) for s in (False, True)], [180, 135])
        self.assertIn("Çevir", str(self.ac("pazar")))

    def test_ejderha_on_bakimda_buyur(self):  # PopupDragons: 10 adım, 21600 sn
        for i in range(10):
            d = self.kart("ejderha")["dugme"][0]
            self.assertEqual(d["komut"][0]["cmd"], "next_step", i)
            self.bas(d)
            k = self.kart("ejderha")
            self.assertEqual((k["dugme"][0]["bedel"], k["oran"]), (["c", 3], [i + 1, 10]))
            self.assertEqual(k["sure"], self.ps["timeStampTakeCare"] + 21600)
            self.ps["timeStampTakeCare"] = timestamp_now() - 21600
        self.bas(self.kart("ejderha")["dugme"][0])
        self.assertIn([638, 90, 91], [e[:3] for e in self.harita["items"]])
        self.assertEqual((self.ps["dragonNumber"], self.ps["stepNumber"]), (1, 0))
        self.bas(self.kart("ejderha")["dugme"][0])
        self.assertEqual(self.kart("ejderha")["dugme"][0]["bedel"], ["c", 15])  # tek sıradakiler: CASH_BIG

    def test_son_ejderhadan_sonra_yuva_kapanir(self):  # PopupDragons/init: dragonNumber > length - 1
        self.ps.update(dragonNumber=5, stepNumber=10)
        self.bas(self.kart("ejderha")["dugme"][0])
        self.assertEqual(self.ps["dragonNestActive"], 0)
        self.assertEqual(self.kart("ejderha")["ad"], "Yuvayı aç")

    def test_binici(self):  # DRAGON_RIDERS[1].steps = 5, STEP_TIME 15 saat
        self.bas(self.kart("binici")["dugme"][0])
        for _ in range(5):
            self.bas(self.kart("binici")["dugme"][0])
            self.assertEqual(self.kart("binici")["sure"], self.ps["riderTimeStamp"] + 15 * 3600)
            self.ps["riderTimeStamp"] -= 15 * 3600
        self.bas(self.kart("binici")["dugme"][0])
        self.assertIn([822, 90, 91], [e[:3] for e in self.harita["items"]])
        self.assertEqual(self.ps["riderNumber"], 0)
        self.harita["level"] = 39
        self.assertEqual(len([k for k in self.ac("binici")["kart"] if k["dugme"]]), 1)  # ikincisi 40. seviyede

    def test_ehlilestirme_uyan_ciftle(self):  # globals.DRAGONS: 649 -> binici 1, ehli hâli 832
        meydan = next(e for e in self.harita["items"] if e[0] == 1346)
        meydan[6] = [823, 649]
        self.assertFalse(any(k["dugme"] for k in self.ac("ehlilestirme")["kart"]))
        meydan[6] = [822, 649]
        self.bas(self.kart("ehlilestirme")["dugme"][0])
        self.assertEqual(meydan[6], [])
        self.assertIn([832, 90, 91], [e[:3] for e in self.harita["items"]])

    def test_tapinak(self):  # _configTemple: 12 adım, TIME_WAIT_STEP 48 saat; sonunda 2003
        self.bas(self.kart("tapinak")["dugme"][0])
        self.assertEqual(self.ps["templeStep"], [0])
        k = self.kart("tapinak")
        self.assertEqual((k["dugme"][0]["bedel"], k["sure"]), (["c", 5], self.ps["timeStampTemple"] + 48 * 3600))
        self.assertFalse(any(d["acik"] for k in self.ac("tapinak")["kart"][1:] for d in k["dugme"]))
        self.ps["timeStampTemple"] = 1
        self.assertFalse(next(k for k in self.ac("tapinak")["kart"] if "kurban" in k["ad"])["dugme"][0]["acik"])
        self.harita["items"].append([649, 3, 3, 0, 0, 0])
        self.bas(next(k for k in self.ac("tapinak")["kart"] if "kurban" in k["ad"])["dugme"][0])
        self.assertNotIn(649, [e[0] for e in self.harita["items"]])
        self.ps.update(templeStep=list(range(12)), timeStampTemple=1)
        self.bas(self.kart("tapinak")["dugme"][0])
        self.assertIn([2003, 90, 91], [e[:3] for e in self.harita["items"]])
        self.assertEqual(self.ps["templeStep"], [])

    def test_mezarlik_nufus_ister(self):  # PopupGraveyard/onBuyItem: iPopulationCurrent + population <= iPopulationMax
        self.assertTrue(self.kart("mezarlik", 1)["dugme"][0]["acik"])
        self.harita["items"] = [e for e in self.harita["items"] if e[0] == 486] + [[511, 1, 1, 0, 0, 0]] * 5
        self.assertFalse(self.kart("mezarlik", 1)["dugme"][0]["acik"])

    def test_buyu_ogrenince_mana_gelir(self):  # SelectedMagic/updateMagicEntry: adjustStatByType(manaCost, COST_MANA)
        once = self.ps["mana"]
        self.komut("buy_magic", 2, 0, 0)
        self.assertEqual(self.ps["mana"], once + 5)
        self.harita["level"] = 40
        k = {x["no"]: x for x in self.ac("buyuler")["kart"]}
        self.assertEqual((k[2]["durum"], k[2]["dugme"]), ("bilinen", []))
        # PopupWizardry/sortMagicEntries: seviyesine göre; seviyesi yeten büyü altınla ya da nakitle öğrenilir, bedeli config'teki
        self.assertEqual([x["seviye"] for x in k.values()], sorted(x["seviye"] for x in k.values()))
        self.assertEqual({x["durum"] for x in k.values() if x["seviye"] > 40}, {"kilitli"})
        for m in Ortam(self.kayit).ayar["magics"]:
            if int(m["level"]) <= 40 and m["id"] != 2:
                self.assertEqual([d["bedel"] for d in k[int(m["id"])]["dugme"]], [["g", int(m["gold"])], ["c", int(m["cash"])]], m["name"])
        self.harita["level"] = 34  # Ateş Fırtınası 35. seviyede
        self.ps["magics"] = {}
        self.assertFalse(any(k["dugme"] for k in self.ac("buyuler")["kart"]))

    def test_kitaptan_mana(self):  # PopupBuyMana: COST_MANA_GOLD 20000 altın ya da COST_MANA_CASH 1 nakit, MANA_PER_PURCHASE 5
        for d, bedel in zip(self.ac("buyuler")["hepsi"], (["g", 20000], ["c", 1])):
            once, para = self.ps["mana"], self.var(bedel[0])
            self.assertEqual(d["bedel"], bedel)
            self.bas(d)
            self.assertEqual((self.ps["mana"], self.var(bedel[0])), (once + 5, para - bedel[1]))

    def test_menudeki_sayi_bekleyen_oduldur(self):
        def rozet():
            return {k["ad"]: k["rozet"] for k in self.ac("menu")["kart"]}
        self.ps["collections"] = [[0] * 6 for _ in range(30)]
        for k in self.ac("menu")["kart"]:
            self.assertEqual(app.test_client().get("/godot/" + k["resim"]).status_code, 200, k["ad"])
        once = rozet()
        self.assertEqual(once["Koleksiyonlar"], 0)
        self.ps["collections"][2] = [0, 1, 1, 1, 1, 1]
        self.ps["collections"][4] = [0, 1, 1, 1, 1, 0]
        self.assertEqual(rozet(), {**once, "Koleksiyonlar": 1})  # dört parçalı olan sayılmaz
        self.assertEqual(once["Görevler"], sum(bool(k["dugme"]) for k in self.ac("gorevler")["kart"]))

    def test_dart(self):
        """PopupDarts: dağılım 1-1-4-4-7-8; karıştırma Park-Miller üreteci (1 tohumuyla bilinen dizisi 16807, 282475249, 1622650073)."""
        self.assertEqual(sorted(pk.balonlar(5)), [0, 1, 2, 2, 2, 2, 3, 3, 3, 3] + [4] * 7 + [5] * 8)
        self.assertEqual(pk.balonlar(1)[:3], [0, 2, 5])
        an = 1357000000  # 2013: son liste (33) geçerli
        with mock.patch.object(pk, "timestamp_now", return_value=an), mock.patch.object(self.komutlar, "timestamp_now", return_value=an):
            v = self.ac("dart")
            self.assertEqual((v["durum"], [b[2] for b in v["balon"]], [u[2] for u in v["odul"]]), ("yeni", [None] * 25, [False] * 6))
            self.bas(v["basla"])
            v = self.ac("dart")
            self.assertEqual((v["durum"], {json.dumps(b[2]["bedel"]) for b in v["balon"]}), ("bedava", {"[]"}))
            d = v["balon"][17][2]  # oyuncu hangi balonu seçerse o patlar
            odul = json.loads(d["komut"][1]["args"][0])[0]
            self.assertEqual(d["cikan"][0][0], odul)
            self.bas(d)
            self.assertEqual((self.ps["gifts"][odul], self.ps["dartsBalloonsShot"]), (1, [17]))
            v = self.ac("dart")
            self.assertEqual((v["durum"], [i for i, b in enumerate(v["balon"]) if b[1]], [u[0] for u in v["odul"] if u[2]]), ("parali", [17], [odul]))
            nakit = self.var("c")
            for i in range(25):
                if i != 17:
                    d = self.ac("dart")["balon"][i][2]
                    self.assertEqual(d["bedel"], ["c", 20])
                    self.bas(d)
            self.assertEqual(sorted(self.ps["dartsBalloonsShot"]), list(range(25)))
            self.assertEqual(self.var("c"), nakit - 24 * 20)
            self.assertEqual(self.ps["gifts"][837], 1)  # ek ödül bir kez
            v = self.ac("dart")
            self.assertEqual((v["durum"], any(b[2] for b in v["balon"]), v["ek"][2], all(u[2] for u in v["odul"])), ("bitti", False, True, True))
            self.assertEqual(sum(self.ps["gifts"]), 26)

    def test_dart_ertesi_gun_bedava(self):
        """Base: yeni günde bedava atış (darts_new_free) ilk atışla birlikte alınır, nakit düşmez; gün içinde ikinci kez verilmez."""
        an = 1357000000
        self.ps.update(timeStampDartsReset=an - 100, timeStampDartsNewFree=an - 86400, dartsHasFree=False, dartsBalloonsShot=[3], dartsRandomSeed=5, dartsGotExtra=False)
        with mock.patch.object(pk, "timestamp_now", return_value=an), mock.patch.object(self.komutlar, "timestamp_now", return_value=an):
            v, nakit = self.ac("dart"), self.var("c")
            self.assertEqual((v["durum"], v["balon"][0][2]["bedel"]), ("bedava", []))
            self.bas(v["balon"][0][2])
            self.assertEqual((self.var("c"), self.ps["timeStampDartsNewFree"], self.ps["dartsHasFree"]), (nakit, an, False))
            self.assertEqual(self.ac("dart")["durum"], "parali")

    def test_dart_yeni_liste_tahtayi_doldurur(self):
        """PopupDarts/checkForDartsReset: yeni liste gelince balonların ve ödüllerin hepsi yerine döner; başlamadan balon patlamaz."""
        self.ps.update(timeStampDartsReset=1, dartsHasFree=False, dartsBalloonsShot=list(range(25)), dartsRandomSeed=5, dartsGotExtra=True)
        v = self.ac("dart")
        self.assertEqual((v["durum"], [b[1:] for b in v["balon"]], [u[2] for u in v["odul"]], v["ek"][2]), ("yeni", [[False, None]] * 25, [False] * 6, False))

    def _dostlu(self, no, n, an=0):
        self.harita["items"].append([no, 80, 80, 0, an, 0, [], {"si": [0] * n}])
        return self.harita["items"][-1]

    def _ikinci(self, ad, sira=0):
        return [k for k in self.ac(ad, 80, 80)["kart"] if k["dugme"]][sira]

    def test_dost_pazari(self):  # Config.RESOURCES_MARKET_PER_ALLY 125; IsoElement/collect @284-305: si.length + 1
        e = self._dostlu(266, 0)
        self.bas(self._ikinci("dost_pazari", 1)["dugme"][0])
        self.assertEqual(self.harita["resourceAlliesMarket"], "s")
        self.assertFalse(any(d["yazi"] == "Topla" for k in self.ac("dost_pazari")["kart"] for d in k["dugme"]))
        self.bas(self._ikinci("dost_pazari")["dugme"][1])
        self.assertEqual(self.ac("dost_pazari")["kart"][1]["oran"], [1, 8])
        once = self.var("s")
        self.komut("finish_si", 80, 80, 0, 266)  # bir gün dolmadan kaynak gelmez
        self.assertEqual(self.var("s"), once)
        e[7]["si"], e[4] = [0] * 3, timestamp_now() - 86400
        self.bas(self._ikinci("dost_pazari")["dugme"][0])
        self.assertEqual((self.var("s"), self.harita["resourceAlliesMarket"]), (once + 500, "n"))
        self.assertEqual(len(self.ac("dost_pazari")["kart"]), 4)

    def test_yuvarlak_masa(self):  # PopupSocialFeeds/onOpenBuilding: 4 -> 1000 altın, 6 -> 100 tecrübe, 8 -> kahraman
        for n, beklenen in ((4, (1000, 0, 0)), (6, (1000, 100, 0)), (8, (1000, 100, 1))):
            e = self._dostlu(389, n)
            once = self.var("g"), self.harita.get("xp", 0), sum(self.ps.get("gifts") or [])
            self.bas(self._ikinci("yuvarlak_masa")["dugme"][0])
            self.assertEqual((self.var("g") - once[0], self.harita["xp"] - once[1], sum(self.ps.get("gifts") or []) - once[2]), beklenen)
            self.assertEqual(e[7]["si"], [])
            self.assertGreater(self.ac("yuvarlak_masa")["kart"][0]["sure"], timestamp_now())
            e[7]["si"] = [0] * 8
            self.assertEqual(self.ac("yuvarlak_masa")["kart"][0]["dugme"], [])  # ödül günde bir
            self.harita["items"].remove(e)

    def test_ulu_kilise(self):  # dört dost +10 nüfus (POPULATION_INCREASE), en çok 5 kez
        from oyun import dukkan
        e = self._dostlu(470, 3)
        self.assertEqual(self._ikinci("ulu_kilise")["dugme"][0]["komut"][0]["cmd"], "dosttan_iste")
        once = dukkan.nufus(self.harita, {}, Ortam(self.kayit).binalar)[1]
        for i in range(1, 6):
            e[7]["si"] = [0] * 4
            self.bas(self._ikinci("ulu_kilise")["dugme"][0])
            self.assertEqual((e[7]["si"], self.harita["increasedPopulation"]), ([], i))
        self.assertEqual(dukkan.nufus(self.harita, {}, Ortam(self.kayit).binalar)[1], once + 50)
        self.assertEqual(self.ac("ulu_kilise")["kart"][0]["dugme"], [])
        self.komut("increase_population", 0)
        self.assertEqual(self.harita["increasedPopulation"], 5)

    def test_askere_alma(self):  # recruitment_prices: 1 -> 556, bir dost; 4 -> 569,569, iki dost
        e = self._dostlu(387, 3)
        self.bas(self._ikinci("askere_alma", 1)["dugme"][0])
        self.assertEqual((self.ps["gifts"][556], len(e[7]["si"])), (1, 2))
        k = self.ac("askere_alma")["kart"]
        self.assertEqual((k[1]["dugme"], k[4]["dugme"][0]["acik"], k[6]["dugme"][0]["acik"]), ([], True, False))

    def test_sosyal_yapi_ve_zirve(self):
        from oyun import godot
        e = self._dostlu(224, 2)
        self.assertEqual(godot.mesgul(e, {}), 2)
        self.bas(self._ikinci("sosyal")["dugme"][1])  # worker_cost 3
        self.bas(self._ikinci("sosyal")["dugme"][0])
        self.assertEqual(godot.mesgul(e, {}), 0)
        self.harita["items"].remove(e)
        e = self._dostlu(234, 9)
        self.assertFalse(self._ikinci("sosyal")["dugme"][0]["acik"])  # konak 3 kişilik
        self.harita["items"] += [[2, 70, 70, 0, 0, 0]] * 2
        self.assertEqual(godot.mesgul(e, {}), 0)
        d = self._ikinci("sosyal")["dugme"][0]
        self.assertTrue(d["acik"])
        self.bas(d)
        self.assertEqual(sum(x[0] == 576 for x in self.harita["items"]), 9)  # spawnAlliedTroops: 3 x 3

    def test_dosttan_iste_bot_yardimidir(self):
        from oyun import bot_yardim, godot
        e = self._dostlu(387, 0)
        veri = {"commands": self._ikinci("askere_alma")["dugme"][0]["komut"] + [{"cmd": "ping", "args": []}]}
        with mock.patch.object(bot_yardim, "_botlar", return_value=["5"]):
            self.assertEqual(godot._dosttan_iste(self.kayit, copy.deepcopy(veri)), "Bir dost yardıma geldi.")
            self.assertIn("yarın", godot._dosttan_iste(self.kayit, veri))
        self.assertEqual((e[7]["si"], [k["cmd"] for k in veri["commands"]]), (["5"], ["ping"]))

    def test_koyde_dugmesi_cikar(self):
        from oyun import godot
        self.assertEqual(godot._pencereli({"23", "1463", "1"}, Ortam(self.kayit).binalar), {"23": "pazar", "1463": "zaman"})
        for ad in list(pk.YAPI_PENCERESI.values()) + list(pk.ISLEV_PENCERESI.values()):
            self.assertIn(ad, PENCERELER)
        with app.test_client().get("/godot/v/market.png") as y:
            self.assertEqual(y.status_code, 200)


if __name__ == "__main__":
    unittest.main()
