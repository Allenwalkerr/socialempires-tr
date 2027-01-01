"""Görev kitabının bulgu kaydı (docs/gorev/BULGULAR.json ve BULGULAR-ARSIV.json) denetlenebilir kalsın."""

import json
import os
import re
import sys
import unittest

from ortak import KOK

sys.path.insert(0, os.path.join(KOK, "araclar"))
import bulgular  # noqa: E402

OTURUM_BASI = ("CLAUDE.md", "docs/gorev/DEVIR.md", "docs/gorev/00-CEKIRDEK.md")
OTURUM_SINIRI = 40_000  # bayt; docs/MUHENDISLIK_STANDARDI.md B5 kabul ölçütü
ALANLAR = {"id", "baslik", "sinif", "onem", "durum", "isaret", "kanit", "test", "pr", "onay", "notlar"}
DURUMLAR = {"acik", "dogrulandi", "curutuldu", "ci_bekliyor", "duzeltildi", "onay_bekliyor",
            "karar_verildi", "engelli", "ertelendi"}
SINIFLAR = {"hata", "ozellik", "karar"}
ONEMLER = {"Yüksek", "Orta", "Düşük"}
ISARETLER = {"✔", "◐", "?"}


class BulguKaydiTestleri(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kayit = bulgular.oku(bulgular.ACIK)
        cls.arsiv = bulgular.oku(bulgular.ARSIV)
        cls.maddeler = cls.kayit["maddeler"] + cls.arsiv["maddeler"]

    def test_ust_alanlar(self):
        self.assertTrue({"surum", "guncelleme", "devam_noktasi", "maddeler"} <= set(self.kayit))
        self.assertRegex(self.kayit["guncelleme"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertTrue({"faz", "madde", "sonraki_adim"} <= set(self.kayit["devam_noktasi"]))

    def test_maddeler(self):
        kimlikler = set()
        for m in self.maddeler:
            with self.subTest(m.get("id")):
                self.assertEqual(set(m), ALANLAR)
                self.assertRegex(m["id"], r"^[A-Z0-9]+-\d{2}$")
                self.assertNotIn(m["id"], kimlikler)
                kimlikler.add(m["id"])
                self.assertIn(m["durum"], DURUMLAR)
                self.assertIn(m["sinif"], SINIFLAR)
                self.assertIn(m["onem"], ONEMLER)
                self.assertIn(m["isaret"], ISARETLER)
                self.assertTrue(m["kanit"].strip(), "kanıtsız madde olmaz")
                if m["pr"] is not None:
                    self.assertRegex(m["pr"], r"^#\d+$")
                if m["durum"] == "duzeltildi":
                    self.assertIsNotNone(m["pr"], "düzeltilen madde bir PR'a bağlı olmalı")
                if m["durum"] == "karar_verildi":
                    self.assertTrue(m["onay"], "kararın kimden ve ne zaman geldiği yazılı olmalı")

    def test_kapanan_arsivde_acik_olan_listede(self):
        """Karışırsa düzeltmek için: python araclar/bulgular.py --arsivle"""
        kapali = {"duzeltildi", "curutuldu", "karar_verildi"}
        self.assertEqual([m["id"] for m in self.kayit["maddeler"] if m["durum"] in kapali], [])
        self.assertEqual([m["id"] for m in self.arsiv["maddeler"] if m["durum"] not in kapali], [])

    def test_arsivleme_madde_dusurmez(self):
        m = [{"id": str(i), "durum": d} for i, d in enumerate(["acik", "duzeltildi", "karar_verildi", "engelli"])]
        acik, arsiv = {"maddeler": m[:2]}, {"maddeler": m[2:]}
        bulgular.ayir(acik, arsiv)
        self.assertEqual([x["id"] for x in acik["maddeler"]], ["3", "0"])
        self.assertEqual([x["id"] for x in arsiv["maddeler"]], ["2", "1"])

    def test_oturum_basi_belgeleri_kisa(self):
        """Her oturumda okunanların toplamı; liste CLAUDE.md'de yazanla aynıdır."""
        with open(os.path.join(KOK, "CLAUDE.md"), encoding="utf-8") as f:
            kural = next(b for b in re.split(r"\n(?=- )", f.read()) if b.startswith("- Her oturumun başında"))
        anilan = set(re.findall(r"`(docs/[^`]+)`", kural))
        self.assertEqual(anilan, set(OTURUM_BASI) - {"CLAUDE.md"})
        toplam = sum(os.path.getsize(os.path.join(KOK, y)) for y in OTURUM_BASI) + len(bulgular.liste().encode())
        self.assertLess(toplam, OTURUM_SINIRI)

    def test_devam_noktasi_var_olan_maddeyi_gosterir(self):
        madde = self.kayit["devam_noktasi"]["madde"]
        if madde is not None:
            self.assertIn(madde, {m["id"] for m in self.maddeler})

    def test_test_alanindaki_dosyalar_var(self):
        for m in self.maddeler:
            for yol in re.findall(r"(?:tests|araclar)/[\w/.-]+\.(?:py|js)", m["test"] or ""):
                with self.subTest(m["id"], yol=yol):
                    self.assertTrue(os.path.exists(os.path.join(KOK, yol)), yol)


if __name__ == "__main__":
    unittest.main()
