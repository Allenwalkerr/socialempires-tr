"""Kayıt yazımı her adımda kesilse de köy kaybolmaz (docs/MUHENDISLIK_STANDARDI.md B2).

Beklenen sonuç değişmezdir: diskteki kayıt her an ya eski ya yeni hâlin tamamıdır. SIGKILL yalnızca süreç ölümünü sınar;
elektrik kesintisi için yazmanın sırası (dosya fsync → taşıma → klasör fsync) ayrıca denetlenir.
Uzun ölçüm: SE_OLDURME=1000 python -m unittest discover -s tests -p test_dosya.py
"""

import builtins
import contextlib
import io
import json
import os
import random
import signal
import tempfile
import time
import unittest
from unittest import mock

from ortak import bos_kayit

from oyun import dosya, kayit, yedek

UID = "0b2b2b2b-0000-4000-8000-00000000b2b2"


def _hazirla(sayac=0):
    """Köyün hâlini `coins` gösterir."""
    k = bos_kayit(UID)
    k["maps"][0]["coins"] = sayac
    k["dolgu"] = "ğ" * 60_000  # tek write() ile bitmeyecek kadar büyük (gerçek köy 100-300 KB)
    return k


def _coins(yol):
    with open(yol, encoding="utf-8") as f:
        k = json.load(f)
    assert len(k["dolgu"]) == 60_000
    return k["maps"][0]["coins"]


