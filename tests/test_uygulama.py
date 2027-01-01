"""Mobil uygulama (mobil/): sunucunun JSON uçları, Python girişi, motorla uygulamanın sözleşmesi, paket."""

import ast
import importlib.util
import json
import os
import re
import tempfile
import unittest
from unittest import mock

import ortak  # noqa: F401  (kayıtlar geçici klasöre yönlenir)
from ortak import KOK

from oyun import kayit, sunucu as server

MOBIL = os.path.join(KOK, "mobil")
JAVA = os.path.join(MOBIL, "app", "src", "main", "java", "io", "github", "lahmacunveayran", "socialempires")
GIRIS = os.path.join(MOBIL, "app", "src", "main", "python", "mobil_giris.py")


def oku(*yol):
    with open(os.path.join(*yol), encoding="utf-8") as f:
        return f.read()


class Uclar(unittest.TestCase):
    def setUp(self):
        self.istemci = server.app.test_client()

    def test_yeni_imparatorluk_kurulur_ve_oyuna_girilir(self):
        y = self.istemci.post("/uygulama/yeni", json={})
        self.assertEqual(y.status_code, 201)
        v = y.get_json()
        uid = v["imparatorluk"]["uid"]
        self.assertIn(uid, kayit.all_saves_userid())
        self.assertEqual(v["parametreler"]["fb_sig_user"], uid)
        # Oturum açılmış olmalı: oyunun komutları ve yedek aynı çerezle gider
        self.assertEqual(self.istemci.get("/oyuncu/baslik").status_code, 200)
        liste = self.istemci.get("/uygulama/imparatorluklar").get_json()["imparatorluklar"]
        self.assertIn(uid, [o["uid"] for o in liste])

    def test_oyun_ayni_degiskenlerle_acilir(self):
        """Uygulama oyuna tarayıcı sayfasının verdiği değişkenleri vermeli (saat dışında)."""
        uid = self.istemci.post("/uygulama/yeni", json={}).get_json()["imparatorluk"]["uid"]
        v = self.istemci.post("/uygulama/gir", json={"uid": uid}).get_json()
        sayfa = self.istemci.get("/play.html").get_data(as_text=True)
        self.assertIn(json.dumps(v["swf"]), sayfa)
        web = json.loads(re.search(r"parametreler: (\{.*\})", sayfa)[1])
        # İstemcinin okuduğu adlar (templates/play.html, asıl oyunun gömme sayfası)
        self.assertLessEqual({"staticUrl", "dynamicUrl", "fb_sig_user", "user_key", "language", "friendsInfo",
                              "serverTime"}, set(web))
        for p in (web, v["parametreler"]):
            p.pop("serverTime")
            json.loads(p["friendsInfo"])  # istemci JSON dizisi olarak çözer
        self.assertEqual(web, v["parametreler"])

    def test_bilinmeyen_bot_ve_bozuk_kimlik_reddedilir(self):
        bot = next(u for u in kayit.all_saves_userid() if kayit.session(u)["playerInfo"].get("bot"))
        for uid in ("yok", "../x", "", None, 5, ["a"], bot):
            y = self.istemci.post("/uygulama/gir", json={"uid": uid})
            self.assertEqual(y.status_code, 404, uid)
        self.assertTrue(kayit.session(bot)["playerInfo"].get("bot"))
        self.assertEqual(self.istemci.post("/uygulama/gir", data="[").status_code, 404)
        self.assertEqual(self.istemci.post("/uygulama/gir", json=["a"]).status_code, 404)

    def test_listede_bot_yok(self):
        for o in self.istemci.get("/uygulama/imparatorluklar").get_json()["imparatorluklar"]:
            self.assertFalse(kayit.session(o["uid"])["playerInfo"].get("bot"))

    def test_egitim_bitene_kadar_oyun_kendi_boyunda(self):
        """Beklenen değerler istemciden: tutorialCheck @36-62: eğitim yalnızca 0'da başlar."""
        v = self.istemci.post("/uygulama/yeni", json={}).get_json()
        uid = v["imparatorluk"]["uid"]
        self.assertIs(v["egitim"], True)
        bilgi = server.kayit_oturumu(uid)["playerInfo"]
        for adim in (0, 14, 15):
            bilgi["completed_tutorial"] = adim
            self.assertEqual(self.istemci.get("/uygulama/egitim").get_json(), {"adim": adim})
        bilgi["completed_tutorial"] = 3  # yarıda bırakılan eğitim yeniden başlamaz
        self.assertIs(self.istemci.post("/uygulama/gir", json={"uid": uid}).get_json()["egitim"], False)
        self.assertEqual(server.app.test_client().get("/uygulama/egitim").status_code, 403)

    def test_jetonsuz_uygulama_ulasamaz(self):
        with mock.patch.dict(os.environ, SE_UYGULAMA_JETONU="gizli"):
            self.assertEqual(self.istemci.get("/uygulama/imparatorluklar").status_code, 403)
            self.istemci.set_cookie("se_uygulama", "gizli")
            self.assertEqual(self.istemci.get("/uygulama/imparatorluklar").status_code, 200)

    def test_motor_yalniz_oturum_cereziyle_oynar(self):
        """Ruffle tek çerez taşır (frontend-utils navigator: add_cookie_str); jeton çerezi oyunun isteklerine gitmez."""
        komut = server.DINAMIK_YOL + "get_player_info.php"
        with mock.patch.dict(os.environ, SE_UYGULAMA_JETONU="gizli"):
            self.istemci.set_cookie("se_uygulama", "gizli")
            uid = self.istemci.post("/uygulama/yeni", json={}).get_json()["imparatorluk"]["uid"]
            self.istemci.delete_cookie("se_uygulama")
            veri = {"USERID": uid, "user_key": "x", "language": "tr"}
            self.assertNotEqual(self.istemci.post(komut, data=veri).status_code, 403)
            self.assertEqual(server.app.test_client().post(komut, data=veri).status_code, 403)
        with mock.patch.dict(os.environ, SE_UYGULAMA_JETONU="baska-surec"):
            self.assertEqual(self.istemci.post(komut, data=veri).status_code, 403)


