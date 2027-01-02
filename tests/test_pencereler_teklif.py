"""Ruh Karıştırıcı, paketler, teklifler, Ada Ocağı, pazartesi ödülü, hava durumu (oyun/pencereler_teklif.py). Beklenen değerlerin kaynağı
1.4.07 istemcisinin bayt kodu (belge dizelerinde adı geçen işlevler) ve config'tir; ana değişmez: düğmede yazan bedel kayıttan düşer."""

import json
import math
import time
import unittest
from unittest import mock

from test_pencereler_koy import PencereTemel

from oyun import godot, hedefler, komutlar, pencereler_teklif as pt
from oyun.config import get_item_from_id
from oyun.ekonomi import timestamp_now
from oyun.pencereler import Ortam
from oyun.sunucu import app
from oyun.zaman import zaman_olcegi

GUN = 86400


class TeklifTemel(PencereTemel):
    def setUp(self):
        super().setUp()
        self.harita["items"] += [[1529, 60, 60, 0, 0, 0, [], {}], [373, 64, 60, 0, 0, 0, []]]
        self.ps["numDayLogged"] = 1

    def bas(self, d):
        """Sunucunun çevirdiği iş de düğmedeki gibi: önce çevrilir, sonra uygulanır."""
        veri = {"commands": json.loads(json.dumps(d["komut"]))}
        if [k["cmd"] for k in veri["commands"]] == ["dosttan_iste"]:
            godot._dosttan_iste(self.kayit, veri)
        self.yazi, self.cikan = godot._sunucu_islerini_cevir(self.kayit, veri)
        super().bas({"komut": veri["commands"]})
        return veri["commands"]

    def acik(self, *anahtar, bitis=GUN):
        t = timestamp_now()
        return mock.patch.object(pt, "teklif_pencereleri", lambda seviye: {a: (t - 10, bitis + 10) for a in anahtar})

    def is_(self, *a):
        return self.bas({"komut": [{"cmd": "sunucu_isi", "args": list(a)}]})

    def dugmesi(self, ad, yazi, *deger):
        return [d for k in self.ac(ad, *deger)["kart"] for d in k["dugme"] if d["yazi"] == yazi]


class Bedel(TeklifTemel):
    def test_dugmede_yazan_bedel_dusmeli(self):
        n = 0
        for guc in ("paketler", "kampanyalar", "hava", "iksirler"):
            with mock.patch.object(pt.random, "choice", lambda L: L[0]):
                n += self.hepsini_bas(guc)
        self.assertGreaterEqual(n, 35)
        with self.acik(("viral", 1), ("viral", 3), ("ada", 1), ("viral", 2)):
            self.assertGreaterEqual(self.hepsini_bas("dost_teklifi"), 4)
            self.assertGreaterEqual(self.hepsini_bas("ada"), 6)


