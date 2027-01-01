"""Koleksiyonlar: hangi parça nereden düşer, takas ve nakit bedeli (1.4.07 CollectableManager). Tablo: config/koleksiyonlar.json."""

import json
import os
import random

from oyun.komutlar import _koleksiyon, _takas_olur

DUSMAN, PATRON, AKIN, HASAT, SANDIK, ZOR = range(6)  # SOURCE_*
ORANLAR = (0.5, 2.5, 4)  # DROP_RATES: destansı, nadir, sıradan (yüzde, birikimli)
PATRON_ISLEV = "84"  # SUBCATFUNC_UNIT_BOSS
_tablo = None


def tablo():
    global _tablo
    if _tablo is None:
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "koleksiyonlar.json"), encoding="utf-8") as d:
            _tablo = json.load(d)["liste"]
    return _tablo


def dusen(kaynak, irk, r=random):
    """CollectableManager$/getLoot: düşen parça (koleksiyon, parça) ya da None. Trol köyüne parça düşmez."""
    if irk == "t":
        return None
    zar = r.random() * (ORANLAR[1] if kaynak in (PATRON, SANDIK) else 100)
    sira = next((i for i, oran in enumerate(ORANLAR) if oran > zar), None)
    if kaynak == ZOR and r.random() >= 0.5:
        return None
    for i in range(len(ORANLAR) if sira is None else sira, len(ORANLAR)):  # o sıklıkta parça yoksa bir sonrakine bakılır
        L = [(c + 1, p + 1) for c, k in enumerate(tablo()) for p, (_, yer, siklik) in enumerate(k["parca"]) if (yer, siklik) == (kaynak, i)]
        if L:
            return L[int(r.random() * len(L))]
    return None


def nakit(kayit, c):
    """CollectableManager$/getRealPrice: eldeki her farklı parça bir nakit düşürür (en az 1); 10. ve 20. sabit."""
    k = tablo()[c - 1]["nakit"]
    return k if c in (10, 20) else max(1, k - sum(int(p or 0) >= 1 for p in _koleksiyon(kayit, c)[1:6]))


def takas(kayit, c):
    return bool(_takas_olur(kayit, c, tablo()[c - 1]["odul"]))
