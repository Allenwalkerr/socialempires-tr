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


def carpmayi_geri_al(r):
    """`onceden_carp`ın tersi: düz saydamlıklı PNG isteyenler için."""
    return Image.frombytes("RGBa", r.size, r.tobytes()).convert("RGBA")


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
        if len(yollar) == 1:
            ImageDraw.Draw(buyuk).polygon(n, fill=1)
            continue
        a, b = max(0, math.floor(min(q[0] for q in n))), max(0, math.floor(min(q[1] for q in n)))
        alan = (a, b, min(buyuk.width, math.ceil(max(q[0] for q in n)) + 2), min(buyuk.height, math.ceil(max(q[1] for q in n)) + 2))
        if alan[2] <= a or alan[3] <= b:
            continue
        tek = Image.new("1", (alan[2] - a, alan[3] - b))
        ImageDraw.Draw(tek).polygon([(x - a, y - b) for x, y in n], fill=1)
        buyuk.paste(ImageChops.logical_xor(buyuk.crop(alan), tek), (a, b))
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
    if olcek in s.setdefault("parca", {}):
        return s["parca"][olcek]
    L, yigin = [], None
    x0, y0, x1, y1 = s["kutu"]
    x0, y0 = math.floor(x0) - 1, math.floor(y0) - 1
    boyut = (max(1, math.ceil((x1 - x0 + 1) * olcek)), max(1, math.ceil((y1 - y0 + 1) * olcek)))
    m = [olcek, 0, 0, olcek, -x0 * olcek, -y0 * olcek]
    geri = [1 / olcek, 0, 0, 1 / olcek, x0, y0]
    yayik = boyut[0] * boyut[1] > 1e6 and 2 * _kat_alani(s) * olcek * olcek < boyut[0] * boyut[1]  # dağınık: tek tuvale boyanmaz

    def koy(k, yer):
        """Yalnız boyanan yere dokunur: kimi çizimde binlerce küçük şekil var."""
        nonlocal yigin
        if yayik:
            L.append((k, carp(geri, [1, 0, 0, 1, *yer])))
            return
        if yigin is None:
            yigin = Image.new("RGBA", boyut)
        alan = (*yer, yer[0] + k.width, yer[1] + k.height)
        yigin.paste(ust_uste(yigin.crop(alan), k), yer)

    def kat(renkli, maske, yer):
        koy(onceden_carp(Image.merge("RGBA", (*renkli.split()[:3], ImageChops.multiply(renkli.getchannel("A"), maske)))), yer)

    def alan(yollar, pay):
        """Yolların kapladığı yer: (dönüşüm, boyut, köşe)."""
        P = [n for yol in yollar for n in _duzle(yol, m)]
        a, b = max(0, int(min(q[0] for q in P) - pay)), max(0, int(min(q[1] for q in P) - pay))
        z, t = min(boyut[0], int(max(q[0] for q in P) + pay) + 2), min(boyut[1], int(max(q[1] for q in P) + pay) + 2)
        return [m[0], 0, 0, m[3], m[4] - a, m[5] - b], (max(1, z - a), max(1, t - b)), (a, b)

    for k in s["kat"]:
        d = k.get("dolgu")
        if d is None:
            am, ab, ay = alan(k["yol"], k["cizgi"]["en"] * olcek)
            kat(Image.new("RGBA", ab, tuple(k["cizgi"]["renk"])), _cizgi(k, am, ab), ay)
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
                am, ab, ay = alan(k["yol"], 1)
                doku = donustur(r, carp(am, d["m"]), ab)
                mas = _maske(k["yol"], am, ab)
                doku = Image.merge("RGBA", [ImageChops.multiply(a, mas) for a in doku.split()])
                koy(doku, ay)
        elif "gecis" in d:
            am, ab, ay = alan(k["yol"], 1)
            kat(_gecis(d, am, ab), _maske(k["yol"], am, ab), ay)
        else:
            am, ab, ay = alan(k["yol"], 1)
            kat(Image.new("RGBA", ab, tuple(d["renk"])), _maske(k["yol"], am, ab), ay)
    if yigin is not None:
        L.append((yigin, geri))
    s["parca"][olcek] = L
    return L