class Kazan(TeklifTemel):
    def koy(self, *nolar):
        e = next(e for e in self.harita["items"] if e[0] == 1529)
        e[6] = list(nolar)
        return e

    L = [{"id": str(i), "breeding_order": str(i)} for i in range(1, 447)]
    SEV = [{"order_increment": n} for n in (1, 1, 2, 3, 4, 4)]

    def sonuc(self, a, b, guc=0, zar=lambda x, y: x):
        return pt.kazan_sonucu(self.L, [a, b], guc, self.SEV, zar)

    def test_sonucun_gucu(self):
        # getResultPower: ceil(az*0.3 + cok*0.7), en az 10, üstüne 0..11; en güçlüye eşitse +1
        self.assertEqual(self.sonuc(100, 200), 170)
        self.assertEqual(self.sonuc(1, 2), 10)
        self.assertEqual(self.sonuc(1, 2, zar=lambda x, y: y - 0.01), 21)
        self.assertEqual(self.sonuc(200, 200), 201)
        self.assertEqual(self.sonuc(420, 430), 400)  # 400 üstü: 400 ile en yüksek arasında rastgele
        self.assertEqual(self.sonuc(420, 430, zar=lambda x, y: y if x else 0), 446)

    def test_guclendirme(self):
        # 170 -> (171)+1 -> (173)+2 -> (176)+3; applyPowerup: her adım order_increment kadar ileri; konanlar ve önceki sonuçlar atlanır
        self.assertEqual([self.sonuc(100, 200, g) for g in (1, 2, 3)], [172, 175, 179])

    def test_karistir_al(self):
        self.koy(511, 512)
        self.assertFalse(self.dugmesi("kazan", "Karıştır", 60, 60, 0) is None)
        d = self.dugmesi("kazan", "Karıştır", 60, 60, 3)[0]
        self.assertEqual(d["bedel"], ["c", 1 + 2 + 4])  # SOUL_MIXER_POWERUPS_LEVELS
        nakit, sonuc = self.var("c"), pt._kazan(Ortam(self.kayit, 0, [60, 60]), 3)[2]
        self.bas(d)
        self.assertEqual(self.var("c"), nakit - 7)
        self.assertEqual(self.dugmesi("kazan", "Hemen", 60, 60)[0]["bedel"][0], "c")
        self.bas(self.dugmesi("kazan", "Hemen", 60, 60)[0])
        self.harita["items"] = [e for e in self.harita["items"] if e[0] not in (511, 512, sonuc)]
        self.bas(self.dugmesi("kazan", "Al", 60, 60)[0])
        cikan = sorted(e[0] for e in self.harita["items"] if e[1:3] == [90, 91])
        self.assertEqual(cikan, sorted([511, 512, sonuc]))  # onBtnGet: popAll, koyduğun birlikler geri döner
        self.assertEqual(next(e for e in self.harita["items"] if e[0] == 1529)[6], [])

    def test_pencereden_secilen_birlik(self):
        """PopupGenericUnitSelector/getArmy: yalnız breeding_order > 0 olan birlikler, türüne göre. onUnitSelected -> PushUnit, onBtnRemove -> PopUnit."""
        self.koy()
        self.harita["items"] = [e for e in self.harita["items"] if e[0] == 1529] + [[511, 1, 1, 0, 0, 0], [511, 2, 1, 0, 0, 0], [512, 3, 1, 0, 0, 0],
                                                                                [1, 9, 9, 0, 0, 0], [500, 5, 1, 0, 0, 0]]
        koylu = Ortam(self.kayit).esya(500)
        self.assertLessEqual(int(koylu.get("breeding_order") or 0), 0)
        v = self.ac("kazan", 60, 60)
        self.assertEqual((v["durum"], sorted([a[0], a[2]] for a in v["liste"])), ("sec", [[511, 2], [512, 1]]))
        self.komut("push_unit", 1, 1, 511, 60, 60, 0)
        v = self.ac("kazan", 60, 60)
        self.assertEqual((v["durum"], [i[0] for i in v["icinde"]], sorted([a[0], a[2]] for a in v["liste"])), ("sec", [511], [[511, 1], [512, 1]]))
        self.komut("push_unit", 3, 1, 512, 60, 60, 0)
        v = self.ac("kazan", 60, 60)
        self.assertEqual((v["durum"], v["liste"]), ("hazir", []))  # iki yer de dolu: seçilecek kalmaz
        self.assertEqual(v["kart"][0]["ad"], Ortam(self.kayit).esya(v["sonuc"])["name"])
        self.komut("pop_unit", 60, 60, 0, 511, 7, 7, 0)
        self.assertEqual(self.ac("kazan", 60, 60)["durum"], "sec")

    def test_halleri(self):
        self.koy(2048, 511)
        self.harita["level"] = 19
        self.harita["items"].append([511, 1, 1, 0, 0, 0])
        v = self.ac("kazan", 60, 60)
        self.assertEqual((v["durum"], v["kart"], v["liste"]), ("kilitli", [], []))  # iki yer dolu: seçilecek yok
        self.koy(511, 512)
        self.bas(self.dugmesi("kazan", "Karıştır", 60, 60)[0])
        v = self.ac("kazan", 60, 60)
        self.assertEqual(v["durum"], "pisiyor")
        self.assertEqual(v["kart"][0]["sure"] - timestamp_now(), v["toplam"])  # çubuk boştan başlar
        for k in self.ps["barracksQueues"].values():
            k["ts"] = 1
        self.assertEqual(self.ac("kazan", 60, 60)["durum"], "al")
        self.harita["items"] = [e for e in self.harita["items"] if e[0] != 1529]
        v = self.ac("kazan", 60, 60)
        self.assertEqual((v["durum"], v["kart"], v["liste"]), ("yok", [], []))

    def test_sure_ve_hizlandirma_sunucununkiyle_ayni(self):
        """Süre ve "Hemen"in bedeli: kuyruğun kendisi (sm_training_time / zaman ölçeği), başlamış her saat bir nakit (GOD-31)."""
        self.koy(515, 569)
        self.bas(self.dugmesi("kazan", "Karıştır", 60, 60)[0])
        k = next(iter(self.ps["barracksQueues"].values()))
        sure = int(float(get_item_from_id(int(k["unit"]))["sm_training_time"]) / zaman_olcegi())
        v = self.ac("kazan", 60, 60)["kart"][0]
        self.assertEqual(v["sure"], k["ts"] + sure)
        self.assertEqual(godot.koy_bilgisi(self.kayit)["karisan"], {"60,60": k["ts"] + sure})
        nakit = self.var("c")
        self.bas(v["dugme"][0])
        self.assertEqual(nakit - self.var("c"), v["dugme"][0]["bedel"][1])
        self.assertEqual(nakit - self.var("c"), math.ceil(sure / 3600))

    def test_bedava_kazan(self):
        """IsoEngine/checkSoulMixer: SOUL_MIXER_MIN_LEVEL (8); haritada ya da depoda varsa verilmez."""
        self.koy()
        kazan = lambda: godot.koy_bilgisi(self.kayit)["kazan"]  # noqa: E731
        self.harita["level"] = 8
        self.assertEqual(kazan(), [])
        self.harita["items"] = [e for e in self.harita["items"] if e[0] != 1529]
        self.assertEqual(kazan(), [1529, 59, 59])
        self.assertIn("1529", godot.koy_bilgisi(self.kayit)["gerekli"])
        self.assertIn("boş yer", self.ac("kazan")["kucuk"][1])
        self.harita["level"] = 7
        self.assertEqual(kazan(), [])
        self.assertIn("8. seviyede", self.ac("kazan")["kucuk"][1])
        self.harita["level"] = 8
        self.ps["gifts"] = [0] * 1529 + [1]
        self.assertEqual(kazan(), [])
        self.assertIn("depoda", self.ac("kazan")["kucuk"][1])

    def test_kazan_ne_zaman_kucuk_pencere(self):
        self.koy()
        self.harita["items"] = [e for e in self.harita["items"] if e[0] == 1529] + [[2048, 1, 1, 0, 0, 0]]
        self.harita["level"] = 19
        v = self.ac("kazan", 60, 60)
        self.assertEqual(([a[3] for a in v["liste"]], "kucuk" in v), ([True], False))  # checkLegacy: 20'den önce kilitli görünür
        self.harita["level"] = 20
        self.assertEqual([a[3] for a in self.ac("kazan", 60, 60)["liste"]], [False])
        self.harita["items"].pop()
        self.assertIn("ocaklarda", self.ac("kazan", 60, 60)["kucuk"][1])

    def test_karistirmak_gorevi_sayar(self):
        """PopupSoulMixer/onBtnMix @124: SIG_UNIT_MIXED -> GoalSoulMixerGet/onMix."""
        o = hedefler.olaylar("push_queue_unit", [60, 60, 1529, 574, 1, 0], {})
        self.assertEqual(o, [("karistir", {}, 1)])
        self.assertTrue(hedefler.sayar("soulmixer_mix_unit", {}, o[0][0], o[0][1]))
        self.assertEqual(hedefler.olaylar("push_queue_unit", [60, 60, 47, 510, 1, 1], {}), [])

    def test_pencereyi_acip_kapamak_sonucu_degistirmez(self):
        self.koy(511, 512)
        self.assertEqual(len({self.ac("kazan", 60, 60, 2)["kart"][0]["ad"] for _ in range(8)}), 1)

    def test_eski_ejderha_yirminci_seviyede(self):
        self.koy(2048, 511)
        self.harita["level"] = 19
        self.assertEqual(self.dugmesi("kazan", "Karıştır", 60, 60), [])
        self.harita["level"] = 20
        self.assertEqual(len(self.dugmesi("kazan", "Karıştır", 60, 60)), 1)


