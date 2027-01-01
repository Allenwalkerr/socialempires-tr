"""Çizim dosyalarının zaman çizelgesi betiklerini config/cizim_betikleri.json'a yazar: {çizim: {simge: {kare: hedef}}}.

Çizimlerdeki betikler yalnızca `stop()` ve `gotoAndPlay(n)`dir. Hedef -1: durur; n: o kareye gider (0'dan başlar); yazı: o etiketli kareye gider;
bilinmeyen betik `?` ile yazılır ve sayısı ekrana basılır. Kullanım: python araclar/cizim_betikleri.py [assets klasörü]
"""

import glob
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
from araclar import abc_okur  # noqa: E402

ITMELER = ("pushbyte", "pushshort", "pushint", "pushuint")


def _govde(a, g):
    """Karenin betiği ne yapar? -1, n ya da '?'; hiçbir şey yapmıyorsa None."""
    sonuc, son = None, None
    for i in a.coz(g).values():
        if i.ad in ITMELER or i.ad == "pushstring":
            son = a.deger(i)
        elif i.ad in ("callpropvoid", "callproperty"):
            ad = str(a.ad(i.isl[0])).split("::")[-1]
            if ad == "stop":
                sonuc = -1
            elif ad == "gotoAndPlay" and isinstance(son, (int, str)):
                sonuc = son - 1 if isinstance(son, int) else son  # yazıysa kare etiketidir
            elif ad == "play":
                continue
            else:
                return "?" + ad
        elif i.ad.startswith("if"):
            return "?kosul"
    return sonuc


def oku(yol):
    sonuc = {}
    try:
        with open(yol, "rb") as d:
            veri = d.read()
        for abc in abc_okur.abc_etiketleri(veri):
            a = abc_okur.Abc(abc[1] if isinstance(abc, tuple) else abc)
            adlar = a.yontem_adlari()
            govde = {str(ad): a.govdeler[m] for m, ad in adlar.items() if m in a.govdeler}
            for ad, g in govde.items():
                if not ad.endswith("/<kurucu>"):
                    continue
                sinif, kare, kayit = ad[:-len("/<kurucu>")], None, {}
                for i in a.coz(g).values():
                    if i.ad in ITMELER:
                        kare = a.deger(i)
                    elif i.ad == "getproperty" and kare is not None:
                        b = govde.get(f"{sinif}/{str(a.ad(i.isl[0])).split('::')[-1]}")
                        if b is not None:
                            s = _govde(a, b)
                            if s is not None:
                                kayit[str(kare)] = s
                        kare = None
                if kayit:
                    sonuc[sinif.split("::")[-1]] = kayit
    except (ValueError, IndexError, KeyError, TypeError) as hata:
        return os.path.basename(yol)[:-4], {"?": repr(hata)}
    return os.path.basename(yol)[:-4], sonuc


def main():
    assets = sys.argv[1] if len(sys.argv) > 1 else os.path.join(KOK, "assets")
    L = sorted(glob.glob(os.path.join(assets, "**", "buildingsprites", "*.swf"), recursive=True))
    with ProcessPoolExecutor() as e:
        hepsi = {ad: s for ad, s in e.map(oku, L, chunksize=8) if s}
    bilinmeyen = {ad: s for ad, s in hepsi.items() if "?" in json.dumps(s)}
    with open(os.path.join(KOK, "config", "cizim_betikleri.json"), "w", encoding="utf-8") as d:
        json.dump(hepsi, d, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        d.write("\n")
    print(f"{len(L)} çizim, betikli {len(hepsi)}, anlaşılmayan {len(bilinmeyen)}: {list(bilinmeyen.items())[:8]}")


if __name__ == "__main__":
    main()
