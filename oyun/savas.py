"""Godot köyündeki savaşın verileri (docs/YOL_HARITASI_GODOT.md, G3): kim ne atar, kim nasıl davranır, köye kim saldırır.

Kurallar istemcinin (1.4.07) bayt kodundan. Savaşın kendisi istemcide geçer (godot/betik/savas.gd); sunucu yalnız ölen
birliği ("sell", nedeni KILL) ve öldürülen düşmanı ("kill") öğrenir, oyunun eski istemcisindeki gibi.
"""

import json
import os
from functools import lru_cache

# config/mermiler.json: IsoUnit/shootProjectil, IsoBuilding/Update @1150-1521, <Birlik>Delegate/get projectileDefinition ve
# ProjectileDefinition/<sınıf>'tan çıkarıldı: {birim|yapi: {id: [çizim, hız (piksel/kare), eğri, saçılma, gecikme (kare)]}}.
# Hızı istemcide ayrı yazılmayan eski mermilerde (FXArrowAnimation) okun hızı kullanıldı.
MERMI_DOSYASI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "mermiler.json")
OK = ["p.arrow", 30.0, 0.3, 20.0, 0]  # iki yöntemin de varsayılanı P_ARROW

SALDIRGAN, EDILGEN, KACAN = 1, 2, 3  # IA.CONDITION_AGGRESSIVE, PASSIVE, SURVIVE
# IA/<kurucu> @527-845: işleve göre davranış; 78-82 ve 77 kolunda kimi birlik ayrı
ISLEV_DAVRANISI = {"71": KACAN, "74": KACAN, "75": KACAN, "88": KACAN, "90": KACAN, "76": KACAN, "89": EDILGEN, "72": KACAN,
                   "73": KACAN, "86": EDILGEN, "87": KACAN}
OZEL_DAVRANIS = {575: EDILGEN, 582: EDILGEN, 604: KACAN, 866: KACAN, 886: KACAN, 569: SALDIRGAN}  # Kamikaze, tekne, davulcu, şifacılar, keşiş
SIFACILAR = {502, 570, 590, 866, 886}  # IsoUnit/updateAttack @57-149: düşmana değil dosta gider
ATAN_ISLEVLER = {"211", "231", "1711", "135"}  # IsoBuilding/Update @150-217: kule, kale, ejder avcısı, konak (ilkinin saldırısı 0)
# ElementsManager$/init @26-164: isStrongerAgainst dizinin ilkine bakar; vuruş 1,35 katıdır
ELEMENT_USTUNLUGU = {"92": "93", "93": "95", "94": "92", "95": "96", "96": "94"}


@lru_cache(maxsize=1)
def _mermiler():
    with open(MERMI_DOSYASI, encoding="utf-8") as d:
        return json.load(d)


def savas_satiri(i):
    """tanim satırının savaş bölümü: [vuruş aralığı (kare), uçar mı, mermi ya da null, ırk, davranış, element üstünlüğü]."""
    no, islev, menzil = int(i["id"]), i["subcat_functional"], int(float(i.get("attack_range") or 0))
    saldiri = float(i.get("attack") or 0)
    mermi = None
    if i["type"] == "u":
        if menzil > 1 and no not in SIFACILAR:  # IsoUnit/updateAttack @1557-1675
            mermi = _mermiler()["birim"].get(i["id"], OK)
        davranis = OZEL_DAVRANIS.get(no, ISLEV_DAVRANISI.get(islev, SALDIRGAN))
    else:
        if islev in ATAN_ISLEVLER and saldiri > 0:
            mermi = _mermiler()["yapi"].get(i["id"], OK)
        davranis = EDILGEN
    return [int(i.get("attack_interval") or 0), str(i.get("flying")) == "1", mermi, i.get("race"), davranis, ELEMENT_USTUNLUGU.get(islev, "")]


# MapInitializer$/getEnemyIds: oyuncunun ırkına göre (en düşük seviye, birlik). Trol şifacısı ve insan rahipleri şifacıdır.
_INSANA = ((0, 525), (4, 526), (8, 527), (12, 530), (16, 531), (20, 528), (20, 529), (26, 547), (28, 601), (30, 590))
_TROLE = ((0, 509), (0, 516), (0, 512), (6, 510), (6, 517), (6, 513), (12, 511), (12, 518), (12, 514), (18, 539), (18, 540),
          (18, 541), (30, 502), (30, 569))


def dusmanlar(seviye, irk):
    return [no for en_az, no in (_INSANA if irk == "h" else _TROLE) if seviye >= en_az]


KUSATANLAR = {"h": (585, 586, 597, 601), "t": (513, 517, 510, 520, 521, 541, 603)}  # siegeTownArmy, assaultTownStampede
KUSATAN_H = (510, 517, 520, 513)  # siegeTown: insan köyünü insan ordusu kuşatır
KUSATAN_T = (525, 526, 527, 528, 529, 530, 531, 547, 600, 598, 589, 585, 586, 587, 588, 601)  # siegeTrollTown
SOZLER = {"1": 582, "2": 584, "3": 586, "geri": 588, "dev": 590}  # Language.ASALTO_CAPITAN_H_*; troller bir fazlası


def saldiri_bilgisi(harita, metinler):
    """Köye kim saldırır: {irk, dusman: [...], tum: [...], soz}."""
    irk = harita.get("race") or "h"
    liste = dusmanlar(int(harita.get("level") or 1), irk)
    return {"irk": irk, "dusman": liste, "tum": sorted({*liste, *KUSATANLAR[irk], *(KUSATAN_H if irk == "h" else KUSATAN_T)}),
            "soz": {k: " ".join(metinler.get(n + (irk == "t"), "").split()) for k, n in SOZLER.items()}}
