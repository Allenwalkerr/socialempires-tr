"""Ağaç, taş ve altın günde bir yenilenir (sahibinin kararı, 12.11.2026: "Günde bir yenilensin").

Yamalı istemci (oyun/swf_yama.py kaynaklari_gunde_bir) kendi köyünde kaynakları yalnızca config'in
globals.NUM_TREE_CLUSTERS[Base.Main.townID]'si doğruysa yeniler; bayrak yoksa yenilemez. İstemci config'i sayfa açılışında
bir kez ister (Base/loadGameConfigSuccess), kasaba değişince istemez (TownManager$/loadTown). Beklenen: o kasabanın
haritası o gün yüklenmediyse 1, yüklendiyse 0, ertesi gün yine 1.
"""

import datetime
import json
import unittest

from ortak import KOK  # noqa: F401

from oyun import config, istemci
from oyun import sunucu as server
from oyun.kayit import session

DIN = "/dynamic.flash1.dev.socialpoint.es/appsfb/socialempiresdev/srvempires"
CONFIG = DIN + "/get_game_config.php"
INFO = DIN + "/get_player_info.php"


class KaynakBayragi(unittest.TestCase):
    def test_bayrak_istemcinin_okudugu_ad(self):
        # MapInitializer'ın sabiti (çok adlı 12596, genel ad alanı); yama globals'tan bu adı okur
        self.assertEqual(config.KAYNAK_BAYRAGI, "NUM_TREE_CLUSTERS")

    def test_her_config_kasaba_basina_bayrak_tasir(self):
        # Yama globals.NUM_TREE_CLUSTERS[Base.Main.townID] okur; verilmezse hepsi 1 (bayrağı olmayan istemci yenilemez)
        self.assertEqual(config.get_client_game_config("tr")["globals"]["NUM_TREE_CLUSTERS"], [1] * 5)
        self.assertEqual(config.get_client_game_config("tr", kaynak_yenile=(0, 1))["globals"]["NUM_TREE_CLUSTERS"], [0, 1])
        self.assertEqual(config.get_client_game_config("en", kaynak_yenile=(1, 0))["globals"]["NUM_TREE_CLUSTERS"], [1, 0])


