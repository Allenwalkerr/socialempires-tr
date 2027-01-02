"""Godot istemcisinin dükkân, nüfus ve eğitim kuralları (oyun/dukkan.py).

Beklenen değerlerin kaynağı istemcinin bayt kodudur (1.4.07): BuildingWindow/createButtons, Base/checkBuildingConstructionLimit,
PlayerStatus/updatePopulation, IsoEngine/addElement @355-446 ve @696, getAdditionalPopulation, IsoBuilding/UnitTrainingStart.
"""

import unittest
from unittest import mock

import ortak  # noqa: F401 - oyun.* geçici kayıt klasörüyle yüklensin

from oyun import dukkan
from oyun.config import get_client_game_config


def bina(no, tur="b", alt="1", nufus=0, kat="1", sigar=0, **ek):
    return {"id": str(no), "name": f"Yapi{no}", "type": tur, "subcat_functional": alt, "population": str(nufus), "category_id": kat,
            "unit_capacity": str(sigar), "upgrades_to": "0", **ek}


BINALAR = {b["id"]: b for b in [
    bina(1, alt="111", nufus=3), bina(26, alt="135", nufus=5, upgrades_to="139"), bina(139, alt="135", nufus=5),
    bina(500, "u", nufus=1), bina(501, "u", nufus=4), bina(60, nufus=50), bina(70, kat="5", nufus=10), bina(470, kat="5", nufus=10),
    bina(80, sigar=5), bina(29, alt="211"), bina(230, alt="111"), bina(11), bina(190), bina(4, alt="132"), bina(8, alt="132"), bina(24),
    bina(226), bina(1529), bina(615, "u", nufus=1, units_limit="1"), bina(601, "u", nufus=1, units_limit="2")]}


def e(no, *icinde, **ozellik):
    return [no, 1, 1, 0, 0, 0, list(icinde), ozellik]


class Nufus(unittest.TestCase):
    def nufus(self, *esya, kuyruk=None, **h):
        return dukkan.nufus({"items": list(esya), **h}, kuyruk or {}, BINALAR)

    def test_birlikler_icindekiler_ve_kuyruk_sayilir(self):
        """updatePopulation @51-337: haritadaki birlik 1 + sığınaktaki 1 + 4 + kuyrukta 2 × 4."""
        self.assertEqual(self.nufus(e(500), e(80, 500, 501), e(1, bq="7"), kuyruk={"7": {"amount": 2, "unit": 501}}), [14, 3])

    def test_yapilarin_verdigi_175te_durur_harika_ustune_eklenir(self):
        """min(175, toplam) + harikalar. Harika hem toplama hem ek listeye girer (@427-439)."""
        self.assertEqual(self.nufus(*[e(60)] * 2), [0, 100])
        self.assertEqual(self.nufus(*[e(60)] * 4), [0, 175])
        self.assertEqual(self.nufus(*[e(60)] * 4, e(70)), [0, 185])
        self.assertEqual(self.nufus(e(60), e(70)), [0, 50 + 10 + 10])

    def test_ulu_kilise(self):
        """Nüfus veren yapı dalı @535'te 1340'a atlar, @696'daki ikinci ekleme yalnız nüfus vermeyende çalışır: bir kez girer. Payı kendi
        nüfusu değil increasedPopulation × 10'dur (getAdditionalPopulation @113-142)."""
        self.assertEqual(self.nufus(*[e(60)] * 4, e(470)), [0, 175])
        self.assertEqual(self.nufus(e(60), e(470), increasedPopulation=3), [0, 50 + 10 + 30])