class PythonGirisi(unittest.TestCase):
    def test_ilk_acilis_kopyalar_sonraki_dokunmaz(self):
        tanim = importlib.util.spec_from_file_location("mobil_giris", GIRIS)
        giris = importlib.util.module_from_spec(tanim)
        tanim.loader.exec_module(giris)
        with tempfile.TemporaryDirectory() as d:
            taban = os.path.join(d, "socialempires")
            giris.hazirla(taban, kok=KOK)
            self.assertEqual(sorted(os.listdir(os.path.join(taban, "mods"))), sorted(os.listdir(os.path.join(KOK, "mods"))))
            ayar = os.path.join(taban, "ayarlar.json")
            with open(ayar, "w", encoding="utf-8") as f:
                f.write("{}")
            giris.hazirla(taban, kok=KOK)
            self.assertEqual(oku(ayar), "{}")
            self.assertEqual(sorted(os.listdir(taban)), ["ayarlar.json", "mods"])


class Sozlesme(unittest.TestCase):
    """Rust ile Kotlin ayrı derlenir; ad ya da değişken sayısı uymazsa uygulama ancak çalışırken çöker."""

    def test_motorun_disa_actigi_islevler_kotlinle_ayni(self):
        rust = oku(MOBIL, "motor", "src", "lib.rs")
        kotlin = oku(JAVA, "motor", "MotorJni.kt")
        tur = {"jlong": "Long", "jint": "Int", "jdouble": "Double", "jfloat": "Float", "jboolean": "Boolean",
               "JString<'l>": "String", "JObjectArray<'l>": "Array<String>"}
        r = {}
        for ad, d in re.findall(r"fn Java_io_github_lahmacunveayran_socialempires_motor_MotorJni_(\w+)\(([^)]*)\)", rust):
            r[ad] = [tur.get(x.split(":")[1].strip(), "nesne") for x in d.split(",") if x.strip()]
        k = {}
        for ad, d in re.findall(r"external fun (\w+)\(([^)]*)\)", kotlin):
            turler = [x.split(":")[1].strip() for x in d.split(",") if x.strip()]
            k[ad] = [t if t in tur.values() else "nesne" for t in turler]
        self.assertGreater(len(k), 10)
        self.assertEqual(r, k)

    def test_motorun_cagirdigi_yontemler_kotlinde_var(self):
        cagrilar = set(re.findall(r'(?:iki_metin\(|call_method\(d, )"(\w+)"', oku(MOBIL, "motor", "src", "kopru.rs")))
        arayuz = oku(JAVA, "motor", "MotorJni.kt").split("interface MotorDinleyici")[1]
        self.assertEqual(cagrilar, set(re.findall(r"fun (\w+)\(", arayuz)))

    def test_python_girisi_ve_bildirim_sinifi(self):
        giris = oku(GIRIS)
        sinif = re.search(r'jclass\("([\w.]+)"\)\.(\w+)', giris)
        yol = os.path.join(MOBIL, "app", "src", "main", "java", *sinif[1].split(".")) + ".java"
        self.assertIn(f"public static void {sinif[2]}(String", oku(yol))
        self.assertIn(sinif[1], oku(MOBIL, "app", "proguard-rules.pro"))
        for ad in re.findall(r'getModule\("mobil_giris"\)\.callAttr\("(\w+)"', oku(JAVA, "Sunucu.kt") + oku(JAVA, "Uygulama.kt")):
            self.assertIn(f"def {ad}(", giris)

    def test_ruffle_tek_surume_sabit(self):
        """Motor kaynaktan derlenir (S-11); dal adı verilirse her derleme başka bir motor üretir."""
        surumler = set(re.findall(r"ruffle\.git\"(.*?)[,}]? ?(?:features|default-features|\})", oku(MOBIL, "motor", "Cargo.toml")))
        self.assertEqual(len(surumler), 1)
        self.assertRegex(surumler.pop(), r'rev = "[0-9a-f]{40}"')