class GundeBir(unittest.TestCase):
    def setUp(self):
        self.uid = server.new_village()
        self.kayit = session(self.uid)
        self.kayit["maps"].append(dict(self.kayit["maps"][0], id=1))  # ikinci kasaba

    def test_kasaba_basina_gunde_bir(self):
        gun = datetime.date(2026, 11, 12)
        self.assertEqual(istemci.kaynak_bayraklari(self.kayit, gun), (1, 1, 1))  # iki kasaba + yeni alınacak
        istemci.kaynak_yenilendi(self.kayit, 0, gun)
        self.assertEqual(istemci.kaynak_bayraklari(self.kayit, gun), (0, 1, 1))  # 1. kasaba o gün açılmadı: yenilenir
        istemci.kaynak_yenilendi(self.kayit, 1, gun)
        self.assertEqual(istemci.kaynak_bayraklari(self.kayit, gun), (0, 0, 1))
        self.assertEqual(istemci.kaynak_bayraklari(self.kayit, gun + datetime.timedelta(days=1)), (1, 1, 1))

    def test_kayit_yoksa_yeniler(self):
        self.assertEqual(istemci.kaynak_bayraklari(None), (1,))

    def test_gun_harita_yuklenince_yazilir_config_istenince_degil(self):
        tarayici = server.app.test_client()
        tarayici.post("/", data={"USERID": self.uid, "GAMEVERSION": "SocialEmpires1.4.07sec_fixed.swf"})
        session(self.uid)["maps"].append(dict(session(self.uid)["maps"][0], id=1))
        bayrak = lambda: tarayici.get(CONFIG).get_json()["globals"]["NUM_TREE_CLUSTERS"]  # noqa: E731
        self.assertEqual(bayrak(), [1, 1, 1])
        self.assertEqual(bayrak(), [1, 1, 1])  # harita yüklenmeden (yarıda kalan açılış) gün harcanmaz
        tarayici.post(INFO, data={"USERID": self.uid, "map": 0})
        self.assertEqual(bayrak(), [0, 1, 1])  # aynı gün F5: 0. kasaba yenilenmez, 1. kasaba yenilenir
        tarayici.post(INFO, data={"USERID": self.uid, "map": 1})
        self.assertEqual(bayrak(), [0, 0, 1])
        session(self.uid)["privateState"]["kaynakYenilemeGunu"] = {"0": "2000-01-01", "1": "2000-01-01"}  # ertesi gün
        self.assertEqual(bayrak(), [1, 1, 1])

    def test_aralik_disi_kasaba_numarasi_yuklenen_kasabaya_yazilir(self):
        # get_player_info aralık dışı map'i 0. kasabaya indirir (oyun/oyuncu.py); gün de 0. kasabanın olmalı
        tarayici = server.app.test_client()
        tarayici.post("/", data={"USERID": self.uid, "GAMEVERSION": "SocialEmpires1.4.07sec_fixed.swf"})
        tarayici.get(CONFIG)
        for numara in (7, -1):
            tarayici.post(INFO, data={"USERID": self.uid, "map": numara})
        self.assertEqual(set(session(self.uid)["privateState"]["kaynakYenilemeGunu"]), {"0"})
        self.assertEqual(tarayici.get(CONFIG).get_json()["globals"]["NUM_TREE_CLUSTERS"][0], 0)

    def test_izin_gitmeyen_yukleme_gunu_harcamaz(self):
        """Sayfa gece yarısını geçerek açık kalır: 12.11'in ikinci açılışında bayrak 0 gitti; 13.11'de komşudan dönüşte
        istemci yenilemez (bayrak 0), gün de yazılmamalı; yoksa 13.11'de hiç yenileme olmaz."""
        uid, gun = self.uid, datetime.date(2026, 11, 12)
        istemci.kaynak_yenilendi(self.kayit, 0, gun)  # 12.11'in ilk açılışı
        istemci.kaynak_bayraklari_gitti(uid, istemci.kaynak_bayraklari(self.kayit, gun))  # ikinci açılış: [0, 1, 1]
        ertesi = gun + datetime.timedelta(days=1)
        self.assertFalse(istemci.kaynak_yenilendi(self.kayit, 0, ertesi, uid=uid))
        self.assertEqual(istemci.kaynak_bayraklari(self.kayit, ertesi)[0], 1)

    def test_izin_oturumda_bir_kez_kullanilir(self):
        """İstemci her kasabayı oturumda bir kez yeniler: ikinci yükleme (komşudan dönüş) günü yeniden yazmaz."""
        uid, gun = self.uid, datetime.date(2026, 11, 12)
        istemci.kaynak_bayraklari_gitti(uid, istemci.kaynak_bayraklari(self.kayit, gun))  # [1, 1, 1]
        self.assertTrue(istemci.kaynak_yenilendi(self.kayit, 0, gun, uid=uid))
        ertesi = gun + datetime.timedelta(days=1)  # aynı oturum gece yarısını geçti
        self.assertFalse(istemci.kaynak_yenilendi(self.kayit, 0, ertesi, uid=uid))
        self.assertTrue(istemci.kaynak_yenilendi(self.kayit, 1, gun, uid=uid))  # öteki kasabanın izni ayrı

    def test_config_gitmeden_gelen_yukleme_gunu_yazmaz(self):
        istemci._GIDEN_BAYRAKLAR.pop(self.uid, None)
        self.assertFalse(istemci.kaynak_yenilendi(self.kayit, 0, datetime.date(2026, 11, 12), uid=self.uid))



