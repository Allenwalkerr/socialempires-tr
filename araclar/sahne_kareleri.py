"""Oyunun SWF'lerindeki bir çizimi, betiksiz küçük bir SWF'ye koyar: mobil/masaustu onu saydam karelere döker.

Çizim değişmez; yalnızca oyun kodu çıkarılır ve istenen sembol boş bir sahneye konur.
    python araclar/sahne_kareleri.py <kaynak.swf> <sembol adı ya da kimliği> <çıktı.swf> <en> <boy> <x> <y> [büyütme [kare]]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from oyun import swf_yama  # noqa: E402

ATILAN = {0, 1, 4, 5, 9, 12, 15, 26, 28, 41, 43, 56, 69, 70, 76, 77, 82, 86, 255}
SEMBOLLER, CIZIMI_KOY, BETIK, KARE, SON, OZELLIK = 76, 26, 12, 1, 0, 69


def semboller(govde: bytes):
    """{ad: kimlik}"""
    cikti = {}
    for kod, bas, _, _ in swf_yama._etiketler(govde):
        if kod == SEMBOLLER:
            p = bas + 2
            for _ in range(struct.unpack_from("<H", govde, bas)[0]):
                son = govde.index(b"\0", p + 2)
                cikti[govde[p + 2:son].decode()] = struct.unpack_from("<H", govde, p)[0]
                p = son + 1
    return cikti


class _Bit:
    def __init__(self):
        self.b = ""

    def yaz(self, deger, n):
        self.b += format(deger & ((1 << n) - 1), f"0{n}b")
        return self

    def bayt(self):
        b = self.b + "0" * (-len(self.b) % 8)
        return bytes(int(b[i:i + 8], 2) for i in range(0, len(b), 8))


def sembollu_swf(veri: bytes, sembol, en: float, boy: float, x: float, y: float, buyut: float = 1.0,
                 kare: int = 0) -> bytes:
    """kare: çizimin içinde durulacak kare (her kare bir duruş ya da yürüyüştür); 0 ise çizim kendi akışında oynar."""
    govde = swf_yama._govde(veri)
    kimlik = int(sembol) if str(sembol).isdigit() else semboller(govde)[sembol]
    dik = _Bit().yaz(25, 5)
    for d in (0, en, 0, boy):
        dik.yaz(round(d * 20), 25)
    hiz = govde[(5 + (govde[0] >> 3) * 4 + 7) // 8:][:2]
    etiket = [swf_yama._baslik(OZELLIK, 4) + b"\0" * 4]
    for kod, bas, son, _ in swf_yama._etiketler(govde):
        if kod is not None and kod not in ATILAN:
            etiket.append(swf_yama._baslik(kod, son - bas) + govde[bas:son])
    o = round(buyut * 65536)
    matris = _Bit().yaz(1, 1).yaz(22, 5).yaz(o, 22).yaz(o, 22).yaz(0, 1).yaz(22, 5).yaz(round(x * 20), 22).yaz(round(y * 20), 22)
    koy = bytes([0b00100110]) + struct.pack("<HH", 1, kimlik) + matris.bayt() + b"c\0"
    etiket.append(swf_yama._baslik(CIZIMI_KOY, len(koy)) + koy)
    if kare:
        # c.gotoAndStop(kare)
        it = struct.pack("<BiBi", 7, kare, 7, 1) + b"\0c\0"
        betik = b"\x96" + struct.pack("<H", len(it)) + it + b"\x1c\x96\x0d\0\0gotoAndStop\0\x52\x17\0"
        etiket.append(swf_yama._baslik(BETIK, len(betik)) + betik)
    etiket += [swf_yama._baslik(KARE, 0), swf_yama._baslik(SON, 0)]
    yeni = dik.bayt() + hiz + b"\x01\x00" + b"".join(etiket)
    return b"FWS" + veri[3:4] + struct.pack("<I", len(yeni) + 8) + yeni


if __name__ == "__main__":
    kaynak, ad, hedef, *olcu = sys.argv[1:]
    with open(kaynak, "rb") as f:
        sonuc = sembollu_swf(f.read(), ad, *map(float, olcu[:5]), *map(int, olcu[5:]))
    with open(hedef, "wb") as f:
        f.write(sonuc)
