"""Godot köyündeki savaş (oyun/savas.py, godot/betik/savas.gd). Beklenenler istemcinin bayt kodundan (GOD-13)."""

import os
import shutil
import subprocess
import unittest

import ortak  # noqa: F401 - oyun.* geçici kayıt klasörüyle yüklensin

from oyun import savas
from oyun.config import get_client_game_config, get_item_from_id

DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GODOT = os.environ.get("SE_GODOT") or shutil.which("godot")


def satir(no):
    return savas.savas_satiri(get_item_from_id(no))


class Savas(unittest.TestCase):
    def test_vurus_araligi_ve_mermi(self):
        aralik, _, mermi, *_ = satir(517)  # okçu: oyunun tanımında attack_interval 35, menzil 6
        self.assertEqual((aralik, mermi[0]), (35, "p.arrow"))
        self.assertEqual(satir(510)[2], None)  # kılıçlının menzili 1: mermi atmaz (updateAttack @1557)
        self.assertEqual(satir(502)[2], None)  # şifacı düşmana atmaz (@57-149)
        self.assertEqual(satir(26)[2], None)  # ilk konak atmaz, sonrakiler atar (IsoBuilding/Update @226-238)
        self.assertIsNotNone(satir(27)[2])
        self.assertIsNotNone(satir(29)[2])  # kule

    def test_davranis(self):  # IA/<kurucu> @527-845
        self.assertEqual([satir(n)[4] for n in (510, 517, 520, 513, 500, 575, 582, 569, 502)], [1, 1, 1, 1, 3, 2, 2, 1, 3])

    def test_koye_gelenler(self):  # MapInitializer$/getEnemyIds
        self.assertEqual(savas.dusmanlar(3, "h"), [525])
        self.assertEqual(savas.dusmanlar(8, "h"), [525, 526, 527])
        self.assertEqual(savas.dusmanlar(5, "t"), [509, 516, 512])
        self.assertEqual(len(savas.dusmanlar(30, "h")), 10)
        for irk in "ht":
            for no in savas.saldiri_bilgisi({"race": irk, "level": 40}, {})["tum"]:
                self.assertEqual(get_item_from_id(no)["type"], "u", no)

    def test_kaptanin_sozu_kendi_irkindan(self):
        m = {int(x["id"]): x["text"] for x in get_client_game_config("tr")["localization_strings"]}
        for irk, no in (("h", 582), ("t", 583)):
            self.assertEqual(savas.saldiri_bilgisi({"race": irk, "level": 30}, m)["soz"]["1"], " ".join(m[no].split()))

    def test_mermi_cizimleri(self):  # adları oyunun fx klasöründedir; "p." ile başlar, uçları başka yola çıkmaz
        for grup in savas._mermiler().values():
            for no, (ad, hiz, *_) in grup.items():
                self.assertRegex(ad, r"^p\.\w+$", no)
                self.assertGreater(hiz, 0)

    @unittest.skipUnless(GODOT, "Godot yok (SE_GODOT)")
    def test_formuller(self):
        s = subprocess.run([GODOT, "--headless", "--path", os.path.join(DIR, "godot"), "-s", "res://sinama/formul.gd"],
                           capture_output=True, text=True, timeout=120, check=False)
        self.assertIn("TAMAM", s.stdout, s.stdout + s.stderr)
        self.assertEqual(s.returncode, 0)


if __name__ == "__main__":
    unittest.main()