class Paket(TeklifTemel):
    def paket(self, no):
        return next(p for p in Ortam(self.kayit).ayar["unit_packs"] if p["id"] == no)

    def test_cikan_birlik_paketin_havuzundan(self):
        o = Ortam(self.kayit)
        p = self.paket(3)
        havuz = {int(c["id"]) for c in p["custom"]}
        self.assertTrue(all(set(pt.paketten(o, p)) <= havuz for _ in range(50)))
        zorlu = self.paket(2)  # custom 1.5, tür "2" 8.5: ağırlık 10 üzerinden
        ozel = {int(c["id"]) for c in zorlu["custom"]}
        tur2 = {int(b["id"]) for b in o.ayar["items"] if str(b.get("pack_category")) == "2"}
        zarlar = iter([0.0, 0.14, 0.0, 0.0, 0.16, 0.0])
        self.assertIn(pt.paketten(o, zorlu, lambda: next(zarlar))[0], ozel)
        self.assertIn(pt.paketten(o, zorlu, lambda: next(zarlar))[0], tur2)

    def test_sinir_ve_para(self):
        self.is_("paket", 1, 1)
        self.assertIn("Çıkan", self.yazi)
        self.assertEqual(self.is_("paket", 1, 1), [])  # max_purchable 1
        self.assertNotIn(self.paket(1)["name"], [k["ad"] for k in self.ac("paketler")["kart"]])
        self.kayit["playerInfo"]["cash"] = 7
        self.assertEqual(self.is_("paket", 3, 1), [])  # 8 nakit ister
        self.assertEqual(self.is_("paket", 3, 9), [])  # MAX_PACKS_ALLOWED_TO_BUY 8

    def test_super_kutu(self):
        # buySuperPack: 1, 2, 4 birlik; büyüğünün ilki ilk (çok nadir) gruptan; kaynak da verilir (65: 5 mana)
        p = next(p for p in Ortam(self.kayit).ayar["offer_packs"] if p["id"] == 65)
        for mod, n, bedel in ((0, 1, 60), (1, 2, 100), (2, 4, 200)):
            nakit, mana = self.var("c"), self.ps["mana"]
            k = self.is_("super_kutu", 65, mod)
            cikan = [int(x) for x in k[0]["args"][2].split(",")]
            self.assertEqual((len(cikan), nakit - self.var("c"), self.ps["mana"] - mana), (n, bedel, 5))
        self.assertIn(cikan[0], p["items"][0])

    def test_gizemli_kutu_birligi_bir_kez_verir(self):
        with mock.patch.object(pt.random, "random", lambda: 0.5):  # 35 <= 50 < 70: ikinci
            k = self.is_("kutu", 11)
        self.assertEqual([x["cmd"] for x in k], ["buy_offer_pack"])
        self.assertEqual(k[0]["args"][2], 662)
        self.assertEqual(self.ps["gifts"][662], 1)


