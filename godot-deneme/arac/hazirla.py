"""Dökülen köyü (cikar.py çıktısı) Godot projesinin kullandığı sayfalara ve koy.json'a çevirir.

python hazirla.py <döküm klasörü> <köy.json | kayıt.save.json> <adlar.json>
Çıktı ../varlik/ altına yazılır; oyunun çizimleri olduğu için depoya girmez (.gitignore).
"""
import collections
import functools
import glob
import json
import os
import shutil
import sys

from PIL import Image, ImageChops

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from maske import maske  # noqa: E402
from oku import koy_oku  # noqa: E402

BURASI = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.dirname(os.path.dirname(BURASI))
CIKTI = os.path.join(BURASI, "..", "varlik")
SAYFA, PAY, OLCEK = 4096, 8, 2
OX, OY = 84, -2733  # istemcinin TileToPixel'i: x = 54(a-b)+OX, y = 27(a+b)+OY; köydeki 35 tekil eşyayla doğrulandı
C, KOY, ADLAR = sys.argv[1:4]
oku = lambda y: json.load(open(y, encoding="utf-8"))  # noqa: E731
yer, liste, adlar = oku(C + "/yer.json"), oku(C + "/liste.json"), oku(ADLAR)
harita = oku(C + "/sahne.json")["a"][0]["a"][0]["a"][0]["a"][0]
isiklar = oku(os.path.join(BURASI, "isiklar.json"))
resimden = {}
for v in adlar.values():
    resimden.setdefault(v[0], v)
esya = collections.defaultdict(list)
for e in koy_oku(KOY)["maps"][0]["items"]:
    esya[adlar[str(e[0])][0]].append(e)
shutil.rmtree(CIKTI, ignore_errors=True)
os.makedirs(CIKTI)
donusmeyen, adim = [], {}
BUYUK = {"714_dragon": 0.6, "713_trex": 0.6}  # çok kareli iki dev birlik: bellek için 2 yerine 1,2 kat
BIRLIK = 0.75  # öteki birlikler 1,5 kat


def ac(ad):
    """Kırpılmış çizim ve sol üstünün nesneye göre yeri (oyun birimi)."""
    r = Image.open(f"{C}/{ad}.png").convert("RGBA")
    x, y = yer[ad][:2]
    k = r.getbbox()
    if not k:
        return None
    return r.crop(k), x + k[0] / OLCEK, y + k[1] / OLCEK, k


