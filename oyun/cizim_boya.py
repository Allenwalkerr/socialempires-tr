"""`cizim.Cizim`in parçalarını resme çevirir (Pillow). Resim parçaları dosyadaki çözünürlüğüyle kalır, yalnız şekiller
`olcek` katında boyanır. Bütün resimler önceden çarpılmış saydamlıkla (premultiplied) tutulur: Flash da böyle karıştırır."""

import io
import math
import zlib

from PIL import Image, ImageChops, ImageDraw

KAT = 4  # şekil kenarları bu kadar büyük çizilip küçültülür


def carp(a, b):
    """Önce b, sonra a uygulanan dönüşüm."""
    return [a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1], a[0] * b[2] + a[2] * b[3], a[1] * b[2] + a[3] * b[3],
            a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5]]


def ters(m):
    d = m[0] * m[3] - m[1] * m[2]
    if abs(d) < 1e-12:
        return None
    return [m[3] / d, -m[1] / d, -m[2] / d, m[0] / d, (m[2] * m[5] - m[3] * m[4]) / d, (m[1] * m[4] - m[0] * m[5]) / d]


def onceden_carp(r):
    a = r.getchannel("A")
    k = Image.merge("RGB", [ImageChops.multiply(r.getchannel(c), a) for c in "RGB"])
    return Image.merge("RGBA", (*k.split(), a))


def resim(c, no):
    """Dosyadaki resmin önceden çarpılmış RGBA hâli."""
    r = c.resim[no]
    if "hazir" not in r:
        if "ham" in r:
            s = onceden_carp(Image.frombytes("RGBA", (r["en"], r["boy"]), c.rgba(no)))
        else:
            s = Image.open(io.BytesIO(r["dosya"]))
            if s.format != "JPEG":
                s = onceden_carp(s.convert("RGBA"))
            else:
                s = s.convert("RGB")  # JPEG3'ün renkleri zaten önceden çarpılmıştır
                if r["alfa"]:
                    a = Image.frombytes("L", s.size, zlib.decompress(c.v[r["alfa"][0]:r["alfa"][1]]))
                    s = Image.merge("RGBA", [ImageChops.darker(k, a) for k in s.split()] + [a])
                else:
                    s = s.convert("RGBA")
        r["hazir"] = s
    return r["hazir"]


def _duzle(yol, m):
    """Eğrileri doğru parçalarına böler, dönüşümü uygular."""
    s, x, y = [], *yol[0]
    s.append((x, y))
    olc = max(abs(m[0]), abs(m[1]), abs(m[2]), abs(m[3]))
    for p in yol[1:]:
        if len(p) == 4:
            cx, cy, ex, ey = p
            n = max(2, min(24, int(math.sqrt((abs(x - 2 * cx + ex) + abs(y - 2 * cy + ey)) * olc) + 1)))
            for i in range(1, n + 1):
                t = i / n
                s.append(((1 - t) ** 2 * x + 2 * t * (1 - t) * cx + t * t * ex, (1 - t) ** 2 * y + 2 * t * (1 - t) * cy + t * t * ey))
            x, y = ex, ey
        else:
            x, y = p
            s.append((x, y))
    return [(m[0] * a + m[2] * b + m[4], m[1] * a + m[3] * b + m[5]) for a, b in s]


def _maske(yollar, m, boyut):
    """Çift-tek kuralıyla dolu alan; kenarları yumuşak."""
    buyuk = Image.new("1", (boyut[0] * KAT, boyut[1] * KAT))
    mk = [v * KAT for v in m]
    for yol in yollar:
        n = [(x - 0.5, y - 0.5) for x, y in _duzle(yol, mk)]
        if len(n) < 3:
            continue
        tek = Image.new("1", buyuk.size) if len(yollar) > 1 else buyuk
        ImageDraw.Draw(tek).polygon(n, fill=1)
        if tek is not buyuk:
            buyuk = ImageChops.logical_xor(buyuk, tek)
    return buyuk.convert("L").resize(boyut, Image.Resampling.BOX)


