"""Köydeki doğal kaynaklar: ağaç, taş ve altın ne verir, nasıl geri gelir (docs/YOL_HARITASI_GODOT.md, G2).

Kurallar istemcinin (1.4.07) bayt kodundan: IsoElement/tick @300-2610, IsoEngine/getResourceMultiplier, MapInitializer$
(regenerateResources, spawnInitResources, spawnRemainingResources). Köy açılınca eski istemci bunları kendisi yapıp sunucuya
satma ve alma komutu yollardı; Godot köyünde sunucu doğrudan yapar.
"""

import math
import random

from oyun.ekonomi import timestamp_now

AGAC, TAS, ALTIN = "125", "126", "127"  # SUBCATFUNC_RESOURCE_*
TURLER = {AGAC: (19, 20, 21), TAS: (69, 70, 71, 72), ALTIN: (73, 74, 75, 76)}
YENILENEN = {80: ALTIN, 81: TAS}  # ID_BUILDING_REGEN_GOLD, _STONE
KAYNAK_KARESI = {AGAC: 4, TAS: 5, ALTIN: 2}
HIZLANDIRICI = {AGAC: 223, TAS: 222, ALTIN: 222}  # ID_BUILDING_FORESTRY, _MINERY
KENAR = (1, 2, 3, 4, 5, 6, 10, 11, 15, 16, 20, 21, 22, 23, 24, 25)  # arBorderTiles
ORTA = (7, 8, 9, 12, 13, 14, 17, 18, 19)  # Base/prepareAvailableGrid
BUYUK_KARO, EN = 20, 100
HAYVANLAR = {"h": ((505, "75", 7, 0), (504, "74", 7, 0), (571, "88", 6, 11)), "t": ((584, "90", 7, 0),)}  # no, işlev, NUM_*, en az seviye


def carpan(tur, seviye):
    """IsoEngine/getResourceMultiplier: yalnız altın 10, 15, 20 ve 25. seviyeden sonra 2, 3, 4, 5 katıdır; ağaç ve taş hep 1."""
    return 1 + sum(seviye > s for s in (10, 15, 20, 25)) if tur == ALTIN else 1


def dogal_bilgi(seviye, binalar, harita):
    """{işlev: [kesme süresi (sn), miktar, kaynağın karesi, yerine gelen ya da 0, çarpan]}. İstemci saniyede bir sayar: süre yukarı
    yuvarlanır; kereste ocağı ya da maden varsa ilk saniyede biter (@348-466)."""
    varlar = {int(e[0]) for e in harita["items"]}
    yeni = {tur: no for no, tur in YENILENEN.items()}
    return {tur: [1 if HIZLANDIRICI[tur] in varlar else math.ceil(float(binalar[str(nolar[0])]["activation"])),
                  int(float(binalar[str(nolar[0])]["collect"])) * carpan(tur, seviye), KAYNAK_KARESI[tur], yeni.get(tur, 0), carpan(tur, seviye)]
            for tur, nolar in TURLER.items()}


def _dolu_kareler(harita, binalar):
    dolu = set()
    for e in harita["items"]:
        b = binalar.get(str(e[0]))
        if b:
            dolu |= {(int(e[1]) - i, int(e[2]) - j) for i in range(int(b["width"])) for j in range(int(b["height"]))}
    return dolu


def _yakin_bos(dolu, x, y):
    """IsoEngine/encontrarTileProximaLibre: en yakın boş kare."""
    for r in range(EN):
        halka = [(a, b) for a in range(x - r, x + r + 1) for b in range(y - r, y + r + 1)
                 if max(abs(a - x), abs(b - y)) == r and 0 <= a < EN and 0 <= b < EN and (a, b) not in dolu]
        if halka:
            return min(halka, key=lambda k: (k[0] - x) ** 2 + (k[1] - y) ** 2)
    return None


def _rastgele_kare(karolar, r):
    k = r.choice(karolar) - 1
    return k % 5 * BUYUK_KARO + r.randrange(BUYUK_KARO), k // 5 * BUYUK_KARO + r.randrange(BUYUK_KARO)


def yenilenenler(harita, simdi, sure, r=random):
    """Kesilen taş ve altının yeri süre dolunca yeniden dolar (regenerateResources). Değişen öğe sayısı."""
    n = 0
    for e in harita["items"]:
        if int(e[0]) in YENILENEN and simdi - int(e[4] or 0) >= sure:
            e[0], e[3], e[4], n = r.choice(TURLER[YENILENEN[int(e[0])]]), 1, simdi, n + 1
    return n


def tamamla(kayit, harita, binalar, hayvan_siniri, r=random):
    """Eksilen taş, altın, ağaç ve hayvanları tamamlar. Yalnız sahip olunmayan arazide çıkar. Eklenen öğe sayısı."""
    simdi, dolu, once = timestamp_now(), _dolu_kareler(harita, binalar), len(harita["items"])
    karolar = list(KENAR) + [k for k in ORTA if k not in {int(g) for g in harita.get("expansions") or []}]

    def koy(no, x, y):
        k = _yakin_bos(dolu, x, y)
        if k:
            dolu.add(k)
            harita["items"].append([no, k[0], k[1], 1, simdi, 0])

    def say(*nolar):
        return sum(int(e[0]) in nolar for e in harita["items"][:once])

    for tur, kume, az, cok in ((ALTIN, 3, 5, 7), (TAS, 3, 5, 7), (AGAC, 10, 16, 20)):
        yeri = [no for no, t in YENILENEN.items() if t == tur]
        var = say(*TURLER[tur], *yeri)
        boy = r.randrange(az, cok)
        for _ in range(max(0, kume - var // ((az + cok) // 2))):
            x, y = _rastgele_kare(karolar, r)
            for _ in range(boy):
                koy(r.choice(TURLER[tur]), x, y)
        if tur == AGAC:
            for _ in range(max(0, 100 - var)):  # NUM_TREE_DISPERSE
                koy(r.choice(TURLER[AGAC]), *_rastgele_kare(karolar, r))
    gunluk = kayit["privateState"].setdefault("arrayAnimals", {})
    for no, islev, tam, en_az in HAYVANLAR.get(harita.get("race") or "h", ()):
        gelen = min(tam - say(no), hayvan_siniri - int(gunluk.get(islev) or 0))
        if int(harita.get("level") or 1) >= en_az and gelen > 0:
            for _ in range(gelen):
                koy(no, *_rastgele_kare(karolar, r))
            gunluk[islev] = int(gunluk.get(islev) or 0) + gelen
    return len(harita["items"]) - once
