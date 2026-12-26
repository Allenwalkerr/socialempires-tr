"""Mobil uygulamanın Python girişi: Sunucu.kt `baslat()`ı ayrı bir iş parçacığında çağırır.

Oyun dosyaları (oyun/, templates/, config/...) uygulamayla gelir. Kayıtlar, ayarlar, modlar ve indirilen varlıklar
`taban` klasöründedir; güncellemede korunur, uygulama kaldırılınca silinir.
"""

import os
import shutil

KOK = os.path.dirname(os.path.abspath(__file__))


def hazirla(taban, kok=KOK):
    """Yazılabilir klasörü kurar; ayar ve modları yalnızca ilk açılışta kopyalar. Yarım kopya yerine geçmez."""
    os.makedirs(taban, exist_ok=True)
    ayar = os.path.join(taban, "ayarlar.json")
    if not os.path.exists(ayar):
        shutil.copyfile(os.path.join(kok, "ayarlar.json"), ayar + ".tmp")
        os.replace(ayar + ".tmp", ayar)
    modlar = os.path.join(taban, "mods")
    if not os.path.isdir(modlar):
        gecici = modlar + ".tmp"
        shutil.rmtree(gecici, ignore_errors=True)
        # copytree değil: Android dosya izni ve SELinux özniteliği kopyalamayı reddeder
        kaynak = os.path.join(kok, "mods")
        for klasor, _, dosyalar in os.walk(kaynak):
            hedef = os.path.join(gecici, os.path.relpath(klasor, kaynak))
            os.makedirs(hedef, exist_ok=True)
            for ad in dosyalar:
                shutil.copyfile(os.path.join(klasor, ad), os.path.join(hedef, ad))
        os.replace(gecici, modlar)


def baslat(taban, jeton, kapi):
    """Sunucuyu 127.0.0.1:`kapi`de açar; dönmez. `jeton`u bilmeyen öteki uygulamalar oyuna ulaşamaz."""
    # oyun modülleri bunları içe aktarılırken okur
    os.environ["SE_TABAN_DIZINI"] = taban
    os.environ["SE_UYGULAMA_JETONU"] = jeton
    os.environ["SE_PORT"] = str(kapi)
    hazirla(taban)
    from oyun.sunucu import calistir
    _saldiri_bildirimini_bagla()
    calistir()


def _saldiri_bildirimini_bagla():
    try:
        from java import jclass
    except ImportError:  # masaüstünde ve testlerde Java yok
        return
    from oyun import bildirim
    bildirim.dinleyici = jclass("io.github.lahmacunveayran.socialempires.Bildirimler").saldiri


def bildirimler():
    """Uygulama arka plana geçince kurulacak bildirimler, JSON [{kimlik, zaman, metin}]."""
    try:
        from oyun import bildirim
        return bildirim.android_listesi()
    except Exception as hata:  # bildirim kurulamasa da uygulama kapanabilsin
        print(f" ! Bildirimler hesaplanamadi: {hata}")
        return "[]"