def _gecis(d, m, boyut):
    """Renk geçişi: geçiş karesi ±819,2 pikseldir (belge: GRADIENT)."""
    t = ters(carp(m, d["m"]))
    if t is None:
        return Image.new("RGBA", boyut, tuple(d["durak"][-1][1]))
    k = 256 / 1638.4
    if d["gecis"] == "dogru":
        g = Image.linear_gradient("L").rotate(90)  # soldan sağa 0 -> 255
    else:
        g = Image.radial_gradient("L").resize((256, 256))  # ortada 0
    a = [k * t[0], k * t[2], k * t[4] + 128, k * t[1], k * t[3], k * t[5] + 128]
    if d["gecis"] == "dogru":
        a = [a[0], a[1], a[2], 0, 0, 128]
        uc = g.resize((256, 256))
        # karenin dışı uç renktir
        genis = Image.new("L", (768, 3))
        genis.paste(255, (512, 0, 768, 3))
        genis.paste(uc.crop((0, 0, 256, 3)), (256, 0))
        alan = genis.transform(boyut, Image.Transform.AFFINE, (a[0], a[1], a[2] + 256, 0, 0, 1.5), Image.Resampling.BILINEAR, fillcolor=255)
    else:
        genis = Image.new("L", (512, 512), 255)
        genis.paste(ImageChops.multiply(g, Image.new("L", g.size, 255)), (128, 128))
        alan = genis.transform(boyut, Image.Transform.AFFINE, (a[0], a[1], a[2] + 128, a[3], a[4], a[5] + 128), Image.Resampling.BILINEAR,
                               fillcolor=255)
    ds = d["durak"]
    tablo = []
    for i in range(256):
        sol = max((s for s in ds if s[0] <= i), key=lambda s: s[0], default=ds[0])
        sag = min((s for s in ds if s[0] >= i), key=lambda s: s[0], default=ds[-1])
        o = (i - sol[0]) / (sag[0] - sol[0]) if sag[0] > sol[0] else 0
        tablo.append([round(p + (q - p) * o) for p, q in zip(sol[1], sag[1])])
    return Image.merge("RGBA", [alan.point([r[j] for r in tablo]) for j in range(4)])


def sekil(c, no, olcek):
    """Şekli parçalara ayırır: [(resim, dönüşüm)]. Tam resim dolguları kendi çözünürlüğüyle, gerisi boyanmış olarak."""
    s = c.sekil[no]
    if "parca" in s and s["parca"][0] == olcek:
        return s["parca"][1]
    L, yigin = [], None
    x0, y0, x1, y1 = s["kutu"]
    x0, y0 = math.floor(x0) - 1, math.floor(y0) - 1
    boyut = (max(1, math.ceil((x1 - x0 + 1) * olcek)), max(1, math.ceil((y1 - y0 + 1) * olcek)))
    m = [olcek, 0, 0, olcek, -x0 * olcek, -y0 * olcek]
    geri = [1 / olcek, 0, 0, 1 / olcek, x0, y0]

    def kat(renkli, maske):
        nonlocal yigin
        k = onceden_carp(Image.merge("RGBA", (*renkli.split()[:3], ImageChops.multiply(renkli.getchannel("A"), maske))))
        yigin = k if yigin is None else ust_uste(yigin, k)

    for k in s["kat"]:
        d = k.get("dolgu")
        if d is None:
            kat(Image.new("RGBA", boyut, tuple(k["cizgi"]["renk"])), _cizgi(k, m, boyut))
        elif "resim" in d:
            if d["resim"] not in c.resim:
                c.eksik.add("eksik resim %d" % d["resim"])
                continue
            r = resim(c, d["resim"])
            if _tam(k["yol"], d["m"], r.size):
                if yigin is not None:
                    L.append((yigin, geri))
                    yigin = None
                L.append((r, d["m"]))
            else:
                doku = donustur(r, carp(m, d["m"]), boyut)
                mas = _maske(k["yol"], m, boyut)
                doku = Image.merge("RGBA", [ImageChops.multiply(a, mas) for a in doku.split()])
                yigin = doku if yigin is None else ust_uste(yigin, doku)
        elif "gecis" in d:
            kat(_gecis(d, m, boyut), _maske(k["yol"], m, boyut))
        else:
            kat(Image.new("RGBA", boyut, tuple(d["renk"])), _maske(k["yol"], m, boyut))
    if yigin is not None:
        L.append((yigin, geri))
    s["parca"] = (olcek, L)
    return L


def _cizgi(k, m, boyut):
    buyuk = Image.new("L", (boyut[0] * KAT, boyut[1] * KAT))
    f = ImageDraw.Draw(buyuk)
    en = max(KAT, k["cizgi"]["en"] * m[0] * KAT)  # Flash'ta çizgi bir pikselden ince olmaz
    for yol in k["yol"]:
        n = _duzle(yol, [v * KAT for v in m])
        f.line(n, fill=255, width=round(en), joint="curve")
        if en > 2 * KAT:
            for x, y in (n[0], n[-1]):
                f.ellipse((x - en / 2, y - en / 2, x + en / 2, y + en / 2), fill=255)
    return buyuk.resize(boyut, Image.Resampling.BOX)