def _kat_alani(s):
    """Katların kapladığı dikdörtgenlerin toplam alanı."""
    t = 0
    for k in s["kat"]:
        P = [q[-2:] for yol in k["yol"] for q in yol]
        t += (max(q[0] for q in P) - min(q[0] for q in P)) * (max(q[1] for q in P) - min(q[1] for q in P))
    return t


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


def yapistir(z, r, m, renk=None):
    """`r`yi m dönüşümüyle z'nin üstüne boyar (yerinde); yalnız kapladığı yere dokunur."""
    x = [m[0] * u + m[2] * v + m[4] for u in (0, r.width) for v in (0, r.height)]
    y = [m[1] * u + m[3] * v + m[5] for u in (0, r.width) for v in (0, r.height)]
    a, b = max(0, math.floor(min(x)) - 1), max(0, math.floor(min(y)) - 1)
    alan = (a, b, min(z.width, math.ceil(max(x)) + 1), min(z.height, math.ceil(max(y)) + 1))
    if alan[2] <= a or alan[3] <= b:
        return
    d = donustur(r, [*m[:4], m[4] - a, m[5] - b], (alan[2] - a, alan[3] - b))
    z.paste(ust_uste(z.crop(alan), renkle(d, renk) if renk else d), (a, b))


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
        if "kes" in y:  # maskenin kendisi görünmez; kesmesini oyun/pisir.py işler
            continue
        for r, pm, rk, k in parcalar(c, y["no"], kare if y["no"] in c.film else 0, carp(m, y["m"]), olcek, renk_birlestir(renk, y.get("r"))):
            yield r, pm, rk, k or y.get("karisim", 0)


def ciz(c, no, kare, kutu, olcek=2, ic=0):
    """Denetim için: simgeyi saydam resme çizer. kutu: [x0, y0, en, boy] çıktı pikseli; `no`nun kendi karesi `kare`, içtekiler `ic`."""
    z = Image.new("RGBA", (kutu[2], kutu[3]))
    k = [olcek, 0, 0, olcek, -kutu[0], -kutu[1]]
    for y in c.film[no]["kare"][kare]:
        for r, m, renk, _ in parcalar(c, y["no"], ic, carp(k, y["m"]), olcek, y.get("r")):
            yapistir(z, r, m, renk)
    return z


# --- Godot paketi

SAYFA = 2048
PAY = 2
BUTCE = 16e6  # bir çizim için en çok piksel (64 MB)


def _genislet(kutu, ek, m):
    """kutu'yu, m ile dönüşen ek kutuyu içine alacak kadar büyütür; boş kutu (sol > sağ) sayılmaz."""
    if ek[0] > ek[2]:
        return
    for x in (ek[0], ek[2]):
        for y in (ek[1], ek[3]):
            u, v = m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]
            kutu[:] = [min(kutu[0], u), min(kutu[1], v), max(kutu[2], u), max(kutu[3], v)]


def _sinir(c, no, kare, m, kutu):
    if no in c.sekil:
        _genislet(kutu, c.sekil[no]["kutu"], m)
    elif no in c.film and c.film[no]["kare"]:
        for y in c.film[no]["kare"][kare]:
            if "kes" not in y:
                _sinir(c, y["no"], 0, carp(m, y["m"]), kutu)


def _buyukluk(c, kok):
    """Her simgenin ekranda en çok kaç kat büyüdüğü (dönüşümlerin çarpımı; en büyük tekil değer)."""
    en, yigin = {kok: 1.0}, [kok]
    while yigin:
        no = yigin.pop()
        if no not in c.film:
            continue
        gor = set()
        for kare in c.film[no]["kare"]:
            if id(kare) in gor:
                continue
            gor.add(id(kare))
            for y in kare:
                a, b, k, e = y["m"][:4]
                t, f = (a * a + b * b + k * k + e * e) / 2, a * e - b * k
                s = en[no] * math.sqrt(t + math.sqrt(max(0.0, t * t - f * f)))
                if s > en.get(y["no"], 0) * 1.0001:
                    en[y["no"]] = s
                    yigin.append(y["no"])
    return en