@unittest.skipUnless(hasattr(os, "fork"), "süreç çoğaltma yok")
class Kesinti(unittest.TestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        self.klasor = gecici.name
        self.yol = os.path.join(self.klasor, UID + ".save.json")
        self.koy = _hazirla()
        for ad, deger in (("SAVES_DIR", self.klasor), ("session", lambda _uid: self.koy)):
            y = mock.patch.object(kayit, ad, deger)
            y.start()
            self.addCleanup(y.stop)

    def yaz(self, sayac):
        self.koy["maps"][0]["coins"] = sayac
        with contextlib.redirect_stdout(io.StringIO()):
            kayit.save_session(UID)

    def cocuk(self, is_):
        pid = os.fork()
        if pid == 0:
            try:
                is_()
            finally:
                os._exit(0)
        return pid

    def saglam(self, izinli):
        self.assertIn(_coins(self.yol), izinli)
        if os.path.exists(self.yol + ".bak"):
            _coins(self.yol + ".bak")

    def test_her_disk_adiminda_olum(self):
        """Dosya açma, yazma, fsync, taşıma: her birinden önce ve yazmanın ortasında süreç ölür."""
        self.yaz(1)
        self.yaz(2)
        adim = 0
        while True:
            adim += 1

            def is_():
                kalan = [adim]

                def sayan(asil, yarim=False):
                    def cagri(*a, **k):
                        kalan[0] -= 1
                        if kalan[0] == 0:
                            if yarim:
                                asil(a[0][:len(a[0]) // 2])
                            os._exit(9)
                        return asil(*a, **k)
                    return cagri

                def ac(yol, kip="r", *a, **k):
                    f = asil_ac(yol, kip, *a, **k)
                    if "w" in kip:
                        kalan[0] -= 1
                        if kalan[0] == 0:
                            os._exit(9)
                        f = f.detach() if hasattr(f, "raw") else f
                        sahte = mock.MagicMock(wraps=f)
                        sahte.__enter__.return_value = sahte
                        sahte.__exit__.side_effect = lambda *_: f.close()
                        sahte.write = sayan(f.write, yarim=True)
                        return sahte
                    return f
                asil_ac = builtins.open
                builtins.open = ac
                os.fsync, os.replace = sayan(os.fsync), sayan(os.replace)
                self.yaz(3)
            _, durum = os.waitpid(self.cocuk(is_), 0)
            self.saglam({2, 3})
            if os.waitstatus_to_exitcode(durum) == 0:
                break
        self.assertGreaterEqual(adim, 11, "kesme noktaları sayılmadı")  # yedek ve kayıt: 5'er adım, sonra başarı
        self.assertEqual(_coins(self.yol), 3)

    def test_rastgele_anda_oldurulen_surec(self):
        """Çocuk aralıksız yazar, ebeveyn rastgele anda öldürür. 'Yazıldı' dediği son hâl kaybolmaz."""
        self.yaz(0)
        rasgele, son = random.Random(20270101), 0
        for _ in range(int(os.environ.get("SE_OLDURME", "60"))):
            oku, soyle = os.pipe()

            def is_(bas=son):
                n = bas
                while True:
                    n += 1
                    self.yaz(n)
                    os.write(soyle, b"%d\n" % n)
            pid = self.cocuk(is_)
            os.close(soyle)
            time.sleep(rasgele.uniform(0.0005, 0.02))
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
            with os.fdopen(oku, "rb") as f:
                satirlar = f.read().split()
            soylenen = int(satirlar[-1]) if satirlar else son
            self.saglam({soylenen, soylenen + 1})
            son = _coins(self.yol)
        self.assertGreater(son, 0)


class Sira(unittest.TestCase):
    def setUp(self):
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        self.yol = os.path.join(gecici.name, "a.json")

    @unittest.skipIf(os.name == "nt", "Windows klasör fsync'i vermez")
    def test_once_dosya_sonra_tasima_sonra_klasor(self):
        """Elektrik kesintisine dayanmanın bilinen sırası (belgedeki kaynak 8)."""
        olan = []
        fsync, replace = os.fsync, os.replace

        def izle_fsync(fd):
            olan.append(("fsync", os.readlink(f"/proc/self/fd/{fd}") if os.path.isdir("/proc/self/fd") else ""))
            fsync(fd)
        with mock.patch.object(os, "fsync", izle_fsync), \
                mock.patch.object(os, "replace", lambda a, b: (olan.append(("taşı", b)), replace(a, b))):
            dosya.atomik_yaz(self.yol, "ğüş")
        klasor = os.path.realpath(os.path.dirname(self.yol))
        self.assertEqual([a for a, _ in olan], ["fsync", "taşı", "fsync"])
        if os.path.isdir("/proc/self/fd"):
            self.assertEqual(os.path.realpath(olan[2][1]), klasor)
            self.assertTrue(olan[0][1].endswith("a.json.tmp"))
        with open(self.yol, "rb") as f:
            self.assertEqual(f.read(), "ğüş".encode())

    def test_disk_doluysa_eski_dosya_kalir(self):
        dosya.atomik_yaz(self.yol, b"eski")
        with mock.patch.object(os, "fsync", side_effect=OSError(28, "yer yok")), self.assertRaises(OSError):
            dosya.atomik_yaz(self.yol, b"yeni")
        with open(self.yol, "rb") as f:
            self.assertEqual(f.read(), b"eski")
        self.assertEqual(os.listdir(os.path.dirname(self.yol)), ["a.json"])

    def test_klasor_fsync_reddedilse_de_yazar(self):
        asil = os.fsync
        cagri = []

        def red(fd):
            cagri.append(fd)
            if len(cagri) > 1:
                raise OSError(22, "desteklenmiyor")
            asil(fd)
        with mock.patch.object(os, "fsync", red):
            dosya.atomik_yaz(self.yol, b"yeni")
        self.assertTrue(os.path.exists(self.yol))

    def test_gunluk_yedek_yarim_kalmaz(self):
        """Yarım kalan günlük yedek 'var' sayılıp o gün bir daha alınmıyordu."""
        d = os.path.dirname(self.yol)
        kaynak = os.path.join(d, UID + ".save.json")
        dosya.atomik_yaz(kaynak, b"k" * 1000)
        with mock.patch.multiple(yedek, SAVES_DIR=d, YEDEK_KOK=os.path.join(d, "y"), all_saves_userid=lambda: [UID]), \
                contextlib.redirect_stdout(io.StringIO()):
            with mock.patch.object(os, "replace", side_effect=OSError(28, "yer yok")):
                yedek.gunluk_yedek_al()
            (gun,) = os.listdir(os.path.join(d, "y"))
            self.assertEqual(os.listdir(os.path.join(d, "y", gun)), [], "yarım yedek kendi adıyla göründü")
            yedek.gunluk_yedek_al()
        with open(os.path.join(d, "y", gun, UID + ".save.json"), "rb") as f:
            self.assertEqual(f.read(), b"k" * 1000)


if __name__ == "__main__":
    unittest.main()