class Engel(unittest.TestCase):
    AYAR = {"globals": {"TOWNHALL_HOUSE_LIMIT": {"26": 2, "139": 3}}}

    def engel(self, no, *esya, nufus=(0, 99), araziler=1):
        h = {"items": [e(k) for k in esya], "expansions": [0] * araziler}
        return dukkan.engel(BINALAR[str(no)], h, BINALAR, self.AYAR, lambda ad: ad + " #0# #1#", nufus)

    def test_ev_siniri_konaga_gore(self):
        """@427-603: hamam ev sayılmaz; konak yükselebiliyorsa ikinci cümle eklenir."""
        self.assertEqual(self.engel(1, 26, 1, 230), "")
        self.assertEqual(self.engel(1, 26, 1, 1), "MAX_NUM_OF_HOUSES_REACHED Yapi26 2MAX_NUM_OF_HOUSES_REACHED_UPGRADE #0# #1#")
        self.assertEqual(self.engel(1, 139, 1, 1), "")
        self.assertEqual(self.engel(1, 139, 1, 1, 1), "MAX_NUM_OF_HOUSES_REACHED Yapi139 3")
        self.assertEqual(self.engel(230, 26, 1, 1), "")

    def test_kule_siniri_arazi_basina_on(self):
        self.assertEqual(self.engel(29, *[29] * 9), "")
        self.assertIn("AVISO_TOPE_TORRES 10", self.engel(29, *[29] * 10))
        self.assertEqual(self.engel(29, *[29] * 10, araziler=2), "")

    def test_birer_tane_olanlar(self):
        """Ağılların üç kademesi bir sayılır (@1239-1343); pazarın her türü tek (@603-643); ötekiler aynı numaradan."""
        self.assertIn("RANCH", self.engel(11, 190))
        self.assertIn("POPUP_TOPE_EDIFICIOS Yapi4", self.engel(4, 8))
        self.assertIn("Yapi24", self.engel(24, 24))
        self.assertEqual(self.engel(24, 4), "")

    def test_sayisi_farkli_olanlar(self):
        """Kuluçka 3 (@2179-2239), Ruh Karıştırıcı 2 (@2239-2280)."""
        self.assertEqual((self.engel(226, 226, 226), self.engel(1529, 1529)), ("", ""))
        self.assertTrue(self.engel(226, 226, 226, 226) and self.engel(1529, 1529, 1529))

    def test_birlik(self):
        """Yer ve birlik sınırı; mumya ve ent sınıra takılmaz."""
        self.assertEqual(self.engel(501, nufus=(10, 14)), "")
        self.assertIn("ALOJAMIENTO", self.engel(501, nufus=(11, 14)))
        self.assertEqual(self.engel(601, 601), "")
        self.assertIn("UNIDADES", self.engel(601, 601, 601))
        self.assertEqual(self.engel(615, 615), "")