def _eklenenler(c, kok):
    """Renk eklenerek gösterilen şekiller."""
    sonuc, gor, yigin = set(), set(), [(kok, False)]
    while yigin:
        no, ekli = yigin.pop()
        if (no, ekli) in gor:
            continue
        gor.add((no, ekli))
        if no in c.sekil:
            if ekli:
                sonuc.add(no)
            continue
        for kare in c.film[no]["kare"] if no in c.film else ():
            for y in kare:
                yigin.append((y["no"], ekli or any(v >= 1 for v in y.get("r", ())[4:])))
    return sorted(sonuc)


def _olcek(kutu, istenen):
    """Boyama ölçeği: göründüğü kadar; hiçbir şekil bir sayfadan büyük olmaz."""
    uzun = max(kutu[2] - kutu[0], kutu[3] - kutu[1], 1)
    return max(0.02, min(istenen, (SAYFA - 2 * PAY - 4) / uzun))


def _yuvarla(L, n=4):
    return [round(v, n) for v in L]


def paketle(c, ad, olcek=2, betik=None):
    """(bilgi sözlüğü, [sayfa resimleri]). Bilgi: parca [[sayfa, x, y, en, boy, a, b, c, d, tx, ty]], sekil {no: [parça]},
    film {no: {kare: [liste no], liste: [[[no, a, b, c, d, tx, ty, ek?]...]], betik}}, kok, kutu (kök karelerinin sınırı)."""
    kok = c.ad.get(ad)
    if kok is None:  # kimi dosyada sınıf adı dosya adından ayrıdır: kök sahnedeki tek simge
        ilk = c.kok["kare"][0] if c.kok["kare"] else []
        kok = ilk[0]["no"] if len(ilk) == 1 else None
    if kok not in c.film:
        raise ValueError("kök simge yok: " + ad)
    from oyun.pisir import pisir
    pisir(c, kok, olcek)
    gerekli, yigin = [], [kok]
    while yigin:
        no = yigin.pop()
        if no in gerekli:
            continue
        gerekli.append(no)
        for kare in (c.film[no]["kare"] if no in c.film else ()):
            yigin += [y["no"] for y in kare]
    parca, resimler, sekiller, yer = [], [], {}, {}
    buyukluk = _buyukluk(c, kok)
    alan = 0
    olcekler = {}
    for no in gerekli:  # dev efektler: bütün çizim bütçeyi aşmasın diye hepsi aynı oranda küçülür
        if no in c.sekil:
            s = c.sekil[no]
            o = olcek * buyukluk.get(no, 0)
            doku = [k["dolgu"]["m"] for k in s["kat"] if "resim" in (k.get("dolgu") or {})]
            if doku and len(doku) == len(s["kat"]):  # yalnız resim: kendi çözünürlüğünden büyük boyanmaz
                o = min(o, max(1 / max(1e-6, math.hypot(*m[:2])) for m in doku))
            olcekler[no] = o = _olcek(s["kutu"], o)
            k = s["kutu"]
            alan += min((k[2] - k[0]) * (k[3] - k[1]), _kat_alani(s)) * o * o
    kucult = min(1, math.sqrt(BUTCE / max(alan, 1)))
    for no in sorted(n for n in gerekli if n in c.sekil):
        sekiller[no] = []
        for r, m in sekil(c, no, max(0.02, olcekler[no] * kucult)):
            k = r.getbbox()
            if not k:
                continue
            b = math.hypot(m[0], m[1]), math.hypot(m[2], m[3])
            q = min(1, max(b) * olcekler[no] * kucult)  # ekranda küçük duran büyük resim göründüğü boyda saklanır
            q = 1 if q > 0.8 else max(0.02, q)
            if (id(r), q) not in yer:
                yer[id(r), q] = len(resimler)
                kesik = r.crop(k)
                resimler.append(kesik if q == 1 else kesik.resize((max(1, round(kesik.width * q)), max(1, round(kesik.height * q))),
                                                                  Image.Resampling.BOX if q < 0.5 else Image.Resampling.BILINEAR))
            i = yer[id(r), q]
            sekiller[no].append(len(parca))
            parca.append([i, carp(m, [(k[2] - k[0]) / resimler[i].width, 0, 0, (k[3] - k[1]) / resimler[i].height, k[0], k[1]])])
    golge = {}
    for no in _eklenenler(c, kok):  # renk ekleme: aynı biçimin yalnız alfası, üstüne toplanarak çizilir (alfası 0: altı örtmez)
        golge[no] = []
        for i in sekiller.get(no, ()):
            r, m = parca[i]
            if (r, "golge") not in yer:
                yer[r, "golge"] = len(resimler)
                a = resimler[r].getchannel("A")
                resimler.append(Image.merge("RGBA", (a, a, a, Image.new("L", a.size))))
            golge[no].append(len(parca))
            parca.append([yer[r, "golge"], m])
    sayfalar, konum = _diz(resimler)
    filmler = {}
    simge = {n: a.split(".")[-1].split("::")[-1].strip() for a, n in c.ad.items()}
    for no in gerekli:
        if no not in c.film:
            continue
        listeler, kareler, gor = [], [], {}
        for kare in c.film[no]["kare"]:
            if id(kare) not in gor:
                gor[id(kare)] = len(listeler)
                L = []
                for y in kare:
                    s = [y["no"], *_yuvarla(y["m"])]
                    ek = {}
                    if "r" in y:
                        ek["r"] = _yuvarla(y["r"])
                    if y["bas"] and y["no"] in c.film:
                        ek["bas"] = y["bas"]
                    for a in ("ad",) if y["no"] in c.film else ():
                        if a in y:
                            ek[a] = y[a]
                    L.append(s + [ek] if ek else s)
                listeler.append(L)
            kareler.append(gor[id(kare)])
        filmler[no] = {"kare": kareler, "liste": listeler}
        b = (betik or {}).get(simge.get(no))
        if b:  # etiketle yazılmış hedef kare numarasına çevrilir
            b = {k: c.film[no]["etiket"].get(h, 0) if isinstance(h, str) else h for k, h in b.items() if not str(h).startswith("?")}
        if b:
            filmler[no]["betik"] = b
    kutular = []
    for i in range(min(len(c.film[kok]["kare"]), 8)):
        k = [1e9, 1e9, -1e9, -1e9]
        _sinir(c, kok, i, [1, 0, 0, 1, 0, 0], k)
        kutular.append(_yuvarla(k, 2) if k[0] < 1e9 else [0, 0, 0, 0])
    return {"ad": ad, "hiz": c.hiz, "kok": kok, "kutu": kutular, "film": filmler, "sekil": sekiller, "golge": golge,
            "parca": [[*konum[r], *_yuvarla(m, 5)] for r, m in parca], "sayfa": len(sayfalar), "eksik": sorted(c.eksik)}, sayfalar