class HalkaTemizligi(unittest.TestCase):
    """Kaynak yenilemesi olmayan açılışta istemci MapInitializer$/cleanBorderTiles'ı atlar; o açılışta yeni kamp kurulacaksa
    (DNT-72) biten kampın kalıntısını sunucu siler. safeAreaClean@240-507: halkadaki (orta 3×3 dışı) binalar satılır, oyuncunun ırkından
    birlikler geri çekilir, hayvanlar (inek 504, koyun 505) kalır. Sunucu birliklerden yalnızca kampın birliklerini
    (getEnemyIds) siler. Ağaç (19), taş (69), altın (73) yenilenmez, kalır.
    Kimlikler config'ten: 305 Troll Wall II (b, t), 526 Devious Troll (u, t), 512 Light Knight (u, h)."""

    def harita(self):
        return {"race": "h", "expansions": [13, 1], "items": [
            [305, 5, 30, 0], [526, 90, 90, 0], [19, 5, 30, 0], [69, 85, 85, 0], [73, 2, 95, 0],
            [505, 3, 50, 0], [512, 95, 3, 0], [305, 5, 5, 0], [305, 50, 50, 0], [526, 40, 40, 0]]}

    def test_kamp_silinir_kaynak_hayvan_kendi_birligi_kalir(self):
        h = self.harita()
        self.assertEqual(istemci.halkadaki_kampi_temizle(h), 2)
        self.assertEqual(h["items"], [[19, 5, 30, 0], [69, 85, 85, 0], [73, 2, 95, 0], [505, 3, 50, 0], [512, 95, 3, 0],
                                      [305, 5, 5, 0],     # genişleme 1 (0..19, 0..19) oyuncunun
                                      [305, 50, 50, 0], [526, 40, 40, 0]])  # orta 3×3 halkada değil

    def test_oyuncunun_baska_irktan_birligi_kalir(self):
        """#84 incelemesi: kayıtta birliğin sahibi yok; halkaya yürümüş oyuncu birliği silinmemeli. Kamp birlikleri
        MapInitializer$/getEnemyIds'ten gelir (insan kasabada trol: Constants ID_UNIT_TROLL_*, ör. 525, 547, 590).
        Config: 523 Wolf (n), 544 Yeti (a), 538 Stone Golem (e), 564 Ravager Troll (h, kamp listesinde değil)."""
        h = {"race": "h", "expansions": [13], "items": [
            [523, 2, 2, 0], [544, 3, 3, 0], [538, 4, 4, 0], [564, 6, 6, 0], [525, 5, 5, 0], [547, 7, 7, 0],
            [590, 8, 8, 0]]}
        self.assertEqual(istemci.halkadaki_kampi_temizle(h), 3)
        self.assertEqual(h["items"], [[523, 2, 2, 0], [544, 3, 3, 0], [538, 4, 4, 0], [564, 6, 6, 0]])

    def test_trol_kasabada_kamp_insanlardan(self):
        """getEnemyIds: kasaba insan değilse kamp insan birliklerinden (509 Spearman, 569 Monk); trol kasabanın kendi
        trolleri (526) halkada kalır: sahibi bilinmeyen birlik silinmez (veri kaybından kaçınılır)."""
        h = {"race": "t", "expansions": [13], "items": [[509, 2, 2, 0], [569, 3, 3, 0], [526, 4, 4, 0]]}
        self.assertEqual(istemci.halkadaki_kampi_temizle(h), 2)
        self.assertEqual(h["items"], [[526, 4, 4, 0]])

    def test_izinsiz_acilista_sunucu_temizler(self):
        tarayici = server.app.test_client()
        tarayici.post("/", data={"USERID": self.uid, "GAMEVERSION": "SocialEmpires1.4.07sec_fixed.swf"})
        tarayici.get(CONFIG)
        tarayici.post(INFO, data={"USERID": self.uid, "map": 0})  # izinli açılış: istemci kendisi temizler
        h = session(self.uid)["maps"][0]
        h["items"] += [[305, 5, 30, 0], [526, 90, 90, 0]]  # istemcinin kurduğu kamp
        tarayici.post(INFO, data={"USERID": self.uid, "map": 0})  # aynı oturumda dönüş: izin kullanıldı
        self.assertNotIn([305, 5, 30, 0], h["items"])
        self.assertNotIn([526, 90, 90, 0], h["items"])

    def test_suren_kamp_silinmez(self):
        """DNT-72: haritada sandık varken (82: Constants SUBCATFUNC_TREASURE 811) kamp sürüyordur; sunucu dokunmaz."""
        tarayici = server.app.test_client()
        tarayici.post("/", data={"USERID": self.uid, "GAMEVERSION": "SocialEmpires1.4.07sec_fixed.swf"})
        h = session(self.uid)["maps"][0]
        h["items"] += [[305, 5, 30, 0], [526, 90, 90, 0], [82, 6, 31, 0]]
        tarayici.post(INFO, data={"USERID": self.uid, "map": 0})
        for e in ([305, 5, 30, 0], [526, 90, 90, 0], [82, 6, 31, 0]):
            self.assertIn(e, h["items"])

    def test_kamp_kurulacak(self):
        """0926 MapInitializer$/Init@932-983 koşulu; süre Config.TIMER_OGRES_VILLAGE 14400 sn."""
        h = {"items": [[305, 5, 30, 0]], "timestampLastTreasure": 1000}
        self.assertFalse(istemci.kamp_kurulacak(h, 1000 + 14399))
        self.assertTrue(istemci.kamp_kurulacak(h, 1000 + 14400))
        self.assertTrue(istemci.kamp_kurulacak({**h, "currentQuestVars": {"spawned": False}}, 99999))
        self.assertFalse(istemci.kamp_kurulacak({**h, "currentQuestVars": {"spawned": True}}, 99999))
        self.assertFalse(istemci.kamp_kurulacak({**h, "items": [[82, 6, 31, 0]]}, 99999))

    def test_biten_gorevin_durumu_silinir(self):
        """CustomQuestNew/checkQuestState@156-208: 'spawned' doğruysa görev kurulmuş sayılır. Önceki görevden ya da
        DNT-72'den önceki kayıttan (numarasız) kalırsa sıradaki kamp hiç gelmezdi."""
        for h in ({"idCurrentTreasure": 17, "currentQuestVars": {"spawned": True}, "currentQuestVarsGorev": 16},
                  {"idCurrentTreasure": 0, "currentQuestVars": {"spawned": True}}):
            self.assertTrue(istemci.eski_gorev_durumunu_sil(h))
            self.assertEqual(h["currentQuestVars"], {})
        h = {"idCurrentTreasure": 16, "currentQuestVars": {"spawned": True}, "currentQuestVarsGorev": 16}
        self.assertFalse(istemci.eski_gorev_durumunu_sil(h))
        self.assertEqual(h["currentQuestVars"], {"spawned": True})

    def test_acilis_biten_gorevin_durumunu_siler(self):
        tarayici = server.app.test_client()
        tarayici.post("/", data={"USERID": self.uid, "GAMEVERSION": "SocialEmpires1.4.07sec_fixed.swf"})
        h = session(self.uid)["maps"][0]
        h.update(idCurrentTreasure=17, currentQuestVars={"spawned": True}, currentQuestVarsGorev=16)
        veri = tarayici.post(INFO, data={"USERID": self.uid, "map": 0}).get_json()
        self.assertEqual(h["currentQuestVars"], {})
        self.assertEqual(veri["map"]["currentQuestVars"], {})  # istemciye giden (PlayerStatus/load@81-85 okur)

    def setUp(self):
        self.uid = server.new_village()


