"""Mobil uygulamanın ekranlarındaki oyun çizimlerini oyunun kendi dosyalarından, keskin boyda çıkarır.

Hiçbir şey çizilmez: her resim, oyunun SWF'indeki bir çizimin motorla (mobil/masaustu) büyük boyda görüntülenmiş
hâlidir. Oyunun çizimleri çizgisel olduğu için büyütünce bulanıklaşmaz.

Kullanım: python araclar/mobil_gorselleri.py [ad ...]
Gerekli: oyun varlıkları (assets/), `cargo build --release` edilmiş mobil/masaustu ve webp destekli Pillow.
Çıktı: mobil/app/src/main/res/drawable-nodpi/*.webp
"""

import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)

from araclar.sahne_kareleri import sembollu_swf  # noqa: E402

OYUN = "flash/SocialEmpires1.4.07sec_fixed.swf"
MOTOR = os.path.join(KOK, "mobil", "masaustu", "target", "release", "se_masaustu")
HEDEF = os.path.join(KOK, "mobil", "app", "src", "main", "res", "drawable-nodpi")

# ad: (dosya, çizim, tuval eni, boyu, x, y, büyütme)
RESIMLER = {
    "dugme_yesil": (OYUN, 446, 900, 300, 450, 150, 5),
    "dugme_ahsap": (OYUN, 1309, 900, 400, 450, 200, 4),
    "tomar": (OYUN, 2682, 1400, 600, 700, 480, 3),
    "buyuk_pencere": (OYUN, 2306, 1400, 1100, 700, 600, 2),
    "balon": (OYUN, 800, 1600, 1000, 600, 400, 4),
    "kapat": (OYUN, 77, 300, 300, 150, 150, 4),
    "xp_bos": (OYUN, 303, 1400, 600, 200, 100, 4),
    "xp_dolu": (OYUN, 306, 1400, 600, 200, 100, 4),
    "yildiz": (OYUN, 309, 2000, 500, 200, 250, 5),
}

# Oyunun görev tabloları ve olay resimleri; dosya olduğu gibi kopyalanır. Yükleme ekranında ve menü kartlarında.
TABLOLAR = {
    "tablo_ejderha": "quest_chinos_dragones", "tablo_iblis": "quest_balrog", "tablo_buyuculer": "quest_magos",
    "tablo_hazine": "quest_treasure", "tablo_viking": "quest_vikingos_cerveza", "tablo_agac": "quest_arbolvida",
    "tablo_gecitler": "quest_portales", "tablo_yeti": "quest_yeti_negro", "tablo_kralice": "quest_cleopatra",
    "tablo_pagoda": "quest_chinos_fuegos", "tablo_gemi": "barco", "tablo_savunma": "ganas_defensa",
    "tablo_ordu": "ataque_ganado", "tablo_sandik": "TESORO", "tablo_muttefik": "alert_allies",
    "tablo_kupa": "tournament_friends",
}

# ad: (dosya, çizim, en, boy, x, y, büyütme, kare, kaç kare, kaçta bir, kare süresi (ms), yer gölgesi atılsın mı)
HAREKETLER = {
    "arthur": (OYUN, 3057, 520, 880, -1060, -560, 2.0, 0, 132, 3, 100, False),
    "ates_ejderhasi": ("buildingsprites/2177_fireExtremeDragon.swf", "2177_fireExtremeDragon", 1100, 1150, 600, 980, 1.35, 8, 40, 1, 33, True),
}


def kareler(dosya, cizim, en, boy, x, y, buyut, kare=0, adet=1):
    with open(os.path.join(KOK, "assets", dosya), "rb") as f:
        swf = sembollu_swf(f.read(), cizim, en, boy, x, y, buyut, kare)
    with tempfile.TemporaryDirectory() as gecici:
        yol = os.path.join(gecici, "cizim.swf")
        with open(yol, "wb") as f:
            f.write(swf)
        subprocess.run([MOTOR, "kareler", yol, str(en), str(boy), str(adet), os.path.join(gecici, "k")],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        adlar = sorted(a for a in os.listdir(gecici) if a.endswith(".png"))
        return [Image.open(os.path.join(gecici, a)).convert("RGBA") for a in adlar]


def kirp(resimler):
    """Bütün kareler aynı kutudan kırpılır: hareket yerinden oynamasın."""
    kutular = [k for k in (r.getchannel("A").getbbox() for r in resimler) if k]
    kutu = (min(k[0] for k in kutular), min(k[1] for k in kutular), max(k[2] for k in kutular), max(k[3] for k in kutular))
    en, boy = resimler[0].size
    if kutu[0] == 0 or kutu[1] == 0 or kutu[2] == en or kutu[3] == boy:
        print(f"  uyarı: çizim tuvale sığmıyor {kutu}")
    return [r.crop(kutu) for r in resimler]


def golgesiz(resim):
    """Oyunun birlik altına koyduğu düz, yarı saydam yer gölgesi; havada uçarken anlamsız kalır."""
    nokta = resim.load()
    en, boy = resim.size
    for y in range(boy // 2, boy):
        for x in range(en):
            r, g, b, a = nokta[x, y]
            if a < 120 and r + g + b < 40:
                nokta[x, y] = (0, 0, 0, 0)
    return resim


def dongu(resimler):
    """İlk kareye geri dönülen yer: kanat çırpışı kendi boyunda döner."""
    kucuk = [r.resize((64, 64)).tobytes() for r in resimler]
    fark = [sum(abs(a - b) for a, b in zip(kucuk[0], k)) for k in kucuk]
    aday = range(10, len(fark))
    if not aday:
        return resimler
    en_yakin = min(aday, key=lambda i: fark[i])
    print("  döngü", en_yakin, "kare; dikiş farkı en büyük farkın %", round(100 * fark[en_yakin] / max(fark), 1))
    return resimler[:en_yakin]


def main(istenen):
    os.makedirs(HEDEF, exist_ok=True)
    for ad, olcu in RESIMLER.items():
        if not istenen or ad in istenen:
            resim = kirp(kareler(*olcu))[0]
            resim.save(os.path.join(HEDEF, ad + ".webp"), quality=92, method=6, exact=False)
            print(ad, resim.size)
    for ad, kaynak in TABLOLAR.items():
        if not istenen or ad in istenen:
            shutil.copyfile(os.path.join(KOK, "assets", "images_new", kaynak + ".jpg"), os.path.join(HEDEF, ad + ".jpg"))
    for ad, (dosya, cizim, en, boy, x, y, buyut, kare, adet, atla, sure, golge) in HAREKETLER.items():
        if istenen and ad not in istenen:
            continue
        hepsi = kareler(dosya, cizim, en, boy, x, y, buyut, kare, adet)
        if golge:
            hepsi = [golgesiz(r) for r in hepsi]
        hepsi = kirp(dongu(hepsi) if golge else hepsi)[::atla]
        yol = os.path.join(HEDEF, ad + ".webp")
        hepsi[0].save(yol, save_all=True, append_images=hepsi[1:], duration=sure, loop=0, quality=78, method=4)
        print(ad, hepsi[0].size, len(hepsi), "kare", os.path.getsize(yol) // 1024, "KB")


if __name__ == "__main__":
    main(set(sys.argv[1:]))