def _diz(resimler):
    """Resimleri sayfalara raf raf dizer: [(sayfa, x, y, en, boy)]."""
    sira = sorted(range(len(resimler)), key=lambda i: -resimler[i].height)
    alan = sum((r.width + PAY) * (r.height + PAY) for r in resimler)
    en = min(SAYFA, max([64] + [r.width + 2 * PAY for r in resimler] + [int(math.sqrt(alan) * 1.1)]))
    en = max(en, max((r.width + 2 * PAY for r in resimler), default=0))
    konum, sayfa, x, y, raf, yukler = {}, 0, PAY, PAY, 0, [0]
    for i in sira:
        r = resimler[i]
        if x + r.width + PAY > en:
            x, y, raf = PAY, y + raf + PAY, 0
        if y + r.height + PAY > SAYFA and y > PAY:
            sayfa, x, y, raf = sayfa + 1, PAY, PAY, 0
            yukler.append(0)
        konum[i] = (sayfa, x, y, r.width, r.height)
        x, raf = x + r.width + PAY, max(raf, r.height)
        yukler[sayfa] = max(yukler[sayfa], y + r.height + PAY)
    sayfalar = [Image.new("RGBA", (en, max(1, h))) for h in yukler]
    for i, (s, x, y, *_) in konum.items():
        sayfalar[s].paste(resimler[i], (x, y))
    return sayfalar, konum
