"""Oyunun çizim dosyalarını (SWF) Godot'un anlayacağı parçalara ayırır: resimler, şekiller, zaman çizelgeleri.

Hiçbir şey yeniden çizilmez: resimler dosyadaki baytlardır, şekiller dosyadaki köşelerdir, hareketler dosyadaki
dönüşümlerdir. Biçim: SWF File Format Specification 19. Anlaşılmayan her şey `eksik` listesine yazılır.
"""

import lzma
import struct
import zlib


class _Bit:
    """SWF bit okuyucusu (en anlamlı bit önce)."""

    def __init__(self, veri, yer):
        self.v, self.p = veri, yer * 8

    def u(self, n):
        if not n:
            return 0
        a, b = self.p >> 3, (self.p + n + 7) >> 3
        self.p += n
        return (int.from_bytes(self.v[a:b], "big") >> (b * 8 - self.p)) & ((1 << n) - 1)

    def s(self, n):
        d = self.u(n)
        return d - (1 << n) if n and d >> (n - 1) else d

    def hizala(self):
        self.p = (self.p + 7) & ~7
        return self.p >> 3

    def bayt(self):
        y = self.hizala()
        self.p += 8
        return self.v[y]

    def u16(self):
        y = self.hizala()
        self.p += 16
        return self.v[y] | self.v[y + 1] << 8

    def kutu(self):
        self.hizala()
        n = self.u(5)
        d = [self.s(n) for _ in range(4)]
        return [d[0] / 20, d[2] / 20, d[1] / 20, d[3] / 20]  # x0 y0 x1 y1, piksel

    def matris(self):
        """[a, b, c, d, tx, ty]: x' = a x + c y + tx, y' = b x + d y + ty; kaydırma piksel."""
        self.hizala()
        a = d = 1.0
        b = c = 0.0
        if self.u(1):
            n = self.u(5)
            a, d = self.s(n) / 65536, self.s(n) / 65536
        if self.u(1):
            n = self.u(5)
            b, c = self.s(n) / 65536, self.s(n) / 65536
        n = self.u(5)
        tx, ty = self.s(n) / 20, self.s(n) / 20
        return [a, b, c, d, tx, ty]

    def renk(self, alfa):
        y = self.hizala()
        n = 4 if alfa else 3
        self.p += n * 8
        r = list(self.v[y:y + n])
        return r if alfa else r + [255]

    def renk_donusumu(self):
        """[r, g, b, a çarpanı, r, g, b, a eki]; ek 0-255."""
        self.hizala()
        ek, carp = self.u(1), self.u(1)
        n = self.u(4)
        c = [self.s(n) / 256 for _ in range(4)] if carp else [1.0] * 4
        return c + ([self.s(n) for _ in range(4)] if ek else [0] * 4)


def ac(veri):
    if veri[:3] == b"CWS":
        return veri[:8] + zlib.decompress(veri[8:])
    if veri[:3] == b"ZWS":
        return veri[:8] + lzma.decompress(veri[12:17] + b"\xff" * 8 + veri[17:], format=lzma.FORMAT_ALONE)
    if veri[:3] == b"FWS":
        return veri
    raise ValueError("SWF değil")


def etiketler(v, i, son):
    while i + 2 <= son:
        h = v[i] | v[i + 1] << 8
        i += 2
        tur, n = h >> 6, h & 63
        if n == 63:
            n, = struct.unpack_from("<I", v, i)
            i += 4
        yield tur, i, i + n
        i += n
        if tur == 0:
            return