class IkinciKasaba(unittest.TestCase):
    """DNT-73. TownManager$/loadTown@120-132 kasaba değiştirirken Base.Main.loadMap(kendi kimliği, kasaba) çağırır,
    Base/realLoadMap@130-169 bunu `user` olarak yollar; istek yine kendi haritasıdır (Ruffle'da görüldü)."""

    def setUp(self):
        from oyun import komutlar
        self.komutlar = komutlar
        self.uid = server.new_village()
        self.tarayici = server.app.test_client()
        self.tarayici.post("/", data={"USERID": self.uid, "GAMEVERSION": "SocialEmpires1.4.07sec_fixed.swf"})
        self.kayit = session(self.uid)
        self.kayit["maps"].append({**json.loads(json.dumps(self.kayit["maps"][0])), "race": "t", "id": 1})

    def yukle(self, **ek):
        return self.tarayici.post(INFO, data={"USERID": self.uid, "map": 1, **ek}).get_json()

    def test_kendi_kimligiyle_istenen_harita_kendi_kasabasidir(self):
        self.komutlar._SON_PAKET[self.uid] = ("eski", "paket")
        veri = self.yukle(user=self.uid)
        self.assertEqual(veri["map"]["race"], "t")
        self.assertEqual(self.kayit["playerInfo"]["acik_kasaba"], 1)
        self.assertNotIn(self.uid, self.komutlar._SON_PAKET)  # realLoadMap@97-103: komut numarası 1'den başlar
        self.assertIs(self.komutlar._EVDE.get(self.uid), True)

    def test_kasaba_irklari_gider_kayda_yazilmaz(self):
        """TownManager$/getSecondRace@2-28: maps[1].r."""
        for ek in ({}, {"user": self.uid}):
            self.assertEqual(self.yukle(**ek)["playerInfo"]["maps"], [{"r": "h"}, {"r": "t"}])
        self.assertNotIn("maps", self.kayit["playerInfo"])

    def test_mantiksal_deger_sayi_gider(self):
        """OData/set@91-368: Boolean OString olur, "false" doğru sayılır; PlayerStatus.dartsHasFree Boolean yuvadır."""
        self.kayit["privateState"].update(dartsHasFree=False, dartsGotExtra=False)
        self.kayit["maps"][1]["currentQuestVars"] = {"a": [False, True]}
        self.kayit["maps"][1]["currentQuestVarsGorev"] = self.kayit["maps"][1].get("idCurrentTreasure", 0)
        veri = self.yukle()
        self.assertIs(type(veri["privateState"]["dartsHasFree"]), int)
        self.assertEqual(veri["privateState"]["dartsHasFree"], 0)
        self.assertEqual([type(x) for x in veri["map"]["currentQuestVars"]["a"]], [int, int])
        self.assertIs(self.kayit["privateState"]["dartsHasFree"], False)  # kayıt değişmez


if __name__ == "__main__":
    unittest.main()