class Dukkan(unittest.TestCase):
    def kur(self, seviye=5, irk="h", **ps):
        kayit = {"maps": [{"items": [], "expansions": [13], "level": seviye, "race": irk}], "privateState": ps}
        return dukkan.dukkan(kayit, 0, get_client_game_config("tr"))

    def test_liste_irka_gore(self):
        """in_store: insan 1 ve 3, trol 2 ve 4 (createButtons)."""
        ayar = {i["id"]: i["in_store"] for i in get_client_game_config("tr")["items"]}
        for irk, olur in (("h", {"1", "3"}), ("t", {"2", "4"})):
            satilan = {ayar[str(u["no"])] for u in self.kur(irk=irk)["urun"]}
            self.assertTrue(satilan and satilan <= olur, (irk, satilan))

    def test_kilitliler_sonda_seviyesine_gore(self):
        urun = self.kur()["urun"]
        kilit = [u["kilit"] for u in urun]
        self.assertEqual(kilit, sorted(kilit))
        kilitli = [u["seviye"] for u in urun if u["kilit"]]
        self.assertTrue(kilitli and min(kilitli) > 5)
        self.assertEqual(kilitli, sorted(kilitli))
        self.assertTrue(all(u["seviye"] <= 5 for u in urun if not u["kilit"]))

    def test_erken_acilan_kilitli_degildir(self):
        no = next(u["no"] for u in self.kur()["urun"] if u["kilit"])
        u = next(u for u in self.kur(unlockedEarlyBuildings={str(no): True})["urun"] if u["no"] == no)
        self.assertFalse(u["kilit"])

    def test_depo(self):
        """gifts[id] adettir; oyunda olmayan ve sıfır olan görünmez."""
        gifts = [0] * 64
        gifts[62] = 3
        d = self.kur(gifts=gifts)["depo"]
        self.assertEqual([(x[0], x[3]) for x in d], [(62, 3)])
        self.assertEqual(len(d[0]), 7)


    def test_kart_bilgisi(self):
        """Sayılar eşyanın config kaydından: Ev I nüfus 3, Kule I saldırı 4 can 300, Kışla I 509 eğitir, Değirmen I 250 erzak."""
        b = {i["id"]: i for i in get_client_game_config("tr")["items"]}
        self.assertEqual([dukkan.bilgi(b[n], b) for n in ("1", "29", "38", "5", "62", "501")],
                         ["+3 nüfus", "Saldırı 4, can 300", b["509"]["name"] + " eğitir", "250 erzak üretir", "", "Saldırı 6, can 25"])

    def test_raflar(self):
        """Aile upgrades_to zinciridir (config): 38>39>40>136>390, 41>...>391, 44>...>392, 48>...>51. Kalanlar alt kategorisine göre; her ürün tek rafta."""
        for irk in "ht":
            d = self.kur(irk=irk)
            for k in d["kategori"]:
                self.assertEqual(sorted(n for r in k["raf"] for n, *_ in r["urun"]), sorted(u["no"] for u in d["urun"] if u["kat"] == k["id"]), (irk, k["ad"]))
        raf = next(k for k in self.kur()["kategori"] if k["id"] == 3)["raf"]
        self.assertEqual([(r["ad"], r["alt"], [n for n, *_ in r["urun"]]) for r in raf if r["aile"]], [
            ("Kışla", "Yakın dövüş", [38, 39, 40, 136, 390]), ("Okçu Ocağı", "Uzaktan vurur", [41, 42, 43, 137, 391]),
            ("Ahır", "Yakın dövüş", [44, 45, 46, 138, 392]), ("Atölye", "Kuşatma aracı", [48, 49, 50, 51])])
        self.assertEqual([y for _, y, _ in raf[0]["urun"]], ["Seviye I", "Seviye II", "Seviye III", "Seviye IV", "Seviye V"])
        # upgrades_to'su olmayan ocaklar: süvari 47 ve 370, kuşatma 1293, 215 ve 216, özel 371; 9101-9103 hazır birlik
        self.assertEqual([(r["ad"], r["ozel"], [n for n, *_ in r["urun"]]) for r in raf if not r["aile"]], [
            ("Özel Ocaklar", True, [47, 370, 1293]), ("Özel Ocaklar", True, [215, 216, 371]), ("Özel Birlikler", True, [9101, 9102, 9103])])
        self.assertEqual(raf[4]["urun"][0], [47, "Atlı Okçu Ahırı", "Uzaktan vurur"])
        yeni = next(k for k in self.kur()["kategori"] if k["id"] == 12)["raf"]
        tur = {n: alt for r in yeni if r["ozel"] for n, _, alt in r["urun"]}
        self.assertEqual((tur[1235], tur[1225]), ("Yakın dövüş", "Uzaktan vurur"))  # config attack_range: paladin 3, mızraklı 7
        trol = next(k for k in self.kur(irk="t")["kategori"] if k["id"] == 3)["raf"]
        self.assertEqual([[n for n, *_ in r["urun"]] for r in trol if r["ozel"]], [[386, 331, 372, 385]])  # dördü tek rafta
        self.assertTrue(all(len(r["urun"]) <= 5 for r in raf))

    def test_bilgi_karti(self):
        """InfoButtonOver @4160-4281: can, hasar, vuruş arası, hız, menzil, nüfus eğitilen birliğindir. Sayılar config'ten: Uzun Kılıççı 55/18,
        Güçlü Kılıççı 175/22 (sahibinin resmindeki +120 ve +4). Güçlü Okçu'nun vuruş arası 35'ten 30'a iner: iyileşmedir."""
        u = {x["no"]: x["kart"] for x in self.kur()["urun"]}
        self.assertEqual([x[1:] for x in u[136]["deger"]], [["175", "+120"], ["22", "+4"], ["35", ""], ["3", ""], ["1", ""], ["1", ""]])
        self.assertEqual([x[1:] for x in u[137]["deger"]], [["150", "+110"], ["10", "+1"], ["30", "−5"], ["3", ""], ["7", ""], ["1", ""]])
        self.assertEqual([x[2] for x in u[41]["deger"]], [""] * 6)  # ailenin ilki
        self.assertEqual([x[2] for x in u[49]["deger"]], ["", "", "", "", "+7", ""])  # can 75'ten 40'a, vuruş arası 75'ten 175'e: kötüleşen yazılmaz
        self.assertEqual((u[136]["bedel"], u[136]["asker"]), ([["g", 300], ["f", 600]], int(next(i["trains"] for i in get_client_game_config("tr")["items"] if i["id"] == "136"))))
        self.assertIn("sersemletir", u[370]["aciklama"])
        self.assertEqual((u[9101]["asker"], u[9101]["bedel"], u[9101]["baslik"]), (9101, [], ""))
        self.assertIsNone(u[1])

    def test_kart_bedeli_egitimin_aldigidir(self):
        """Demirci varken kart da indirimi gösterir: egitim_bedeli tek kaynaktır (BuildingQueueData/returnCost, %10)."""
        b = {i["id"]: i for i in get_client_game_config("tr")["items"]}
        demirci = next(int(i) for i in b if b[i]["subcat_functional"] == "131")  # SUBCATFUNC_BUILDING_* (komutlar.DEMIRCI)
        k = dukkan.kart(b["136"], None, {"items": [[demirci, 0, 0, 0, 0, 0]]}, b, lambda a: a)
        self.assertEqual(k["bedel"], [["g", 270], ["f", 540]])

    def test_bolum_dugmesinin_resmi_o_bolumden(self):
        for irk in "ht":
            d = self.kur(irk=irk)
            kat = {u["no"]: u["kat"] for u in d["urun"]}
            for k in d["kategori"]:
                if k["id"] in kat.values():
                    self.assertEqual(kat[k["simge"]], k["id"], (irk, k["ad"]))

    def test_satis_yazisi_gercek_iadeyle_ayni(self):
        """sell_gift: bedelin %5'i döner, nakitle alınan dönmez; karttaki sayı komutun verdiğidir."""
        from oyun.komutlar import satis_iadesi
        b = {i["id"]: i for i in get_client_game_config("tr")["items"]}
        alan = {"altın": "coins", "odun": "wood", "erzak": "food", "taş": "stone"}
        turler = set()
        for no in ("1", "5", "406", "1457", *[i for i in b if b[i]["cost_type"] == "c" and int(b[i]["cost"] or 0) > 20][:3]):
            h = {"coins": 0, "wood": 0, "food": 0, "stone": 0}
            satis_iadesi({}, h, int(no))
            yazi = dukkan.satis(b[no])
            self.assertEqual({k: v for k, v in h.items() if v}, {alan[yazi.split()[1]]: int(yazi.split()[0])} if yazi else {}, no)
            turler.add(b[no]["cost_type"])
        self.assertLessEqual({"c", "g", "w"}, turler)