class Paket(unittest.TestCase):
    def test_arayuzun_kullandigi_her_gorsel_oyunun_resmi(self):
        from araclar import mobil_paketi
        with tempfile.TemporaryDirectory() as d:
            mobil_paketi.hazirla(d)
            gelen = {os.path.splitext(a)[0] for a in os.listdir(os.path.join(d, "oyun-res", "drawable-nodpi"))}
            self.assertFalse(os.path.exists(os.path.join(d, "oyun-verisi", "ruffle-paketi.tgz")))
        kod = "".join(oku(k, a) for k, _, ds in os.walk(JAVA) for a in ds)
        kullanilan = set(re.findall(r"R\.drawable\.(\w+)", kod))
        self.assertTrue(kullanilan)
        # Uygulamanın kendi klasöründeki her resim ve film, onu oyunun dosyasından çıkaran aracın tablosunda olmalı
        # (CLAUDE.md: yalnızca oyunun görselleri)
        with open(os.path.join(KOK, "araclar", "mobil_gorselleri.py"), encoding="utf-8") as f:
            agac = ast.parse(f.read())
        cikan = {ast.literal_eval(a) for n in agac.body if isinstance(n, ast.Assign) and n.targets[0].id in
                 ("RESIMLER", "HAREKETLER", "TABLOLAR") for a in n.value.keys}
        res = os.path.join(MOBIL, "app", "src", "main", "res")
        kendi = {os.path.splitext(a)[0]: a for k, _, ds in os.walk(res) for a in ds
                 if not a.endswith((".xml", ".ttf"))}
        self.assertEqual(set(kendi), cikan | {"koy"})  # koy.webp ve koy.mp4: araclar/koy_cekimi.py
        self.assertLessEqual(kullanilan, gelen | set(kendi))
        for k, _, ds in os.walk(res):
            self.assertFalse([a for a in ds if a.endswith(".xml") and "drawable" in k], "elle çizilmiş vektör")


if __name__ == "__main__":
    unittest.main()