def parcala(kareler, dizi):
    """Hareketli yapıyı duran gövdeye ve yalnızca değişen bölgelere ayırır: her karede bütün yapıyı saklamamak için."""
    sol = min(k[2] for k in kareler)
    ust = min(k[3] for k in kareler)
    yerler = [(round((k[2] - sol) * OLCEK), round((k[3] - ust) * OLCEK)) for k in kareler]
    en = max(x + k[0].width for (x, _), k in zip(yerler, kareler))
    boy = max(y + k[0].height for (_, y), k in zip(yerler, kareler))
    tam, mas = [], []
    for (x, y), k in zip(yerler, kareler):
        t, m = Image.new("RGBA", (en, boy)), Image.new("RGB", (en, boy))
        t.paste(k[0], (x, y))
        if k[1]:
            m.paste(k[1], (x, y))
        tam.append(t)
        mas.append(m)
    K = 8
    fark = set()
    for t in tam[1:]:
        f = ImageChops.difference(t, tam[0])
        f = functools.reduce(ImageChops.lighter, f.split()).point(lambda v: 255 if v > 2 else 0)
        b = f.load()
        for y in range(0, boy, 2):
            for x in range(0, en, 2):
                if b[x, y]:
                    fark.add((x // K, y // K))
    kutular = []
    while fark:
        yigin = [fark.pop()]
        k = [*yigin[0], *yigin[0]]
        while yigin:
            x, y = yigin.pop()
            k = [min(k[0], x), min(k[1], y), max(k[2], x), max(k[3], y)]
            for i in range(-3, 4):
                for j in range(-3, 4):
                    if (x + i, y + j) in fark:
                        fark.discard((x + i, y + j))
                        yigin.append((x + i, y + j))
        kutular.append([k[0] * K - 6, k[1] * K - 6, k[2] * K + K + 6, k[3] * K + K + 6])
    birlesti = True
    while birlesti:
        birlesti = False
        for i in range(len(kutular)):
            for j in range(i):
                a, b = kutular[i], kutular[j]
                if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                    kutular[j] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                    del kutular[i]
                    birlesti = True
                    break
            if birlesti:
                break
    parca = []
    for x0, y0, x1, y1 in kutular:
        kutu = (max(0, x0), max(0, y0), min(en, x1), min(boy, y1))
        gor, L, sira_ = {}, [], []
        for n in dizi:
            r, m = tam[n].crop(kutu), mas[n].crop(kutu)
            iz = r.tobytes()
            if iz not in gor:
                gor[iz] = len(L)
                L.append((r, m if m.getbbox() else None, sol + kutu[0] / OLCEK, ust + kutu[1] / OLCEK))
            sira_.append(gor[iz])
        if len(L) > 30:  # çok kareli parça: iki karede bir
            sira_ = [k for k in sira_[::2] for _ in (0, 1)][:len(sira_)]
            kalan = sorted(set(sira_))
            L, sira_ = [L[k] for k in kalan], [kalan.index(k) for k in sira_]
        parca.append((L, sira_))
    govde = tam[0].copy()
    for x0, y0, x1, y1 in kutular:  # kenarda 3 piksel üst üste biner: dikiş görünmesin
        govde.paste((0, 0, 0, 0), (max(0, x0 + 3), max(0, y0 + 3), min(en, x1 - 3), min(boy, y1 - 3)))
    return (govde, mas[0] if mas[0].getbbox() else None, sol, ust), parca


# --- kareler: ad -> [(resim, maske, x, y)]
kare, sira, parcalar = collections.OrderedDict(), {}, {}
for ad, k, _ in liste["U"]:
    if ad == "terreno":
        continue
    isim, tarif = f"{ad}_{k}", isiklar.get(ad)
    hepsi, dizi, gorulen = [], [], {}
    hareket = sorted(glob.glob(f"{C}/h_{isim}_*.png"))
    for yol in ["b_" + isim] + [os.path.basename(h)[:-4] for h in hareket]:
        a = ac(yol)
        if not a:
            donusmeyen.append(yol)
            continue
        r, x, y, kutu = a
        iz = (r.tobytes(), x, y)
        if iz not in gorulen:
            m = None
            if tarif:  # tarif ilk çizimin piksellerine göredir; karenin kaymasına taşınır
                tam = Image.open(f"{C}/{yol}.png").convert("RGBA")
                dx, dy = (round((yer["b_" + isim][i] - yer[yol][i]) * OLCEK) for i in (0, 1))
                t = {"pencere": [[p[0] + dx, p[1] + dy] + p[2:] for p in tarif["pencere"]],
                     "ates": [[p[0] + dx, p[1] + dy, p[2]] for p in tarif["ates"]],
                     "kes": [[p[0] + dx, p[1] + dy, p[2]] for p in tarif.get("kes", [])]}
                if "koyu" in tarif:
                    t["koyu"] = tarif["koyu"]
                m = maske(tam, t).crop(kutu)
            gorulen[iz] = len(hepsi)
            hepsi.append((r, m, x, y))
        if yol[0] == "h":
            dizi.append(gorulen[iz])
    if not hepsi:
        continue
    if len(set(dizi)) > 1:
        govde, parca = parcala(hepsi, dizi)
        kare[isim] = [govde]
        parcalar[isim] = []
        for n, (L, dz) in enumerate(parca):
            kare[f"{isim}+{n}"], sira[f"{isim}+{n}"] = L, dz
            parcalar[isim].append(f"{isim}+{n}")
    else:
        kare[isim] = hepsi[:1]
for ad in liste["birlik"]:
    for f in range(1, 11):
        g = []
        yollar = sorted(glob.glob(f"{C}/u_{ad}_{f:02}_*.png"))
        toplam = len(yollar) * (2 if len(yollar) > 1 and yollar[1][-5] == "2" else 1)  # 1/30 sn cinsinden
        yollar = yollar[::-(-len(yollar) // 10)]
        for yol in yollar:
            a = ac(os.path.basename(yol)[:-4])
            if a:
                r, ol = a[0], BUYUK.get(ad, BIRLIK)
                if ol != 1:
                    r = r.resize((round(r.width * ol), round(r.height * ol)), Image.LANCZOS)
                g.append((r, None, a[1], a[2]))
        if not g:
            donusmeyen.append(f"{ad} kare {f}")
            continue
        if all(x[0].tobytes() == g[0][0].tobytes() for x in g):
            g = g[:1]
        adim[f"{ad}:{f}"] = toplam / len(g)
        kare[f"{ad}:{f}"] = g

# --- sayfalara dizme (raf); ışıyanlar ayrı sayfalarda ki maske yalnız onlara açılsın
sayfalar, cerceve, doku = [], {}, {}


def diz(parcalar):
    x = y = raf = 0
    s = None
    for isim, n, (r, m, ox, oy) in sorted(parcalar, key=lambda p: -p[2][0].height):
        iz = (r.size, r.tobytes(), m.tobytes() if m else b"")
        ol = OLCEK * (BUYUK.get(isim.split(":")[0], BIRLIK) if ":" in isim else 1)
        en, boy = r.width + 2 * PAY, r.height + 2 * PAY
        if iz not in doku:
            if s is None or x + en > SAYFA:
                x, y, raf = 0, y + raf, 0
            if s is None or y + boy > SAYFA:
                s = [Image.new("RGBA", (SAYFA, SAYFA)), Image.new("RGB", (SAYFA, SAYFA)), 0]
                sayfalar.append(s)
                x = y = raf = 0
            s[0].paste(r, (x + PAY, y + PAY))
            if m:
                s[1].paste(m, (x + PAY, y + PAY))
            doku[iz] = [len(sayfalar) - 1, x, y, en, boy]
            x, raf = x + en, max(raf, boy)
            s[2] = y + raf
        cerceve.setdefault(isim, {})[n] = doku[iz] + [round(ox - PAY / ol, 2), round(oy - PAY / ol, 2), ol]


P = [(i, n, k) for i, L in kare.items() for n, k in enumerate(L)]
diz([p for p in P if p[2][1]])
diz([p for p in P if not p[2][1]])
maskeli = []


def ithal(ad, tur="texture", **ayar):
    """Godot'nun içe aktarma ayarı. Sıkıştırılmış çizim bellekte dörtte bir yer tutar (ASTC 4x4, bilgisayarda BPTC)."""
    with open(f"{CIKTI}/{ad}.png.import", "w", encoding="utf-8") as d:
        d.write(f'[remap]\n\nimporter="{tur}"\n\n[params]\n\n' + "".join(f"{k.replace('__', '/')}={v}\n" for k, v in ayar.items()))


SIKI = {"compress__mode": 2, "compress__high_quality": "true", "mipmaps__generate": "true", "process__fix_alpha_border": "true",
        "detect_3d__compress_to": 0}
for n, (r, m, yuk) in enumerate(sayfalar):
    yuk = min(SAYFA, (yuk + 255) // 256 * 256)
    r.crop((0, 0, SAYFA, yuk)).save(f"{CIKTI}/sayfa{n}.png")
    r.getchannel("A").crop((0, 0, SAYFA, yuk)).resize((SAYFA // 4, yuk // 4), Image.BOX).save(f"{CIKTI}/dokunma{n}.png")
    ithal(f"sayfa{n}", **SIKI)
    ithal(f"dokunma{n}", "image")  # yalnızca işlemcide okunur, ekran kartına gitmez
    maskeli.append(bool(m.getbbox()))
    if maskeli[-1]:
        m.crop((0, 0, SAYFA, yuk)).resize((SAYFA // 2, yuk // 2), Image.BOX).save(f"{CIKTI}/isik{n}.png")
        ithal(f"isik{n}", **SIKI | {"mipmaps__generate": "false"})

# --- köy
zemin, nesne, birlik, eklenti = [], [], [], collections.Counter()
for z, c in enumerate(harita["a"]):
    if z in liste["dusman"] or not c["a"]:
        continue
    s, x, y = c["a"][0], c["m"][4], c["m"][5]
    ad = s["c"]
    for e in c["a"][1:]:
        if e["g"]:
            eklenti[e["c"]] += 1
    if ad == "terreno":
        zemin.append([s["k"], round(x + s["m"][4] + yer[f"b_terreno_{s['k']}"][0], 2),
                      round(y + s["m"][5] + yer[f"b_terreno_{s['k']}"][1], 2)])
        continue
    bilgi = resimden.get(ad)
    birim = ad in liste["birlik"]
    f, t = (x - OX) / 54, (y - OY + (27 if birim else 0)) / 27
    a, b = round((t + f) / 2), round((t - f) / 2)
    # aynı adlı eşyadan o karede duranı: ad ve taban ölçüsü oradan
    for e in esya.get(ad, []):
        if e[1:3] == [a, b]:
            bilgi = adlar[str(e[0])]
    isim = bilgi[1] if bilgi else ad
    if birim:
        birlik.append({"ad": ad, "isim": isim, "x": x, "y": y, "a": a, "b": b, "yon": s["k"],
                       "ters": s["m"][0] < 0, "hiz": bilgi[5] if bilgi else 3, "z": z})
    else:
        nesne.append({"ad": f"{ad}_{s['k']}", "isim": isim, "x": x + s["m"][4], "y": y + s["m"][5], "a": a, "b": b,
                      "w": bilgi[2] if bilgi else 1, "h": bilgi[3] if bilgi else 1, "z": z,
                      "koyden": bool(esya.get(ad))})

# Oyunun zemini 5x5 parçadır; en uzak bakışta dışı da görünür. Kenardaki parça, oyunun dizdiği aralıkla sürdürülür.
dis, x0, y0 = zemin[0]
dolu = {(round(z[1]), round(z[2])) for z in zemin}
for i in range(-9, 14):
    for j in range(-9, 14):
        x, y = x0 + 1080 * (i - j), y0 + 540 * (i + j)
        if (round(x), round(y)) not in dolu and -8960 < x < 6800 and -5000 < y < 4400:
            zemin.append([dis, x, y])

# --- her karede bir birliğin hangi yapının hemen arkasında çizileceği
duz_yerde = {ad for ad, v in resimden.items() if ad.startswith("granja")}  # tarla düzdür, kimseyi örtmez


def iliski(u, n):
    """+1: yapı birliğin önünde, -1: arkasında, 0: yan yana (örtüşmezler)."""
    if n["ad"].rsplit("_", 1)[0] in duz_yerde:
        return -1
    if u[0] <= n["a"] and u[1] <= n["b"]:
        return 1
    return 0 if u[0] <= n["a"] - n["w"] or u[1] <= n["b"] - n["h"] else -1


derinlik, derinlik_alt, celiski = [], [], 0  # hangi yapının hemen arkasında: en çok ve en az
for a in range(100):
    for b in range(100):
        yakin = [(iliski((a, b), n), n["z"]) for n in nesne]
        on, arka = [z for i, z in yakin if i > 0], [z for i, z in yakin if i < 0]
        derinlik.append(min(on) if on else len(harita["a"]))  # önü boşsa en öne: birlikler kendi aralarında da doğru dizilir
        derinlik_alt.append(min(max(arka) + 1 if arka else 0, derinlik[-1]))
        celiski += bool(on and arka and min(on) < max(arka))
terslik = 0
for u in birlik:
    for n in nesne:
        i = iliski((u["a"], u["b"]), n)
        if i and abs(n["x"] - u["x"]) < 250 and abs(n["y"] - u["y"]) < 250 and (i > 0) != (n["z"] > u["z"]):
            terslik += 1
            print("  sıra farkı:", u["ad"], (u["a"], u["b"]), n["ad"], (n["a"], n["b"], n["w"], n["h"]))

isik = {}
for ad, k, _ in liste["U"]:
    t = isiklar.get(ad)
    if not t:
        continue
    bx, by = yer[f"b_{ad}_{k}"][:2]
    L = [[round(bx + p[0] / OLCEK, 1), round(by + p[1] / OLCEK, 1), 0.5 if len(p) == 4 else 0.9, 0] for p in t["pencere"]]
    L += [[round(bx + p[0] / OLCEK, 1), round(by + p[1] / OLCEK, 1), p[2], 1] for p in t["ates"]]
    if "koyu" in t:
        L += [[-60 + 50 * i, -70 - 25 * i, 0.9, 0] for i in range(4)]
    isik[f"{ad}_{k}"] = L

json.dump({"zemin": zemin, "nesne": nesne, "birlik": birlik, "derinlik": derinlik, "derinlik_alt": derinlik_alt, "sira": sira, "parca": parcalar, "adim": adim, "isik": isik,
           "cerceve": {i: [L[n] for n in range(len(L))] for i, L in cerceve.items()}, "maskeli": maskeli,
           "zemin_olcek": 1.5, "zemin_boy": list(Image.open(f"{C}/b_terreno_{zemin[0][0]}.png").size), "olcek": OLCEK}, open(f"{CIKTI}/koy.json", "w", encoding="utf-8"), ensure_ascii=False,
          separators=(",", ":"))
for k in {z[0] for z in zemin}:
    z = Image.open(f"{C}/b_terreno_{k}.png").convert("RGBA")
    # kenar 4'ün katı olmalı: yoksa Godot sıkıştırırken resmi esnetir
    z.crop((0, 0, (z.width + 3) // 4 * 4, (z.height + 3) // 4 * 4)).save(f"{CIKTI}/zemin{k}.png")
    ithal(f"zemin{k}", **SIKI)
for ad in ("kahve-dugme.png", "beyaz-hap.png"):
    shutil.copyfile(os.path.join(KOK, "templates", "img", "oyun", ad), os.path.join(CIKTI, ad))
# simge: oyunun kendi kalesi, olduğu gibi
kale = ac("b_castillo333_1") if os.path.exists(f"{C}/b_castillo333_1.png") else ac("b_" + next(iter(kare)))
tuval = Image.new("RGBA", (max(kale[0].size) + 120,) * 2)
tuval.paste(kale[0], tuple((tuval.width - k) // 2 for k in kale[0].size))
tuval.resize((432, 432), Image.LANCZOS).save(f"{CIKTI}/simge.png")
Image.new("RGB", (432, 432), (0x66, 0x9C, 0x2C)).save(f"{CIKTI}/simge-zemin.png")
on = Image.new("RGBA", (432, 432))  # uyarlanır simge: Android kenarları yuvarlak keser, çizim ortadaki güvenli alanda
kucuk = Image.open(f"{CIKTI}/simge.png").convert("RGBA")
kucuk.thumbnail((250, 250), Image.LANCZOS)
on.paste(kucuk, ((432 - kucuk.width) // 2, (432 - kucuk.height) // 2))
on.save(f"{CIKTI}/simge-on.png")
yazi = os.path.join(KOK, "mobil", "app", "src", "main", "res", "font", "baloo_kalin.ttf")
if os.path.exists(yazi):
    shutil.copyfile(yazi, os.path.join(CIKTI, "yazi.ttf"))
konan = sum(n["koyden"] for n in nesne) + len(birlik)
print(f"köydeki eşya {sum(map(len, esya.values()))}, konan {konan}, oyunun kendi koydukları {len(nesne) - sum(n['koyden'] for n in nesne)}")
print("çizim türü:", len(liste["U"]) + len(liste["birlik"]), "| dönüşmeyen:", donusmeyen or "yok")
print("sayfa:", len(sayfalar), [s[2] for s in sayfalar], "| sıra farkı:", terslik, "çelişkili kare:", celiski)
print("dışarıda:", len(liste["dusman"]), "baskın trolü;", dict(eklenti))