class Cizim:
    def __init__(self, veri):
        self.v = v = ac(veri)
        b = _Bit(v, 8)
        self.sahne = b.kutu()
        i = b.hizala()
        self.hiz = v[i + 1] + v[i] / 256
        self.resim, self.sekil, self.film, self.ad, self.eksik = {}, {}, {}, {}, set()
        self.jpeg_tablosu = None
        self.kok = self._film(i + 4, len(v), True)

    # --- resimler

    def _resim(self, tur, i, son):
        v = self.v
        no = v[i] | v[i + 1] << 8
        if tur in (20, 36):
            bicim, en, boy = v[i + 2], v[i + 3] | v[i + 4] << 8, v[i + 5] | v[i + 6] << 8
            self.resim[no] = {"en": en, "boy": boy, "ham": (tur, bicim, i + 7, son)}
            return
        alfa = None
        if tur == 6:
            d = (self.jpeg_tablosu or b"") + v[i + 2:son]
        elif tur == 21:
            d = v[i + 2:son]
        else:
            n, = struct.unpack_from("<I", v, i + 2)
            bas = i + 6 + (2 if tur == 90 else 0)
            d = v[bas:bas + n]
            if bas + n < son:
                alfa = (bas + n, son)
        if d[:4] in (b"\xff\xd9\xff\xd8", b"\xff\xd8\xff\xd9"):  # eski SWF'lerdeki bozuk başlık (belge: DefineBitsJPEG2)
            d = d[4:]
        d = d.replace(b"\xff\xd9\xff\xd8", b"")
        en, boy = _olcu(d)
        self.resim[no] = {"en": en, "boy": boy, "dosya": d, "alfa": alfa}

    def rgba(self, no):
        """Kayıpsız resmi RGBA baytlarına açar (önceden çarpılmış saydamlık geri bölünür)."""
        r = self.resim[no]
        tur, bicim, i, son = r["ham"]
        en, boy = r["en"], r["boy"]
        cikti = bytearray(en * boy * 4)
        if bicim == 3:
            renk_sayisi = self.v[i] + 1
            d = zlib.decompress(self.v[i + 1:son])
            k = 4 if tur == 36 else 3
            tablo = [d[j * k:j * k + k] + (b"" if k == 4 else b"\xff") for j in range(renk_sayisi)]
            tablo += [b"\0\0\0\0"] * (256 - renk_sayisi)
            satir, yer = (en + 3) & ~3, renk_sayisi * k
            pikseller = b"".join(d[yer + y * satir:yer + y * satir + en] for y in range(boy))
            for kanal in range(4):
                cikti[kanal::4] = pikseller.translate(bytes(t[kanal] for t in tablo))
        elif bicim == 5:
            d = zlib.decompress(self.v[i:son])[:en * boy * 4]
            cikti[0::4], cikti[1::4], cikti[2::4] = d[1::4], d[2::4], d[3::4]
            cikti[3::4] = d[0::4] if tur == 36 else b"\xff" * (en * boy)
        else:
            d = zlib.decompress(self.v[i:son])
            satir = (en * 2 + 3) & ~3
            for y in range(boy):
                for x in range(en):
                    p = d[y * satir + x * 2] << 8 | d[y * satir + x * 2 + 1]
                    cikti[(y * en + x) * 4:(y * en + x) * 4 + 4] = bytes(
                        ((p >> 10 & 31) * 255 // 31, (p >> 5 & 31) * 255 // 31, (p & 31) * 255 // 31, 255))
        if tur == 36:
            for j in range(0, len(cikti), 4):
                a = cikti[j + 3]
                if 0 < a < 255:
                    for k in range(j, j + 3):
                        cikti[k] = min(255, (cikti[k] * 255 + a // 2) // a)
        return bytes(cikti)

    # --- şekiller

    def _dolgular(self, b, surum, morf=False):
        n = b.bayt()
        if n == 255 and surum > 1:
            n = b.u16()
        L = []
        for _ in range(n):
            t = b.bayt()
            if t == 0:
                r = b.renk(surum >= 3)
                L.append({"renk": r})
                if morf:
                    b.renk(True)
            elif t in (0x10, 0x12, 0x13):
                m = b.matris()
                if morf:
                    b.matris()
                b.hizala()
                b.u(4)
                duraklar = []
                for _ in range(b.u(4)):
                    duraklar.append([b.bayt(), b.renk(surum >= 3)])
                    if morf:
                        b.bayt()
                        b.renk(True)
                if t == 0x13:
                    b.u16()
                L.append({"gecis": "daire" if t != 0x10 else "dogru", "m": m, "durak": duraklar})
            elif 0x40 <= t <= 0x43:
                no = b.u16()
                m = b.matris()
                if morf:
                    b.matris()
                L.append({"resim": no, "m": [m[0] / 20, m[1] / 20, m[2] / 20, m[3] / 20, m[4], m[5]],
                          "tekrar": not t & 1, "keskin": t >= 0x42} if no != 65535 else None)
            else:
                raise ValueError("bilinmeyen dolgu %#x" % t)
        return L

    def _cizgiler(self, b, surum, morf=False):
        n = b.bayt()
        if n == 255 and surum > 1:
            n = b.u16()
        L = []
        for _ in range(n):
            en = b.u16() / 20
            if morf:
                b.u16()
            if surum < 4:
                r = b.renk(surum >= 3)
                if morf:
                    b.renk(True)
                L.append({"en": en, "renk": r, "uc": 0, "kose": 0})
                continue
            uc, kose, dolgulu = b.u(2), b.u(2), b.u(1)
            b.u(2 + 1 + 5 + 1)
            son_uc = b.u(2)
            if kose == 2:
                b.u16()
            if dolgulu:
                # DefineShape4 dolgusu tek dolgu kaydıdır: sayaçsız okunur
                d = self._tek_dolgu(b, surum)
                L.append({"en": en, "renk": (d or {}).get("renk") or [0, 0, 0, 0], "uc": uc, "kose": kose})
                self.eksik.add("çizgi dolgusu")
            else:
                L.append({"en": en, "renk": b.renk(True), "uc": uc, "kose": kose})
                if morf:
                    b.renk(True)
            del son_uc
        return L

    def _tek_dolgu(self, b, surum):
        y = b.hizala()
        gecici = _Bit(b"\x01" + self.v[y:y + 4096], 0)
        d = self._dolgular(gecici, surum)[0]
        b.p = (y + gecici.hizala() - 1) * 8
        return d

    def _sekil(self, tur, i, son):
        surum = {2: 1, 22: 2, 32: 3, 83: 4}[tur]
        no = self.v[i] | self.v[i + 1] << 8
        b = _Bit(self.v, i + 2)
        kutu = b.kutu()
        if surum == 4:
            b.kutu()
            b.bayt()
        dolgu, cizgi = self._dolgular(b, surum), self._cizgiler(b, surum)
        self.sekil[no] = {"kutu": kutu, "kat": self._yollar(b, dolgu, cizgi, surum)}

    def _yollar(self, b, dolgu, cizgi, surum):
        """Kenar kayıtlarını boya sırasında katmanlara çevirir: {dolgu|cizgi, yol: [[x, y, (cx, cy)?]...]}."""
        b.hizala()
        nd, nc = b.u(4), b.u(4)
        katlar, x, y = [], 0, 0
        d0 = d1 = ci = 0
        kenar_d, kenar_c = {}, {}

        def bosalt():
            for k in sorted(kenar_d):
                if dolgu[k - 1]:
                    katlar.append({"dolgu": dolgu[k - 1], "yol": _zincirle(kenar_d[k])})
            for k in sorted(kenar_c):
                katlar.append({"cizgi": cizgi[k - 1], "yol": _zincirle(kenar_c[k])})
            kenar_d.clear()
            kenar_c.clear()

        while True:
            if not b.u(1):
                f = b.u(5)
                if not f:
                    break
                if f & 1:
                    n = b.u(5)
                    x, y = b.s(n), b.s(n)
                if f & 2:
                    d0 = b.u(nd)
                if f & 4:
                    d1 = b.u(nd)
                if f & 8:
                    ci = b.u(nc)
                if f & 16:
                    bosalt()
                    dolgu, cizgi = self._dolgular(b, surum), self._cizgiler(b, surum)
                    b.hizala()
                    nd, nc = b.u(4), b.u(4)
                continue
            if b.u(1):
                n = b.u(4) + 2
                if b.u(1):
                    dx, dy = b.s(n), b.s(n)
                elif b.u(1):
                    dx, dy = 0, b.s(n)
                else:
                    dx, dy = b.s(n), 0
                k = ((x, y), None, (x + dx, y + dy))
            else:
                n = b.u(4) + 2
                cx, cy = x + b.s(n), y + b.s(n)
                k = ((x, y), (cx, cy), (cx + b.s(n), cy + b.s(n)))
            x, y = k[2]
            if d1:
                kenar_d.setdefault(d1, []).append(k)
            if d0:
                kenar_d.setdefault(d0, []).append((k[2], k[1], k[0]))
            if ci:
                kenar_c.setdefault(ci, []).append(k)
        bosalt()
        return katlar

    # --- zaman çizelgeleri

    def _film(self, i, son, kok=False):
        """Her kare, o karede görünen parçaların derinlik sırasıyla listesi; aynı kare tekrar yazılmaz."""
        v, liste, kareler, etiket = self.v, {}, [], {}
        for tur, a, z in etiketler(v, i, son):
            try:
                if tur == 1:
                    kare = [liste[d] for d in sorted(liste)]
                    kareler.append(kareler[-1] if kareler and kareler[-1] == kare else kare)
                elif tur in (26, 70):
                    self._yerlestir(tur, a, liste, len(kareler))
                elif tur == 4:
                    no, d = struct.unpack_from("<HH", v, a)
                    b = _Bit(v, a + 4)
                    liste[d] = {"no": no, "m": b.matris(), "bas": len(kareler), "derin": d}
                elif tur in (5, 28):
                    liste.pop(struct.unpack_from("<H", v, a + (2 if tur == 5 else 0))[0], None)
                elif tur == 43:
                    etiket[v[a:v.index(b"\0", a)].decode("utf-8", "replace")] = len(kareler)
                elif not kok:
                    pass
                elif tur in (2, 22, 32, 83):
                    self._sekil(tur, a, z)
                elif tur in (6, 20, 21, 35, 36, 90):
                    self._resim(tur, a, z)
                elif tur == 8:
                    self.jpeg_tablosu = v[a:z - 2] if v[z - 2:z] == b"\xff\xd9" else v[a:z]
                elif tur == 39:
                    self.film[v[a] | v[a + 1] << 8] = self._film(a + 4, z)
                elif tur == 76:
                    j = a + 2
                    for _ in range(v[a] | v[a + 1] << 8):
                        s = v.index(b"\0", j + 2)
                        self.ad[v[j + 2:s].decode("utf-8", "replace")] = v[j] | v[j + 1] << 8
                        j = s + 1
                elif tur == 34:
                    self._dugme(a, z)
                elif tur in (46, 84):
                    self.eksik.add("biçim değiştiren şekil")
                elif tur in (11, 33, 37):
                    self.eksik.add("yazı")
            except (IndexError, ValueError, struct.error) as hata:
                self.eksik.add("etiket %d okunamadı: %s" % (tur, hata))
        return {"kare": kareler, "etiket": etiket}

    def _dugme(self, i, son):
        """DefineButton2: dört kareli film sayılır (duruş, üstünde, basılı, dokunma alanı)."""
        v, haller = self.v, [{}, {}, {}, {}]
        b = _Bit(v, i + 5)
        while (f := b.bayt()) and b.p < son * 8:
            no, derin = b.u16(), b.u16()
            y = {"no": no, "m": b.matris(), "r": b.renk_donusumu(), "bas": 0, "derin": derin}
            if f & 16:
                b.hizala()
                y["suz"] = self._suzgec(b)
            if f & 32:
                kip = b.bayt()
                if kip > 2:
                    y["karisim"] = kip
            for h in range(4):
                if f >> h & 1:
                    haller[h][derin] = y
        self.film[v[i] | v[i + 1] << 8] = {"kare": [[h[d] for d in sorted(h)] for h in haller], "etiket": {}}

    def _yerlestir(self, tur, i, liste, kare):
        v = self.v
        f = v[i]
        g = 0
        i += 1
        if tur == 70:
            g = v[i]
            i += 1
        d = v[i] | v[i + 1] << 8
        i += 2
        if g & 8 or (g & 16 and f & 2):
            i = v.index(b"\0", i) + 1
        b = _Bit(v, i)
        y = dict(liste[d]) if f & 1 and d in liste else {"m": [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]}
        if f & 2:
            y["no"] = b.u16()
            y["bas"] = kare  # içteki film bu karede baştan başlar
        if f & 4:
            y["m"] = b.matris()
        if f & 8:
            y["r"] = b.renk_donusumu()
        if f & 16:
            b.u16()
        if f & 32:
            s = v.index(b"\0", b.hizala())
            y["ad"] = v[b.hizala():s].decode("utf-8", "replace")
            b.p = (s + 1) * 8
        if f & 64:
            y["kes"] = b.u16()
        if g & 1:
            y["suz"] = self._suzgec(b)
        if g & 2:
            kip = b.bayt()
            y.pop("karisim", None)
            if kip > 2:  # 1 düz, 2 katman: ikisi de olağan boyanır
                y["karisim"] = kip
        y["derin"] = d
        if "no" in y:
            liste[d] = y

    def _suzgec(self, b):
        """FILTERLIST: [(tür, ayarlar...)]. Yarıçaplar piksel; 1 bulanıklık (x, y, geçiş), 2 parlama (renk, x, y, güç, bayrak),
        0 gölge (renk, x, y, güç, bayrak, açı, uzaklık), 3 kabartma (gölge, ışık, x, y, güç, bayrak, açı, uzaklık), 6 renk matrisi (20 sayı)."""
        v, L = self.v, []
        for _ in range(b.bayt()):
            t, i = b.bayt(), b.hizala()
            if t in (4, 7):
                n = v[i]
                b.p += 8 * (1 + 5 * n + 19)
                self.eksik.add("geçişli süzgeç")
            elif t == 5:
                x, y = v[i], v[i + 1]
                b.p += 8 * (2 + 8 + 4 * x * y + 5)
                self.eksik.add("evrişim süzgeci")
            else:
                b.p += 8 * {0: 23, 1: 9, 2: 15, 3: 27, 6: 80}[t]
                sabit = lambda k, n: [s / 65536 for s in struct.unpack_from("<%di" % n, v, k)]
                if t == 1:
                    L.append((1, *sabit(i, 2), v[i + 8] >> 3))
                elif t == 2:
                    L.append((2, tuple(v[i:i + 4]), *sabit(i + 4, 2), struct.unpack_from("<h", v, i + 12)[0] / 256, v[i + 14]))
                elif t == 0:
                    x, y, aci, uzak = sabit(i + 4, 4)
                    L.append((0, tuple(v[i:i + 4]), x, y, struct.unpack_from("<h", v, i + 20)[0] / 256, v[i + 22], aci, uzak))
                elif t == 3:
                    x, y, aci, uzak = sabit(i + 8, 4)
                    L.append((3, tuple(v[i:i + 4]), tuple(v[i + 4:i + 8]), x, y, struct.unpack_from("<h", v, i + 24)[0] / 256, v[i + 26], aci, uzak))
                else:
                    L.append((6, *struct.unpack_from("<20f", v, i)))
        return tuple(L)


def _olcu(d):
    """Resmin eni ve boyu: JPEG, PNG ya da GIF başlığından."""
    if d[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack_from(">II", d, 16)
    if d[:3] == b"GIF":
        return struct.unpack_from("<HH", d, 6)
    i = 2
    while i + 9 < len(d):
        if d[i] != 255:
            i += 1
            continue
        t = d[i + 1]
        if t in (0xC0, 0xC1, 0xC2):
            boy, en = struct.unpack_from(">HH", d, i + 5)
            return en, boy
        i += 2 if t in (0xFF, 0x01, 0xD8) or 0xD0 <= t <= 0xD7 else 2 + struct.unpack_from(">H", d, i + 2)[0]
    raise ValueError("resim ölçüsü yok")


def _zincirle(kenarlar):
    """Kenarları uç uca ekler: [[(x, y), (x, y), (cx, cy, x, y)...]...] piksel cinsinden."""
    bas = {}
    for k in kenarlar:
        bas.setdefault(k[0], []).append(k)
    yollar = []
    for ilk in kenarlar:
        if not bas.get(ilk[0]) or ilk not in bas[ilk[0]]:
            continue
        bas[ilk[0]].remove(ilk)
        yol, k = [[ilk[0][0] / 20, ilk[0][1] / 20]], ilk
        while True:
            yol.append([p / 20 for p in ((k[1] or ()) + k[2])])
            if k[2] == ilk[0] or not bas.get(k[2]):
                break
            k = bas[k[2]].pop(0)
        yollar.append(yol)
    return yollar
