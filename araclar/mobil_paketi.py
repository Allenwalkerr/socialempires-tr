"""Mobil uygulamaya (mobil/) girecek oyun dosyalarını ve görselleri Gradle derlemesinden önce hazırlar.

mobil/app/build/oyun-verisi/ : uygulamanın içinde çalışan sunucu (araclar/android_paketi.py ile aynı; Ruffle'ın tarayıcı
                               paketi girmez, oyunu motor açar)
mobil/app/build/oyun-res/    : simge ve arayüzün kullandığı oyun görselleri (templates/img), olduğu gibi

Kullanım: python araclar/mobil_paketi.py
"""

import os
import shutil
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)

from araclar import android_paketi  # noqa: E402

GORSELLER = os.path.join(KOK, "templates", "img")


def kaynak_adi(dosya):
    """Android kaynak adı küçük harf, rakam ve alt çizgi ister: altin-kutu.png -> altin_kutu.png"""
    return dosya.lower().replace("-", "_")


def hazirla(cikti):
    veri = android_paketi.hazirla(cikti, "yok")
    hedef = os.path.join(cikti, "oyun-res", "drawable-nodpi")
    os.makedirs(hedef)
    oyun = os.path.join(GORSELLER, "oyun")
    for yol in [os.path.join(oyun, ad) for ad in os.listdir(oyun)] + [os.path.join(GORSELLER, "logo.png")]:
        shutil.copyfile(yol, os.path.join(hedef, kaynak_adi(os.path.basename(yol))))
    return veri


if __name__ == "__main__":
    hazirla(os.path.join(KOK, "mobil", "app", "build"))