def _tam(yollar, m, boyut):
    """Yol, resmin dört köşesi mi?"""
    if len(yollar) != 1 or len(yollar[0]) != 5 or any(len(p) > 2 for p in yollar[0]):
        return False
    t = ters(m)
    if t is None:
        return False
    kose = set()
    for x, y in yollar[0][:4]:
        u, v = t[0] * x + t[2] * y + t[4], t[1] * x + t[3] * y + t[5]
        if min(abs(u), abs(u - boyut[0])) > 1.5 or min(abs(v), abs(v - boyut[1])) > 1.5:
            return False
        kose.add((u > boyut[0] / 2, v > boyut[1] / 2))
    return len(kose) == 4


def ust_uste(alt, ust):
    """Önceden çarpılmış iki resim: ust + alt * (1 - ust.a)."""
    t = ImageChops.invert(ust.getchannel("A"))
    return Image.merge("RGBA", [ImageChops.add(u, ImageChops.multiply(a, t)) for a, u in zip(alt.split(), ust.split())])


def donustur(r, m, boyut):
    t = ters(m)
    if t is None:
        return Image.new("RGBA", boyut)
    kucuk = math.sqrt(abs(m[0] * m[3] - m[1] * m[2]))
    if kucuk < 0.5:  # çok küçülüyorsa önce ortala: yoksa pikseller atlanır
        b = int(1 / kucuk)
        r2 = r.reduce(b)
        t = [v / b for v in t]
        r = r2
    # bir piksellik saydam pay: kenar yumuşak biter
    p = Image.new("RGBA", (r.width + 2, r.height + 2))
    p.paste(r, (1, 1))
    return p.transform(boyut, Image.Transform.AFFINE, (t[0], t[2], t[4] + 1, t[1], t[3], t[5] + 1), Image.Resampling.BILINEAR)


def renkle(r, d):
    k = r.split()
    ek = [d[4 + i] / 255 * d[3] for i in range(3)]
    if not any(d[4:]):
        return Image.merge("RGBA", [k[i].point([min(255, max(0, round(v * d[i] * d[3]))) for v in range(256)]) for i in range(3)]
                           + [k[3].point([min(255, max(0, round(v * d[3]))) for v in range(256)])])
    c = []
    for i in range(3):
        ana = k[i].point([min(255, max(0, round(v * max(0, d[i]) * d[3]))) for v in range(256)])
        pay = k[3].point([min(255, round(v * abs(ek[i]))) for v in range(256)])
        c.append(ImageChops.add(ana, pay) if ek[i] >= 0 else ImageChops.subtract(ana, pay))
    a = k[3].point([min(255, max(0, round(v * d[3] + (d[7] if v else 0)))) for v in range(256)])
    return Image.merge("RGBA", [ImageChops.darker(x, a) for x in c] + [a])


def renk_birlestir(a, b):
    """Önce b, sonra a."""
    if a is None or b is None:
        return a or b
    return [a[i] * b[i] for i in range(4)] + [a[i] * b[4 + i] + a[4 + i] for i in range(4)]


def parcalar(c, no, kare, m=(1, 0, 0, 1, 0, 0), olcek=2, renk=None):
    """Simgenin o karesindeki bütün parçalar, alttan üste: (resim, dönüşüm, renk, karışım)."""
    if no in c.sekil:
        for r, pm in sekil(c, no, olcek):
            yield r, carp(m, pm), renk, 0
        return
    f = c.film.get(no)
    if not f or not f["kare"]:
        return
    for y in f["kare"][kare % len(f["kare"])]:
        if "kes" in y:
            c.eksik.add("kesme maskesi")
            continue
        for r, pm, rk, k in parcalar(c, y["no"], kare if y["no"] in c.film else 0, carp(m, y["m"]), olcek, renk_birlestir(renk, y.get("r"))):
            yield r, pm, rk, k or y.get("karisim", 0)


def ciz(c, no, kare, kutu, olcek=2, ic=0):
    """Denetim için: simgeyi saydam resme çizer. kutu: [x0, y0, en, boy] çıktı pikseli; `no`nun kendi karesi `kare`, içtekiler `ic`."""
    z = Image.new("RGBA", (kutu[2], kutu[3]))
    k = [olcek, 0, 0, olcek, -kutu[0], -kutu[1]]
    for y in c.film[no]["kare"][kare]:
        for r, m, renk, _ in parcalar(c, y["no"], ic, carp(k, y["m"]), olcek, y.get("r")):
            d = donustur(r, m, z.size)
            z = ust_uste(z, renkle(d, renk) if renk else d)
    return z