class Zamanli(TeklifTemel):
    PAZAR = time.mktime((2027, 1, 3, 12, 0, 0, 0, 0, -1))

    def test_pazartesi(self):
        o = Ortam(self.kayit)
        self.assertEqual([pt.haftalik_durum(o, self.PAZAR + i * GUN) for i in range(-1, 3)], ["", "yarin", "hazir", ""])
        self.ps["timeStampMondayBonus"] = int(self.PAZAR + GUN + 60)
        self.assertEqual(pt.haftalik_durum(o, self.PAZAR + GUN), "alindi")
        self.assertEqual(pt.haftalik_durum(o, self.PAZAR + 8 * GUN), "hazir")

    def test_pazartesi_odulu(self):
        with mock.patch.object(pt, "haftalik_durum", lambda o: "hazir"), mock.patch.object(pt.random, "choice", lambda L: L[2]):
            nakit = self.var("c")
            self.is_("haftalik")
        self.assertEqual(self.var("c"), nakit + 5)  # MONDAY_BONUS_REWARDS[2]
        with mock.patch.object(pt, "haftalik_durum", lambda o: "alindi"):
            self.assertEqual(self.is_("haftalik"), [])

    def test_haftalik_pencere_halleri(self):
        for durum, kart, kucuk in (("hazir", 3, False), ("yarin", 0, False), ("", 0, False), ("alindi", None, True)):
            with mock.patch.object(pt, "haftalik_durum", lambda o: durum):
                v = self.ac("haftalik")
            self.assertEqual(("kucuk" in v, None if kucuk else len(v["kart"])), (kucuk, kart))
            if not kucuk:  # MONDAY_BONUS_REWARDS: 2500 altın, birlik, 5 nakit
                self.assertEqual([x[:2] for x in v["odul"]], [["g", 2500], ["u", 0], ["c", 5]])

    def test_kampanya_sayfasi_verdigini_gosterir(self):
        """Sayfada ve alınca gösterilen birlikler, adetler ve kaynaklar kayda yazılanlarla aynıdır."""
        for s in self.ac("kampanyalar")["sayfa"]:
            if s["tur"] != "al":
                continue
            once = {t: self.var(t) for t in "gwsfm"}
            hediye = list(self.ps["gifts"]) + [0] * 9999
            self.bas(s["dugme"][0])
            yeni = {i: n - hediye[i] for i, n in enumerate(self.ps["gifts"]) if n - hediye[i]}
            with self.subTest(s["ad"]):
                self.assertEqual(yeni, {i: n for i, _, n, _ in s["birlik"]})
                self.assertEqual({t: self.var(t) - once[t] for t in "gwsfm" if self.var(t) != once[t]}, dict(s["kaynak"]))
                self.assertEqual([c[0] for c in s["dugme"][0]["cikan"]], [b[0] for b in s["birlik"]] + [k[0] for k in s["kaynak"]])

    def test_ilk_alim(self):
        self.ps.update(firstPurchaseTimestamp=0, numDayLogged=3)
        self.assertFalse(pt.ilk_alim_acik(Ortam(self.kayit)))
        self.ps["numDayLogged"] = 2
        self.bas(self.dugmesi("ilk_alim", "Teklifi aç")[0])
        nakit = self.var("c")
        self.bas(self.dugmesi("ilk_alim", "Al")[0])
        self.assertEqual(self.var("c"), nakit - 28)  # POPUP_FIRST_PURCHASE_OFFER_COST
        self.assertNotIn("kart", self.ac("ilk_alim"))

    def test_dost_teklifi_bir_kez(self):
        with self.acik(("viral", 3)):
            self.assertEqual(self.is_("viral_odul", 3), [])
            self.bas(self.dugmesi("dost_teklifi", "Hepsini doldur")[0])
            self.assertEqual([k["cmd"] for k in self.bas(self.dugmesi("dost_teklifi", "Ödülü al")[0])], ["store_add_items", "reward_viral_offer"])
            self.assertEqual(self.ac("dost_teklifi")["kart"], [])
            self.assertEqual(self.is_("viral_odul", 3), [])
        self.assertEqual(self.ac("dost_teklifi")["kart"], [])

    def test_ada(self):
        self.assertEqual(self.ac("ada").get("kart"), None)
        self.assertEqual(self.is_("cekic"), [])
        with self.acik(("ada", 1), ("viral", 2)):
            self.bas(self.dugmesi("ada", "Vur")[0])
            self.assertEqual((self.dugmesi("ada", "Vur"), self.is_("cekic")), ([], []))  # 90000 sn bekler
            self.assertEqual(self.is_("ada_odul", 2272), [])
            self.bas(self.dugmesi("ada", "Al")[0])  # hepsini tamamla
            self.assertEqual([k["cmd"] for k in self.is_("ada_odul", 2272)], ["collect_game_reward_given", "store_add_items"])
            self.assertEqual(self.is_("ada_odul", 2272), [])
            self.assertEqual(self.is_("ada_odul", 2269)[-1]["cmd"], "reward_viral_offer")
            self.assertEqual(self.ac("ada").get("kart"), None)

    def test_ada_malzemesi_duser(self):
        # generate: 3^(kalan/7) * şans; demirin şansı üretim süresi / 8 saat, diş 0.25 ve 300 sn bekleme
        o = Ortam(self.kayit)
        sekiz = [{"cp": 4}]
        self.assertEqual(pt.ada_dusen(o, sekiz, 1, lambda: 0), [])
        with self.acik(("ada", 1)):
            sinir = 3 ** (25 / 7) / 100
            self.assertEqual(pt.ada_dusen(o, sekiz, 0, lambda: sinir - 1e-6), [3])
            self.assertEqual(pt.ada_dusen(o, sekiz, 0, lambda: sinir + 1e-6), [])
            self.assertEqual(pt.ada_dusen(o, [{"cp": 2}], 0, lambda: sinir / 8 + 1e-6), [])
            self.assertEqual(pt.ada_dusen(o, [{"cp": 0}], 0, lambda: 0), [])
            self.assertEqual(pt.ada_dusen(o, [], 5, lambda: sinir / 4 - 1e-6), [2])
            self.assertEqual(pt.ada_dusen(o, [], 5, lambda: sinir / 4 + 1e-6), [])
            self.ps["collectGame"] = {"2": {"id": 2, "counter": 1, "timestamp": timestamp_now() - 100}, "3": {"id": 3, "counter": 25}}
            self.assertEqual(pt.ada_dusen(o, sekiz, 5, lambda: 0), [])

    def test_hava_adlari_oyunun_kendi_yazisi(self):
        """POPUP_METEO_* (1.4.07 yazı tablosu); resim sırası GameStatic.IMAGES_THEMES: NIEVE karlıdır, bozkır değil."""
        adlar = {k["resim"].split("/")[-1]: k["ad"] for k in self.ac("hava")["kart"][1:]}
        self.assertEqual((adlar["NIEVE.jpg"], adlar["DESIERTO.jpg"], adlar["nubes.jpg"]), ("Karlı Ovalar", "Güneşli Çöl", "Bulutlu Gökler"))

    def test_hava(self):
        d = self.dugmesi("hava", "Aç")[0]
        self.bas(d)
        self.assertEqual(self.harita["skin"], 1)
        self.harita["items"].append([19, 80, 80, 0, 0, 0, []])
        self.assertEqual({e[4] for e in godot.koy_bilgisi(self.kayit)["esya"] if e[0] == 19}, {2})  # IsoElement/setGraphic: skinMap + 1
        self.assertEqual(len(self.dugmesi("hava", "Aç")), 4)
        self.assertEqual(self.dugmesi("hava", "Uygula")[0]["bedel"], [])

    def test_iksir(self):
        self.assertTrue(self.dugmesi("iksirler", "Dene"))
        with mock.patch("oyun.istemci.random.random", lambda: 0.19):  # kalfa 1/5
            self.is_("iksir", 1)
        self.assertEqual((self.yazi, self.ps["kompuSpells"]), ("İksir tuttu.", 1))
        self.assertEqual(self.dugmesi("iksirler", "Dene"), [])
        self.bas(self.dugmesi("iksirler", "Hemen")[0])
        self.assertTrue(self.dugmesi("iksirler", "Dene"))