class Egitim(unittest.TestCase):
    def test_bedel_sure_kuyruk(self):
        """Kışla I (38) hafif kılıççı eğitir: bedel kadar kaynak, iki katı yemek; süre kısaltması bir kez uygulanır."""
        from oyun.config import get_item_from_id
        from oyun.komutlar import egitim_suresi
        b = {i["id"]: i for i in get_client_game_config("tr")["items"]}
        kisla = e(38, bq="4")
        t = dukkan.egitim(kisla, b["38"], {"items": [kisla]}, {"4": {"ts": 50, "amount": 2, "unit": 509}}, b)
        ham = get_item_from_id(509)
        self.assertEqual((t["birim"], t["bedel"], t["yemek"]), (509, int(ham["cost"]), 2 * int(ham["cost"])))
        self.assertEqual((t["sure"], t["adet"], t["baslangic"], t["kuyruk"], t["sinir"]), (egitim_suresi(ham), 2, 50, "4", 5))

    def test_sure_bir_kez_kisalir(self):
        """Mancınığın (521) config süresi: istemci ölçekle kısalmış süreyi görür (BuildingQueueData/setData @77), iki kez değil."""
        from oyun.config import get_item_from_id
        b = {i["id"]: i for i in get_client_game_config("tr")["items"]}
        ham = float(get_item_from_id(521)["training_time"])
        b["521"] = {**b["521"], "training_time": "300"}  # istemciye giden, kısalmış değer: yeniden kısaltılmaz, ham süre okunur
        with mock.patch("oyun.komutlar.zaman_olcegi", return_value=3.0):
            self.assertEqual(dukkan.egitim(e(50), b["50"], {"items": []}, {}, b)["sure"], int(ham / 3))

    def test_koylu_yemek_istemez_ve_egitmeyen(self):
        b = {i["id"]: i for i in get_client_game_config("tr")["items"]}
        self.assertEqual(dukkan.egitim(e(26), b["26"], {"items": []}, {}, b)["yemek"], 0)
        for no in ("1", "1529", "500"):
            self.assertIsNone(dukkan.egitim(e(int(no)), b[no], {"items": []}, {}, b), no)


class Girme(unittest.TestCase):
    """IsoUnit/CanGetInside @299-1230."""

    def girer(self, birim, yapi, icinde=()):
        b = {i["id"]: i for i in get_client_game_config("tr")["items"]}
        return dukkan.girebilir(b[str(birim)], b[str(yapi)], list(icinde))

    def test_siginaga_herkes_yer_varsa(self):
        """Küçük Sığınak (151) iki birlik alır."""
        self.assertTrue(self.girer(516, 151, [512]))
        self.assertFalse(self.girer(516, 151, [512, 512]))

    def test_koylu_ocak_degirmen_tarla(self):
        for yapi in (13, 5, 200):
            self.assertTrue(self.girer(500, yapi), yapi)
            self.assertFalse(self.girer(509, yapi), yapi)
        self.assertFalse(self.girer(500, 11))

    def test_hayvanlar(self):
        """Koyun (505) koyun ağılına, inek (504) inek ağılına; yavru ağılında ikisi de aynı türden olmalı."""
        self.assertTrue(self.girer(505, 190) and self.girer(504, 193) and self.girer(571, 227))
        self.assertFalse(self.girer(505, 12) or self.girer(504, 11) or self.girer(571, 11))
        self.assertTrue(self.girer(505, 226) and self.girer(505, 226, [505]))
        self.assertFalse(self.girer(504, 226, [505]) or self.girer(509, 226))

    def test_sunak_ve_hisar(self):
        """Sunağa kuşatma aracı (519) girmez; Hisar'a (469) yalnız menzilli birlik."""
        self.assertTrue(self.girer(509, 225) and self.girer(516, 469))
        self.assertFalse(self.girer(519, 225) or self.girer(509, 469) or self.girer(521, 469))


if __name__ == "__main__":
    unittest.main()