class Uc(TeklifTemel):
    def setUp(self):
        super().setUp()
        komutlar._SON_PAKET.clear()
        godot._son_istek.clear()
        for hedef, deger in (("_oturumdaki_kayit", lambda: ("test", self.kayit)), ("save_session", lambda uid: None)):
            y = mock.patch.object(godot, hedef, deger)
            y.start()
            self.addCleanup(y.stop)

    def yolla(self, no, *liste):
        with app.test_client() as c:
            return c.post("/godot/komut", json={"first_number": no, "commands": [{"cmd": k, "args": a} for k, a in liste]}).get_json()

    def test_yaniti_ulasmayan_paket_iki_kez_acilmaz(self):
        nakit = self.var("c")
        self.assertIn("Çıkan", self.yolla(7, ("sunucu_isi", ["paket", 3, 1]))["bildirim"])
        self.yolla(7, ("sunucu_isi", ["paket", 3, 1]))
        self.assertEqual((self.var("c"), sum(self.ps["gifts"])), (nakit - 8, 1))
        self.yolla(8, ("sunucu_isi", ["paket", 3, 1]))
        self.assertEqual((self.var("c"), sum(self.ps["gifts"])), (nakit - 16, 2))

    def test_ondalikli_numara_tam_sayi_sayilir(self):
        """Godot'un JSON'u 33'ü 33.0 diye geri yollar (motorda görüldü: kampanya alınınca nakit düşmüyor, birlik gelmiyordu)."""
        nakit = self.var("c")
        y = self.yolla(30, ("buy_offer_pack", [0.0, 33.0]))  # offer_packs 33: 45 nakit, dört yapı
        self.assertEqual((self.var("c"), [self.ps["gifts"][i] for i in (1358, 1359, 1360, 1361)], y["cikan"]), (nakit - 45, [1] * 4, []))
        y = self.yolla(31, ("sunucu_isi", ["super_kutu", 65.0, 2.0]))
        self.assertEqual((self.var("c"), len(y["cikan"])), (nakit - 245, 4))
        self.assertEqual(godot._tamsayili([1.5, {"a": 2.0}, "3.0", True]), [1.5, {"a": 2}, "3.0", True])
        self.yolla(32, ("unit_collections_completed", [12.0]))
        self.assertEqual(self.ps["unitCollectionsCompleted"][-1], "12")

    def test_dosttan_istenen_bildirilir(self):
        with mock.patch.object(godot, "_dosttan_iste", lambda kayit, veri: "Bir dost yardıma geldi."):
            y = self.yolla(40, ("ping", []))
        self.assertEqual((y["bildirim"], y["cikan"]), ("Bir dost yardıma geldi.", []))

    def test_cikanlar_en_iyisi_sonda(self):
        """PopupOpenPack en iyiyi sona bırakır: UnitPacksManager/selectUnits sortOn group (pack_category)."""
        o = Ortam(self.kayit)
        iyi = next(int(b["id"]) for b in o.ayar["items"] if str(b.get("pack_category")) == "2")
        kotu = next(int(b["id"]) for b in o.ayar["items"] if not b.get("pack_category"))
        self.assertEqual([c[0] for c in pt.cikanlar(o, [("buy_unit_pack", [3, 2]), ("store_add_items", [json.dumps([iyi, kotu])])])], [kotu, iyi])
        self.assertEqual(pt.cikanlar(o, [("weekly_reward", ["c", 5])]), [["c", "5 nakit", 0]])
        self.assertEqual(pt.cikanlar(o, [("weekly_reward", ["g", 2500])]), [["g", "2.500 altın", 0]])
        self.assertEqual(pt.cikanlar(o, [("weekly_reward", ["u", 784])])[0][:2], [784, o.esya(784)["name"]])
        self.assertEqual(pt.cikanlar(o, [("buy_offer_pack", [0, 11, 662])])[0][0], 662)

    def test_bozuk_is_sunucuyu_dusurmez(self):
        for i, a in enumerate((["yok"], ["paket"], ["paket", "a", []], [[]], ["super_kutu", 65, 9])):
            self.assertIn("kaynak", self.yolla(20 + i, ("sunucu_isi", a)))

    def test_toplarken_ada_malzemesi(self):
        self.harita["items"].append([23, 70, 70, 0, 0, 0, [], {"cp": 4}])
        with self.acik(("ada", 1)), mock.patch.object(pt.ada_dusen, "__defaults__", (lambda: 0,)):
            y = self.yolla(1, ("collect_new", [70, 70, 0, 23, 0, 1, 0]), ("activate", [70, 70, 0, 23, 0]))
            self.assertEqual((self.ps["collectGame"]["3"]["counter"], y["bildirim"]), (1, "Ada Ocağı için malzeme buldun!"))
            self.yolla(2, ("kill", [70, 70, 0]))
        self.assertEqual(self.ps["collectGame"]["3"]["counter"], 1)

    def test_resimler(self):
        with app.test_client() as c:
            for ad in ("paket-first.png", "ocak-6.png", *(f"{t[2]}.jpg" for t in pt.TEMALAR)):
                self.assertEqual(c.get("/godot/v/" + ad).status_code, 200)
            self.assertEqual(c.get("/godot/v/paket-yok.png").status_code, 404)


if __name__ == "__main__":
    unittest.main()
